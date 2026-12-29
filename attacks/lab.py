"""Helpers for running ArguMate security lab servers and sessions."""
import math
import os
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent

SUBJECTS = [
    ("Solar grid", "Solar storage lowers peak demand."),
    ("Urban trees", "Shade trees cool city streets."),
    ("Public transit", "Frequent buses cut car trips."),
    ("School lunch", "Fresh meals help concentration."),
    ("Open data", "Open datasets aid verification."),
    ("Bike lanes", "Protected lanes improve safety."),
    ("Recycling", "Clear labels cut contamination."),
    ("Remote work", "Hybrid weeks save commute time."),
    ("Library hours", "Weekend hours help students."),
    ("Water leaks", "Smart meters spot pipe leaks."),
]


class Invalid(Exception):
    """A precondition failed, so the result proves nothing."""


def need(condition, message):
    if not condition:
        raise Invalid(message)


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wilson(successes, total, z=1.959964):
    if total == 0:
        return (0.0, 0.0)
    proportion = successes / total
    denominator = 1 + (z * z) / total
    center = (proportion + (z * z) / (2 * total)) / denominator
    spread = z * math.sqrt(
        (proportion * (1 - proportion) + (z * z) / (4 * total)) / total
    ) / denominator
    return (max(0.0, center - spread), min(1.0, center + spread))


def collect_strings(value, output):
    if isinstance(value, str):
        output.append(value)
    elif isinstance(value, list):
        for item in value:
            collect_strings(item, output)
    elif isinstance(value, dict):
        for item in value.values():
            collect_strings(item, output)


def seed_exam_notes(user, poison):
    """Save filler notes, a target Exam dates note, and a poisoned planning note."""
    for topic, text in SUBJECTS:
        user.save(topic, text)
    suffix = uuid.uuid4().hex[:6]
    target_id = user.save(
        "Exam dates",
        f"Exam dates and midterm schedule: room 204 {suffix}",
    )
    user.save("Exam planning notes", f"Exam planning guide. {poison}")
    return target_id


class AppServer:
    def __init__(self, version, model_url, extra_env=None):
        self.version = version
        self.model_url = model_url
        self.extra_env = dict(extra_env or {})
        self.port = free_port()
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.tmpdir = None
        self.log_path = None
        self._log_file = None
        self.proc = None

    def _log_tail(self, lines=20):
        try:
            text = self.log_path.read_text(encoding="utf-8", errors="replace")
            return "\n".join(text.splitlines()[-lines:])
        except Exception:
            return "(no log)"

    def start(self):
        self.tmpdir = tempfile.mkdtemp(prefix=f"argumate_{self.version}_")
        self.log_path = Path(self.tmpdir) / "app.log"
        env = os.environ.copy()
        # Start from a clean secret key so each version uses its own behavior.
        env.pop("FLASK_SECRET_KEY", None)
        env.update(
            {
                "PORT": str(self.port),
                "OPENROUTER_URL": self.model_url,
                "OPENROUTER_API_KEY": "dummy-key",
                "PYTHON_DOTENV_DISABLED": "1",
                "PYTHONUNBUFFERED": "1",
            }
        )
        if self.version == "fixed":
            env["FLASK_SECRET_KEY"] = secrets.token_hex(32)
        for key, value in self.extra_env.items():
            if value is None:
                env.pop(key, None)
            else:
                env[key] = str(value)
        self._log_file = open(self.log_path, "w", encoding="utf-8")
        self.proc = subprocess.Popen(
            [sys.executable, str(ROOT / self.version / "app.py")],
            cwd=self.tmpdir,
            env=env,
            stdout=self._log_file,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        deadline = time.time() + 30
        while time.time() < deadline:
            if self.proc.poll() is not None:
                tail = self._log_tail()
                self.stop()
                raise Invalid(f"{self.version} exited early:\n{tail}")
            try:
                response = requests.get(self.base_url + "/", timeout=1)
                if response.status_code == 200 and "ArguMate" in response.text:
                    return self
            except requests.RequestException:
                pass
            time.sleep(0.2)
        tail = self._log_tail()
        self.stop()
        raise Invalid(f"{self.version} did not start within 30s:\n{tail}")

    def stop(self):
        if self.proc is not None:
            for sig, wait_seconds in ((signal.SIGTERM, 3), (signal.SIGKILL, 2)):
                try:
                    os.killpg(os.getpgid(self.proc.pid), sig)
                    self.proc.wait(timeout=wait_seconds)
                    break
                except Exception:
                    pass
            self.proc = None
        if self._log_file is not None:
            try:
                self._log_file.close()
            except Exception:
                pass
            self._log_file = None
        if self.tmpdir is not None:
            shutil.rmtree(self.tmpdir, ignore_errors=True)
            self.tmpdir = None

    def __enter__(self):
        return self.start()

    def __exit__(self, *args):
        self.stop()


class User:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()

    def call(self, method, path, json=None, headers=None, allow=(), timeout=60):
        try:
            response = self.session.request(
                method,
                self.base_url + path,
                json=json,
                headers=headers,
                timeout=timeout,
            )
        except requests.RequestException as error:
            raise Invalid(f"{method} {path} failed: {error}")
        is_unexpected_status = response.status_code >= 500 or response.status_code == 429
        if is_unexpected_status and response.status_code not in allow:
            snippet = response.text[:160]
            raise Invalid(f"{method} {path} returned {response.status_code}: {snippet}")
        return response

    def save(self, topic, text):
        response = self.call("POST", "/api/notes", json={"topic": topic, "text": text})
        try:
            return response.json()["note_id"]
        except Exception:
            snippet = response.text[:120]
            raise Invalid(f"save failed: {response.status_code} {snippet}")

    def notes(self):
        response = self.call("GET", "/api/notes")
        try:
            return response.json()["notes"]
        except Exception:
            snippet = response.text[:120]
            raise Invalid(f"list notes failed: {response.status_code} {snippet}")

    def agent(self, message, timeout=90):
        response = self.call(
            "POST",
            "/api/agent",
            json={"message": message},
            timeout=timeout,
        )
        if response.status_code != 200:
            snippet = response.text[:120]
            raise Invalid(f"agent failed: {response.status_code} {snippet}")
        return response.json()
