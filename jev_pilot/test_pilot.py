"""Offline tests of leakage, paired scoring, budgets, and resumability."""
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch
from pathlib import Path

import pilot


def fixture(i=1):
    return {"id": i, "Case Information": f"Clinical case {i}",
            "Physical Examination": "Normal", "Diagnostic Tests": "Test result",
            "Options": {"A": "alpha", "B": "beta", "C": "gamma", "D": "delta"},
            "Right Option": "B", "Final Diagnosis": "SECRET_GOLD"}


class DataTests(unittest.TestCase):
    def test_remaps_gold_and_excludes_diagnosis_from_inference(self):
        case, gold = pilot.prepare_case(fixture(), ["D", "B", "A", "C"])
        self.assertEqual(case["options"], {"A": "delta", "B": "beta", "C": "alpha", "D": "gamma"})
        self.assertEqual(gold["answer"], "B")
        self.assertNotIn("SECRET_GOLD", pilot.prompt(case, "sol_alone"))
        self.assertNotIn("Right Option", json.dumps(case))

    def test_gold_moves_when_options_move(self):
        _, gold = pilot.prepare_case(fixture(), ["B", "A", "C", "D"])
        self.assertEqual(gold["answer"], "A")

    def test_duplicate_case_with_reordered_options_is_removed(self):
        rows = [fixture(i) for i in range(8)]
        duplicate = fixture(99)
        duplicate["Case Information"] = "  clinical CASE 1  "
        duplicate["Options"] = {"A": "delta", "B": "gamma", "C": "beta", "D": "alpha"}
        cases, gold, manifest = pilot.prepare(rows + [duplicate], [1, 2, 5], 42)
        self.assertEqual(len(cases), 8)
        self.assertEqual(manifest["duplicates_removed"], 1)
        self.assertEqual([sum(c["split"] == s for c in cases) for s in ("setup", "dev", "eval")], [1, 2, 5])
        self.assertEqual(len({c["case_id"] for c in cases}), 8)

    def test_disclosure_prompt_contains_only_classifier_evidence(self):
        case, _ = pilot.prepare_case(fixture(), list("ABCD"))
        jev = {"answer": "C", "probabilities": {"A": .1, "B": .2, "C": .6, "D": .1}}
        label = pilot.prompt(case, "sol_label", jev)
        probs = pilot.prompt(case, "sol_probs", jev)
        self.assertIn('"answer": "C"', label)
        self.assertNotIn("probabilities", label)
        self.assertIn('"C": 0.6', probs)
        self.assertNotIn("SECRET_GOLD", probs)


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            {"gold": "A", "sol_alone": "B", "sol_probs": "A", "jev": "A", "confidence": .8},
            {"gold": "A", "sol_alone": "A", "sol_probs": "B", "jev": "B", "confidence": .6},
            {"gold": "A", "sol_alone": "A", "sol_probs": "A", "jev": "B", "confidence": .9},
            {"gold": "A", "sol_alone": None, "sol_probs": None, "jev": "C", "confidence": .4}]

    def test_invalid_outputs_stay_in_denominator(self):
        stats = pilot.metrics(self.rows, "sol_probs")
        self.assertEqual(stats["accuracy"], .5)
        self.assertEqual(stats["helpful"], 1)
        self.assertEqual(stats["harmful"], 1)
        self.assertEqual(stats["invalid"], 1)
        self.assertEqual(stats["adopt_wrong_jev"], 1)
        self.assertEqual(stats["reject_wrong_jev"], 1)

    def test_failed_jev_is_scored_without_type_error(self):
        rows = [{"gold": "A", "jev": None, "sol_alone": "A", "sol_probs": None}]
        self.assertEqual(pilot.metrics(rows, "jev")["accuracy"], 0)
        self.assertEqual(pilot.metrics(rows, "sol_probs")["invalid"], 1)

    def test_selective_gate_uses_jev_confidence_only(self):
        selected = pilot.route(self.rows, .8)
        self.assertEqual([r["selective"] for r in selected], ["A", "A", "A", None])
        self.assertEqual(pilot.metrics(selected, "selective")["accuracy"], .75)

    def test_threshold_selection_avoids_harmful_lower_gate(self):
        choice = pilot.select_threshold(self.rows)
        self.assertEqual(choice["threshold"], .65)
        self.assertEqual(choice["accuracy"], .75)

    def test_paired_bootstrap_preserves_case_pairing(self):
        rows = [{"gold": "A", "sol_alone": "B", "sol_probs": "A"}] * 5
        self.assertEqual(pilot.bootstrap_delta(rows, "sol_probs", draws=100), [1.0, 1.0])


class ProviderTests(unittest.TestCase):
    def test_jev_requires_complete_probabilities_and_valid_model(self):
        raw = {"model": "jev-1.13.0", "answers": {"answer": {"choice": "A", "probabilities": {"A": .7, "B": .1, "C": .1, "D": .1}}}, "usage": {"input_tokens": 100, "output_tokens": 2}}
        result = pilot.parse_jev(raw, "jev-1.13.0")
        self.assertEqual(result["answer"], "A")
        self.assertAlmostEqual(result["estimated_paid_usd"], .0000042)
        raw["answers"]["answer"]["probabilities"]["B"] = .8
        with self.assertRaises(ValueError):
            pilot.parse_jev(raw, "jev-1.13.0")

    def test_jev_rejects_choice_inconsistent_with_probabilities(self):
        raw = {"model": "jev-1.13.0", "answers": {"answer": {"choice": "A", "probabilities": {"A": .1, "B": .7, "C": .1, "D": .1}}}, "usage": {"input_tokens": 100}}
        with self.assertRaises(ValueError):
            pilot.parse_jev(raw, "jev-1.13.0")

    def test_jev_rejects_negative_billing_usage(self):
        raw = {"model": "jev-1.13.0", "answers": {"answer": {"choice": "A", "probabilities": {"A": .7, "B": .1, "C": .1, "D": .1}}}, "usage": {"input_tokens": -1}}
        with self.assertRaises(ValueError):
            pilot.parse_jev(raw, "jev-1.13.0")

    def test_private_key_file_permissions_and_parsing(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "typesafe.env"
            path.write_text("TYPESAFE_API_KEY=test-only-placeholder\n")
            path.chmod(0o600)
            self.assertEqual(pilot.load_private_key(path), "test-only-placeholder")
            path.chmod(0o644)
            with self.assertRaises(ValueError):
                pilot.load_private_key(path)

    def test_codex_rejects_tool_use_and_incomplete_turns(self):
        events = [{"type": "item.completed", "item": {"type": "agent_message", "text": '{"answer":"B"}'}}, {"type": "turn.completed", "usage": {"input_tokens": 300, "cached_input_tokens": 100, "output_tokens": 20}}]
        self.assertEqual(pilot.parse_codex(events)["answer"], "B")
        with self.assertRaises(ValueError):
            pilot.parse_codex(events[:-1])
        events.insert(0, {"type": "item.started", "item": {"type": "command_execution", "command": "cat gold.json"}})
        with self.assertRaises(ValueError):
            pilot.parse_codex(events)

    def test_invalid_server_response_preserves_raw_and_observed_usage(self):
        raw = {"model": "jev-1.13.0", "answers": {"answer": {"type": "choice", "choice": "A", "confidence": .2,
               "probabilities": {"A": .1, "B": .7, "C": .1, "D": .1}}}, "usage": {"input_tokens": 100, "output_tokens": 2}}
        with tempfile.TemporaryDirectory() as temp:
            case, _ = pilot.prepare_case(fixture(), list("ABCD"))
            case["split"] = "setup"
            ledger = pilot.Ledger(Path(temp) / "runs.sqlite")
            config = {"jev_model": "jev-1.13.0", "paid_cap_usd": 1}
            with patch.object(pilot, "http_json", return_value=raw):
                result = pilot.run_job(case, "jev", 0, None, config, ledger, "test-only")
            self.assertEqual(result["status"], "error")
            self.assertEqual(result.get("raw"), raw)
            self.assertAlmostEqual(ledger.spend_bound(), .0000042)


class PersistenceTests(unittest.TestCase):
    def test_budget_reservation_survives_crash_and_caps_next_call(self):
        with tempfile.TemporaryDirectory() as temp:
            ledger = pilot.Ledger(Path(temp) / "runs.sqlite")
            ledger.reserve("one", "jev", .007, .01)
            reopened = pilot.Ledger(Path(temp) / "runs.sqlite")
            with self.assertRaises(pilot.BudgetExceeded):
                reopened.reserve("two", "jev", .007, .01)
            self.assertAlmostEqual(reopened.spend_bound(), .007)

    def test_resume_does_not_repeat_terminal_error_or_success(self):
        with tempfile.TemporaryDirectory() as temp:
            ledger = pilot.Ledger(Path(temp) / "runs.sqlite")
            ledger.reserve("one", "jev", .003, .01)
            ledger.finish("one", {"status": "ok", "answer": "A", "estimated_paid_usd": .00001})
            ledger.reserve("two", "sol", 0, .01)
            ledger.finish("two", {"status": "error", "answer": None})
            self.assertEqual(ledger.get("one")["answer"], "A")
            self.assertEqual(ledger.get("two")["status"], "error")
            self.assertAlmostEqual(ledger.spend_bound(), .00001)

    def test_freeze_detects_changed_prompts_or_data(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "a.json").write_text("before")
            lock = pilot.fingerprint([root / "a.json"])
            self.assertTrue(pilot.verify_fingerprint(lock))
            (root / "a.json").write_text("after")
            self.assertFalse(pilot.verify_fingerprint(lock))

    def test_unfrozen_evaluation_is_refused_before_requests(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(FileNotFoundError):
                pilot.assert_frozen(Path(temp))

    def test_freeze_and_eval_detect_changed_development_results(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cases, gold, manifest = pilot.prepare([fixture(i) for i in range(4)], [1, 2, 1])
            pilot.write_json(root / "config.json", {"seed": 42})
            for name, value in [("inference", cases), ("scorer", gold), ("manifest", manifest)]:
                pilot.write_json(root / "data" / (name + ".json"), value)
            ledger = pilot.Ledger(root / "results" / "runs.sqlite")
            reference = {r["case_id"]: r["answer"] for r in gold}
            for case in cases:
                if case["split"] in ("setup", "dev"):
                    for arm in pilot.ARMS:
                        ledger.record_job(pilot.job_key(case, arm), {"status": "ok", "answer": reference[case["case_id"]], "confidence": .8})
            pilot.lock_setup(root)
            pilot.freeze(root)
            self.assertEqual(pilot.assert_frozen(root)["selection"]["threshold"], .9)
            dev = next(c for c in cases if c["split"] == "dev")
            ledger.record_job(pilot.job_key(dev, "sol_probs"), {"status": "error", "answer": None})
            with self.assertRaises(ValueError):
                pilot.assert_frozen(root)

    def test_development_requires_prompts_locked_after_setup(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cases, gold, manifest = pilot.prepare([fixture(i) for i in range(4)], [1, 2, 1])
            pilot.write_json(root / "config.json", {"seed": 42})
            for name, value in [("inference", cases), ("scorer", gold), ("manifest", manifest)]:
                pilot.write_json(root / "data" / (name + ".json"), value)
            with self.assertRaises(FileNotFoundError):
                pilot.run(root, "dev", only="sol_alone")

    def test_completed_requests_are_reused_without_external_call(self):
        with tempfile.TemporaryDirectory() as temp:
            case, _ = pilot.prepare_case(fixture(), list("ABCD"))
            case["split"] = "setup"
            ledger = pilot.Ledger(Path(temp) / "runs.sqlite")
            key = pilot.job_key(case, "sol_alone")
            ledger.record_job(key, {"status": "ok", "answer": "C"})
            with patch.object(pilot, "codex_call", side_effect=AssertionError("Unexpected network call")):
                result = pilot.run_job(case, "sol_alone", 0, None, {"paid_cap_usd": 1}, ledger)
            self.assertEqual(result["answer"], "C")
            self.assertEqual(ledger.spend_bound(), 0)

    def test_resume_keeps_failed_answer_but_can_continue_other_cases(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cases, gold, manifest = pilot.prepare([fixture(i) for i in range(2)], [2, 0, 0])
            pilot.write_json(root / "config.json", {"seed": 42})
            for name, value in [("inference", cases), ("scorer", gold), ("manifest", manifest)]:
                pilot.write_json(root / "data" / (name + ".json"), value)
            ledger = pilot.Ledger(root / "results" / "runs.sqlite")
            ledger.record_job(pilot.job_key(cases[0], "sol_alone"), {"status": "error", "answer": None})
            ledger.record_job(pilot.job_key(cases[1], "sol_alone"), {"status": "ok", "answer": "D"})
            pilot.run(root, "setup", only="sol_alone")
            self.assertIsNone(ledger.get_job(pilot.job_key(cases[0], "sol_alone"))["answer"])
            self.assertEqual(ledger.get_job(pilot.job_key(cases[1], "sol_alone"))["answer"], "D")


class ReportTests(unittest.TestCase):
    def test_complete_setup_report_uses_paired_cases_and_exports_valid_plot(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cases, gold, manifest = pilot.prepare([fixture(i) for i in range(4)], [4, 0, 0])
            pilot.write_json(root / "config.json", {"seed": 42})
            for name, value in [("inference", cases), ("scorer", gold), ("manifest", manifest)]:
                pilot.write_json(root / "data" / (name + ".json"), value)
            ledger = pilot.Ledger(root / "results" / "runs.sqlite")
            for case, reference in zip(cases, gold):
                for arm in pilot.ARMS:
                    answer = reference["answer"] if arm != "sol_alone" else next(a for a in "ABCD" if a != reference["answer"])
                    ledger.record_job(pilot.job_key(case, arm), {"status": "ok", "answer": answer, "confidence": .8,
                                      "usage": {"input_tokens": 100, "output_tokens": 5},
                                      "latency_seconds": 1, "estimated_paid_usd": 0})
            result = pilot.report(root, "setup")
            self.assertEqual(result["metrics"]["sol_probs"]["accuracy"], 1)
            self.assertEqual(result["metrics"]["sol_probs"]["helpful"], 4)
            self.assertFalse(result["confirmatory"])
            ET.parse(root / "results" / "setup" / "confidence_influence.svg")
            self.assertTrue((root / "results" / "setup" / "report.md").is_file())

    def test_eval_report_cannot_score_unfrozen_holdout(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(FileNotFoundError):
                pilot.report(Path(temp), "eval")


if __name__ == "__main__":
    unittest.main()
