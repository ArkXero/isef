# Pilot complete

October 2, 2026. Setup, development, the locked 100-case evaluation and all prespecified repeats are complete. No requests remain running.

Read [the held-out interpretation](results/eval/interpretation.md), [the primary report](results/eval/report.md), and [the coverage verification](results/eval/verification.json).

| Evaluation condition | Correct | Accuracy |
|---|---:|---:|
| Jev alone | 45/100 | 45% |
| Sol alone | 78/100 | 78% |
| Sol with Jev label | 72/100 | 72% |
| Sol with Jev probabilities | 64/100 | 64% |
| Frozen selective policy | 78/100 | 78% |

Probability disclosure produced three nominal helpful and 17 harmful changes relative to Sol alone: −14 percentage points, paired 95% bootstrap interval −23 to −6. One helpful change comes from the quota-failed baseline request. Excluding that complete paired case yields 78.8% Sol-alone accuracy and 63.6% probability-disclosure accuracy; the negative comparison persists. First outcomes were preserved.

Development selected threshold 1.01, which never discloses Jev. The selective policy equals Sol alone by construction. The automated advancement heuristic is mechanically met because withholding advice removes harm; no incremental classifier value or cheaper deployment was established. A controlled classifier-influence follow-up is more defensible than a CT efficiency claim from this pilot.

Repeat stability: on 40 additional comparisons per condition, Jev changed zero answers, Sol alone five, label disclosure seven, and probability disclosure one. All 160 repeat outcomes were valid. Stability does not imply accuracy.

Verification accounted for all 800 planned condition outcomes: 796 valid, three setup invalid outcomes, and one evaluation quota error. Setup and evaluation fingerprints match; no jobs are missing. All 25 offline tests passed. The held-out SVG was rendered to PNG and visually inspected.

The paid Jev request cost upper bound is $0.009449118, under the $1 pilot cap. Sol used the existing subscription allowance. The user redeemed one free reset after the run reached a subscription limit; no credit purchase was made. The TypeSafe key remains privately stored outside Drive, with file mode 600.

Sol logged 8,704,586 input tokens and 35,786 output tokens across all stages; the $5.0204 token-price calculation is counterfactual, not an invoice. Codex startup and system scaffolding prevent a bare-API latency or deployment-cost comparison.

The cohort contains public DiagnosisArena text questions: 10 setup, 50 development, and 100 evaluation. All 160 option/reference remappings were checked; no exact normalized duplicates were found. Public training overlap and unverified patient uniqueness remain limitations. No private CT data was read or sent. CT interpretation and the additional model families were not tested.

Setup audit note: the original Jev response on case 710 failed choice/probability validation. Its original raw response was not captured, and its conservative billing reservation remains. A separate diagnostic response was saved and excluded. Before development, logging was fixed to preserve later invalid responses. The original setup failure and its two unavailable disclosure outcomes were retained.

The student owns the hypothesis, interpretation, and official submitted writing. The README records the protocol, supported transports and primary sources; the SQLite ledger preserves requests and first outcomes.
