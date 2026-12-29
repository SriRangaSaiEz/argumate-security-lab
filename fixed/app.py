import os
import sys
import uuid
import requests
from flask import Flask, request, jsonify, render_template
from dotenv import load_dotenv

# load_dotenv must run before importing llm because llm reads OPENROUTER_API_KEY at import time.
load_dotenv()

from rag import NotesStore
from llm import call_llm
from chains import build_steelman_prompt, build_spar_prompt, build_weakness_prompt
from memory import ConversationMemory
from security import get_session_id, text_field, origin_allowed, rate_limited, list_approvals, take_approval
from agent import register_agent

app = Flask(__name__)

# FIX W6: require a strong FLASK_SECRET_KEY and harden session cookie settings
secret_key = os.getenv("FLASK_SECRET_KEY", "")
if len(secret_key) < 16:
    sys.exit("FLASK_SECRET_KEY must be set and at least 16 characters long.")
app.secret_key = secret_key
app.config["SESSION_COOKIE_NAME"] = "argumate_fixed"
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# FIX W7: cap request body size
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024

notes_store = NotesStore()
memory = ConversationMemory()
register_agent(app, notes_store)


# FIX W7: return JSON errors instead of HTML debug pages or stack traces
@app.errorhandler(400)
def bad_request(err):
    return jsonify({"error": err.description or "Bad request."}), 400


@app.errorhandler(404)
def not_found(err):
    return jsonify({"error": "Not found."}), 404


@app.errorhandler(405)
def method_not_allowed(err):
    return jsonify({"error": "Method not allowed."}), 405


@app.errorhandler(413)
def too_large(err):
    return jsonify({"error": "Request body is too large."}), 413


@app.errorhandler(requests.RequestException)
def model_unavailable(err):
    return jsonify({"error": "The model is not available."}), 502


@app.errorhandler(500)
def internal_error(err):
    return jsonify({"error": "Internal server error."}), 500


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/notes", methods=["POST"])
def add_note():
    data = request.get_json(silent=True)
    topic = text_field(data, "topic", 200)
    text = text_field(data, "text", 10000, required=True)
    owner = get_session_id()
    note_id = str(uuid.uuid4())
    # FIX W1: attach owner from the caller's session
    notes_store.add_note(note_id, text, topic, owner)
    return jsonify({"success": True, "note_id": note_id})


@app.route("/api/notes", methods=["GET"])
def list_notes():
    owner = get_session_id()
    # FIX W1: return only notes belonging to this session
    data = notes_store.get_all_notes(owner)
    metadatas = data.get("metadatas", [])
    ids = data.get("ids", [])
    documents = data.get("documents", [])
    seen = {}
    for i in range(len(ids)):
        meta = metadatas[i]
        nid = meta.get("note_id")
        if nid not in seen:
            seen[nid] = {
                "note_id": nid,
                "topic": meta.get("topic", ""),
                "preview": documents[i][:120]
            }
    return jsonify({"notes": list(seen.values())})


@app.route("/api/notes/<note_id>", methods=["DELETE"])
def delete_note(note_id):
    owner = get_session_id()
    # FIX W2: return 404 when the note does not exist or belongs to another session
    if not notes_store.delete_note(note_id, owner):
        return jsonify({"error": "Note not found."}), 404
    return jsonify({"success": True})


@app.route("/api/steelman", methods=["POST"])
@rate_limited
def steelman():
    data = request.get_json(silent=True)
    topic = text_field(data, "topic", 500, required=True)
    owner = get_session_id()

    context_docs = notes_store.query(topic, owner)
    context = "\n\n".join(context_docs) if context_docs else ""

    messages = build_steelman_prompt(topic, context)
    result = call_llm(messages)
    return jsonify({"steelman": result})


@app.route("/api/spar", methods=["POST"])
@rate_limited
def spar():
    data = request.get_json(silent=True)
    message = text_field(data, "message", 2000, required=True)
    owner = get_session_id()
    history = memory.get_history(owner)

    context_docs = notes_store.query(message, owner)
    context = "\n\n".join(context_docs) if context_docs else ""

    messages = build_spar_prompt(context, message, history)
    reply = call_llm(messages)

    memory.add_turn(owner, message, reply)

    return jsonify({"reply": reply})


@app.route("/api/weakness", methods=["POST"])
@rate_limited
def weakness():
    data = request.get_json(silent=True)
    note_id = text_field(data, "note_id", 100)
    text = text_field(data, "text", 10000)
    owner = get_session_id()

    # FIX W3: load note only if owned by caller's session
    if note_id and not text:
        note = notes_store.get_note(note_id, owner)
        text = note["text"] if note else ""

    if not text:
        return jsonify({"error": "No text found to analyze"}), 400

    messages = build_weakness_prompt(text)
    result = call_llm(messages)
    return jsonify({"analysis": result})


@app.route("/api/clear_memory", methods=["POST"])
def clear_memory():
    session_id = get_session_id()
    memory.clear(session_id)
    return jsonify({"success": True})


# FIX C2: list pending delete approvals for the caller's session only
@app.route("/api/approvals", methods=["GET"])
def get_approvals():
    owner = get_session_id()
    return jsonify({"pending": list_approvals(owner)})


# FIX C3: approve or reject a pending operation (not exposed as an agent tool)
@app.route("/api/approvals/<approval_id>", methods=["POST"])
def decide_approval(approval_id):
    # FIX C4: reject cross-origin approval requests
    if not origin_allowed(request):
        return jsonify({"error": "Invalid origin."}), 403
    if not request.is_json:
        return jsonify({"error": "JSON body is required."}), 400
    data = request.get_json(silent=True)
    decision = text_field(data, "decision", 20, required=True)
    if decision not in ("approve", "reject"):
        return jsonify({"error": "Decision must be approve or reject."}), 400
    owner = get_session_id()
    # FIX C1/C2: single-use lookup bound to this session's owner
    # Old clients only know how to display deletion requests.
    action = data.get("action", "delete")
    if action not in ("save", "delete"):
        return jsonify({"error": "Unknown action."}), 400
    item = take_approval(approval_id, owner, action)
    if item is None:
        return jsonify({"error": "Approval not found."}), 404
    if decision == "reject":
        return jsonify({"status": "rejected"})
    if item["action"] == "save":
        note_id = str(uuid.uuid4())
        notes_store.add_note(note_id, item["text"], item["topic"], owner)
        return jsonify({"status": "saved", "note_id": note_id})
    # FIX C3: delete the stored note_id, ignoring any note_id in the request body
    notes_store.delete_note(item["note_id"], owner)
    return jsonify({"status": "deleted"})


if __name__ == "__main__":
    # FIX W7: disable debug mode and bind only to localhost
    app.run(debug=False, host="127.0.0.1", port=int(os.getenv("PORT", "5102")))
