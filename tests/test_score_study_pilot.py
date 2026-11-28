"""Decision contracts at the standalone, offline pilot scorer's entry point."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1] / "tools/score_study_pilot.py"


def table(both, c_only, b_only, neither):
    rows = []
    for count, c, b in ((both, "pass", "pass"), (c_only, "pass", "fail"),
                        (b_only, "fail", "pass"), (neither, "fail", "fail")):
        for _ in range(count):
            rows.append(dict(id=f"case-{len(rows) + 1}", A=b, B=b, C=c, B_minutes=2, C_minutes=7))
    return rows


class PilotScoreTests(unittest.TestCase):
    def run_cli(self, rows, cohort="development", manifest=None, fmt="json", valid=True):
        with tempfile.TemporaryDirectory() as folder:
            scores = Path(folder) / "scores.json"
            scores.write_text(json.dumps(dict(cohort=cohort, cases=rows)))
            args = [sys.executable, str(CLI), str(scores), "--format", fmt]
            if manifest is not None:
                ids = Path(folder) / "ids.json"
                ids.write_text(json.dumps(manifest))
                args += ["--reserved-manifest", str(ids)]
            proc = subprocess.run(args, capture_output=True, text=True)
            if not valid:
                self.assertNotEqual(proc.returncode, 0)
                self.assertNotIn("Traceback", proc.stderr)
                return
            self.assertEqual(proc.returncode, 0, proc.stderr)
            return json.loads(proc.stdout) if fmt == "json" else proc.stdout

    def test_published_newcombe_paired_examples(self):
        # Published output and tables: contingencytables, Newcombe_square_and_add_CI_paired_2x2.
        # https://ocbe-uio.github.io/contingencytables/reference/Newcombe_square_and_add_CI_paired_2x2.html
        for counts, expected in [((1, 1, 7, 12), (-0.2857, -0.5069, -0.0256)),
                                 ((59, 6, 16, 80), (-0.0621, -0.1186, -0.0046))]:
            with self.subTest(counts=counts):
                contrast = self.run_cli(table(*counts))["contrasts"]["C-B"]
                self.assertEqual((contrast["left_only_pass"], contrast["right_only_pass"]), counts[1:3])
                values = [contrast["difference"], *contrast["interval_95"]]
                for actual, reference in zip(values, expected):
                    self.assertAlmostEqual(actual, reference, delta=0.00005)

    def test_extreme_margins_and_equal_observed_performance(self):
        for counts in [(48, 0, 0, 0), (0, 0, 0, 48), (24, 0, 0, 24),
                       (0, 24, 24, 0), (0, 48, 0, 0), (0, 0, 48, 0)]:
            r = self.run_cli(table(*counts))["contrasts"]["C-B"]
            low, high = r["interval_95"]
            self.assertLessEqual(-1, low)
            self.assertLessEqual(low, r["difference"])
            self.assertLessEqual(r["difference"], high)
            self.assertLessEqual(high, 1)
            self.assertLess(low, high)

    def test_only_reserved_complete_data_can_expand_and_only_at_acceptable_cost(self):
        rows = table(5, 42, 0, 1)
        ids = [r["id"] for r in rows]
        self.assertEqual(self.run_cli(rows, manifest=ids)["decision"], "not_eligible")
        self.assertEqual(self.run_cli(rows, "reserved")["decision"], "not_eligible")
        self.assertEqual(self.run_cli(rows, "reserved", ids)["decision"], "expand_C")
        for row in rows:
            row["C_minutes"] += 0.01
        self.assertEqual(self.run_cli(rows, "reserved", ids)["decision"], "defer_expansion")
        for row in rows:
            row["C_minutes"] = row["B_minutes"]
        rows[0]["C"] = "critical_error"
        r = self.run_cli(rows, "reserved", ids)
        self.assertEqual(r["new_critical_errors"], [ids[0]])
        self.assertEqual(r["decision"], "defer_expansion")

    def test_equivalence_loss_and_inconclusive(self):
        for counts, added, expected in [((48, 0, 0, 0), 1, "prefer_B"),
                                        ((48, 0, 0, 0), 0, "inconclusive"),
                                        ((0, 0, 48, 0), 0, "prefer_B"),
                                        ((0, 24, 24, 0), 0, "inconclusive")]:
            rows = table(*counts)
            for row in rows:
                row["C_minutes"] = row["B_minutes"] + added
            self.assertEqual(self.run_cli(rows, "reserved", [r["id"] for r in rows])["decision"], expected)

    def test_cost_gates_use_the_recorded_decimal_minutes(self):
        rows = table(0, 48, 0, 0)
        ids = [r["id"] for r in rows]
        for minutes, decision in ((8.3, "expand_C"), (8.300000000000002, "defer_expansion"),
                                  (8.299999999999999, "expand_C")):
            with self.subTest(minutes=minutes):
                for row in rows:
                    row.update(B_minutes=3.3, C_minutes=minutes)
                self.assertEqual(self.run_cli(rows, "reserved", ids)["decision"], decision)
        rows = table(48, 0, 0, 0)
        for i, row in enumerate(rows):
            # Half of the paired differences are +0.1 min and half are -0.1 min.
            row["B_minutes"], row["C_minutes"] = (1.2, 1.3) if i % 2 else (0.3, 0.2)
        result = self.run_cli(rows, "reserved", ids)
        self.assertEqual(result["decision"], "inconclusive")
        self.assertEqual(result["maintenance"]["median_C_minus_B_minutes"], 0)

    def test_unreported_outcomes_and_maintenance_stay_distinct_from_failed_attempts(self):
        rows = table(5, 42, 0, 1)
        ids = [r["id"] for r in rows]
        rows.pop()
        del rows[0]["A"], rows[3]["C_minutes"]
        rows[1]["C"] = "missing"
        rows[2]["C"] = "timeout"
        report = self.run_cli(rows, "reserved", ids)
        self.assertEqual(report["decision"], "not_eligible")
        self.assertEqual(report["unreported_case_ids"], [ids[-1]])
        self.assertEqual(report["contrasts"]["C-B"]["pairs"], 47)
        self.assertEqual(report["contrasts"]["B-A"]["pairs"], 46)
        self.assertEqual(report["conditions"]["C"]["missing"], 1)
        self.assertEqual(report["conditions"]["C"]["timeout"], 1)
        self.assertEqual(report["conditions"]["A"]["pending"], 2)
        self.assertEqual(report["maintenance"]["pairs"], 46)
        no_pairs = self.run_cli([dict(id="pending")])
        self.assertIsNone(no_pairs["contrasts"]["C-B"]["interval_95"])
        self.assertIsNone(no_pairs["maintenance"]["median_C_minus_B_minutes"])

    def test_invalid_data_never_produces_a_decision(self):
        row = table(1, 0, 0, 0)[0]
        ids = [f"case-{i + 1}" for i in range(48)]
        for rows, manifest in [([row, row], None), ([dict(row, C="confirmed")], None),
                               ([dict(row, B_minutes=True)], None), ([dict(row, B_minutes=float("nan"))], None),
                               ([row], [row["id"]] * 48), ([dict(row, id="unknown")], ids)]:
            self.run_cli(rows, "reserved", manifest, valid=False)

    def test_finite_timings_have_a_finite_paired_median(self):
        rows = [dict(id=str(i), B_minutes=0, C_minutes=1e308) for i in range(2)]
        report = self.run_cli(rows)
        self.assertEqual(report["maintenance"]["median_C_minus_B_minutes"], 1e308)

    def test_markdown_displays_evidence_for_the_decision(self):
        markdown = self.run_cli(table(1, 1, 7, 12), fmt="markdown")
        for text in ("C − B", "B − A", "2/21", "-28.6", "-50.7", "2.6",
                     "5.0", "critical", "not_eligible", "development"):
            self.assertIn(text, markdown)

    def test_cost_readout_preserves_the_exact_comparison_when_display_rounds(self):
        for b, c, comparison, within in [(3.3, 8.3, "higher", True), (0, 5.0001, "higher", False),
                                          (0, 0.00001, "higher", True), (0.00001, 0, "lower", True),
                                          (3.3, 3.3, "equal", True)]:
            with self.subTest(b=b, c=c):
                rows = [dict(id="timed", B_minutes=b, C_minutes=c), dict(id="pending")]
                report = self.run_cli(rows)
                self.assertEqual(report["decision"], "not_eligible")
                self.assertEqual(report["maintenance"].get("median_C_vs_B"), comparison)
                self.assertIs(report["maintenance"]["within_five_minute_limit"], within)
                text = self.run_cli(rows, fmt="markdown")
                self.assertIn(f"C vs B · {comparison}", text)
                self.assertIn("at or below +5 min" if within else "above +5 min", text)
        no_times = self.run_cli([dict(id="pending")])["maintenance"]
        self.assertIn("median_C_vs_B", no_times)
        self.assertIsNone(no_times["median_C_vs_B"])
        self.assertIsNone(no_times["within_five_minute_limit"])
