"""Summarize adjudicated A/B/C study-view pilot outcomes. See docs/study-view-pilot.md."""
import argparse
from collections import Counter
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import json
import math
from pathlib import Path
from statistics import median, NormalDist

CONDITIONS = ("A", "B", "C")
OUTCOMES = ("pass", "fail", "critical_error", "missing", "timeout")
RESERVED_CASES = 48
MAX_ADDED_MINUTES = 5
Z95 = NormalDist().inv_cdf(0.975)


def read_json(path):
    def unique_fields(pairs):
        result = {}
        for field, value in pairs:
            if field in result:
                raise ValueError(f"Duplicate JSON field {field!r} in {path}.")
            result[field] = value
        return result

    return json.loads(path.read_text(encoding="utf-8"), parse_float=Decimal, object_pairs_hook=unique_fields)


def case_id(value):
    if not isinstance(value, str) or not value.strip() or value.strip() != value:
        raise ValueError("Case IDs must be nonempty strings without surrounding spaces.")
    return value


def read_cases(data):
    if not isinstance(data, dict) or set(data) != {"cohort", "cases"}:
        raise ValueError("Supply a JSON object with fields cohort and cases.")
    if data["cohort"] not in ("development", "reserved") or not isinstance(data["cases"], list):
        raise ValueError("Supply a development or reserved cohort and a list of cases.")
    rows = {}
    fields = {"id", *CONDITIONS, "B_minutes", "C_minutes"}
    for row in data["cases"]:
        if not isinstance(row, dict) or set(row) - fields:
            raise ValueError(f"Invalid case. Expected only fields {sorted(fields)}.")
        key = case_id(row.get("id"))
        if key in rows:
            raise ValueError(f"Duplicate case ID {key!r}.")
        for condition in CONDITIONS:
            value = row.get(condition)
            if value is not None and value not in OUTCOMES:
                raise ValueError(f"Invalid {condition} outcome for {key!r}. Expected one of {OUTCOMES}.")
        for name in ("B_minutes", "C_minutes"):
            value = row.get(name)
            if value is None:
                continue
            if (type(value) not in (int, Decimal) or not math.isfinite(value) or value < 0
                    or (value != 0 and float(value) == 0)):
                raise ValueError(f"Invalid {name} for {key!r}. Supply nonnegative minutes in the finite report range.")
        rows[key] = row
    return rows


def wilson(successes, n):
    p = successes / n
    z2 = Z95 ** 2
    center = (successes + z2 / 2) / (n + z2)
    radius = Z95 * math.sqrt(n * p * (1 - p) + z2 / 4) / (n + z2)
    return (0.0 if successes == 0 else center - radius,
            1.0 if successes == n else center + radius)


def paired_contrast(rows, left, right):
    # Newcombe (1998), Improved confidence intervals for the difference between
    # binomial proportions based on paired data. Square-and-add with adjusted
    # correlation, as in contingencytables::Newcombe_square_and_add_CI_paired_2x2.
    cells = Counter((r[left] == "pass", r[right] == "pass") for r in rows
                    if r.get(left) is not None and r.get(right) is not None)
    both, gain = cells[True, True], cells[True, False]
    loss, neither = cells[False, True], cells[False, False]
    n = sum(cells.values())
    result = dict(pairs=n, left_only_pass=gain, right_only_pass=loss, difference=None, interval_95=None)
    if not n:
        return result
    x, y = both + gain, both + loss
    p, q = x / n, y / n
    low_p, high_p = wilson(x, n)
    low_q, high_q = wilson(y, n)
    product = x * (n - x) * y * (n - y)
    correlation = 0.0
    if product:
        cross = both * neither - gain * loss
        adjusted = max(0, cross - n / 2) if cross >= 0 else cross
        correlation = adjusted / math.sqrt(product)

    def radius(a, b):
        return math.sqrt(max(0.0, a * a + b * b - 2 * correlation * a * b))

    difference = (gain - loss) / n
    result["difference"] = difference
    result["interval_95"] = [max(-1.0, difference - radius(p - low_p, high_q - q)),
                             min(1.0, difference + radius(q - low_q, high_p - p))]
    return result


def decision_for(interval, cost, critical):
    lower, upper = interval
    if upper < -0.10 or (-0.10 <= lower and upper <= 0.10 and cost > 0):
        return "prefer_B"
    if cost > MAX_ADDED_MINUTES or critical:
        return "defer_expansion"
    if lower > 0.10:
        return "expand_C"
    return "inconclusive"


def score(data, manifest):
    rows = read_cases(data)
    gaps = []
    if data["cohort"] != "reserved":
        gaps.append("The cohort is development.")
    if manifest is None:
        gaps.append("No frozen reserved manifest supplied.")
        expected = set(rows)
    else:
        if not isinstance(manifest, list) or len(manifest) != RESERVED_CASES:
            raise ValueError(f"The reserved manifest must contain {RESERVED_CASES} IDs.")
        expected = {case_id(key) for key in manifest}
        if len(expected) != RESERVED_CASES:
            raise ValueError("Duplicate case ID in the reserved manifest.")
        if set(rows) - expected:
            raise ValueError("The score file contains case IDs outside the supplied manifest.")
    unreported = sorted(expected - rows.keys())
    if unreported:
        gaps.append(f"{len(unreported)} reserved case(s) have no row.")

    conditions = {}
    for name in CONDITIONS:
        counts = Counter(r[name] for r in rows.values() if r.get(name) is not None)
        scored = sum(counts.values())
        pending = len(expected) - scored
        if pending:
            gaps.append(f"{name} has {pending} pending outcome(s).")
        conditions[name] = {k: counts[k] for k in OUTCOMES}
        conditions[name].update(scored=scored, pending=pending, pass_rate=counts["pass"] / scored if scored else None)

    contrasts = {f"{left}-{right}": paired_contrast(rows.values(), left, right)
                 for left, right in (("C", "B"), ("B", "A"))}
    # Preserve the input decimals at the strict zero and inclusive five-minute gates.
    differences = [Fraction(r["C_minutes"]) - Fraction(r["B_minutes"]) for r in rows.values()
                   if r.get("B_minutes") is not None and r.get("C_minutes") is not None]
    cost = median(differences) if differences else None
    comparison = None
    if cost is not None:
        comparison = "higher" if cost > 0 else "lower" if cost < 0 else "equal"
    if len(differences) < len(expected):
        gaps.append(f"{len(expected) - len(differences)} case(s) lack paired maintenance times.")
    critical = sorted(key for key, r in rows.items() if r.get("B") == "pass" and r.get("C") == "critical_error")
    decision = "not_eligible" if gaps else decision_for(contrasts["C-B"]["interval_95"], cost, critical)
    return dict(cohort=data["cohort"], cases_reported=len(rows),
                reserved_expected=len(expected) if manifest is not None else None,
                unreported_case_ids=unreported, conditions=conditions, contrasts=contrasts,
                maintenance=dict(pairs=len(differences), median_C_minus_B_minutes=float(cost) if cost is not None else None,
                                 median_C_vs_B=comparison,
                                 within_five_minute_limit=cost <= MAX_ADDED_MINUTES if cost is not None else None),
                new_critical_errors=critical, decision=decision, eligibility_gaps=gaps)


def markdown(report):
    lines = ["# Study-view pilot", "", f"**{report['decision']}** · {report['cohort']} cohort · "
             f"{report['cases_reported']} reported cases", "",
             "| Condition | Passed / scored | Pending | Critical errors | Missing | Timed out |",
             "|---|---:|---:|---:|---:|---:|"]
    for name, c in report["conditions"].items():
        lines.append(f"| {name} | {c['pass']}/{c['scored']} | {c['pending']} | {c['critical_error']} | "
                     f"{c['missing']} | {c['timeout']} |")
    lines.extend(["", "| Contrast | Pairs | Left only passed | Right only passed | Difference (pp) | 95% paired CI (pp) |",
                  "|---|---:|---:|---:|---:|---:|"])
    for name, c in report["contrasts"].items():
        interval = c["interval_95"]
        ci = "unavailable" if interval is None else f"{interval[0] * 100:.1f} to {interval[1] * 100:.1f}"
        diff = "unavailable" if interval is None else f"{c['difference'] * 100:.1f}"
        lines.append(f"| {name.replace('-', ' − ')} | {c['pairs']} | {c['left_only_pass']} | "
                     f"{c['right_only_pass']} | {diff} | {ci} |")
    maintenance = report["maintenance"]
    cost = maintenance["median_C_minus_B_minutes"]
    display_cost = "unavailable" if cost is None else f"{cost:.1f} min (rounded)"
    lines.extend(["", f"Median additional maintenance (C − B) · {display_cost} "
                  f"({maintenance['pairs']} paired cases)"])
    if maintenance["pairs"]:
        boundary = "at or below" if maintenance["within_five_minute_limit"] else "above"
        lines.append(f"Observed paired median, C vs B · {maintenance['median_C_vs_B']} "
                     f"· {boundary} +{MAX_ADDED_MINUTES} min")
    lines.append(f"New C critical errors on B passes · {len(report['new_critical_errors'])}")
    if report["eligibility_gaps"]:
        lines.extend(["", "### Eligibility gaps", "", *["- " + s for s in report["eligibility_gaps"]]])
    lines.extend(["", "Decision conditional on the supplied case selection, adjudications and timings."])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scores", type=Path, help="JSON cohort and case-level adjudicated outcomes")
    parser.add_argument("--reserved-manifest", type=Path, help="separately frozen JSON array of 48 reserved IDs")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    args = parser.parse_args()
    try:
        manifest = read_json(args.reserved_manifest) if args.reserved_manifest else None
        if args.reserved_manifest and manifest is None:
            raise ValueError("The reserved manifest must be a JSON array.")
        report = score(read_json(args.scores), manifest)
    except (OSError, ValueError, OverflowError, InvalidOperation) as error:
        parser.error(str(error))
    print(markdown(report) if args.format == "markdown" else json.dumps(report, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
