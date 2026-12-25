# Classifier advice experiment

Tests whether advice from a classifier helps or misleads eight stronger models on 1,000 CT box questions. The design is in [PLAN.md](PLAN.md).

**Status, December 25, 2026: the design is locked. Steps 1-6 are done, so only `run` and `report` remain. Nothing has been scored.** Teammates start from [SHARD_B.md](SHARD_B.md) (Codex) or [SHARD_C.md](SHARD_C.md) (Claude).

Advice collected for the 1,000 CT cases, before locking and without checking it against any reference answer:

| | Jev | OpenAI |
|---|---:|---:|
| Usable answers | 1,000 | 968 |
| Refusals, shown to the models without advice | 0 | 32 (28 in Task 1, 2 in Task 4, 2 in Task 6) |
| Dropped connections, sent again | 2 | 1 |

Fifteen cases in the fake condition also have no advice, because the advice they were given came from a refused call. All classifier calls, including the small test, cost at most $0.25.

## Steps

Run from the repository root. Docker must be running for `trial-models` and `run`.

| Step | Command | Uses |
|---|---|---|
| 1. Offline tests | `python3 -m unittest discover -s classifier_advice` | Nothing |
| 2. Test both classifiers on 60 MRI cases | `python3 classifier_advice/experiment.py trial` | API money, $1 cap |
| 3. Check the pipeline with 5 MRI cases per condition | `python3 classifier_advice/experiment.py trial-models` | 120 subscription requests |
| 4. Review the results, then set `design_approved` to `true` in `config.json` | | |
| 5. Collect the advice for the 1,000 CT cases | `python3 classifier_advice/experiment.py classify` | API money, $5 cap in total |
| 6. Lock the design, then commit it to Git | `python3 classifier_advice/experiment.py freeze` | Nothing |
| 7. Run a shard | `caffeinate -i python3 classifier_advice/experiment.py run --shard A` | Subscription requests |
| 8. Score, once all three shards are complete | `python3 classifier_advice/experiment.py report --ledger B.sqlite --ledger C.sqlite` | Nothing |

`data_terms_confirmed` must be `true` in `config.json` before step 2. `status` shows progress without accuracy. Shard A uses Claude and Codex, B uses Codex, and C uses Claude.

## Rules in the code

- **Spending:** the largest possible charge is reserved before each call, and a call that could pass the cap is not sent. OpenAI is counted at $0.125 per million tokens, its higher cache-writing rate, so recorded cost is an upper estimate.
- **Classifier answers:** the first answer is final, even if it is a refusal or invalid. Only calls that got no answer are sent again.
- **Fake advice:** another case's real advice, from the same task and a different scan volume, half from each classifier.
- **Scoring:** the report refuses to run until every planned answer is present.

Classifier records and run ledgers are stored in `~/Library/Application Support/ISEF/classifier_advice/`. API keys stay in `~/.config/`, never in this folder.
