# CT benchmark: development and collection record

Last updated: December 24, 2026. Times are US Central.

This file records how the test environment was built and how answers are collected, so the work can be traced later. It is an engineering record, not a draft of the paper: the hypotheses, interpretation and official writing belong to the student. It contains no accuracy results, because none have been computed.

For commands, see [README.md](README.md). For current progress, see [STATUS.md](STATUS.md).

## 1. Summary

| Item | Value |
|---|---|
| Benchmark | MedSG-Bench, public evaluation release |
| Task | Return one bounding box for a question about a series of images |
| Cases used | 4,279 CT-only cases from 671 inferred scan volumes |
| Cloud models | 4 GPT and 4 Claude models |
| Planned requests | 34,232 (each model answers each case once) |
| Access | Subscription command-line tools: Codex CLI 0.180.0 and Claude Code 2.1.357 |
| Reasoning effort | Medium for every cloud model |
| Isolation | New sealed container for every request, with no tools and one allowed provider |
| Protocol locked | December 23, 2026, 8:05 PM |
| Collected so far | Shard A: 17,200 of 34,232 requests |

## 2. How the system fits together

```text
HOST MAC
  Benchmark files, answer key, case list, frozen lock, SQLite ledger
      |
      |  question + cleaned PNG images only (through standard input)
      v
AGENT CONTAINER   new for each request, no direct internet, deleted afterwards
  Codex CLI or Claude Code, with no tools
      |
      |  internal Docker network
      v
PROXY CONTAINER   one per provider, port 443 on listed hosts only
      |
      v
PROVIDER          api.anthropic.com, or chatgpt.com + auth.openai.com

The raw reply returns to the host and is saved in the ledger.
Scoring is a separate command that runs later.
```

| File | Role |
|---|---|
| `ct.py` | Case selection, isolation checks, collection, locking and scoring |
| `agent.py` | Runs one CLI request inside the container |
| `proxy.py` | Allows connections only to the listed provider hosts |
| `mock.py` | Fake provider used to record what each CLI sends |
| `Dockerfile` | Container with pinned, checksum-verified CLI versions |
| `config.json` | Models, prompt, seed, effort, shards and scoring choices |
| `cases.json` | Case IDs, order, volume IDs and a hash of each input, without answers |
| `catalog.json` | Edited Codex model settings that remove tools |
| `lock.json` | Hashes and settings of the frozen protocol |
| `../agent_benchmark/` | Dataset download, image cleaning, box scoring and the offline Qwen model |

The runner uses only the Python standard library.

## 3. Data

- **Source:** [MedSG-Bench on Hugging Face](https://huggingface.co/datasets/MedSG-Bench/MedSG-Bench), revision `4fa0c0dafed69b50d8e928ac52d63de5d2481ab8`. Every file is checked against a saved checksum. The paper is [arXiv 2505.11852](https://arxiv.org/abs/2505.11852).
- **Terms:** the listed license is CC BY 4.0. The student confirmed the terms on December 23, 2026.
- **Full release:** 9,630 cases in eight tasks.
- **Selection rule:** Tasks 1-6 cases in which every image filename contains `_CT_`. This gives 4,280 cases. Files labelled `CTA` or `CBCT` are not included.
- **Exclusion:** Task 1 row 0 was removed because an earlier test had already shown it to the models, leaving 4,279.
- **Duplicates:** no two selected cases have identical input.
- **Order:** shuffled with seed `20261223`, then divided into 86 blocks of up to 50 cases.

| Task | 1 | 2 | 3 | 4 | 5 | 6 | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| Shard A | 371 | 384 | 362 | 287 | 377 | 369 | 2,150 |
| Shard B | 413 | 370 | 337 | 309 | 359 | 341 | 2,129 |
| All | 784 | 754 | 699 | 596 | 736 | 710 | 4,279 |

The cases carry 24 source-dataset labels. Two of them, LUNA16 (1,648) and AbdomenCT1K (1,118), supply about 65% of the cases.

Volume IDs are inferred from filenames. They do not prove that patients are unique. The two shards contain different cases but share 530 volumes, so they are not independent samples. A volume contributes between 1 and 29 cases.

## 4. What each model receives

Every model gets the same system prompt:

> Answer the question about the attached images. The images are given in order. Reply only in the requested format.

It then gets the images in order, the benchmark question, and this format instruction:

> Return one JSON array [x1,y1,x2,y2] and nothing else. Use integer coordinates from 0 to 1000, scaled separately across the width and height of the requested target image. Give the top-left and bottom-right corners.

Two changes are made to the released data:

1. **Images:** pixel data is kept, and text and other metadata are removed from each PNG. Files get neutral names such as `image-0.png`.
2. **Task 3 and 4 questions:** these include a reference box written in Qwen's own notation and pixel coordinates. The box is rescaled to 0-1000 using the first image's size and written as `[x1,y1,x2,y2]`. One sentence explains the scale.

These changes mean the setup differs from the benchmark authors' own Qwen evaluation.

The models never receive the answer, original filename, file path, dataset name or other case fields. Each request starts a new session, so nothing carries over between cases.

## 5. Isolation

| Risk | Control |
|---|---|
| Model runs code or searches the web | No tools are declared, and any tool activity invalidates the answer |
| Model reaches other websites | Internal network, with a proxy that allows only that provider's hosts |
| Model reads files on the Mac | No host files are mounted except that provider's login |
| Model sees the answer key | Answers stay on the host and are used only by the scoring command |
| Memory between cases | New container, temporary storage and no saved session |
| Personal settings affect answers | Separate benchmark logins; personal instructions, plugins and memory are not loaded |
| Container changes itself | Read-only system, unprivileged user, no added capabilities |

Three checks must pass on the exact frozen setup before `run` will send a case:

| Check | What it proves | Result on the frozen setup |
|---|---|---|
| `doctor` | Direct internet, DNS, the host, the other provider and unlisted sites are blocked | 32 of 32 probes passed |
| `capture` | What each CLI actually sends, recorded by a fake provider: no tools, only expected text, unchanged images | 12 of 12 passed |
| `live` | Each real model, asked to run a command and open a website, replies `NO_TOOLS` | 8 of 8 passed |

Two harmless CLI additions remain. Claude Code adds a fixed note with the empty container folder, platform, date and model name. Codex sends the system prompt twice.

## 6. Collection rules

1. An attempt is saved in the ledger before the request is sent.
2. The first response is final, including refusals, bad formatting, timeouts and interrupted requests.
3. The only exception is a usage limit that rejects a request before any answer. It is logged and the case stays open.
4. Any other failure pauses the run so a person can review it.
5. The database blocks a second final answer for the same model and case.
6. All models finish a block before the next one starts. The two providers run side by side, with one request at a time for each.
7. Accuracy is never shown during collection.

The ledger stores the raw CLI output, reply text, status, token usage, start and finish times, and the reported model.

`run` refuses to start if the code, container programs, prompt, settings, case list or dataset checksums differ from `lock.json`. Each ledger also stores a copy of the lock, and the report rejects a ledger with a different one.

## 7. Work split across four plans

| Part | Machine and plan | Blocks | Requests | State |
|---|---|---|---:|---|
| A | Main Mac: one Claude plan and one Codex plan | 1-43 | 17,200 | Complete |
| B, Claude | Teammate's Claude plan | 44-86 | 8,516 | Not received |
| B, Codex | Teammate's Codex plan | 44-86 | 8,516 | Not received |

Each account holder uses only their own login. Teammates follow [SHARD_B_CLAUDE.md](SHARD_B_CLAUDE.md) or [SHARD_B_CODEX.md](SHARD_B_CODEX.md) and return one ledger file. The report then combines all three ledgers and stops if any model answered a case twice.

## 8. Scoring, fixed before collection

- **Main measure:** mean overlap between the predicted and reference boxes (intersection over union, IoU). The share of cases with IoU of at least 0.3, 0.5 and 0.7 is also reported.
- **Primary rule, lenient:** accepts a reply that contains exactly one valid box, even with other text.
- **Secondary rule, strict:** accepts only the JSON array.
- **Failures:** a missing or invalid box scores zero.
- **Uncertainty:** 95% intervals from 1,000 bootstrap draws that resample whole scan volumes, because cases from one scan are related.

The student chose the effort level, primary rule, bootstrap unit and number of cases before any evaluation case was sent.

## 9. Development history

All of this took place on December 23, 2026, unless noted.

| Time | Event |
|---|---|
| About 6:45 PM | An early probe sent one Task 1 case to all eight models. Two GPT models used tools although shell access was turned off, so isolation was not established. |
| 6:48 PM | Work began on a plan for an isolated environment. |
| 7:04 PM | Building began, starting with the container and the tool problem. |
| 7:08-7:19 PM | First captures and isolation checks. Problems were found and fixed (section 10). |
| 7:16-7:18 PM | Offline Qwen test on 10 MRI cases. It was stopped after 3 and resumed with no repeats. |
| 7:44 PM | First live check passed on all eight real models. |
| 7:45-7:49 PM | Usage sample: 10 MRI cases per model, 80 of 80 answered. MRI was used so no CT case was spent. |
| About 8:00 PM | The student fixed the remaining choices. Shards and a lock that works across machines were added. |
| 8:04-8:05 PM | All isolation checks were repeated on the final code and passed. The protocol was frozen. |
| 8:40 PM | Shard A started. |
| 8:41 PM | The frozen protocol was committed to Git as `411a925`. |
| 10:04 PM | Guides for the two shard B teammates were committed as `2bac2ab` and pushed to GitHub. |
| December 24, 11:51 AM | Shard A finished. |
| December 25, 3:42 AM | The Claude half of shard B started on the main Mac. |
| December 25, 9:15 AM | It paused at the 5-hour usage limit, and was resumed at 11:57 AM. |
| December 25, 3:21 PM | The Claude half of shard B finished. |

**Order of locking and committing:** the lock was created 35 minutes before the first CT case was sent, but the Git commit was made about one minute after collection started. The lock's own timestamp and the copy inside the ledger are the evidence for the earlier time. The Git history alone does not show it.

## 10. Problems found and how they were fixed

| Problem | Cause | Fix |
|---|---|---|
| GPT models could use tools even with the shell turned off | Codex's model catalog set `tool_mode` to `code_mode_only`, which ordinary settings did not override | Used an edited catalog that turns tools off, and left the program that mode needs out of the container |
| Extra text about an unreadable image appeared in Codex prompts | The `--image` option read the following `-` as a filename | Moved the image options earlier in the command |
| Codex's normal ChatGPT connection could not be inspected | It always connects to `chatgpt.com` | The fake provider stands in for `chatgpt.com` inside the sealed network |
| An isolation probe reported that the provider networks could reach each other | The probe was wrong; a direct test showed the network was unreachable | The probe now attempts a real connection |
| Fake-provider log lines were merged | Several requests wrote at once | Each line is now written under a lock |
| The lock would have failed on another Mac | It used this Mac's container ID and local Codex catalog | It now hashes the programs inside the container and a saved catalog |

The image-option problem probably also affected the GPT prompts in the early probe under `agent_benchmark/cloud_smoke/`. That probe is not evaluation data.

## 11. Shard A collection record

These are operating figures, not accuracy. "Answered" means the model replied, not that the reply contained a valid box.

- **Period:** December 23, 8:40 PM to December 24, 11:51 AM (15 hours 11 minutes)
- **Requests:** 17,200 sent and 17,200 answered. There were no errors, timeouts, tool activity or usage-limit pauses.
- **Coverage:** all 2,150 cases for each model, with none repeated and none from outside the shard.
- **Machine:** Apple M5 Mac with 32 GB memory, macOS 27.0, Python 3.11.4, Docker 29.10.2.

| Model | Median seconds | 95th percentile | Average input tokens | Average output tokens |
|---|---:|---:|---:|---:|
| gpt-6.3-astra | 5.4 | 15.3 | 506 | 113 |
| gpt-6.2-sol | 4.3 | 11.9 | 506 | 152 |
| gpt-6.1-terra | 3.3 | 6.1 | 506 | 102 |
| gpt-6-luna | 8.1 | 13.6 | 506 | 360 |
| claude-opus-5-6 | 3.3 | 7.3 | 866 | 204 |
| claude-sonnet-5-6 | 3.2 | 7.5 | 870 | 305 |
| claude-sonnet-5-5 | 3.4 | 6.5 | 870 | 226 |
| claude-haiku-5-5 | 3.5 | 6.9 | 892 | 500 |

Times cover the CLI request, including its startup. Token counts are as reported by each CLI, and the providers may count images and reasoning differently.

All 8,600 Claude replies reported the requested model. Codex does not report which model answered.

### Shard B, Claude half

- **Period:** December 25, 3:42 AM to 3:21 PM, including a pause of 2 hours 42 minutes at the usage limit.
- **Requests:** 8,516 answered, 2,129 for each model, with none repeated. One further request was rejected by the usage limit before any answer (claude-sonnet-5-6, block 70). It was sent again after the reset, as the protocol allows.
- **Machine and account:** the main Mac and its saved Claude login, the same as shard A. The original plan was for a teammate to run this half on their own plan.

| Model | Median seconds | 95th percentile |
|---|---:|---:|
| claude-opus-5-6 | 3.2 | 7.8 |
| claude-sonnet-5-6 | 3.1 | 7.3 |
| claude-sonnet-5-5 | 3.3 | 6.2 |
| claude-haiku-5-5 | 3.4 | 6.5 |

## 12. Evidence and where it is kept

| Evidence | Location |
|---|---|
| Code, case list and lock | This folder, and `main` in the private GitHub repository |
| Shard A ledger | `~/Library/Application Support/ISEF/ct_benchmark/runs/evaluation-A/run.sqlite` |
| Shard B Claude ledger | `runs/evaluation-B/run.sqlite` in the same storage folder |
| Ledger backups | `ct_benchmark_ledgers/`, which is kept out of Git |
| Usage sample and offline test | `runs/sample-medium/` and `runs/local-check/` in the same storage folder |
| Isolation results | `gates/`, `captures/` and `live/` in the same storage folder |

Checksums (SHA-256):

- Frozen setup fingerprint: `f04dabc76281b1a53c47b5932fa229ac47b7ad22797e400a5e2468074f8851f1`
- Case list: `14dee29d8d033f9eea60fa43561eac6016f2b2175243241f5b7de0a1b88d0403`
- Completed shard A ledger: `c7d33de8cfc895f7c50b35de18e93fa70ef89bb4cfdfba0ce48a631b5b094323`
- Completed shard B Claude ledger: `792d073c43557da3b36373d5113c3d93207ac5ee48178656690b72b66de87939`

The ledger checksums were taken before scoring. A later mismatch means the file changed.

## 13. Known limits

- The models may have seen this public benchmark during training.
- The controls cover this Mac and its containers, not what providers do on their own servers.
- Model names are aliases. A provider could change the model behind one during collection.
- "Medium" effort is each provider's own setting and may not mean equal computation.
- Models ran in a fixed order within each block, so each was tested at slightly different times.
- Shard B runs on different days from shard A. Its Codex half will also use a different machine and account.
- The CLIs add small, different pieces of text (section 5).
- A few CT cases may be missed or mislabelled, because selection relies on filenames.
- Results describe these models through these tools. They are not clinical validation.

## 14. Use of AI tools in development

The environment, its tests and this record were written with Claude Code, an AI coding assistant, at the student's direction. Codex was also consulted about its own tool settings. The student chose the access method, case scope, coordinate handling, effort level, scoring rule, uncertainty method and shard plan, and confirmed the dataset terms.

Claude Code and Codex are also the tools used to reach the tested models, and they come from the companies whose models are being compared. Check the current ISEF and school rules on disclosing AI assistance.

## 15. Still to do

- [x] Shard B, Claude: recorded in sections 11 and 12
- [ ] Shard B, Codex: add the same details
- [ ] Offline Qwen baseline on the CT cases: not started
- [ ] Combine the ledgers and score them, then record the date and command here
- [ ] Record any deviation from the frozen protocol, with its date and reason. None so far.
