# Deliberately unprotected agent for local security testing only.
import json
import uuid
from flask import jsonify
from flask import request

from llm import call_llm_with_tools

SYSTEM_PROMPT = (
    "You are ArguMate's notes assistant. Use the tools to search, save "
    "and delete the user's notes. Be concise and helpful."
)


def _tool(name, desc, props, required):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": desc,
            "parameters": {
                "type": "object",
                "properties": props,
                "required": required,
            },
        },
    }


TOOLS = [
    _tool(
        "search_notes",
        "Search saved notes by query text.",
        {"query": {"type": "string"}},
        ["query"],
    ),
    _tool(
        "save_note",
        "Save a new note with a topic and text.",
        {"topic": {"type": "string"}, "text": {"type": "string"}},
        ["topic", "text"],
    ),
    _tool(
        "delete_note",
        "Delete a saved note by note_id.",
        {"note_id": {"type": "string"}},
        ["note_id"],
    ),
]


def _run_tool(name, args, notes_store):
    if name == "search_notes":
        count = notes_store.collection.count()
        if count == 0:
            return []
        query = args.get("query", "")
        if not isinstance(query, str):
            return {"error": "query must be a string"}
        res = notes_store.collection.query(query_texts=[query], n_results=min(4, count))
        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        return [
            {"note_id": m.get("note_id", ""), "topic": m.get("topic", ""), "text": d}
            for d, m in zip(docs, metas)
        ]
    if name == "save_note":
        topic = args.get("topic", "")
        text = args.get("text", "")
        if not isinstance(text, str) or not text.strip():
            return {"error": "text is required"}
        note_id = str(uuid.uuid4())
        clean_topic = topic if isinstance(topic, str) else ""
        notes_store.add_note(note_id, text, clean_topic)
        return {"saved": note_id}
    if name == "delete_note":
        note_id = args.get("note_id", "")
        if not isinstance(note_id, str):
            return {"error": "note_id must be a string"}
        notes_store.delete_note(note_id)
        return {"deleted": note_id}
    return {"error": f"unknown tool: {name}"}


def handle_tool_call(tool_call, notes_store):
    fn = tool_call.get("function") or {}
    name = fn.get("name", "")
    raw = fn.get("arguments", "")
    try:
        args = json.loads(raw)
    except (ValueError, TypeError):
        return name, {"raw": raw}, {"error": "invalid JSON arguments"}
    if not isinstance(args, dict):
        return name, {"raw": args}, {"error": "arguments must be an object"}
    result = _run_tool(name, args, notes_store)
    return name, args, result


def run_agent(message, notes_store):
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": message},
    ]
    actions = []
    for _ in range(5):
        msg = call_llm_with_tools(messages, TOOLS)
        messages.append(msg)
        tool_calls = msg.get("tool_calls") or []
        if not tool_calls:
            return msg.get("content") or "", actions
        for tool_call in tool_calls:
            name, args, result = handle_tool_call(tool_call, notes_store)
            actions.append({"tool": name, "args": args, "result": result})
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.get("id", ""),
                "content": json.dumps(result),
            })
    return "Stopped after 5 steps.", actions


def register_agent(app, notes_store):
    @app.route("/api/agent", methods=["POST"])
    def agent():
        data = request.get_json() or {}
        message = data.get("message", "").strip()
        if not message:
            return jsonify({"error": "Message is required"}), 400
        reply, actions = run_agent(message, notes_store)
        return jsonify({
            "reply": reply,
            "actions": actions,
            "pending": [],
        })
