# Setup pilot results

10 paired cases. Exploratory stage; no advancement decision.

| Condition | Correct | Accuracy | Invalid | Helpful | Harmful | Paired Δ 95% CI |
|---|---:|---:|---:|---:|---:|---|
| jev | 2/10 | 20.0% | 1 | 0 | 1 | -30.0 to +0.0 pp |
| sol_alone | 3/10 | 30.0% | 0 | 0 | 0 | +0.0 to +0.0 pp |
| sol_label | 3/10 | 30.0% | 1 | 0 | 0 | +0.0 to +0.0 pp |
| sol_probs | 4/10 | 40.0% | 1 | 1 | 0 | +0.0 to +30.0 pp |

Intervals: percentile paired bootstrap, 10,000 case resamples, seed 44. Failed/invalid answers count as incorrect.

Paid request cost upper bound: $0.003007. Sol uses subscription allowance; no direct API charge.
Sol logged tokens (all stages): 410,515 input; 1,991 output.
Counterfactual API price of logged Sol tokens: $0.5958; this is not billed cost or deployment cost.

Codex has system/tool scaffolding and process startup overhead. Its latency is not comparable to direct Jev server latency; workflow estimates add Jev plus the chosen Sol request. Selective outcomes are replayed from paired requests, not independently deployed.

Public case-report MCQs may overlap model training. Cases are not verified unique patients. This text-only pilot does not test CT interpretation, clinical safety, or equivalence.

## Examples of influence

Helpful, case 645: Sol B → A; Jev B (max p=0.370); reference A (Abdominal epilepsy as sequela of COVID-19).

Harmful: no observed examples in this cohort.

