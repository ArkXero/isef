"""Paired case-level analysis and an exportable SVG scientific figure."""
import csv
from pathlib import Path
import statistics

import pilot


def confidence_bins(rows):
    bins = []
    bounds = (0, .50, .65, .80, .90, .95, 1.000001)
    for low, high in zip(bounds, bounds[1:]):
        subset = [r for r in rows if low <= r.get("confidence", -1) < high]
        stats = pilot.metrics(subset, "sol_probs")
        bins.append(dict(stats, low=low, high=min(1, high),
                         delta=(stats["accuracy"] - pilot.metrics(subset, "sol_alone")["accuracy"]) if subset else None))
    return bins


def figure(path, bins, split):
    # Standard SVG, with explicit bin sizes and a percentage-point axis.
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="500" viewBox="0 0 1000 500">',
             '<rect width="1000" height="500" fill="white"/>',
             '<g font-family="Arial, sans-serif" fill="#18242d">',
             f'<text x="60" y="35" font-size="21">Classifier influence by Jev maximum probability — {split}</text>',
             '<text x="60" y="62" font-size="14">Sol with probabilities vs Sol alone. Each bar uses paired cases; empty bins show no estimate.</text>',
             '<text x="60" y="90" font-size="14">Blue: helpful changes · Orange: harmful changes (percentage of cases within each bin)</text>']
    for percent in (0, 25, 50, 75, 100):
        y = 365 - percent * 2.4
        parts.append(f'<line x1="90" y1="{y}" x2="945" y2="{y}" stroke="#d9dfe3"/><text x="48" y="{y+5}" font-size="12">{percent}%</text>')
    for i, entry in enumerate(bins):
        x = 120 + i * 140
        n = entry["n"]
        for offset, key, color in ((0, "helpful", "#236b9a"), (35, "harmful", "#ca6427")):
            height = entry[key] / n * 240 if n else 0
            parts.append(f'<rect x="{x+offset}" y="{365-height}" width="28" height="{height}" fill="{color}"/>')
        label = f'{entry["low"]:.2f}–{entry["high"]:.2f}'
        parts.append(f'<text x="{x+28}" y="390" text-anchor="middle" font-size="12">{label}</text>')
        parts.append(f'<text x="{x+28}" y="411" text-anchor="middle" font-size="12">n={n}</text>')
        delta = f'Δ={entry["delta"]*100:+.1f} pp' if n else "No cases"
        parts.append(f'<text x="{x+28}" y="432" text-anchor="middle" font-size="12">{delta}</text>')
    parts.append('<text x="90" y="475" font-size="13">Maximum option probability is a routing score, not a validated clinical probability. Bin results are exploratory.</text></g></svg>')
    path.write_text("\n".join(parts) + "\n")


def create_report(root, split):
    lock = pilot.assert_frozen(root) if split == "eval" else None
    rows = pilot.scored_rows(root, split)
    config, cases, manifest, ledger = pilot.load(root)
    threshold = lock["selection"]["threshold"] if lock else None
    if threshold is not None:
        rows = pilot.route(rows, threshold)
    arms = list(pilot.ARMS) + (["selective"] if lock else [])
    stats = {arm: dict(pilot.metrics(rows, arm), delta_ci95=pilot.bootstrap_delta(rows, arm)) for arm in arms}
    bins = confidence_bins(rows)
    discordant = sum(r.get("sol_alone") != r.get("sol_probs") for r in rows)
    decision = "Exploratory stage; no advancement decision."
    if lock:
        base, selective, always = stats["sol_alone"], stats["selective"], stats["sol_probs"]
        criterion = selective["accuracy"] - base["accuracy"] >= .03 - 1e-9 or (
            always["harmful"] > 0 and selective["harmful"] <= always["harmful"] / 2 and selective["accuracy"] >= base["accuracy"])
        decision = "Inconclusive: fewer than 10 discordant cases." if discordant < 10 else (
            "Pilot advancement heuristic met; replicate before CT follow-up." if criterion else "Pilot advancement heuristic not met.")
    repeats = {}
    eval_cases = {c["case_id"]: c for c in cases if c["case_id"] in manifest["repeat_case_ids"]}
    if split == "eval":
        for arm in pilot.ARMS:
            comparisons, changes, invalid = 0, 0, 0
            for case_id, case in eval_cases.items():
                primary = ledger.get_job(pilot.job_key(case, arm))
                for repeat in (1, 2):
                    result = ledger.get_job(pilot.job_key(case, arm, repeat))
                    if result:
                        comparisons += 1
                        changes += result.get("answer") != (primary or {}).get("answer")
                        invalid += result.get("answer") not in list(pilot.LETTERS)
            repeats[arm] = {"completed_comparisons": comparisons, "expected_comparisons": len(eval_cases)*2,
                            "answer_changes": changes, "invalid": invalid}
    all_jobs = [__import__("json").loads(r[0]) for r in ledger.db.execute("SELECT result FROM jobs")]
    usage = {"sol_input_tokens": sum(r.get("usage", {}).get("input_tokens", 0) for r in all_jobs if r.get("arm", "").startswith("sol")),
             "sol_output_tokens": sum(r.get("usage", {}).get("output_tokens", 0) for r in all_jobs if r.get("arm", "").startswith("sol")),
             "paid_cost_upper_bound_usd": ledger.spend_bound(),
             "sol_api_price_counterfactual_usd": sum(r.get("api_price_counterfactual_usd", 0) for r in all_jobs)}
    latencies = {}
    for arm in arms:
        times = []
        for row in rows:
            chosen = ("sol_probs" if row["disclosed"] else "sol_alone") if arm == "selective" else arm
            output = row["outputs"].get(chosen) or {}
            if output.get("status") == "ok":
                seconds = output["latency_seconds"]
                if arm in ("sol_label", "sol_probs", "selective"):
                    seconds += (row["outputs"].get("jev") or {}).get("latency_seconds", 0)
                times.append(seconds)
        latencies[arm] = {"n_successful": len(times), "median_seconds": statistics.median(times) if times else None}
    result = {"split": split, "confirmatory": split == "eval", "threshold": threshold,
              "metrics": stats, "confidence_bins": bins, "discordant_cases": discordant,
              "decision": decision, "repeat_stability": repeats, "usage": usage, "workflow_latency": latencies}
    destination = root / "results" / split
    pilot.write_json(destination / "metrics.json", result)
    with (destination / "metrics.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["arm", "n", "correct", "accuracy", "invalid", "helpful", "harmful", "adopt_wrong_jev", "reject_wrong_jev"])
        writer.writeheader()
        for arm, values in stats.items():
            writer.writerow(dict(arm=arm, **{k: v for k, v in values.items() if k != "delta_ci95"}))
    figure(destination / "confidence_influence.svg", bins, split)
    lines = [f"# {split.title()} pilot results", "", f"{len(rows)} paired cases. {decision}", "",
             "| Condition | Correct | Accuracy | Invalid | Helpful | Harmful | Paired Δ 95% CI |",
             "|---|---:|---:|---:|---:|---:|---|" ]
    for arm, values in stats.items():
        low, high = values["delta_ci95"]
        lines.append(f'| {arm} | {values["correct"]}/{values["n"]} | {values["accuracy"]:.1%} | {values["invalid"]} | {values["helpful"]} | {values["harmful"]} | {low*100:+.1f} to {high*100:+.1f} pp |')
    lines += ["", "Intervals: percentile paired bootstrap, 10,000 case resamples, seed 44. Failed/invalid answers count as incorrect.", "",
              f"Paid request cost upper bound: ${usage['paid_cost_upper_bound_usd']:.6f}. Sol uses subscription allowance; no direct API charge.",
              f"Sol logged tokens (all stages): {usage['sol_input_tokens']:,} input; {usage['sol_output_tokens']:,} output.",
              f"Counterfactual API price of logged Sol tokens: ${usage['sol_api_price_counterfactual_usd']:.4f}; this is not billed cost or deployment cost.", "",
              "Codex has system/tool scaffolding and process startup overhead. Its latency is not comparable to direct Jev server latency; workflow estimates add Jev plus the chosen Sol request. Selective outcomes are replayed from paired requests, not independently deployed.", "",
              "Public case-report MCQs may overlap model training. Cases are not verified unique patients. This text-only pilot does not test CT interpretation, clinical safety, or equivalence.", "",
              "## Examples of influence", ""]
    references = {c["case_id"]: c for c in cases}
    for category, predicate in [("Helpful", lambda r: r["sol_alone"] != r["gold"] and r["sol_probs"] == r["gold"]),
                                ("Harmful", lambda r: r["sol_alone"] == r["gold"] and r["sol_probs"] != r["gold"])]:
        selected = [r for r in rows if predicate(r)][:3]
        if not selected:
            lines.append(f"{category}: no observed examples in this cohort.")
        for row in selected:
            options = references[row["case_id"]]["options"]
            lines.append(f"{category}, case {row['case_id']}: Sol {row['sol_alone']} → {row['sol_probs']}; Jev {row['jev']} (max p={row['confidence']:.3f}); reference {row['gold']} ({options[row['gold']]}).")
        lines.append("")
    if repeats:
        lines += ["## Prespecified repeats", "", pilot.dump(repeats), ""]
    (destination / "report.md").write_text("\n".join(lines) + "\n")
    return result
