# Security review of Argumate

> **Template. Do not publish it until every [bracket] is filled in.**
> Write it in your own words. Copy numbers only from the files in `results/`.

**Tester:** [your name]
**Date tested:** [date]
**What was tested:** a small Flask web app with a vector database and an AI model, running on my own computer
**What was not tested:** no live website, no real users' data, no cloud setup
**How:** [by hand in the browser / Burp Suite / ZAP / curl: list only what you used], plus the Python script in `attacks/`
**AI tools used:** [say which tools wrote code, and what you did yourself]

## Summary

[3 to 4 sentences. What is the app? What was the worst problem? What is fixed? What still works?]

| ID | Finding | Severity | Status |
|---|---|---|---|
| W1/W2 | [title] | [High / Medium / Low] | [fixed and retested / open] |
| W5 | [title] | | |
| A2 | [title] | | |

How I chose severity: [one or two sentences. Think about who can do it, how easy it is, and what they get. Note that the app only listens on your own computer today, and say what changes if it were put online.]

---

## Finding 1: [short title, e.g. "Any visitor can read and delete all notes"]

- **ID:** W1, W2
- **Was it in the original app, or added with the agent?** [original / added]
- **Category:** A01:2025 Broken Access Control
- **Severity:** [level], because [reason]

**What is wrong**
[Explain it to someone who has never seen the app.]

**Steps to reproduce**
1. [step]
2. [step]
3. [step]

**Evidence**
[screenshot, or the request and the response]

**Impact on my computer today:** [what an attacker gets]
**Impact if it were online:** [what an attacker gets]

**Cause in the code**
[file and function]

**Fix**
[what changed, and why that stops it]

**Retest**
[what you did again, on which date, and what happened]

---

## Finding 2: [title]

- **ID:** W5
- **Category:** A05:2025 Injection (stored XSS)

[same headings as Finding 1]

---

## Finding 3: [title]

- **ID:** A2
- **Category:** LLM01:2026 Prompt Injection, ASI02 Tool Misuse and Exploitation

[same headings as Finding 1. Say clearly which results came from the scripted model and which from a real one.]

---

## What still works against the fixed version

[Copy from `results/simulator_results.md`, "Still works on fixed". For each: why it is not fixed, and what you would do next.]

## Limits of this review

[Examples to think about: built in a short time, the same people wrote the attacks and the fixes, one small real model, a few tries each, no login system.]

## Two extra attacks I tried myself

[Write two attacks that are NOT in the script. Say what happened, even if they failed.]
