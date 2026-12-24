# CT benchmark status

Last updated: December 23, 2026.

**The protocol is frozen and ready to run. No CT case has been sent to any cloud model.**

| Check | Result |
|---|---|
| Offline tests | 26 passed |
| `doctor` | All 32 isolation probes passed |
| `capture` | All eight models sent no tools and only expected text |
| Offline Qwen sample | 10 MRI cases; stopped after 3 and resumed without repeats |
| `live` | All eight real models reported no tools; 107-520 input tokens each |
| Cloud usage sample | 80 of 80 MRI requests answered at medium effort, no tool activity |

## Findings

- The GPT tool use in the earlier probe came from `code_mode_only` in Codex's model catalog. Replacing that setting removes every tool from the captured requests.
- Codex's `--image` option also reads a following `-` as a filename. It then adds a "could not read the local image" message to the prompt. `agent_benchmark/cloud_smoke/probe.py` builds its command this way, so its GPT prompts were probably affected. This runner avoids it.

## Usage sample

Ten MRI cases per model at medium effort. These are pipeline checks, not CT evidence, and were not scored for accuracy.

| Model | Strictly valid | Average input / output tokens | Hours for 4,279 cases |
|---|---:|---:|---:|
| gpt-6.3-astra | 10/10 | 577 / 84 | 7.6 |
| gpt-6.2-sol | 10/10 | 577 / 316 | 9.8 |
| gpt-6.1-terra | 10/10 | 577 / 80 | 4.2 |
| gpt-6-luna | 9/10 | 577 / 272 | 8.0 |
| claude-opus-5-6 | 10/10 | 933 / 228 | 4.8 |
| claude-sonnet-5-6 | 9/10 | 937 / 220 | 3.8 |
| claude-sonnet-5-5 | 8/10 | 937 / 153 | 3.7 |
| claude-haiku-5-5 | 8/10 | 958 / 390 | 3.4 |

The two providers run side by side, so the full set would take about 30 hours before usage-limit pauses. The 40 Claude requests moved the five-hour meter from 9% to 10% and left the weekly meter at 23%. Those meters are rounded, so they give only a rough estimate. Codex does not report its allowance.

After the sample, the code gained shards and portable locking. The tests, `doctor`, `capture` and `live` were all repeated and passed before freezing. The sample was not repeated.

## Next

1. Main machine: `python3 ct_benchmark/ct.py run --shard A`
2. Other two plans: follow "Four plans, two shards" in [README.md](README.md), then run shard B.
3. Combine both ledgers with `report --ledger`.

Shard B has not been tested on a second machine.
