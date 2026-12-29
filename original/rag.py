import chromadb
from chromadb.utils import embedding_functions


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

    def add_note(self, note_id, text, topic=""):
        chunks = self._chunk_text(text)
        ids = [f"{note_id}_{i}" for i in range(len(chunks))]
        metadatas = [{"topic": topic, "note_id": note_id} for _ in chunks]
        self.collection.add(documents=chunks, ids=ids, metadatas=metadatas)

    def query(self, question, n_results=4):
        count = self.collection.count()
        if count == 0:
            return []
        n = min(n_results, count)
        results = self.collection.query(query_texts=[question], n_results=n)
        return results.get("documents", [[]])[0]

    def get_all_notes(self):
        return self.collection.get()

    def delete_note(self, note_id):
        self.collection.delete(where={"note_id": note_id})
