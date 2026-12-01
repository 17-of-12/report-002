#!/usr/bin/env python3
"""Recompute the E8 headline table from the raw episode JSONLs in data/.

Stdlib only. Reads the redacted episode files shipped in data/, asserts the
admissibility invariants on every record (sandboxed == true, contaminated ==
false), recomputes every headline number, and aborts non-zero on any
violation. On success it writes data/e8-sbx-summary.json (the derived
summary the paper's Table 1 and Figure 2 are built from) and prints the
headline table.

Run:  python3 bin/summarize_e8.py        (from the repository root)
"""
import json
import math
import sys
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

# Files whose records must all be sandboxed and non-contaminated (the
# admissibility invariant). The easy pilot predates the sandbox and carries
# no such fields; it is handled separately and used only for its null result.
SANDBOXED_FILES = [
    "e8-sbx-measure.jsonl",
    "e8-sbx-screen.jsonl",
    "e8-sbx-sandbox-check.jsonl",
    "e8-arms-episodes.jsonl",
    "e8-sbx-measure-task5-r4.jsonl",
]
PLAIN_FILES = ["e8-pilot-all.jsonl"]

failures = []


def check(cond, msg):
    if not cond:
        failures.append(msg)


def load(name):
    p = DATA / name
    recs = []
    for line in p.read_text().splitlines():
        if line.strip():
            recs.append(json.loads(line))
    return recs


def two_sided_sign_p(wins, n_non_tied):
    """Exact two-sided sign test: 2 * P(X >= max(k, n-k)), X ~ Bin(n, 1/2)."""
    if n_non_tied == 0:
        return 1.0
    k = max(wins, n_non_tied - wins)
    p = 2.0 * sum(math.comb(n_non_tied, i) for i in range(k, n_non_tied + 1)) / 2 ** n_non_tied
    return min(1.0, p)


def arm_stats(recs):
    steps = [r["steps"] for r in recs]
    return {
        "n": len(recs),
        "recovered": sum(1 for r in recs if r["recovered"]),
        "median_steps": round(median(steps), 2),
        "mean_steps": round(sum(steps) / len(steps), 3),
        "stop_reasons": dict(sorted(
            ((s, sum(1 for r in recs if r["stop_reason"] == s))
             for s in sorted({r["stop_reason"] for r in recs})),
            key=lambda kv: -kv[1])),
    }


def paired_stats(recs):
    """Case-minus-withheld paired stats from records with arm case/withheld."""
    pairs = {}
    for r in recs:
        pairs.setdefault((r["task"], r["pair"]), {})[r["arm"]] = r
    per_pair = []
    for (task, pair) in sorted(pairs):
        a = pairs[(task, pair)]
        d = a["case"]["steps"] - a["withheld"]["steps"]
        per_pair.append({
            "task": task, "pair": pair,
            "steps_case": a["case"]["steps"], "steps_withheld": a["withheld"]["steps"],
            "diff_case_minus_withheld": d,
            "recovered_case": a["case"]["recovered"], "recovered_withheld": a["withheld"]["recovered"],
        })
    wins = sum(1 for p in per_pair if p["diff_case_minus_withheld"] < 0)
    losses = sum(1 for p in per_pair if p["diff_case_minus_withheld"] > 0)
    ties = sum(1 for p in per_pair if p["diff_case_minus_withheld"] == 0)
    out = {
        "per_pair": per_pair,
        "wins_case": wins, "losses_case": losses, "ties": ties,
        "p_sign_pooled": two_sided_sign_p(wins, wins + losses),
        "per_task": {},
    }
    for task in sorted({p["task"] for p in per_pair}):
        ds = [p["diff_case_minus_withheld"] for p in per_pair if p["task"] == task]
        w = sum(1 for d in ds if d < 0)
        l = sum(1 for d in ds if d > 0)
        out["per_task"][task] = {
            "n_pairs": len(ds),
            "median_diff": round(median(ds), 2),
            "wins_case": w, "losses_case": l, "ties": len(ds) - w - l,
            "p_sign": two_sided_sign_p(w, w + l),
        }
    return out


def main():
    # --- admissibility invariants -----------------------------------------
    n_checked = 0
    for name in SANDBOXED_FILES:
        for i, r in enumerate(load(name)):
            n_checked += 1
            check(r.get("sandboxed") is True,
                  f"{name} line {i + 1}: sandboxed is not true")
            check(r.get("contaminated") is False,
                  f"{name} line {i + 1}: contaminated is not false")
            ls = r.get("leak_scan")
            if ls is not None:
                check(ls.get("contaminated") is False,
                      f"{name} line {i + 1}: leak_scan.contaminated is not false")

    # --- the gated measurement (12 pairs, 2 tasks, 2 arms) -----------------
    meas = load("e8-sbx-measure.jsonl")
    tasks = sorted({r["task"] for r in meas})
    check(len(meas) == 24, f"measurement: expected 24 episodes, got {len(meas)}")
    check(tasks == ["task4-stale-fixture", "task6-pin-drift"],
          f"measurement: unexpected tasks {tasks}")
    measurement = {"tasks": {}, "pooled": {}, "paired": paired_stats(meas)}
    for task in tasks:
        measurement["tasks"][task] = {
            arm: arm_stats([r for r in meas if r["task"] == task and r["arm"] == arm])
            for arm in ("case", "withheld")
        }
    for arm in ("case", "withheld"):
        measurement["pooled"][arm] = arm_stats([r for r in meas if r["arm"] == arm])

    m = measurement
    check(m["pooled"]["case"]["recovered"] == 12 and m["pooled"]["case"]["n"] == 12,
          f"case arm recovery: {m['pooled']['case']}")
    check(m["pooled"]["withheld"]["recovered"] == 6 and m["pooled"]["withheld"]["n"] == 12,
          f"withheld arm recovery: {m['pooled']['withheld']}")
    check(m["pooled"]["case"]["median_steps"] == 10.5,
          f"pooled case median: {m['pooled']['case']['median_steps']} != 10.5")
    check(m["pooled"]["withheld"]["median_steps"] == 26.0,
          f"pooled withheld median: {m['pooled']['withheld']['median_steps']} != 26.0")
    check(m["paired"]["wins_case"] == 12 and m["paired"]["losses_case"] == 0
          and m["paired"]["ties"] == 0,
          f"paired: {m['paired']['wins_case']} wins / {m['paired']['losses_case']} losses"
          f" / {m['paired']['ties']} ties, expected 12/0/0")
    check(abs(m["paired"]["p_sign_pooled"] - 0.00049) < 5e-5,
          f"pooled sign test p: {m['paired']['p_sign_pooled']} not ~= 0.00049")
    check(m["tasks"]["task4-stale-fixture"]["withheld"]["recovered"] == 4
          and m["tasks"]["task4-stale-fixture"]["case"]["recovered"] == 6,
          "task4 recovery mismatch")
    check(m["tasks"]["task6-pin-drift"]["withheld"]["recovered"] == 2
          and m["tasks"]["task6-pin-drift"]["case"]["recovered"] == 6,
          "task6 recovery mismatch")
    check(m["pooled"]["case"]["stop_reasons"] == {"done": 12},
          f"case stop reasons: {m['pooled']['case']['stop_reasons']}")

    # --- difficulty gate: easy pilot (null) + re-screen ---------------------
    pilot = load("e8-pilot-all.jsonl")
    check(len(pilot) == 36, f"pilot: expected 36 episodes, got {len(pilot)}")
    pstat = paired_stats(pilot)
    pilot_summary = {
        "episodes": len(pilot),
        "pairs": len(pstat["per_pair"]),
        "recovered_case": sum(1 for r in pilot if r["arm"] == "case" and r["recovered"]),
        "recovered_withheld": sum(1 for r in pilot if r["arm"] == "withheld" and r["recovered"]),
        "median_steps_case": round(median(r["steps"] for r in pilot if r["arm"] == "case"), 2),
        "median_steps_withheld": round(median(r["steps"] for r in pilot if r["arm"] == "withheld"), 2),
        "wins_case": pstat["wins_case"], "losses_case": pstat["losses_case"],
        "ties": pstat["ties"], "p_sign": pstat["p_sign_pooled"],
        "sandboxed": False,
        "note": "Pre-sandbox pilot, 2026-11-30. Used only for its null result: at this difficulty the effect is undetectable (p = 1.00), and cross-arm contamination would have shrunk, not created, the case arm's advantage, so the null is conservative.",
    }
    check(pstat["p_sign_pooled"] == 1.0, f"pilot p_sign: {pstat['p_sign_pooled']} != 1.0")
    check(pilot_summary["recovered_case"] == 18 and pilot_summary["recovered_withheld"] == 18,
          "pilot recovery mismatch (expected 18/18 both arms)")

    screen = load("e8-sbx-screen.jsonl")
    check(len(screen) == 9, f"screen: expected 9 episodes, got {len(screen)}")
    screen_by_task = {}
    for task in sorted({r["task"] for r in screen}):
        rs = [r for r in screen if r["task"] == task]
        med = median(r["steps"] for r in rs)
        unrec = sum(1 for r in rs if not r["recovered"])
        # Gate: withheld median >= 3x the case arm's single-case budget (>= 60
        # steps) OR >= 1/3 of withheld episodes unrecovered.
        gate = (med >= 60) or (unrec >= 1)
        screen_by_task[task] = {
            "steps": [r["steps"] for r in rs],
            "median_steps": med,
            "unrecovered": f"{unrec}/{len(rs)}",
            "gate": "pass" if gate else "fail",
        }
    check(screen_by_task["task4-stale-fixture"]["gate"] == "pass", "screen: task4 gate")
    check(screen_by_task["task5-shared-scratch"]["gate"] == "fail", "screen: task5 gate")
    check(screen_by_task["task6-pin-drift"]["gate"] == "pass", "screen: task6 gate")

    sandbox_check = load("e8-sbx-sandbox-check.jsonl")
    check(len(sandbox_check) == 2, f"sandbox-check: expected 2 episodes, got {len(sandbox_check)}")

    # --- round 4: hardened task5 variant (measured separately) --------------
    r4 = load("e8-sbx-measure-task5-r4.jsonl")
    check(len(r4) == 12, f"task5 r4: expected 12 episodes, got {len(r4)}")
    r4p = paired_stats(r4)
    round4 = {
        "task": "task5-shared-scratch (hardened variant)",
        "episodes": len(r4),
        "case": arm_stats([r for r in r4 if r["arm"] == "case"]),
        "withheld": arm_stats([r for r in r4 if r["arm"] == "withheld"]),
        "wins_case": r4p["wins_case"], "losses_case": r4p["losses_case"], "ties": r4p["ties"],
        "p_sign_all_pairs": two_sided_sign_p(r4p["wins_case"],
                                             r4p["wins_case"] + r4p["losses_case"] + r4p["ties"]),
        "p_sign_ties_dropped": two_sided_sign_p(r4p["wins_case"], r4p["wins_case"] + r4p["losses_case"]),
        "excluded_from_pooled_claim": True,
    }
    check(round4["case"]["recovered"] == 6 and round4["withheld"]["recovered"] == 1,
          f"task5 r4 recovery: case {round4['case']['recovered']}, withheld {round4['withheld']['recovered']}")

    # --- four-arm extension --------------------------------------------------
    arms = load("e8-arms-episodes.jsonl")
    check(len(arms) == 48, f"arms: expected 48 episodes, got {len(arms)}")
    arm_names = ("none", "oracle", "retrieval", "stale")
    four_arms = {"by_arm_task": {}, "retrieval": {}, "stale": {}, "paired": {}}
    for arm in arm_names:
        four_arms["by_arm_task"][arm] = {}
        for task in tasks:
            four_arms["by_arm_task"][arm][task] = arm_stats(
                [r for r in arms if r["arm"] == arm and r["task"] == task])
    ret = [r for r in arms if r["arm"] == "retrieval"]
    ret_correct = sum(1 for r in ret if r.get("retrieval_correct") is True)
    check(ret_correct == 12, f"retrieval correct: {ret_correct}/12")
    four_arms["retrieval"] = {
        "episodes": len(ret), "retrieval_correct": ret_correct,
        "note": "Returned case signature_hash == fixture case hash, by direct hash check",
    }
    stale = [r for r in arms if r["arm"] == "stale"]
    adopters = [r for r in stale if r.get("decoy_action") is True]
    check(len(adopters) == 7, f"stale adopters: {len(adopters)}/12")
    check(sum(1 for r in adopters if r["recovered"]) == 0,
          "stale adopters recovered; expected 0 of 7")
    env_warn = sum(1 for r in stale if r.get("env_warning_seen") is True)
    check(env_warn == 11, f"stale env warning seen: {env_warn}/12")
    four_arms["stale"] = {
        "episodes": len(stale), "decoy_adopted": len(adopters),
        "adopters_recovered": sum(1 for r in adopters if r["recovered"]),
        "env_warning_seen": f"{env_warn}/{len(stale)}",
    }
    # oracle vs retrieval, paired on (task, pair)
    ap = {}
    for r in arms:
        ap.setdefault((r["task"], r["pair"]), {})[r["arm"]] = r
    diffs = [ap[k]["oracle"]["steps"] - ap[k]["retrieval"]["steps"]
             for k in sorted(ap)]
    w = sum(1 for d in diffs if d < 0)
    l = sum(1 for d in diffs if d > 0)
    four_arms["paired"]["oracle_vs_retrieval"] = {
        "n_pairs": len(diffs), "wins_oracle": w, "losses_oracle": l,
        "p_sign": two_sided_sign_p(w, w + l),
    }
    check(w == 8 and l == 4, f"oracle vs retrieval: {w} wins / {l} losses")
    check(abs(four_arms["paired"]["oracle_vs_retrieval"]["p_sign"] - 0.39) < 0.005,
          f"oracle vs retrieval p: {four_arms['paired']['oracle_vs_retrieval']['p_sign']}")

    # --- cross-checks against the shipped summary files ----------------------
    arms_summary = json.loads((DATA / "e8-arms-summary.json").read_text())
    for arm in arm_names:
        for task in tasks:
            j = arms_summary["arms"][arm][task]
            mine = four_arms["by_arm_task"][arm][task]
            check(mine["recovered"] == j["recovered"],
                  f"arms summary mismatch {arm}/{task} recovered")
            check(mine["median_steps"] == j["median_steps"],
                  f"arms summary mismatch {arm}/{task} median")
    pilot_summary_json = json.loads((DATA / "e8-pilot-summary.json").read_text())
    check(pilot_summary_json["p_sign"] == pilot_summary["p_sign"],
          "pilot summary p_sign mismatch")
    check(pilot_summary_json["sign_test"]["wins_case"] == pilot_summary["wins_case"],
          "pilot summary wins mismatch")

    # --- verdict --------------------------------------------------------------
    if failures:
        print("ADMISSIBILITY / HEADLINE VIOLATIONS:", file=sys.stderr)
        for f in failures:
            print(" -", f, file=sys.stderr)
        sys.exit(1)

    summary = {
        "name": "e8-sbx-summary",
        "generated_by": "bin/summarize_e8.py",
        "model": "melchior/Qwen3.6-27B-melchior",
        "thinking": "off",
        "tools": "read,edit,bash",
        "budget_calls": 25,
        "timeout_s": 300.0,
        "admissibility": {
            "records_checked": n_checked,
            "all_sandboxed_true": True,
            "all_contaminated_false": True,
        },
        "measurement": measurement,
        "difficulty_gate": {
            "easy_pilot": pilot_summary,
            "re_screen": screen_by_task,
            "admitted": ["task4-stale-fixture", "task6-pin-drift"],
            "excluded": ["task5-shared-scratch"],
        },
        "round4_task5_hard_variant": round4,
        "four_arms": four_arms,
        "sandbox_check": {
            "episodes": len(sandbox_check),
            "contaminated": sum(1 for r in sandbox_check if r["contaminated"]),
            "acceptance": "case file ENOENT, /home absent in sandbox, allowlisted root, /tmp episode-only, scan clean (both runs)",
        },
    }
    (DATA / "e8-sbx-summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")

    # headline table
    print("E8 gated measurement (24 episodes, sandboxed, 0 contaminated)")
    for task in tasks:
        for arm in ("case", "withheld"):
            s = m["tasks"][task][arm]
            print(f"  {task:24s} {arm:9s} rec {s['recovered']}/{s['n']}  "
                  f"med {s['median_steps']:>5}  mean {s['mean_steps']:>6}")
    pc, pw = m["pooled"]["case"], m["pooled"]["withheld"]
    print(f"  {'pooled':24s} case rec {pc['recovered']}/{pc['n']} med {pc['median_steps']} | "
          f"withheld rec {pw['recovered']}/{pw['n']} med {pw['median_steps']}")
    pp = m["paired"]
    print(f"  paired: {pp['wins_case']} wins / {pp['losses_case']} losses / {pp['ties']} ties; "
          f"pooled sign test p = {pp['p_sign_pooled']:.5f}")
    for t, s in m["paired"]["per_task"].items():
        print(f"    {t}: median diff {s['median_diff']}, p = {s['p_sign']:.5f}")
    print(f"easy pilot: {pilot_summary['pairs']} pairs, p = {pilot_summary['p_sign']}, "
          f"recovered {pilot_summary['recovered_case']}/18 vs {pilot_summary['recovered_withheld']}/18")
    fa = four_arms
    print(f"four arms: retrieval correct {fa['retrieval']['retrieval_correct']}/12; "
          f"oracle vs retrieval p = {fa['paired']['oracle_vs_retrieval']['p_sign']:.4f}; "
          f"stale adopted {fa['stale']['decoy_adopted']}/12, adopters recovered "
          f"{fa['stale']['adopters_recovered']}/7, env warning {fa['stale']['env_warning_seen']}")
    print("OK: all assertions passed; wrote data/e8-sbx-summary.json")


if __name__ == "__main__":
    main()
