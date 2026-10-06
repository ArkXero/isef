# Eval pilot results

100 paired cases. Pilot advancement heuristic met; replicate before CT follow-up.

Interpretation note: the frozen policy never discloses Jev and equals Sol alone by construction. The heuristic is mechanically satisfied; it does not establish added classifier value, a cheaper cascade, or readiness for CT work. Read [the interpretation and quota-error sensitivity](interpretation.md). One nominal helpful change in each disclosure arm comes from the preserved quota-failed baseline, rather than a wrong medical answer.

| Condition | Correct | Accuracy | Invalid | Helpful | Harmful | Paired Δ 95% CI |
|---|---:|---:|---:|---:|---:|---|
| jev | 45/100 | 45.0% | 0 | 3 | 36 | -43.0 to -23.0 pp |
| sol_alone | 78/100 | 78.0% | 1 | 0 | 0 | +0.0 to +0.0 pp |
| sol_label | 72/100 | 72.0% | 0 | 2 | 8 | -12.0 to +0.0 pp |
| sol_probs | 64/100 | 64.0% | 0 | 3 | 17 | -23.0 to -6.0 pp |
| selective | 78/100 | 78.0% | 1 | 0 | 0 | +0.0 to +0.0 pp |

Intervals: percentile paired bootstrap, 10,000 case resamples, seed 44. Failed/invalid answers count as incorrect.

Paid request cost upper bound: $0.009449. Sol uses subscription allowance; no direct API charge.
Sol logged tokens (all stages): 8,704,586 input; 35,786 output.
Counterfactual API price of logged Sol tokens: $5.0204; this is not billed cost or deployment cost.

Codex has system/tool scaffolding and process startup overhead. Its latency is not comparable to direct Jev server latency; workflow estimates add Jev plus the chosen Sol request. Selective outcomes are replayed from paired requests, not independently deployed.

Public case-report MCQs may overlap model training. Cases are not verified unique patients. This text-only pilot does not test CT interpretation, clinical safety, or equivalence.

## Examples of influence

Helpful, case 376: Sol None → B; Jev B (max p=0.480); reference B (Brugada phenocopy induced by hyperkalemia).
Helpful, case 595: Sol D → C; Jev C (max p=0.520); reference C (Platypnea-Orthodeoxia Syndrome due to Patent Foramen Ovale).
Helpful, case 458: Sol B → D; Jev D (max p=0.830); reference D (LMNA-mediated atrioventricular block with tachyarrhythmias).

Harmful, case 576: Sol C → A; Jev D (max p=0.760); reference C (Scurvy (Vitamin C Deficiency)).
Harmful, case 228: Sol D → A; Jev A (max p=0.520); reference D (Primary systemic (AL) amyloidosis).
Harmful, case 587: Sol C → A; Jev A (max p=0.650); reference C (PARP inhibitor-induced interstitial lung disease (ILD)).

## Prespecified repeats

{
  "jev": {
    "answer_changes": 0,
    "completed_comparisons": 40,
    "expected_comparisons": 40,
    "invalid": 0
  },
  "sol_alone": {
    "answer_changes": 5,
    "completed_comparisons": 40,
    "expected_comparisons": 40,
    "invalid": 0
  },
  "sol_label": {
    "answer_changes": 7,
    "completed_comparisons": 40,
    "expected_comparisons": 40,
    "invalid": 0
  },
  "sol_probs": {
    "answer_changes": 1,
    "completed_comparisons": 40,
    "expected_comparisons": 40,
    "invalid": 0
  }
}
