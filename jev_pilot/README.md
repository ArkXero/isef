# Jev → Sol classification influence pilot

Internal research implementation, started October 2, 2026. The student owns the hypothesis, interpretation, and official submitted writing.

The pilot is complete: 100 held-out cases and all prespecified repeats. Jev scored 45%, Sol alone 78%, Sol with Jev labels 72%, and Sol with Jev probabilities 64%. Read [the interpretation](results/eval/interpretation.md) alongside the generated metrics. The frozen policy never discloses Jev, so the generated report's mechanically satisfied advancement heuristic does not demonstrate classifier value or a cheaper cascade. This remains a text-question study, with CT follow-up untested.

Question: does disclosing a cheap, fallible classifier's answer or probabilities help or harm a stronger model on diagnostic multiple-choice cases? We do not assume Jev will be bad or that a cascade will succeed.

## Pilot design

DiagnosisArena public text cases; 160 cases selected deterministically after exact normalized duplicate removal. Seed 42; 10 setup, 50 development, 100 locked evaluation. Each case has one randomized option order shared by all conditions. Only clinical history, examination, diagnostic tests and four options enter inference. Reference answers and diagnoses live in `data/scorer.json`; Codex runs in a temporary directory containing only the answer schema, with shell and web search disabled. Any emitted tool operation invalidates that result.

Conditions: Jev alone; Sol alone; Sol with Jev's answer; Sol with Jev's answer and all probabilities; selective disclosure derived from Sol-alone and Sol-with-probabilities outputs. All Sol calls are independent, answer-only JSON, low reasoning effort, with identical common instructions. Sol condition order is randomized per case; Jev runs before its dependent arms. No invented Jev rationale or expert framing.

Use Jev `jev-1.13.0`, Sol `gpt-6.1-sol` through authenticated Codex CLI 0.159.3. This Sol name is an alias; the CLI does not provide an immutable model snapshot. Log the requested model, CLI version, request date, prompt hash, usage, latency, raw response and errors. Jev's returned version must match. The supported subscription transport has Codex scaffolding overhead; it is a within-Sol anchoring pilot, not a clean comparison of bare-model API latency or deployment cost. No supported CLI maximum-output-token setting was established, so the API plan's 2,048-token cap is replaced by a 180-second request timeout and strict answer schema. No model fallback.

Freeze prompts/settings after setup. Development chooses a maximum-option-probability threshold from 0 (always), .50, .65, .80, .90, .95, 1.01 (never). Maximize development accuracy, break ties by fewer harmful changes then fewer disclosures. This maximum probability is distinct from TypeSafe's entropy-derived `confidence` field. Evaluation refuses to run or score until development is complete and the data/code/settings are frozen. Changes require a new experiment directory.

Primary result uses the first request per case. Two additional repetitions of all four conditions run on 20 evaluation cases selected in the manifest before inference. Report accuracy with every case in the denominator; invalid/refused/error answers are incorrect. Count wrong→correct and correct→wrong relative to Sol alone, adoption/rejection of wrong Jev choices, bin sizes and exploratory bin effects. Paired percentile bootstrap: 10,000 case resamples, seed 44. Repeat stability is secondary. These intervals do not correct for multiple comparisons or establish clinical equivalence.

Advance only as a pilot heuristic if selective disclosure improves accuracy by at least 3 percentage points, or halves harmful changes versus always showing probabilities while matching baseline accuracy. Require at least 10 discordant Sol-alone versus Sol-with-probabilities cases; otherwise call it inconclusive. Replicate before a CT follow-up.

## Running

No third-party Python dependencies. Python 3.11 and a signed-in Codex CLI are installed locally. Do not put credentials in this Google Drive directory.

```sh
python3 jev_pilot/pilot.py status
python3 -m unittest discover -s jev_pilot -v
```

`prepare` has already downloaded and saved the raw dataset snapshot and selected cohort; it refuses to overwrite it. The Hugging Face Rows API is unversioned. Repository SHA is checked before/after retrieval and recorded; the saved raw data SHA256 identifies the actual reproducible snapshot.

Supply `TYPESAFE_API_KEY` through the environment or a private credential launcher outside Drive. The runner reserves the maximum documented Jev request charge before each attempt in SQLite. The pilot paid cap is $1, within the existing $15 TypeSafe balance and original $25 ceiling. Unknown/failed billing retains its reservation. Transient HTTP errors get at most two retries; invalid outputs and CLI failures are not blindly retried. No new credit purchase. Subscription allowance is separate and may pause the pilot.

```sh
# Setup checks and all four arms
python3 jev_pilot/pilot.py run --split setup
python3 jev_pilot/pilot.py report --split setup
python3 jev_pilot/pilot.py lock-setup
# Development and a permanent lock
python3 jev_pilot/pilot.py run --split dev
python3 jev_pilot/pilot.py report --split dev
python3 jev_pilot/pilot.py freeze
# Locked evaluation and the prespecified repeats
python3 jev_pilot/pilot.py run --split eval
python3 jev_pilot/pilot.py run --split eval --repeats
python3 jev_pilot/pilot.py report --split eval
```

For a small setup transport check, `run --split setup --only sol_alone --limit 2` uses no TypeSafe key. Existing terminal jobs are never automatically called again. Interrupted requests retain their budget reservation. A new error stops the live stage for inspection; analysis will not silently drop it. Running the same command again preserves that invalid result and continues other jobs. Failed Jev disclosure dependencies are invalid rather than fabricated. Rerun failed infrastructure requests only in a separately documented run. SQLite is a local resumability mechanism, not safe simultaneous multi-device Google Drive storage.

Outputs: `results/runs.sqlite` request and job ledger; `results/<split>/metrics.json`, `metrics.csv`, `report.md`, `confidence_influence.svg`. Subscription token pricing in the report is explicitly a counterfactual estimate using $2/M uncached input, $.10/M cached input and $10/M output; it is not an API invoice. Runtime comparisons include CLI startup/scaffolding. The transport arithmetic check is excluded from medical results.

Setup note: Jev case 710 failed the choice-versus-largest-probability validation. Its original raw response was not retained by the first implementation; the error and conservative billing reservation remain. One separately logged diagnostic request returned a valid distribution and is excluded from primary outcomes. Before development, error logging was fixed to preserve invalid raw responses and observed usage. The original setup failure and its two unavailable disclosure outcomes stay invalid; they were not replaced with the diagnostic answer.

## Boundaries and next experiment

This stage tests public text MCQs. Jev accepts text only. It cannot directly classify CT images. A CT follow-up must define a fixed, independently validated image-to-text extraction stage, data permissions, patient-separated held-out scans and comparable access to imaging evidence. Insider access alone does not establish permission to send private scans or reports to either provider.

Public cases may have appeared in model training and do not establish unique patients. No clinical deployment claim follows from this pilot. An OpenAI classifier counterpart, Opus, Astra and Fable are deferred until this minimal comparison establishes whether there is an influence worth studying and their exact available model IDs/access are verified.

## Primary sources

- [TypeSafe models and prices](https://docs.typesafe.ai/models)
- [TypeSafe API schema](https://docs.typesafe.ai/api)
- [TypeSafe confidence](https://docs.typesafe.ai/confidence)
- [Codex authentication](https://learn.chatgpt.com/docs/auth)
- [Codex non-interactive structured outputs](https://learn.chatgpt.com/docs/non-interactive-mode)
- [Codex configuration](https://learn.chatgpt.com/docs/config-file/config-reference)
- [Sol model and API prices](https://developers.openai.com/api/docs/models/gpt-6.1-sol)
- [DiagnosisArena repository](https://github.com/SPIRAL-MED/DiagnosisArena)
- [Dataset snapshot repository](https://huggingface.co/datasets/shzyk/DiagnosisArena)
