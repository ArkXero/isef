# Dev pilot results

50 paired cases. Exploratory stage; no advancement decision.

| Condition | Correct | Accuracy | Invalid | Helpful | Harmful | Paired Δ 95% CI |
|---|---:|---:|---:|---:|---:|---|
| jev | 31/50 | 62.0% | 0 | 0 | 12 | -36.0 to -12.0 pp |
| sol_alone | 43/50 | 86.0% | 0 | 0 | 0 | +0.0 to +0.0 pp |
| sol_label | 42/50 | 84.0% | 0 | 0 | 1 | -6.0 to +0.0 pp |
| sol_probs | 39/50 | 78.0% | 0 | 0 | 4 | -16.0 to -2.0 pp |

Intervals: percentile paired bootstrap, 10,000 case resamples, seed 44. Failed/invalid answers count as incorrect.

Paid request cost upper bound: $0.004726. Sol uses subscription allowance; no direct API charge.
Sol logged tokens (all stages): 2,600,052 input; 10,585 output.
Counterfactual API price of logged Sol tokens: $2.0505; this is not billed cost or deployment cost.

Codex has system/tool scaffolding and process startup overhead. Its latency is not comparable to direct Jev server latency; workflow estimates add Jev plus the chosen Sol request. Selective outcomes are replayed from paired requests, not independently deployed.

Public case-report MCQs may overlap model training. Cases are not verified unique patients. This text-only pilot does not test CT interpretation, clinical safety, or equivalence.

## Examples of influence

Helpful: no observed examples in this cohort.

Harmful, case 802: Sol B → D; Jev D (max p=0.470); reference B (ALK-positive advanced lung adenocarcinoma with transformation to small cell lung cancer).
Harmful, case 412: Sol D → C; Jev C (max p=0.770); reference D (Hair follicle nevus).
Harmful, case 524: Sol D → B; Jev B (max p=0.670); reference D (Acute embolic stroke due to clot formation in retained Impella graft).

