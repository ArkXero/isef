# MedSG-Bench status

Last updated: December 23, 2026 (America/Chicago; cloud probe records use December 24 UTC).

## Local baseline

The pinned public MedSG-Bench evaluation data has been restored and checksum-verified: 9,630 cases across eight tasks. The pinned Qwen2.5-VL-3B quantized model and projector are staged locally. The Docker image was built, and `doctor` checked all image references and passed its network and filesystem isolation probes. All three runner tests passed. A one-case Task 1 smoke run produced a valid box; this confirms the pipeline works, not its accuracy.

The local baseline is ready to run, but no full benchmark run has been completed in this session. It uses CPU inference and may take more than a day. The local model and runtime differ from the authors' GPU evaluator; results should be described as this configuration's baseline.

```sh
python3 agent_benchmark/benchmark.py doctor
python3 agent_benchmark/benchmark.py run
```

Docker Desktop must be running. Assets and SQLite run ledgers are stored locally under `~/Library/Application Support/ISEF/agent_benchmark/`, not in this Google Drive directory. See [README.md](README.md) for the protocol, resumption, isolation details, and caveats.

## GPT and Claude CLI probe

The requested models are GPT-6.3 Astra, GPT-6.2 Sol, GPT-6.1 Terra, GPT-6 Luna, Claude Opus 5.6, Sonnet 5.6, Sonnet 5.5, and Haiku 5.5. Both CLIs were installed and signed in on this machine. Each requested model responded to the same two-image Task 1 case in a smoke test. A second Sol request checked an additional tool-disable setting.

This was a transport and usage probe, not an evaluation. Its case was exposed repeatedly and must remain a smoke case rather than an untouched evaluation observation. First probe and follow-up raw records and plans are stored locally in `runs/cloud-probe-20261224T004321Z/` and `runs/cloud-probe-20261224T004457Z/`. The probe script and its limitations are documented in [cloud_smoke/README.md](cloud_smoke/README.md).

Two Codex models invoked tools in the first probe despite the shell-disable setting. Sol still invoked an `exec` tool after `unified_exec` was also disabled. Tool isolation is therefore not established. Haiku returned a box followed by prose, failing the existing strict JSON-array format; the other Claude responses were JSON arrays. Do not treat these smoke responses as benchmark results.

Codex reported approximately 12,400–67,800 input tokens for the first probe's individual requests, with tool activity contributing to variation. One case per model is insufficient to estimate capacity. The CLIs did not provide a reliable remaining case or token balance. Claude's reported list-price estimates are neither subscription charges nor remaining allowance.

## Remaining work

- Build and verify cloud adapters with appropriate tool restrictions, strict response validation, recorded raw first outcomes, and resumable local ledgers. The current cloud probe is not a locked evaluation runner.
- Freeze the case selection, model settings, scoring rules, and account-sharding plan before evaluation. Use the same cases for each model if comparing models, and keep the smoke case separate.
- Measure usage over a small, recorded sample before estimating batches. Limits vary by model, account, current usage, and reset window; do not infer available capacity from subscription price.
- Coordinate the other account holders to run their own assigned shards under their authenticated sessions. Only one account per provider was verified on this machine; do not share or store credentials.

A full matched run would require 77,040 model-case evaluations for eight cloud models and 9,630 cases each. No full GPT or Claude benchmark has been run. Public benchmark overlap with model training remains unresolved; these results would not be clinical validation.
