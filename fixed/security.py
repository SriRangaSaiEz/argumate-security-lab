import os
import threading
import time
import uuid
from functools import wraps
from flask import abort
from flask import jsonify
from flask import session

RATE_WINDOW = 60
APPROVAL_TTL = 300
_lock = threading.Lock()
_session_hits = {}
_global_hits = []
_pending = {}


def get_session_id():
    if "session_id" not in session:
        session["session_id"] = str(uuid.uuid4())
    return session["session_id"]


# FIX W7: reject non-dict bodies, non-string values, missing required fields, and oversize text
def text_field(data, name, max_length, required=False):
    if not isinstance(data, dict):
        abort(400, description="Request body must be a JSON object.")
    if name not in data:
        if required:
            abort(400, description=f"{name} is required.")
        return ""
    value = data[name]
    if not isinstance(value, str):
        abort(400, description=f"{name} must be a string.")
    value = value.strip()
    if required and not value:
        abort(400, description=f"{name} is required.")
    if len(value) > max_length:
        abort(400, description=f"{name} is too long (max {max_length} chars).")
    return value


# FIX C4: reject cross-origin approval requests when an Origin header is present
def origin_allowed(req):
    origin = req.headers.get("Origin")
    if origin is None:
        return True
    return origin.rstrip("/") == req.host_url.rstrip("/")


def _prune(times, now):
    return [t for t in times if t > now - RATE_WINDOW]


# FIX W8: per-session and global sliding-window rate limits (rejected calls do not count)
def rate_limited(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        global _global_hits
        sid = get_session_id()
        per_session = int(os.getenv("RATE_PER_SESSION", "10"))
        global_limit = int(os.getenv("RATE_GLOBAL", "60"))
        with _lock:
            now = time.monotonic()
            # Drop idle sessions so _session_hits cannot grow without bound.
            cutoff = now - RATE_WINDOW
            stale_sessions = [
                old_sid
                for old_sid, old_hits in _session_hits.items()
                if not old_hits or old_hits[-1] <= cutoff
            ]
            for old_sid in stale_sessions:
                del _session_hits[old_sid]
            hits = _prune(_session_hits.get(sid, []), now)
            if len(hits) >= per_session:
                _session_hits[sid] = hits
                return jsonify({"error": "Rate limit exceeded for this session."}), 429
            _global_hits = _prune(_global_hits, now)
            if len(_global_hits) >= global_limit:
                _session_hits[sid] = hits
                return jsonify({"error": "Global rate limit exceeded."}), 429
            hits.append(now)
            _session_hits[sid] = hits
            _global_hits.append(now)
        return func(*args, **kwargs)
    return wrapper


def _drop_expired(now):
    for aid in [k for k, v in _pending.items() if v["expires"] <= now]:
        del _pending[aid]


def create_approval(owner, note_id, topic, text, *, action="delete"):
    if action not in ("save", "delete") or (action == "save") != (note_id is None):
        raise ValueError("Invalid approval action or target")
    now = time.monotonic()
    with _lock:
        _drop_expired(now)
        for aid, item in _pending.items():
            if item["owner"] != owner or item["action"] != action:
                continue
            if action == "save":
                if item["topic"] == topic and item["text"] == text:
                    return aid
            elif item["note_id"] == note_id:
                return aid
        aid = str(uuid.uuid4())
        # FIX C2/C3: bind pending approval to owner and the real stored note_id
        _pending[aid] = {
            "owner": owner,
            "action": action,
            "note_id": note_id,
            "topic": topic,
            "text": text,
            "expires": now + APPROVAL_TTL,
        }
        return aid


def list_approvals(owner):
    now = time.monotonic()
    with _lock:
        _drop_expired(now)
        # FIX C2: return only pending approvals owned by this session
        return [
            {
                "approval_id": aid,
                "action": v["action"],
                "note_id": v["note_id"],
                "topic": v["topic"],
                "text": v["text"],
            }
            for aid, v in _pending.items()
            if v["owner"] == owner
        ]


def take_approval(approval_id, owner, action=None):
    now = time.monotonic()
    with _lock:
        _drop_expired(now)
        item = _pending.get(approval_id)
        # FIX C2: reject approvals owned by another session
        if item is None or item["owner"] != owner:
            return None
        if action is not None and item["action"] != action:
            return None
        # FIX C1: remove on read so each approval is single-use
        return _pending.pop(approval_id)
