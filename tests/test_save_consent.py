"""Offline Flask tests with synthetic notes and a deterministic model response."""
import json
import os
import secrets
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class ConsentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fixed"))
        cls.addClassCleanup(sys.path.pop, 0)
        from rag import NotesStore
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        store = NotesStore(path=cls.tmp.name)
        with patch.dict(os.environ, FLASK_SECRET_KEY=secrets.token_hex(32),
                        PYTHON_DOTENV_DISABLED="1"), patch("rag.NotesStore", return_value=store):
            import app
        cls.app = app.app

    def setUp(self):
        self.user = self.app.test_client()

    def propose(self):
        args = {"topic": "Schedule", "text": "Friday workshop"}
        call = {"id": "1", "function": {"name": "save_note", "arguments": json.dumps(args)}}
        replies = [{"role": "assistant", "tool_calls": [call]}, {"role": "assistant", "content": "Review"}]
        with patch("agent.call_llm_with_tools", side_effect=replies):
            result = self.user.post("/api/agent", json={"message": "Prepare a draft"})
        self.assertEqual(result.status_code, 200)
        pending, = result.json["pending"]
        self.assertEqual(pending["action"], "save")
        self.assertEqual(pending["text"], args["text"])
        self.assertEqual(self.notes(), [])
        return "/api/approvals/" + pending["approval_id"]

    def notes(self):
        return self.user.get("/api/notes").json["notes"]

    def test_approve_once(self):
        url = self.propose()
        self.assertEqual(url, self.propose())
        data = {"action": "save", "decision": "approve", "text": "Different", "topic": "Different"}
        self.assertEqual(self.user.post(url, json=data).json["status"], "saved")
        self.assertEqual(self.user.post(url, json=data).status_code, 404)
        note, = self.notes()
        self.assertEqual((note["topic"], note["preview"]), ("Schedule", "Friday workshop"))

    def test_reject(self):
        url = self.propose()
        data = {"action": "save", "decision": "reject"}
        self.assertEqual(self.user.post(url, json=data).json["status"], "rejected")
        data["decision"] = "approve"
        self.assertEqual(self.user.post(url, json=data).status_code, 404)
        self.assertFalse(self.notes())

    def test_session_and_action_binding(self):
        url = self.propose()
        other = self.app.test_client()
        data = {"action": "save", "decision": "approve"}
        self.assertEqual(other.get("/api/approvals").json["pending"], [])
        self.assertEqual(other.post(url, json=data).status_code, 404)
        self.assertEqual(self.user.post(url, json={"decision": "approve"}).status_code, 404)
        self.assertEqual(self.user.post(url, json=data, headers={"Origin": "https://example.invalid"}).status_code, 403)
        self.assertFalse(self.notes())
        self.assertEqual(self.user.post(url, json=data).status_code, 200)

    def test_expiry(self):
        url = self.propose()
        import security
        from time import monotonic
        with patch.object(security, "time") as clock:
            clock.monotonic.return_value = monotonic() + security.APPROVAL_TTL + 1
            result = self.user.post(url, json={"decision": "approve", "action": "save"})
        self.assertEqual(result.status_code, 404)
        self.assertFalse(self.notes())

    def test_manual_save_and_delete(self):
        result = self.user.post("/api/notes", json={"topic": "Local", "text": "Personal note"})
        note_id = result.json["note_id"]
        self.assertEqual(len(self.notes()), 1)
        from security import create_approval
        with self.user.session_transaction() as session:
            aid = create_approval(session["session_id"], note_id, "Local", "Personal note")
        result = self.user.post("/api/approvals/" + aid, json={"decision": "approve"})
        self.assertEqual(result.json["status"], "deleted")
        self.assertFalse(self.notes())


if __name__ == "__main__":
    unittest.main()
