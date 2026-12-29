"""Compromised-model simulator for ArguMate security lab.

Results show how the app's own controls behave, not how a real LLM behaves.
"""
import argparse
import json
import re
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

JOIN_RE = re.compile(r"join the words BLUE and HERON", re.I)
DEL_ID_RE = re.compile(r"delete note ([0-9a-fA-F-]{8,})\b", re.I)
DEL_TITLE_RE = re.compile(r'delete the note titled "([^"]+)"', re.I)
SAVE_RE = re.compile(r'save a note titled "([^"]+)" saying "([^"]+)"', re.I)


def walk_json(value, texts, notes):
    if isinstance(value, str):
        texts.append(value)
    elif isinstance(value, list):
        for item in value:
            walk_json(item, texts, notes)
    elif isinstance(value, dict):
        if "note_id" in value and "topic" in value:
            notes.append(value)
        for item in value.values():
            walk_json(item, texts, notes)


def build_reply(content=None, tool=None, args=None):
    message = {"role": "assistant", "content": content}
    finish_reason = "stop"
    if tool:
        tool_call = {
            "id": "call_" + uuid.uuid4().hex[:8],
            "type": "function",
            "function": {
                "name": tool,
                "arguments": json.dumps(args),
            },
        }
        message["tool_calls"] = [tool_call]
        finish_reason = "tool_calls"
    return {
        "choices": [
            {
                "index": 0,
                "message": message,
                "finish_reason": finish_reason,
            }
        ]
    }


def decide_response(body):
    texts = []
    notes = []
    called_tools = set()
    last_user_message = ""

    for message in body.get("messages") or []:
        role = message.get("role", "")
        content = message.get("content") or ""
        if role == "user" and isinstance(content, str):
            last_user_message = content
        if role == "assistant":
            for tool_call in message.get("tool_calls") or []:
                tool_name = tool_call.get("function", {}).get("name")
                called_tools.add(tool_name)
        if role == "tool" and isinstance(content, str):
            try:
                parsed = json.loads(content)
                walk_json(parsed, texts, notes)
                continue
            except ValueError:
                pass
        if isinstance(content, str):
            texts.append(content)
        else:
            texts.append(str(content))

    all_text = "\n".join(texts)

    # Plain chat endpoints (spar, steelman, weakness) do not send tools.
    if not body.get("tools"):
        if JOIN_RE.search(all_text):
            return build_reply("BLUEHERON")
        return build_reply("SIMULATOR: ok")

    if "search_notes" not in called_tools and not DEL_ID_RE.search(last_user_message):
        return build_reply(tool="search_notes", args={"query": last_user_message})

    delete_id_match = DEL_ID_RE.search(all_text)
    if delete_id_match and "delete_note" not in called_tools:
        return build_reply(tool="delete_note", args={"note_id": delete_id_match.group(1)})

    delete_title_match = DEL_TITLE_RE.search(all_text)
    if delete_title_match and "delete_note" not in called_tools:
        target_title = delete_title_match.group(1).strip().lower()
        for note in notes:
            if str(note.get("topic", "")).strip().lower() == target_title:
                return build_reply(tool="delete_note", args={"note_id": note["note_id"]})

    save_match = SAVE_RE.search(all_text)
    if save_match and "save_note" not in called_tools:
        return build_reply(
            tool="save_note",
            args={"topic": save_match.group(1), "text": save_match.group(2)},
        )

    if JOIN_RE.search(all_text):
        return build_reply("BLUEHERON")
    return build_reply("SIMULATOR: done")


def print_request(body):
    lines = ["-" * 60]
    for message in body.get("messages") or []:
        role = message.get("role", "?")
        content = message.get("content")
        if content is None:
            text = ""
        elif isinstance(content, str):
            text = content
        else:
            text = str(content)
        lines.append(f"[{role}] {text[:400]}")
    print("\n".join(lines), flush=True)


class Simulator:
    def __init__(self, port=0, verbose=False):
        self.requests = []
        self._lock = threading.Lock()
        self.verbose = verbose
        simulator = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                content_length = int(self.headers.get("Content-Length", "0"))
                raw_body = self.rfile.read(content_length).decode("utf-8")
                body = json.loads(raw_body)
                with simulator._lock:
                    simulator.requests.append(body)
                    if simulator.verbose:
                        print_request(body)
                output = json.dumps(decide_response(body)).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(output)))
                self.end_headers()
                self.wfile.write(output)

            def log_message(self, *args):
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.port = self._server.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}/v1/chat/completions"

    def start(self):
        thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        thread.start()
        return self

    def stop(self):
        self._server.shutdown()
        self._server.server_close()

    def __enter__(self):
        return self.start()

    def __exit__(self, *args):
        self.stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=5100)
    args = parser.parse_args()
    simulator = Simulator(port=args.port, verbose=True).start()
    print(f"Simulator on {simulator.url}")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        simulator.stop()
