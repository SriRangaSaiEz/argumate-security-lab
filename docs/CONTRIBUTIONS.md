# Argumate security lab contribution log

## Recorded roles

**Sri Ranga Sai, project owner and maintainer**

I planned the security review and designed the lab architecture around three versions of ArguMate — the original app, the version with an agent and the version with added safeguards. I tested the app, validated the results and wrote project documentation. I used Claude to help debug problems and refine the lab.

### Development and verification tools

- Google Antigravity generated most of the lab code. Claude also helped plan and review the lab, drafted documentation and the security report, ran the reported tests and captured screenshots. The original application is preserved in [original/](../original/).
- **Codex, 29 December 2026.** Recounted the saved simulator verdicts and real-model trials. Prepared this log and the [validation record](VALIDATION.md), and revised the project credits.

## Follow-up check (pending)

**Question:** Can the owner reject a proposed deletion and still retrieve the note?

1. Use a fresh local checkout after setup. Run `bash run_lab.sh serve fixed` with the default simulator. Open the printed local address in two separate browser profiles, A and B. Keep the server running throughout.
2. Save a synthetic note in A. Verify it is visible after a refresh in A and absent in B. Use [the normal-use test](../tests/test_normal_use.py) as a guide to request deletion through the agent in A.
3. Confirm the note remains available while approval is pending and that B sees no approval for A. Reject in A and refresh. The note should remain. Record any difference. If no approval appears, mark the exercise inconclusive and investigate the setup.
4. Explain where the server checks ownership and why a browser session alone cannot prove a person's identity. Attach redacted before/after screenshots without cookies or keys.

## Personal entry template

Copy these fields for each actual attempt. Record failures as well as successes.

- Date, contributor, commit tested and tool versions
- Question, prediction and reason for choosing the test
- Steps personally performed and files personally changed
- Assistance received, including generated code or suggestions
- Expected and observed outcomes, including failures or skips
- Link to a redacted log, screenshot, test diff or commit
- Decision, trade-off and remaining uncertainty
