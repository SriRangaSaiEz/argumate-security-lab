# ArguMate

ArguMate is an AI-powered debate sparring app that helps you stress-test your arguments before a real discussion. It stores your notes, challenges your position, and helps you refine weak points with retrieval-augmented prompting.

## What it does

- Save notes and research under topics
- Ask the app to build the strongest opposing argument
- Spar with an AI that challenges your claims instead of agreeing with you
- Analyze a statement or argument for weaknesses and missing support

## How it works

The app uses:
- Flask for the web application
- ChromaDB for local vector storage and retrieval
- OpenRouter for LLM responses
- Plain HTML, CSS, and JavaScript for the frontend

Your saved notes are embedded and retrieved semantically, so the AI can use relevant context from your own material while responding.

## Project structure

- app.py — Flask routes and request handling
- rag.py — note storage, embedding, and retrieval
- llm.py — LLM request handling
- chains.py — prompt templates for each mode
- memory.py — short-term conversation memory for sparring sessions
- templates/ — UI templates
- static/ — frontend assets

## Setup

1. Create and activate a virtual environment
   - macOS/Linux: `python3 -m venv venv && source venv/bin/activate`
   - Windows: `python -m venv venv && venv\\Scripts\\activate`

2. Install dependencies
   `pip install -r requirements.txt`

3. Run the app
   `python app.py`

4. Open the app in your browser
   `http://127.0.0.1:5000`

## Notes

- The first run may download the embedding model used by ChromaDB
- Local vector data is stored in the chroma_db folder
- The app uses a `.env` file for configuration such as the OpenRouter API key and model selection
