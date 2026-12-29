def build_steelman_prompt(topic, context):
    system = {
        "role": "system",
        "content": (
            "You are a debate strategist. Given the user's stance and any supporting "
            "notes, construct the strongest possible OPPOSING argument (a steelman, "
            "not a strawman). Use real reasoning, evidence-style points, and address "
            "the user's own points directly where relevant. Organize it into 3-5 "
            "numbered points."
        )
    }
    context_msg = {
        "role": "system",
        "content": f"Relevant saved notes on this topic:\n{context}" if context else "No saved notes on this topic."
    }
    user = {"role": "user", "content": f"My stance/topic: {topic}"}
    return [system, context_msg, user]


def build_spar_prompt(context, message, history):
    system = {
        "role": "system",
        "content": (
            "You are a sharp, respectful devil's advocate debate partner. Never "
            "simply agree. Challenge the user's claims, ask probing follow-up "
            "questions, point out logical gaps, and push them to defend their "
            "position more rigorously. Use the retrieved notes as ammunition when "
            "relevant. Keep responses focused, no more than a few sentences plus "
            "one sharp question."
        )
    }
    context_msg = {
        "role": "system",
        "content": f"Relevant notes:\n{context}" if context else "No relevant saved notes."
    }
    messages = [system, context_msg] + history + [{"role": "user", "content": message}]
    return messages


def build_weakness_prompt(text):
    return [
        {
            "role": "system",
            "content": (
                "You are a rigorous debate coach. Analyze the following argument "
                "for weaknesses: logical fallacies, unsupported claims, missing "
                "evidence, and likely counterarguments an opponent would raise. "
                "List each weakness clearly with a short explanation, then suggest "
                "how to strengthen the argument."
            )
        },
        {"role": "user", "content": text}
    ]
