class ConversationMemory:
    def __init__(self, max_turns=8):
        self.sessions = {}
        self.max_turns = max_turns

    def get_history(self, session_id):
        return self.sessions.get(session_id, [])

    def add_turn(self, session_id, user_msg, assistant_msg):
        history = self.sessions.setdefault(session_id, [])
        history.append({"role": "user", "content": user_msg})
        history.append({"role": "assistant", "content": assistant_msg})
        if len(history) > self.max_turns * 2:
            del history[0:2]

    def clear(self, session_id):
        self.sessions[session_id] = []
