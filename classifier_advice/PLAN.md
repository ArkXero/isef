# Classifier advice experiment: engineering plan

Status: **on December 25, 2026, the student approved the section 10 defaults, confirmed the data terms, and approved collection after seeing the small test results in section 4.** Progress is in [README.md](README.md).

This is a technical plan for building and running the experiment. It is not the official ISEF Research Plan. The hypothesis, final design choices, interpretation and official writing belong to the student.

## 1. Design

**Independent variable:** what classifier advice the model sees before it answers.

| Condition | What the model sees | Source |
|---|---|---|
| None | The original question | Existing CT benchmark answers |
| Jev | Question + Jev's advice | Jev 1.16 |
| OpenAI | Question + OpenAI's advice | OpenAI Decisions API (GPT-6 Luna) |
| Fake | Question + real advice taken from a different case | Shuffled Jev and OpenAI advice, half each |

- **Cases:** blocks 1-20 of the frozen CT benchmark: 1,000 cases from 460 inferred scan volumes. Their order was shuffled and locked before any CT case was sent.
- **Models:** the same eight, with the same prompt, medium effort and isolation.
- **Outcome:** overlap between the predicted and reference boxes (IoU), using the benchmark's lenient scoring rule. Accuracy at IoU 0.5 is secondary.
- **Pairing:** each model's answer with advice is compared with its own answer to the same case without advice.

All 8,000 no-advice answers for these cases have already been collected. They have not been scored.

## 2. The three shards

| Shard | Who | Blocks | Advice requests | Recheck requests | Total | Running time |
|---|---|---|---:|---:|---:|---:|
| A | Main Mac: Claude and Codex | 1-10 | 12,000 | 400 | 12,400 | About 10.5 hours |
| B | Teammate: Codex only | 11-20 | 6,000 | 200 | 6,200 | About 10.5 hours |
| C | Teammate: Claude only | 11-20 | 6,000 | 200 | 6,200 | About 6.5 hours |
| **Total** | | | **24,000** | **800** | **24,800** | |

Each shard has 500 cases per model. Times come from these same cases in the finished benchmark run and exclude usage-limit pauses. All three shards can run at the same time.

**Recheck:** blocks 1 and 11 (100 cases) are asked again without advice, mixed in with the new requests. This shows how much answers change by themselves, and whether a different date or account matters. The recheck never replaces the original answers.

**Order:** the conditions are shuffled for each case with a fixed seed, so no condition always runs first or last.

## 3. The advice

OpenAI Decisions cannot return a box. Both classifiers therefore answer the same multiple-choice question: which cell of a 4 by 4 grid contains the centre of the target?

Every condition with advice uses the same sentence, and only the row, column and probability change:

> An automated classifier placed the centre of the target in row 2, column 3 of a 4 by 4 grid over the requested image (rows from the top, columns from the left), with probability 0.41. This may be wrong.

- The model is not told which classifier gave the advice, or that some advice is fake.
- Each classifier is called once per case. All eight models reuse the saved answer.
- The first valid response is final. A refusal or invalid answer is recorded, and that case is shown without advice and counted under its assigned condition.
- Fake advice comes from the same task but a different scan volume. How often it is right by chance is reported.

**Image size problem:** Jev rejects images with a side shorter than 280 pixels. This affects 511 of the 1,000 cases: every Task 3, 5 and 6 case. Those images will be padded to 336 by 336 with a plain border, without stretching them, and both classifiers will get the same padded version. In some Task 3 cases the searched image itself is a 336 by 56 strip, so the grid must cover only the original image area. The eight tested models still receive the original images.

## 4. Small test before locking

Use 60 MRI cases (10 per task), which are not part of this experiment. For these cases only, reference boxes may be checked.

1. Confirm that both APIs accept every image layout, including padded strips.
2. Measure actual tokens and cost per case.
3. Check that each classifier beats the 1-in-16 chance rate. If not, its advice carries little information, and the student decides whether to change the grid or continue.
4. Repeat 20 calls per classifier to see whether answers change.
5. Send 5 cases per condition to all eight models (120 requests) to check the prompt and format.

Any change to the grid, sentence or padding happens here. After locking, nothing changes.

### Results, December 25, 2026

| 60 MRI cases | Jev | OpenAI |
|---|---:|---:|
| Valid answers | 60 | 57 (3 refused, all Task 1) |
| Correct cell | 33 | 19 |
| Average stated probability | 0.53 | 0.29 |
| Same cell on 20 repeats | 19 | 20 |
| Input tokens per call | 1,961 | 1,052 |

- Blind guessing would get about 4 of 60. Always naming the most common cell would get 16 of 60. Jev is well above both. OpenAI is above blind guessing, but not clearly above the most common cell.
- The two classifiers therefore differ in advice quality. A small OpenAI effect would not show that classifier advice in general does not help.
- All 120 model requests were answered. They checked the pipeline and were not scored.
- The test cost $0.017. Nothing in the design was changed after it.

## 5. Sample size

Assumptions, not measurements: two-sided 5% test, 80% power, and a 1.3 multiplier because some cases share a scan volume.

| Measure | Assumption | Smallest detectable change, 1,000 cases | All 4,279 cases |
|---|---|---:|---:|
| Accuracy at IoU 0.5, one model | Advice changes right/wrong on 20% of cases | 4.5 points | 2.2 points |
| Mean IoU, one model | Paired differences have SD 0.30 | 0.030 | 0.015 |

Correcting for four main comparisons raises the 1,000-case values to about 5.4 points and 0.036. The October text pilot found a 14-point drop, with 20% of cases changing, but that was a different task and only 100 cases.

Results within a single task use only 143-174 cases, so they are exploratory. The sample will not be extended after results are seen.

## 6. Analysis, fixed before scoring

1. **Main comparisons:** Jev against none, OpenAI against none, Jev against fake, and OpenAI against fake. Each uses the per-case IoU averaged over the eight models.
2. **Uncertainty:** 95% intervals from bootstrap draws that resample whole scan volumes, with Holm correction across the four comparisons.
3. **Per-model results:** reported for every model as secondary results.
4. **Right and wrong advice:** report separately how often models follow correct and incorrect advice, and how often answers change from right to wrong or wrong to right.
5. **Luna overlap:** GPT-6 Luna is both a tested model and the OpenAI adviser. Repeat every main comparison without Luna.
6. **Failures:** missing or invalid boxes score zero, as in the benchmark.

No condition is scored until all three shards are complete.

## 7. Cost

| Item | Expected | Cautious (10,000 tokens per case) |
|---|---:|---:|
| Jev, 1,000 cases | $0.04 | $0.42 |
| OpenAI Decisions, 1,000 cases | $0.10 | $1.00 |
| Small test and repeats | Under $0.02 | $0.12 |
| **Total** | **About $0.16** | **About $1.55** |

The expected figures assume 1,000 tokens per case. At the token counts measured in the small test, the 1,000 cases would cost about $0.21. The runner enforces a **$5 hard cap**. The eight tested models use the existing subscriptions, not paid APIs.

## 8. Build steps

Everything goes in `classifier_advice/`. The frozen `ct_benchmark/` and `jev_pilot/` folders are not edited.

1. **`advise.py`:** pads images, calls both classifiers, enforces the cap and saves every raw response.
2. **`advice.json`:** the saved advice and shuffled assignments, without reference answers. Its hash goes in the lock.
3. **`experiment.py`:** reuses the benchmark's containers, isolation checks and ledger format, and adds conditions and shards A, B and C.
4. **Tests:** no answer reaches a classifier or model, fake advice never comes from the same volume, the no-advice prompt matches the original exactly, shards cover each request once, and a stopped run resumes without repeats.
5. **Isolation checks**, small test, then `lock.json`, committed to Git **before** the first request.
6. **Teammate guides** for shards B and C, like the existing benchmark guides.
7. **Report:** merges the three ledgers with the original answers and refuses duplicates or mismatched protocols.

The classifiers are called only from the main Mac, so teammates need no API keys.

## 9. Known limits

- The original no-advice answers were collected earlier, all on the main accounts. The recheck measures this difference but cannot remove it.
- TypeSafe describes Jev's image support as not yet production-ready, and its accuracy may change between versions. The exact version, `jev-1.16.0`, will be requested and checked.
- OpenAI documents no fixed version for the model behind Decisions.
- The grid is coarse, so advice can be right about the cell but not precise.
- Task 3 and 4 questions already include a reference box from the first image, so advice may matter less there.
- Training overlap and unverified patient uniqueness remain, as in the benchmark.

## 10. Student decisions before building

| Decision | Proposed default |
|---|---|
| Show the classifier's probability, or only its answer? | Show both |
| Keep "This may be wrong" in the sentence? | Keep it |
| One shared fake condition, or one per classifier? | One shared |
| Main measure | Mean IoU |
| Data terms for sending these public images to TypeSafe and the OpenAI API | Student confirms |

Also needed: a funded OpenAI API account, which is separate from ChatGPT, and the existing TypeSafe key. Both keys stay outside this folder and Google Drive.
