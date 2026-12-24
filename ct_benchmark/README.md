# Isolated CT benchmark runner

Runs GPT and Claude models, through their subscription CLIs, on the CT-only part of the public [MedSG-Bench](https://huggingface.co/datasets/MedSG-Bench/MedSG-Bench) release. Each question goes to a fresh, sealed container. See [STATUS.md](STATUS.md) for what has been done so far.

Requires Docker Desktop, Python 3.11 or newer, and the assets staged by `agent_benchmark/benchmark.py prepare`. The container image targets Apple silicon (Linux arm64).

## Set up the benchmark logins

Run these in a normal terminal, not through an AI assistant, because the Claude command prints a secret token. These logins are separate from your everyday ones.

```sh
mkdir -p ~/.config/isef-ct/codex && chmod 700 ~/.config/isef-ct ~/.config/isef-ct/codex

# Claude: sign in, copy the printed token, then run the second line to save the clipboard.
command claude setup-token
(umask 077; pbpaste > ~/.config/isef-ct/claude_token)

# Codex: sign in with the device code.
CODEX_HOME=~/.config/isef-ct/codex command codex login --device-auth -c 'cli_auth_credentials_store="file"'
```

Never put these files in the repository or Google Drive. Each account holder uses only their own login.

## Commands

Run from the repository root.

| Command | What it does | Uses allowance |
|---|---|---|
| `python3 ct_benchmark/ct.py prepare` | Builds the container and checks the case list | No |
| `python3 ct_benchmark/ct.py doctor` | Tests network, host and filesystem isolation | No |
| `python3 ct_benchmark/ct.py capture` | Records exactly what each CLI would send, using a fake provider | No |
| `python3 ct_benchmark/ct.py live` | Asks each real model to use a tool, and fails if one can | 8 requests |
| `python3 ct_benchmark/ct.py sample` | Measures usage on 10 MRI cases per model | 80 requests |
| `python3 ct_benchmark/ct.py freeze` | Locks the protocol | No |
| `python3 ct_benchmark/ct.py run --shard A` | Collects or resumes this machine's share of the frozen evaluation | Yes |
| `python3 ct_benchmark/ct.py report` | Scores the collected answers | No |

`--blocks 1-5` limits `run` to part of a shard. `--provider claude` or `--provider codex` limits `live`, `sample` or `run` to one login. Add `--local` to `sample` or `run` to use the offline Qwen model. Press Ctrl-C once to stop after the current requests; repeat the command to resume. Changing the code, image, catalog or settings cancels the earlier checks, so rerun `doctor`, `capture` and `live`.

Tests: `python3 -m unittest discover -s ct_benchmark -v`

## Four plans, two shards

Every model answers every case once. The cases are split so that each shard uses one Claude plan and one Codex plan.

| Shard | Blocks | Cases | Requests per provider |
|---|---|---:|---:|
| A (main machine) | 1-43 | 2,150 | 8,600 |
| B (other two plans) | 44-86 | 2,129 | 8,516 |

To run shard B on another Apple silicon Mac:

1. Install Docker Desktop, Python 3.11 or newer, and the Codex and Claude CLIs. Open this shared ISEF folder in a terminal. Do not edit `ct_benchmark/`, because the lock covers it.
2. Run `python3 agent_benchmark/benchmark.py prepare`. It downloads and verifies about 4 GB.
3. Each account holder creates their own login using the steps above. Do not copy login files between people or machines.
4. Run these in order:

```sh
python3 ct_benchmark/ct.py prepare
python3 ct_benchmark/ct.py doctor
python3 ct_benchmark/ct.py capture
python3 ct_benchmark/ct.py live
python3 ct_benchmark/ct.py run --shard B
```

If the two plans are on different machines, add `--provider claude` or `--provider codex` to `live` and `run` on each one.

When shard B has finished, copy its `runs/evaluation-B/run.sqlite` to the main machine and combine the results:

```sh
python3 ct_benchmark/ct.py report --ledger ~/Downloads/evaluation-B.sqlite
```

The report rejects a ledger from a different protocol, or any case answered twice. Never run the same shard and provider on two machines.

## Cases and prompt

- **Selection:** Tasks 1-6 cases where every image filename contains `_CT_`: 4,279 cases from 671 scan volumes. Task 1 row 0 is excluded because the earlier smoke probe used it. Files labelled `CTA` or `CBCT` are not included.
- **Order:** a seeded shuffle in blocks of 50. All models finish a block before the next begins, so a partial run still compares the same cases.
- **Volume IDs:** inferred from filenames. Similar IDs within one dataset are merged, which can only make groups larger. They do not prove that patients are unique.
- **Coordinates:** boxes in Task 3 and 4 questions are rescaled to 0-1000 using the first image's size, and a sentence says so. Other questions are unchanged. This differs from the authors' Qwen evaluation.

## Isolation

- **No tools:** Codex's model catalog normally forces a code-running mode that ordinary flags do not disable. A replacement catalog turns it off, and the program it needs is left out of the image. Claude runs with an empty tool list.
- **Checked requests:** `capture` allows only known text and fields. For Codex it also stands in for `chatgpt.com` inside the sealed network, so the live configuration is tested.
- **Network:** the container has no route out except a proxy that accepts port 443 on `api.anthropic.com` (Claude) or `chatgpt.com` and `auth.openai.com` (Codex).
- **Container:** unprivileged user, read-only root, temporary storage, and a new container for every request. The provider login is the only host file mounted.
- **Answers:** reference boxes, paths and other fields stay on the host. `run` never shows accuracy.

Two CLI additions remain. Claude Code adds a fixed note giving the empty container folder, platform, date and model name. Codex sends the short system prompt twice. Neither contains case information.

## Answer rules

- The first response is final, including refusals, invalid formats, timeouts and interrupted requests. All of those score zero.
- The only exception is a usage limit that rejects a request before any answer. It is logged and the case stays open.
- Tool activity, an unknown event or a different reported model invalidates the response and stops the run for review. Codex does not report which model answered.
- `strict` scoring accepts only a JSON array. `lenient` accepts text containing exactly one valid box. Both are reported.

Ledgers, captures and reports are stored in `~/Library/Application Support/ISEF/ct_benchmark/`. Do not move a live ledger into Google Drive.

## Frozen decisions

Medium effort for every cloud model, lenient primary scoring, bootstrap by scan volume, blocks 1-86. The student confirmed the dataset terms on December 23, 2026. `lock.json` records the exact setup. A changed protocol needs a new experiment directory.

## Limits

This isolation cannot show whether a model saw the public benchmark during training, what a provider does on its own servers, or whether a model alias changed during collection. The proxy filters by hostname and does not read encrypted traffic. Results describe these models through these CLIs. They are not clinical validation.
