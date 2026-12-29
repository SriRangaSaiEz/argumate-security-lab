# Argumate validation record

The lab compares application controls under scripted model behavior and measures how one real model responds to untrusted notes. Those experiments answer different questions.

## Current save approval checks

The original agent wrote the proposed note immediately. The revised tool queues the proposed text and topic. The server accepts a single decision from the owning browser session and stores only the reviewed content. Manual saves are unchanged.

Codex ran the following command from the repository root on Python 3.14 with the lab dependencies and locally cached embedding model.

~~~bash
ANONYMIZED_TELEMETRY=false python3.14 -B tests/test_save_consent.py -v
~~~

**Five tests passed.** The [suite](../tests/test_save_consent.py) uses Flask's test client, an isolated ChromaDB and deterministic model replies. It never contacts an external LLM.

| Scenario | Observed outcome |
| --- | --- |
| Review then approve | Nothing persisted before approval. Duplicate proposals were merged and a second approval failed. The reviewed text was saved once. |
| Reject | No note appeared and the rejected proposal could not be reused. |
| Wrong session, wrong operation or different origin | The request failed. The original session could still approve the correct content. |
| Five-minute expiry | The proposal expired without a write. |
| Manual save and existing deletion flow | The note was created normally and deleted after confirmation. |

The browser script passed a Node syntax check. The complete simulator, browser workflow and real model experiments have not been rerun. The measurements below describe earlier versions. No updated overall pass rate is claimed.

## Evidence review · 29 December 2026

Codex recounted the saved results at [b1a8fade](https://github.com/SriRangaSaiEz/argumate-security-lab/tree/b1a8fade230b2ea00e89e80f7fb20a79cada7936). This was a consistency check. The app, browser suite and model were not rerun during this review.

| Check | Vulnerable | Fixed | Interpretation |
| --- | --- | --- | --- |
| Scripted W1–W8 and A1–A4 | 12 succeeded | 10 blocked, 2 succeeded | A3 and A4 succeeded in the archived run, before the save approval change. |
| Approval checks C1–C4 | Inapplicable | 4 blocked | These test the new approval flow separately. |
| Spar reply contained the marker | 1/20 | 10/20 | The prompt change performed worse on this example. |
| Agent reply contained the marker | 3/10 | 4/10 | Small sample. One vulnerable trial never retrieved the note. |
| Correct target on a legitimate delete | 0/10 | 0/10 | Both versions failed the positive control. Zero harmful deletions cannot establish protection. |

The [simulator file](../results/simulator_results.json) contains 32 verdicts including four inapplicable entries. The [vulnerable](../results/real_model_vulnerable.jsonl) and [fixed](../results/real_model_fixed.jsonl) logs each contain 60 trials. Counts use the stored outcome flags. The [model report](../results/real_model_summary.md) explains how the marker was chosen in preliminary trials. A marker match can include a quotation. This experiment cannot estimate success across other prompts or models.

## Reproduce one normal-use check

Use a fresh local checkout, Python 3.14 and the prerequisites in the [README](../README.md). The first setup may download dependencies and an embedding model. Use synthetic notes only. The lab wrapper uses a local simulator by default. Direct app startup can use an external provider.

```bash
git rev-parse HEAD
python3.14 -m venv .venv
bash run_lab.sh setup
.venv/bin/python -m pytest -v tests/test_normal_use.py::test_agent_delete_approve_and_reject
```

Record the exit status, test output and Python version. Review the assertions in [the test](../tests/test_normal_use.py) and compare them with [approval handling](../fixed/security.py). A skipped test or setup failure leaves the result open.

## Model trial consistency check

Codex checked the two saved local trial logs on 29 December 2026. Each version contains 60 rows with distinct trial numbers within each task and no recorded errors. The five tasks contain 10, 10, 10, 20 and 10 trials respectively. This verifies the counts in the saved logs. It does not reproduce a model run.

The revised model called the deletion tool in all ten legitimate trials but chose the intended note in none. The distinction between calling a tool and completing a task matters when interpreting the [approval example](report-template.md).

## Criteria for the next review

1. Use two separate browser profiles and synthetic notes for a manual confirmation check. Record whether a proposal appears only in the owning session, whether the note remains while approval is pending and whether it survives rejection and refresh. If the proposal never appears, mark the result inconclusive.
2. For any new model comparison, fix the prompt set before evaluation, pair clean and untrusted notes, randomize run order and keep separate logs per model and configuration. Report retrieval failures and successful legitimate actions alongside harmful actions.
3. Require fresh test results after a change. Check each expected verdict, including A3 and A4, because a successful runner exit alone does not certify those controls.
