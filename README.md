# isef
Effects of Classifier Model Predictions and Confidence Disclosure on Medical Diagnostic Accuracy in Large Language Models

Internal research code, evidence, and planning references for a student ISEF project. The current direction studies whether a fallible classifier's predictions and probability disclosure help or harm a stronger model on diagnostic multiple-choice questions. The student owns the scientific decisions, interpretation, and official submitted writing.

## Start here

- [AGENTS.md](AGENTS.md): project context, evidence boundaries, and instructions for coding agents.
- [Pilot protocol and commands](jev_pilot/README.md).
- [Completed pilot status](jev_pilot/STATUS.md).
- [Held-out interpretation](jev_pilot/results/eval/interpretation.md), [primary metrics](jev_pilot/results/eval/metrics.json), [quota-error sensitivity](jev_pilot/results/eval/quota_sensitivity.json), and [coverage verification](jev_pilot/results/eval/verification.json).
- [Offline MedSG-Bench runner](agent_benchmark/README.md) for the separate image-grounding setup and BodyMaps access checks.
- [Isolated CT benchmark runner](ct_benchmark/README.md) and its [status](ct_benchmark/STATUS.md) for testing GPT and Claude models on the CT-only cases.

## Saved pilot evidence

The October 2, 2026 pilot used public DiagnosisArena text cases: 10 setup, 50 development, and 100 held-out evaluation cases. Four independent inference conditions were evaluated, with two additional repetitions on 20 prespecified evaluation cases. The ledger contains all 800 planned condition outcomes, including four retained invalid outcomes.

| Held-out condition | Correct | Accuracy |
|---|---:|---:|
| Jev alone | 45/100 | 45% |
| Sol alone | 78/100 | 78% |
| Sol with Jev label | 72/100 | 72% |
| Sol with Jev label and probabilities | 64/100 | 64% |
| Frozen selective policy | 78/100 | 78% |

Probability disclosure produced 17 harmful and three nominal helpful changes relative to Sol alone, a difference of -14 percentage points (paired 95% bootstrap interval: -23 to -6). One nominal helpful change reflects the retained quota-failed baseline request; the separate 99-case sensitivity analysis preserves the negative comparison. The development-selected threshold was 1.01, so the selective policy never disclosed advice and equals Sol alone by construction.

These are preliminary text-benchmark results. The pilot did not establish a beneficial classifier cascade, isolate anchoring with matched sham/shuffled-advice controls, or test CT images. Public training overlap and patient uniqueness are unresolved. CLI token-price estimates are counterfactual, and its startup/scaffolding prevents a comparable bare-model speed or deployment-cost claim.

## Local inspection

Python 3.11 was used; the Python code has no third-party dependencies. Run these from the repository root:

```sh
python3 -m unittest discover -s jev_pilot -v
python3 jev_pilot/pilot.py status
```

These commands require no model credentials or live inference. Live Jev requests use `TYPESAFE_API_KEY`; Sol inference uses an authenticated Codex CLI. Historical model names and CLI settings are recorded in the pilot README and configuration and must be checked before a new experiment.

The completed pilot is an evidence archive. Preserve its code, configuration, source snapshot, inference/scorer separation, locks, first outcomes, and SQLite ledger. Implement protocol changes in a new experiment directory. The lock files contain absolute paths from the original workstation; their existing verification is not portable to another checkout. Do not rewrite those locks to bypass the checks. Tests and saved reports remain usable in a clone; reanalysis that invokes lock verification requires addressing portability explicitly.

## Repository map

| Path | Purpose |
|---|---|
| `jev_pilot/pilot.py` | Cohort preparation, prompts, provider transports, resumable request ledger, scoring, and experiment locks |
| `jev_pilot/analysis.py` | Offline metrics, CSV/Markdown reports, and SVG figures |
| `jev_pilot/test_pilot.py` | Standard-library offline unit tests |
| `jev_pilot/data/` | Public source snapshot, randomized inference cases, separate reference answers, and provenance manifest |
| `jev_pilot/results/` | Preserved SQLite ledger, stage reports, figures, and audit artifacts |
| `Medical_Harness_Scientific_Method.md` | Earlier proposed consistency-guided CT protocol; not implemented by this pilot |
| `ISEF_AI_Healthcare_Research_Strategy.md` | Earlier research-strategy reference, with its source PDF alongside it |
| Root checklist PDFs | Sponsor/student checklist references |

Both planning Markdown documents identify themselves as internal material, not an official ISEF Research Plan. Check current rules and data permissions when planning a new study; earlier reference dates are not current verification.

A follow-up direction recorded in the pilot notes is fresh-data and second-model replication with matched no-advice repetitions, shuffled-advice/sham controls, and a development-frozen mitigation. This is proposed work, not a completed experiment.
