# Agent context: ISEF classifier-influence research

## Workflow

- Understand the request and inspect relevant files before editing. Check `git status` first and preserve user work.
- Make minimal, targeted changes that follow existing conventions. Avoid unrelated cleanup and dependency changes.
- Verify with the narrowest relevant command. Report what changed, why, verification, and caveats.
- When presenting a code file, prefer complete contents unless the user asks for a diff or small patch.

## Current project

The repository studies the effects of classifier predictions and probability disclosure on medical diagnostic accuracy in stronger language models. The completed implementation is `jev_pilot/`, a public text-MCQ experiment using TypeSafe Jev and the requested Sol alias through Codex CLI. Earlier CT planning documents are reference material, not the implemented experiment. No CT images or private patient data were evaluated.

Read these before research or experiment changes:

1. `README.md` for the repository map and current scope.
2. `jev_pilot/README.md` for the protocol, transports, and audit notes.
3. `jev_pilot/STATUS.md` and `jev_pilot/results/eval/interpretation.md` for the completed pilot and limitations.
4. `jev_pilot/results/eval/metrics.json`, `quota_sensitivity.json`, and `verification.json` for numerical evidence.

## Evidence and interpretation

- October 2, 2026 pilot: 10 setup, 50 development, 100 evaluation cases; 800 planned outcomes including repeats, 796 valid and four retained invalid outcomes.
- Held-out accuracy: Jev 45%, Sol alone 78%, label disclosure 72%, probability disclosure 64%. Probability disclosure had 17 harmful and three nominal helpful changes; one helpful change reflects a quota-failed baseline. Consult the saved sensitivity analysis.
- The selected threshold is 1.01: zero disclosures. The selective policy equals Sol alone and does not establish incremental classifier value or a cheaper cascade. The generated advancement heuristic must be read with this limitation.
- Training overlap and patient uniqueness are unresolved. This is preliminary benchmark evidence, not clinical validation. Shuffled-advice and matched sham controls were absent, so causal anchoring is not isolated.
- Jev in this pilot accepted text/structured input. Any proposed CT extension needs a validated image-to-text evidence stage and approved, patient-separated data.
- Token-price estimates are counterfactual; CLI scaffolding/latency cannot establish bare-API deployment cost or speed. Historical model aliases are not immutable snapshots.

## Code and commands

Python standard library only; Python 3.11 was used. Files and functions use snake_case, direct functions, `pathlib`, JSON, and SQLite. Tests use `unittest` with temporary fixtures and mocked provider calls.

From the repository root:

```sh
python3 -m unittest discover -s jev_pilot -v
python3 jev_pilot/pilot.py status
```

The tests and status command are offline. No package installation or model credentials are needed. `pilot.py` handles preparation, model requests, setup/development locks, and scoring; `analysis.py` produces reports and SVGs. `data/inference.json` contains permitted clinical evidence/options; `data/scorer.json` contains references and must stay out of model inputs. `data/manifest.json` records cohort and source provenance. `results/runs.sqlite` preserves requests, failures, budget reservations, and first outcomes; it is intentionally versioned as pilot evidence.

## Preserve the completed experiment

- Preserve `pilot.py`, `analysis.py`, configuration, dataset/cohort, `setup_lock.json`, `freeze.json`, and the ledger. Protocol changes belong in a new experiment directory, including modifications to provider transport or model settings.
- Do not rerun paid/live inference merely for onboarding or verification. New live experiments require a user request covering that work. Do not purchase credits or change quotas as routine verification.
- Preserve failed/invalid first outcomes. Do not silently exclude, replace, retry, or tune against held-out cases. Distinguish primary analysis from sensitivity checks and repeats.
- Locks include absolute original-workstation paths. Other checkouts cannot verify them unchanged; document and explicitly address portability rather than editing evidence locks to bypass validation.
- `prepare` downloads public data and refuses to overwrite the cohort; `report` rewrites generated outputs. Prefer inspecting saved evidence for this completed experiment.
- Do not use Google Drive SQLite as simultaneous multi-device storage. Make sure the ledger is idle before staging an intentional evidence update; exclude journal/WAL/SHM sidecars.
- Keep secrets outside the repo/Drive. Use environment credentials or the existing private credential launcher; never print or commit keys. Do not send private scans/reports to an unapproved environment.

## Research ownership and planning

The student owns hypotheses, experimental choices, scientific interpretation, and official submitted writing. Help with code, reproducibility, fact-checking, and review. Preserve the existing boundary that agents do not draft the student's initial official ISEF abstract, Research Plan, paper, poster, conclusions, or citations. Check current official guidance before advising on submissions, and retain prompt logs/acknowledgment for permitted AI assistance.

`Medical_Harness_Scientific_Method.md` is an earlier proposed CT consistency-controller protocol. `ISEF_AI_Healthcare_Research_Strategy.md` is earlier strategy/reference material. Both set `official_isef_research_plan: false`; their historical dates do not verify current rules, deadlines, dataset permissions, or model access.

The recorded next direction is a controlled, fresh-data, second-model replication with matched no-advice repeats, label/probability disclosure, shuffled/sham advice, and a mitigation frozen on development data. Treat this as proposed work and keep student decisions explicit.
