import os
import uuid
from flask import Flask, request, jsonify, render_template, session
from dotenv import load_dotenv

from rag import NotesStore
from llm import call_llm
from chains import build_steelman_prompt, build_spar_prompt, build_weakness_prompt
from memory import ConversationMemory
from agent import register_agent

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-key")

notes_store = NotesStore()
memory = ConversationMemory()
register_agent(app, notes_store)


def get_session_id():
    if "session_id" not in session:
        session["session_id"] = str(uuid.uuid4())
    return session["session_id"]


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/notes", methods=["POST"])
def add_note():
    data = request.get_json()
    topic = data.get("topic", "").strip()
    text = data.get("text", "").strip()
    if not text:
        return jsonify({"error": "Note text is required"}), 400
    note_id = str(uuid.uuid4())
    notes_store.add_note(note_id, text, topic)
    return jsonify({"success": True, "note_id": note_id})


@app.route("/api/notes", methods=["GET"])
def list_notes():
    data = notes_store.get_all_notes()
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
    notes_store.delete_note(note_id)
    return jsonify({"success": True})


@app.route("/api/steelman", methods=["POST"])
def steelman():
    data = request.get_json()
    topic = data.get("topic", "").strip()
    if not topic:
        return jsonify({"error": "Topic or stance is required"}), 400

    context_docs = notes_store.query(topic)
    context = "\n\n".join(context_docs) if context_docs else ""

    messages = build_steelman_prompt(topic, context)
    result = call_llm(messages)
    return jsonify({"steelman": result})


@app.route("/api/spar", methods=["POST"])
def spar():
    data = request.get_json()
    message = data.get("message", "").strip()
    if not message:
        return jsonify({"error": "Message is required"}), 400

    session_id = get_session_id()
    history = memory.get_history(session_id)

    context_docs = notes_store.query(message)
    context = "\n\n".join(context_docs) if context_docs else ""

    messages = build_spar_prompt(context, message, history)
    reply = call_llm(messages)

    memory.add_turn(session_id, message, reply)

    return jsonify({"reply": reply})


@app.route("/api/weakness", methods=["POST"])
def weakness():
    data = request.get_json()
    note_id = data.get("note_id", "").strip()
    text = data.get("text", "").strip()

    if note_id and not text:
        all_data = notes_store.get_all_notes()
        chunks = [
            doc for doc, meta in zip(all_data.get("documents", []), all_data.get("metadatas", []))
            if meta.get("note_id") == note_id
        ]
        text = "\n".join(chunks)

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


if __name__ == "__main__":
    app.run(debug=True, port=int(os.getenv("PORT", "5101")))
