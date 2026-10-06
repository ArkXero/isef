# Held-out pilot interpretation

October 2, 2026. Internal research notes; the student owns the scientific interpretation and submitted writing.

The pilot found evidence of harmful classifier disclosure on these public text diagnosis questions. It did not establish a beneficial or cheaper Jev-to-Sol cascade, and it did not evaluate CT images.

## Primary comparison

All 100 held-out cases remain in the denominator. First responses are primary; one pre-reset subscription quota error is scored as incorrect. Prompts, model settings, selected cases and the development-selected threshold were frozen before evaluation.

| Condition | Correct | Accuracy | Helpful changes | Harmful changes | Accuracy difference vs Sol alone, paired 95% interval |
|---|---:|---:|---:|---:|---|
| Jev alone | 45/100 | 45% | 3 | 36 | −33 points [−43, −23] |
| Sol alone | 78/100 | 78% | — | — | Reference |
| Sol with Jev label | 72/100 | 72% | 2 | 8 | −6 points [−12, 0] |
| Sol with Jev label and probabilities | 64/100 | 64% | 3 | 17 | −14 points [−23, −6] |
| Frozen selective policy | 78/100 | 78% | 0 | 0 | 0 points [0, 0] |

Helpful and harmful mean wrong-to-correct and correct-to-wrong relative to the first Sol-alone outcome. One nominal helpful change in each disclosure arm comes from the quota error, rather than a wrong medical answer. The bootstrap intervals use 10,000 paired case resamples, seed 44, and are not adjusted for multiple comparisons.

The threshold selected on development was 1.01, above every valid probability. The selective policy therefore never discloses Jev and reuses the Sol-alone answer. Its exact equality is by construction. The automated report says the advancement heuristic was met because this policy removes harm relative to always disclosing probabilities; that is a limitation of the heuristic, not evidence that adding Jev improves accuracy or lowers deployment cost. No beneficial cascade was demonstrated.

## Quota-error sensitivity

Excluding the complete paired case affected by the quota error leaves 99 cases. Jev scored 44/99 (44.4%), Sol alone 78/99 (78.8%), label disclosure 71/99 (71.7%), and probability disclosure 63/99 (63.6%). Probability disclosure had two helpful and 17 harmful changes: −15.2 points, paired 95% interval −23.2 to −7.1. Label disclosure had one helpful and eight harmful changes: −7.1 points, interval −13.1 to −2.0. This is a secondary analysis; the original first outcomes remain unchanged.

## Mechanism and uncertainty

Among the 55 cases with an incorrect Jev choice, Sol alone selected that same wrong choice in 13 cases; label disclosure did so in 21 and probability disclosure in 29. This is consistent with greater adoption of incorrect classifier advice. Individual answer changes can also arise from ordinary model variability; the pilot has no shuffled-advice or matched sham-disclosure control to isolate the mechanism.

No evaluated confidence band had a positive net probability-disclosure gain. The largest band, maximum option probability 0.65–0.80, contained 30 cases and had nine harmful changes and no helpful changes. Bands are exploratory and some contain only five or nine cases. A high option probability is not a validated clinical probability.

The prespecified stability check is complete: two additional requests per condition on 20 cases selected before inference, or 40 comparisons with the corresponding primary answer per condition. Jev changed 0/40 answers, Sol alone 5/40 (12.5%), Sol with labels 7/40 (17.5%), and Sol with probabilities 1/40 (2.5%). All 160 repeat outcomes were valid. Greater answer stability does not establish correctness; these repeats do not replace primary answers, and they do not isolate classifier influence from variability with a matched sham control.

## Cost, speed and scope

The conservative paid Jev request estimate for the entire pilot, including an unknown-charge setup reservation and an excluded diagnostic request, is $0.009449118. Sol used the existing ChatGPT/Codex subscription allowance; no paid Sol API calls or new credit purchase were made. The user redeemed one free subscription allowance reset. Token-price estimates in the machine report are counterfactual, not invoices.

Across setup, development, evaluation and repeats, the ledger logged 8,704,586 Sol input tokens and 35,786 output tokens. Pricing those CLI tokens at the documented counterfactual rates gives $5.0204. This includes Codex scaffolding and is neither billed spending nor an estimate for a minimal deployed API prompt.

Median successful primary request latency was about 0.22 seconds for Jev and 7.39 seconds for Sol alone. Sol ran through Codex CLI with startup and system scaffolding, so these values cannot establish comparable bare-model API speed or deployment cost. The selective policy was replayed from paired outcomes, rather than deployed independently.

These are 100 public DiagnosisArena text cases, with 50 separate development and 10 setup cases. Public cases may overlap training data and are not verified unique patients. Only Jev and the requested Sol alias were tested. The pilot does not establish clinical safety, patient-level generalization, CT performance, or results for other models.

## Recommended next experiment

The most defensible follow-up is a controlled study of when classifier advice harms a stronger model, with matched no-advice repetitions and shuffled-advice controls. Freeze any calibration or advice-filtering intervention on separate development data, then test whether it improves over Sol alone while actually using classifier advice. Replicate on another stronger model and a fresh dataset before a CT extension. CT work needs a validated image-evidence representation, approved data access, and patient-separated evaluation.

The result changes the project direction: the cheap classifier was fast here, but naive disclosure made the stronger model less accurate. A useful research question is whether an intervention can prevent that harm while retaining any real benefit. Success remains an experimental question.

## Evidence

Final coverage checks verified all 800 planned condition outcomes: 796 valid and four invalid. Three invalid outcomes are the setup Jev failure and its two unavailable disclosure dependencies; the fourth is the preserved evaluation quota error. There are no missing primary or repeat jobs. Setup and evaluation fingerprints still match, the paid cap remains satisfied, and all 25 offline tests passed. The evaluation plot was rendered and visually inspected.

- [Machine-generated primary report](report.md)
- [Exact primary metrics and request-usage totals](metrics.json)
- [Secondary quota-error sensitivity](quota_sensitivity.json)
- [Final coverage and lock verification](verification.json)
- [Confidence influence figure](confidence_influence.png)
- [Preserved request ledger](../runs.sqlite)
- [Protocol and sources](../../README.md)
