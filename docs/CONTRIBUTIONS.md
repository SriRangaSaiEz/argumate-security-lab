# ArguMate security lab contributors

## Recorded roles

**Sri Ranga Sai · Project owner and maintainer**

### My work

I planned the review and designed the lab around three versions of ArguMate. Keeping the [original app](../original/) separate from the agent extension let me distinguish problems in the existing app from risks introduced by the new tools. I tested the app, validated results and wrote project documentation. Claude helped me debug and refine the lab.

### Screenshot capture

I ran the [Chrome capture script](../attacks/take_screenshots.py) as part of my testing. The [ten archived images](screenshots/) first appeared in [commit 9a98841](https://github.com/SriRangaSaiEz/argumate-security-lab/commit/9a98841271d806ebbaa4861766ae480c90294b7a), whose report attributes that capture to Claude. There is no separate dated log tying my run to these specific files. The [report](report.md) therefore treats them as one set of scripted observations.

## Implementation and review

Google Antigravity generated most of the lab code. Claude assisted with planning, debugging, test automation and drafts of the report and documentation. Codex checked the saved results, revised the documentation and implemented the subsequent approval step for agent saves. Codex ran the [five consent tests](../tests/test_save_consent.py) with synthetic notes and prepared the [offline AWS policy exercise](AWS_REVIEW.md). The recorded runs came from this project team and its tools, with no independent assessment.

## What the evidence supports

- [Browser report](report.md) — The application asked for approval before a deletion. After rejection, both notes remained. The screenshots document the scripted browser run.
- [Model trials](../results/real_model_summary.md) — Codex checked 60 stored trials per version across five tasks. On a direct request, the revised agent called the deletion tool 10 times in 10 trials but selected the intended note zero times. That makes the model's deletion result inconclusive.
- [Validation record](VALIDATION.md) — Scope, limitations and instructions for reproducing the approval check. Recounting saved results did not involve running a new model experiment.
