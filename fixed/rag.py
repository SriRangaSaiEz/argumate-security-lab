import chromadb
from chromadb.utils import embedding_functions


def _chunk_index(chunk_id):
    parts = chunk_id.rsplit("_", 1)
    return int(parts[1]) if len(parts) == 2 and parts[1].isdigit() else 0


class NotesStore:
    def __init__(self, path="chroma_db"):
        self.client = chromadb.PersistentClient(path=path)
        self.embedding_fn = embedding_functions.DefaultEmbeddingFunction()
        self.collection = self.client.get_or_create_collection(
            name="arguments",
            embedding_function=self.embedding_fn
        )

    def _chunk_text(self, text, chunk_size=500, overlap=50):
        words = text.split()
        if len(words) <= chunk_size:
            return [text]
        chunks = []
        start = 0
        while start < len(words):
            end = start + chunk_size
            chunks.append(" ".join(words[start:end]))
            start = end - overlap
        return chunks

    # FIX W1: store owner metadata on every chunk
    def add_note(self, note_id, text, topic, owner):
        chunks = self._chunk_text(text)
        ids = [f"{note_id}_{i}" for i in range(len(chunks))]
        metadatas = [{"topic": topic, "note_id": note_id, "owner": owner} for _ in chunks]
        self.collection.add(documents=chunks, ids=ids, metadatas=metadatas)

    # FIX W4: return note text from owner-scoped search for spar and steelman
    def query(self, question, owner, n_results=4):
        return [note["text"] for note in self.search_notes(question, owner, n_results=n_results)]

    # FIX W4/A1: owner-scoped vector search returning note dicts
    def search_notes(self, question, owner, n_results=4):
        results = self.collection.query(
            query_texts=[question],
            n_results=n_results,
            where={"owner": owner},
        )
        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        return [
            {"note_id": m.get("note_id", ""), "topic": m.get("topic", ""), "text": d}
            for d, m in zip(docs, metas)
        ]

    # FIX W1: list only notes owned by this session
    def get_all_notes(self, owner):
        return self.collection.get(where={"owner": owner})

    # FIX W3: fetch one note only if owned by this session
    def get_note(self, note_id, owner):
        data = self.collection.get(where={"$and": [{"note_id": note_id}, {"owner": owner}]})
        ids = data.get("ids", [])
        if not ids:
            return None
        paired = sorted(zip(ids, data.get("documents", []), data.get("metadatas", [])), key=lambda item: _chunk_index(item[0]))
        return {
            "note_id": note_id,
            "topic": paired[0][2].get("topic", ""),
            "text": "\n".join(doc for _, doc, _ in paired),
        }

    # FIX W2: delete only if note belongs to this owner; return whether anything was deleted
    def delete_note(self, note_id, owner):
        where = {"$and": [{"note_id": note_id}, {"owner": owner}]}
        existing = self.collection.get(where=where, include=[])
        if not existing.get("ids"):
            return False
        self.collection.delete(where=where)
        return True
