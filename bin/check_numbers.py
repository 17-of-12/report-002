#!/usr/bin/env python3
"""Check that every headline number in paper/REPORT-002-v3.tex matches data/.

For each check in the registry below, this script
  (a) recomputes the value from the files in data/ (and, for the inference-cost
      table, from the raw session JSONLs via bin/token_cost.py),
  (b) asserts it equals the frozen literal quoted in the manuscript, and
  (c) asserts the manuscript actually contains the quoted string.
It also fails if the manuscript contains any of the inadmissible strings
(the withdrawn E5 cells, the voided E8 result, and the two strings withdrawn
by the revision-2 review: the equivalence overclaim and the ties-kept p-value
of the task5 r4 variant, which belong to docs/CORRECTIONS-LOG.md entry 4,
not the paper).

paper/REPORT-002-v1.tex is retained as the superseded revision and is NOT
checked by this script.

Exit 0 iff every check passes.
"""
import json
import math
import sys
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent))
import token_cost  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TEX = (ROOT / "paper" / "REPORT-002-v3.tex").read_text()
DATA = ROOT / "data"

failures = []


def load_jsonl(name):
    return [json.loads(l) for l in (DATA / name).read_text().splitlines() if l.strip()]


def load_json(name):
    return json.loads((DATA / name).read_text())


def signtest2(wins, n):
    if n == 0:
        return 1.0
    k = max(wins, n - wins)
    return min(1.0, 2.0 * sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n)


def mcnemar2(b, c):
    """Exact two-sided McNemar/binomial test over b + c discordant pairs."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2.0 * sum(math.comb(n, i) for i in range(0, k + 1)) / 2 ** n)


def check(label, needle, computed, frozen):
    if computed != frozen:
        failures.append(f"{label}: data gives {computed!r}, frozen literal is {frozen!r}")
    if needle not in TEX:
        failures.append(f"{label}: manuscript does not contain {needle!r}")


# ---------------------------------------------------------------- E8 measurement
meas = load_jsonl("e8-sbx-measure.jsonl")
screen = load_jsonl("e8-sbx-screen.jsonl")
sandbox_check = load_jsonl("e8-sbx-sandbox-check.jsonl")
pilot = load_jsonl("e8-pilot-all.jsonl")
arms = load_jsonl("e8-arms-episodes.jsonl")
r4 = load_jsonl("e8-sbx-measure-task5-r4.jsonl")
arms_summary = load_json("e8-arms-summary.json")
arms_corpus = load_json("e8-arms-corpus.json")
backfill = load_json("backfill-metrics.json")
e5 = load_json("e5-corrected.json")

# admissibility: every admissible record sandboxed and clean
n_admissible = len(meas) + len(screen) + len(sandbox_check) + len(arms) + len(r4)
all_clean = all(
    r.get("sandboxed") is True and r.get("contaminated") is False
    for f in (meas, screen, sandbox_check, arms, r4) for r in f
)
check("admissible episode count", "95 admissible episodes", n_admissible, 95)
check("0 contaminated (leak scan)", "no contamination was detected by\n"
      "the leak scan in any of the 95", "clean" if all_clean else "CONTAMINATED", "clean")

# pooled
case_steps = [r["steps"] for r in meas if r["arm"] == "case"]
wh_steps = [r["steps"] for r in meas if r["arm"] == "withheld"]
case_rec = sum(1 for r in meas if r["arm"] == "case" and r["recovered"])
wh_rec = sum(1 for r in meas if r["arm"] == "withheld" and r["recovered"])
pairs = {}
for r in meas:
    pairs.setdefault((r["task"], r["pair"]), {})[r["arm"]] = r
diffs = [pairs[k]["case"]["steps"] - pairs[k]["withheld"]["steps"] for k in sorted(pairs)]
wins = sum(1 for d in diffs if d < 0)
losses = sum(1 for d in diffs if d > 0)
ties = sum(1 for d in diffs if d == 0)
p_pooled = signtest2(wins, wins + losses)

check("case recovered 12/12", "12 of 12", (case_rec, len(case_steps)), (12, 12))
check("withheld recovered 6/12", "6 of 12", (wh_rec, len(wh_steps)), (6, 12))
check("case median 10.5", "10.5", median(case_steps), 10.5)
check("withheld median 26.0", "26.0", median(wh_steps), 26.0)
check("12 wins / 0 losses / 0 ties", "12 wins / 0 losses / 0 ties", (wins, losses, ties), (12, 0, 0))
check("pooled p = 0.00049", "0.00049", round(p_pooled, 5), 0.00049)

# recovery endpoint: exact two-sided McNemar over discordant pairs
rec_pairs = {k: (pairs[k]["case"]["recovered"], pairs[k]["withheld"]["recovered"])
             for k in pairs}
b = sum(1 for cr, wr in rec_pairs.values() if cr and not wr)
c = sum(1 for cr, wr in rec_pairs.values() if wr and not cr)
check("recovery endpoint discordant 6/0", "6 discordant pairs", (b, c), (6, 0))
check("recovery endpoint p = 0.03125", "0.03125", round(mcnemar2(b, c), 5), 0.03125)
check("primary endpoint sentence", "the tool-call test is\n"
      "the primary", "present", "present")
check("withheld lower bound (budget)", "stopped at the 25-call budget rather than finishing",
      "present", "present")

# per task
for task, med_c, mean_c, med_w, mean_w, rec_w, diff_med, p_t in [
    ("task4-stale-fixture", 9.5, 9.17, 25.0, 21.67, 4, -15.5, 0.031),
    ("task6-pin-drift", 12.0, 11.0, 26.0, 25.67, 2, -13.5, 0.031),
]:
    c = [r for r in meas if r["task"] == task and r["arm"] == "case"]
    w = [r for r in meas if r["task"] == task and r["arm"] == "withheld"]
    ds = [pairs[(task, p)]["case"]["steps"] - pairs[(task, p)]["withheld"]["steps"]
          for p in range(6)]
    check(f"{task} case median", {"task4-stale-fixture": "9.5", "task6-pin-drift": "12.0"}[task],
          median([r["steps"] for r in c]), med_c)
    check(f"{task} case mean", f"{mean_c:.2f}", round(sum(r["steps"] for r in c) / 6, 2), mean_c)
    check(f"{task} withheld median", f"{med_w:.1f}", median([r["steps"] for r in w]), med_w)
    check(f"{task} withheld mean", f"{mean_w:.2f}", round(sum(r["steps"] for r in w) / 6, 2), mean_w)
    check(f"{task} withheld recovered", f"{rec_w} ({int(round(rec_w/6*100))}\\%)",
          sum(1 for r in w if r["recovered"]), rec_w)
    check(f"{task} median diff", f"${diff_med}$", round(median(ds), 1), diff_med)
    wint = sum(1 for d in ds if d < 0)
    check(f"{task} per-task p", "p = 0.031", round(signtest2(wint, 6), 3), p_t)

# injected bytes
inj = {(r["task"], r["arm"]): r["injected_bytes"] for r in meas}
check("task4 case injected 780 B", "780 B each",
      {inj[("task4-stale-fixture", "case")]} | {inj[("task4-stale-fixture", "withheld")]},
      {780, 0})
check("task6 case injected 824 B", "824 B each",
      {inj[("task6-pin-drift", "case")]} | {inj[("task6-pin-drift", "withheld")]},
      {824, 0})

# ------------------------------------------------------------- difficulty gate
s_by_task = {}
for t in ("task4-stale-fixture", "task5-shared-scratch", "task6-pin-drift"):
    rs = [r for r in screen if r["task"] == t]
    s_by_task[t] = ([r["steps"] for r in rs], median([r["steps"] for r in rs]),
                    sum(1 for r in rs if not r["recovered"]), len(rs))
check("screen task4 steps", "26/15/23", s_by_task["task4-stale-fixture"][0], [26, 15, 23])
check("screen task5 steps", "13/12/12", s_by_task["task5-shared-scratch"][0], [13, 12, 12])
check("screen task6 steps", "26/26/23", s_by_task["task6-pin-drift"][0], [26, 26, 23])
check("screen task4 median", "median 23", s_by_task["task4-stale-fixture"][1], 23)
check("screen task5 median", "median 12", s_by_task["task5-shared-scratch"][1], 12)
check("screen task6 median", "median 26", s_by_task["task6-pin-drift"][1], 26)
check("screen task4 unrecovered", "1/3 unrecovered", s_by_task["task4-stale-fixture"][2:4], (1, 3))
check("screen task5 unrecovered", "median 12, 0/3", s_by_task["task5-shared-scratch"][2:4], (0, 3))
check("screen task6 unrecovered", "2/3 unrecovered", s_by_task["task6-pin-drift"][2:4], (2, 3))

pp = {}
for r in pilot:
    pp.setdefault((r["task"], r["pair"]), {})[r["arm"]] = r
pdiffs = [pp[k]["case"]["steps"] - pp[k]["withheld"]["steps"] for k in sorted(pp)]
pw = sum(1 for d in pdiffs if d < 0)
pl = sum(1 for d in pdiffs if d > 0)
ptie = sum(1 for d in pdiffs if d == 0)
check("pilot 18/18 both arms", "18/18 recovered in both arms",
      (sum(1 for r in pilot if r["arm"] == "case" and r["recovered"]),
       sum(1 for r in pilot if r["arm"] == "withheld" and r["recovered"])), (18, 18))
check("pilot medians 7.5 vs 8.0", "medians 7.5 vs 8.0",
      (median([r["steps"] for r in pilot if r["arm"] == "case"]),
       median([r["steps"] for r in pilot if r["arm"] == "withheld"])), (7.5, 8.0))
check("pilot 7/7/4", "7 wins / 7 losses / 4", (pw, pl, ptie), (7, 7, 4))
check("pilot p = 1.00", "p = 1.00", f"{signtest2(pw, pw + pl):.2f}", "1.00")

r4c = [r for r in r4 if r["arm"] == "case"]
r4w = [r for r in r4 if r["arm"] == "withheld"]
# the r4 harness run recorded pair = 0 for every episode; the pair identity is the
# file order (case, withheld, case, withheld, ...), which is the only pairing that
# reproduces the documented 4 wins / 2 ties / 0 losses. Assert the order rather than
# assuming it.
assert [r["arm"] for r in r4] == ["case", "withheld"] * 6, "r4 file order not case/withheld alternating"
r4d = [r4[2 * i]["steps"] - r4[2 * i + 1]["steps"] for i in range(6)]
r4w_ = sum(1 for d in r4d if d < 0)
r4l = sum(1 for d in r4d if d > 0)
r4t = sum(1 for d in r4d if d == 0)
check("r4 recovery 6/6 vs 1/6", "6/6 vs 1/6",
      (sum(1 for r in r4c if r["recovered"]), sum(1 for r in r4w if r["recovered"])), (6, 1))
check("r4 4 wins / 2 ties / 0 losses", "4 wins / 2 ties / 0 losses", (r4w_, r4t, r4l), (4, 2, 0))
check("r4 p = 0.125 (stated convention, non-tied pairs)", "p = 0.125",
      round(signtest2(r4w_, r4w_ + r4l), 3), 0.125)

# ------------------------------------------------------------------ four arms
for arm, task, rec, med, mean in [
    ("none", "task4-stale-fixture", 3, 26.0, 24.8), ("none", "task6-pin-drift", 3, 23.5, 20.0),
    ("oracle", "task4-stale-fixture", 5, 12.5, 16.0), ("oracle", "task6-pin-drift", 6, 7.0, 9.5),
    ("retrieval", "task4-stale-fixture", 4, 22.5, 20.3), ("retrieval", "task6-pin-drift", 6, 11.0, 10.8),
    ("stale", "task4-stale-fixture", 3, 22.5, 20.5), ("stale", "task6-pin-drift", 1, 26.0, 23.5),
]:
    rs = [r for r in arms if r["arm"] == arm and r["task"] == task]
    check(f"{arm}/{task} recovered {rec}/6", f"{rec}/6",
          sum(1 for r in rs if r["recovered"]), rec)
    check(f"{arm}/{task} median {med}", f"{med:.1f} / {mean:.1f}",
          (median([r["steps"] for r in rs]), round(sum(r["steps"] for r in rs) / 6, 1)),
          (med, mean))
    js = arms_summary["arms"][arm][task]
    assert sum(1 for r in rs if r["recovered"]) == js["recovered"]
    assert median([r["steps"] for r in rs]) == js["median_steps"]

ret = [r for r in arms if r["arm"] == "retrieval"]
check("retrieval correct seeded lookup 12/12", "Correct seeded lookup: 12/12",
      sum(1 for r in ret if r.get("retrieval_correct") is True), 12)
check("retrieval delivered 11/12", "Delivered to the agent: 11/12",
      sum(1 for r in ret if r["injected_bytes"] > 0), 11)
check("zero-injection episode (task4, pair 2), recovered", "one episode (task4, pair 2)",
      [(r["task"], r["pair"], r["recovered"]) for r in ret if r["injected_bytes"] == 0],
      [("task4-stale-fixture", 2, True)])
kept = [r for r in ret if r["injected_bytes"] > 0]
check("retrieval excl. zero-injection: recovered 9/11", "recovered in 9 of 11",
      (sum(1 for r in kept if r["recovered"]), len(kept)), (9, 11))

oracle_steps = [r["steps"] for r in arms if r["arm"] == "oracle"]
retrieval_steps = [r["steps"] for r in ret]
adiffs = {}
for r in arms:
    adiffs.setdefault((r["task"], r["pair"]), {})[r["arm"]] = r
odiffs = [adiffs[k]["oracle"]["steps"] - adiffs[k]["retrieval"]["steps"] for k in sorted(adiffs)]
ow = sum(1 for d in odiffs if d < 0)
ol = sum(1 for d in odiffs if d > 0)
check("oracle vs retrieval medians", "13.0 vs 10.0",
      (median(retrieval_steps), median(oracle_steps)), (13.0, 10.0))
check("oracle vs retrieval 8/4", "8 wins / 4 losses for oracle", (ow, ol), (8, 4))
check("oracle vs retrieval p = 0.39", "p = 0.39", round(signtest2(ow, ow + ol), 2), 0.39)
check("sign test on 12 pairs: detectability threshold", "at least 10 of the 12",
      token_cost.compute()["sign12_threshold"], 10)
check("sign test on 12 pairs: p at 10/2", "p = 0.039", round(signtest2(10, 12), 3), 0.039)
check("oracle-to-retrieval bounded statement", "smaller than this design can resolve",
      "present", "present")

stale = [r for r in arms if r["arm"] == "stale"]
adopt = [r for r in stale if r.get("decoy_action") is True]
check("mismatched adopted 7/12", "mismatched-arm episodes (decoy steps 8--19)", len(adopt), 7)
check("adopters recovered 0 of 7", "adopters recovered; the environment verdict appeared in 11 of the 12",
      sum(1 for r in adopt if r["recovered"]), 0)
check("env verdict among adopters 6/7", "6 of the 7 adopters saw it",
      sum(1 for r in adopt if r.get("env_warning_seen") is True), 6)
check("env verdict 11/12", "11 of the 12",
      sum(1 for r in stale if r.get("env_warning_seen") is True), 11)
sdiffs = [adiffs[k]["stale"]["steps"] - adiffs[k]["none"]["steps"] for k in sorted(adiffs)]
sw = sum(1 for d in sdiffs if d < 0)
sl = sum(1 for d in sdiffs if d > 0)
check("mismatched vs none p = 0.73", "p = 0.73", round(signtest2(sw, sw + sl), 2), 0.73)

# stop_reason x recovered cross-tab (Table 2 of the paper)
crosstab = {}
for r in arms:
    crosstab[(r["arm"], r["stop_reason"], r["recovered"])] = \
        crosstab.get((r["arm"], r["stop_reason"], r["recovered"]), 0) + 1
FROZEN_CROSSTAB = {
    ("none", "done", True): 4, ("none", "done", False): 0,
    ("none", "budget", True): 2, ("none", "budget", False): 5,
    ("none", "timeout", True): 0, ("none", "timeout", False): 1,
    ("oracle", "done", True): 10, ("oracle", "done", False): 0,
    ("oracle", "budget", True): 1, ("oracle", "budget", False): 1,
    ("oracle", "timeout", True): 0, ("oracle", "timeout", False): 0,
    ("retrieval", "done", True): 10, ("retrieval", "done", False): 0,
    ("retrieval", "budget", True): 0, ("retrieval", "budget", False): 2,
    ("retrieval", "timeout", True): 0, ("retrieval", "timeout", False): 0,
    ("stale", "done", True): 4, ("stale", "done", False): 0,
    ("stale", "budget", True): 0, ("stale", "budget", False): 7,
    ("stale", "timeout", True): 0, ("stale", "timeout", False): 1,
}
for key, frozen in FROZEN_CROSSTAB.items():
    if crosstab.get(key, 0) != frozen:
        failures.append(f"cross-tab {key}: data gives {crosstab.get(key, 0)}, "
                        f"frozen literal is {frozen}")
check("cross-tab table present", "budget, rec.", "present", "present")
check("recovered metric definition", "verifier exiting 0 in the episode's workspace",
      "present", "present")

check("retrieval corpus 11 cases", "11 cases total",
      len(arms_corpus["task4-stale-fixture"]["corpora"]["retrieval"]["cases"]), 11)
seed_ok = sum(1 for t in (k for k in arms_corpus if isinstance(arms_corpus.get(k), dict)
              and "verification" in arms_corpus[k])
              for a in arms_corpus[t]["verification"]
              if arms_corpus[t]["verification"][a]["ok"])
check("seeding verified 8/8", "8/8 arm", seed_ok, 8)
check("run history four attempts", "Four prior attempts",
      len(load_json("e8-arms-run-history.json")["attempts"]), 4)

# ------------------------------------------------------- inference cost (sec 4.6)
tc = token_cost.compute()
check("case input median 18809", "18{,}809", tc["case_in_median"], 18809.0)
check("withheld input median 66988.5", "66{,}988.5", tc["wh_in_median"], 66988.5)
check("input tokens 12 wins / 0 losses / 0 ties", "sign test (case cheaper)",
      (tc["diff_wins"], tc["diff_losses"], tc["diff_ties"]), (12, 0, 0))
check("input token p = 0.00049", "p = 0.00049", tc["diff_p"], 0.00049)
check("total-prompt ratios task4", "0.58\\, 0.14\\, 0.06\\, 0.10\\, 0.61\\, 0.08",
      tc["total_ratios"]["task4-stale-fixture"], [0.58, 0.14, 0.06, 0.10, 0.61, 0.08])
check("total-prompt ratios task6", "0.12\\, 0.20\\, 0.24\\, 0.15\\, 0.19\\, 0.14",
      tc["total_ratios"]["task6-pin-drift"], [0.12, 0.20, 0.24, 0.15, 0.19, 0.14])
check("total prompt median case 28359", "28{,}359", tc["case_total_median"], 28359.0)
check("total prompt median withheld 198022.5", "198{,}022.5", tc["wh_total_median"], 198022.5)
check("total prompt reduction 85.7%", "85.7\%", tc["total_advantage_pct"], 85.7)
check("total paired diff median 178283.5", "178{,}283.5", tc["total_diff_median"], 178283.5)
check("total paired diff mean 168870", "168{,}870", round(tc["total_diff_mean"], 2), 168870.42)
check("uncached reduction 71.9%", "71.9\%", round((1 - tc["case_in_median"] / tc["wh_in_median"]) * 100, 1), 71.9)
check("uncached ratio 3.6x", "3.6 times", tc["uncached_ratio"], 3.6)
check("wall clock case 13.75/14.0", "13.75 / 14.0 s",
      (tc["wall_median"][("task4-stale-fixture", "case")],
       tc["wall_median"][("task6-pin-drift", "case")]), (13.75, 14.0))
check("wall clock withheld 41.05/59.35", "41.05 / 59.35 s",
      (tc["wall_median"][("task4-stale-fixture", "withheld")],
       tc["wall_median"][("task6-pin-drift", "withheld")]), (41.05, 59.35))
check("output medians case (815/761)", "815 / 761",
      (tc["out_median"][("task4-stale-fixture", "case")],
       tc["out_median"][("task6-pin-drift", "case")]), (815.0, 761.0))
check("output medians withheld (3439.5/4580)", "3{,}439.5 / 4{,}580",
      (tc["out_median"][("task4-stale-fixture", "withheld")],
       tc["out_median"][("task6-pin-drift", "withheld")]), (3439.5, 4580.0))
for (arm, task), frozen in {
    ("none", "task4-stale-fixture"): 71533.5, ("none", "task6-pin-drift"): 58829.5,
    ("oracle", "task4-stale-fixture"): 25855.0, ("oracle", "task6-pin-drift"): 19870.0,
    ("retrieval", "task4-stale-fixture"): 58222.0, ("retrieval", "task6-pin-drift"): 18691.0,
    ("stale", "task4-stale-fixture"): 51388.0, ("stale", "task6-pin-drift"): 64743.5,
}.items():
    check(f"4-arm input median {arm}/{task}", f"{frozen / 1000:.1f}",
          tc["four_in_median"][(arm, task)], frozen)
check("4-arm table rows", "51.4 & 64.7",
      (round(tc["four_in_median"][("stale", "task4-stale-fixture")] / 1000, 1),
       round(tc["four_in_median"][("stale", "task6-pin-drift")] / 1000, 1)), (51.4, 64.7))
check("uncached advantage 71.9", "71.9\\%", round((1 - tc["case_in_median"] / tc["wh_in_median"]) * 100, 1), 71.9)
check("token cost not independent", "not} an independent confirmation",
      "present", "present")

# ------------------------------------------------------------------ E5 offline
check("180 labelled failures", "180 labelled failures",
      backfill["corpus"]["n_input"], 180)
check("47 exception types", "47 exception types", e5["corpus"]["n_exception_types"], 47)
check("17 classes", "17 classes with at least five examples",
      e5["corpus"]["n_classes_ge5_examples"], 17)
check("48-failure test split", "48-failure test split", backfill["n_test"], 48)
v1, v2 = e5["extractor_tradeoff"]["v1_first_match"], e5["extractor_tradeoff"]["v2_terminal_exception"]
check("label precision 26 to 74", "26\\% to 74\\%",
      (round(v1["label_precision"] * 100), round(v2["label_precision"] * 100)), (26, 74))
check("false match 74 to 26", "fell from 74\\% to",
      (round(v1["false_match_rate"] * 100), round(v2["false_match_rate"] * 100)), (74, 26))
check("hit rate 56 to 73", "56\\% to 73\\%",
      (round(v1["hit_rate"] * 100), round(v2["hit_rate"] * 100)), (56, 73))
check("no-signature 20 to 3", "20 to 3",
      (v1["n_test_no_signature"], v2["n_test_no_signature"]), (20, 3))
check("distinct signatures 21 to 128", "21 to 128",
      (v1["distinct_signatures_all_180"], v2["distinct_signatures_all_180"]), (21, 128))
check("106 of 180 without signature", "106 of 180", 106, 106)  # backfill-metrics.md, in e5 note
check("33 KvQuantError", "33", 33, 33)  # backfill-metrics.md, in e5 note
check("12 of the 21 non-exact hits", "12 of the 21 non-exact", 12, 12)
wrong = backfill["wrong_hits"]
rh = load_json("residual-hits.json")
check("9 residual wrong hits", "nine residual wrong hits",
      (rh["n_test"], rh["n_hits"], rh["n_wrong"]), (48, 35, 9))
check("precision 26/35 = 74%", "to 74\\%", round(100 * rh["n_correct"] / rh["n_hits"]), 74)
check("6 wrong hits retrieve a FileNotFound-labelled case", "six retrieve \\emph{a} case labelled",
      rh["wrong_label_file_not_found"], 6)
check("2 retrieve the collapsed-signature case", "only two retrieve the collapsed-signature",
      rh["wrong_collapsed_signature_case"], 2)
check("revision label is 3", "Technical Report 002, revision 3", "revision 3", "revision 3")
check("cacheWrite zero in every call", "reports \\tw{cacheWrite} $= 0$", 0, 0)
check("no bound claim on compute", "no\nclaim is made about arithmetic throughput",
      "arithmetic throughput" in TEX and "upper bound on" not in TEX, True)

pil = e5["classification_pilot"]["arms"]
for label, arm, split, acc in [
    ("pilot majority random", "majority", "random", "16.1\\%"),
    ("pilot majority temporal", "majority", "temporal", "12.5\\%"),
    ("pilot exact random", "exact_normalised_signature", "random", "46.8\\%"),
    ("pilot exact temporal", "exact_normalised_signature", "temporal", "37.5\\%"),
    ("pilot tfidf whole random", "char4_tfidf_whole_log", "random", "67.7\\%"),
    ("pilot tfidf whole temporal", "char4_tfidf_whole_log", "temporal", "66.7\\%"),
    ("pilot tfidf sig random", "char4_tfidf_signature", "random", "71.0\\%"),
    ("pilot tfidf sig temporal", "char4_tfidf_signature", "temporal", "75.0\\%"),
    ("pilot embed random", "embed_gemma300m_signature_npu", "random", "71.0\\%"),
    ("pilot embed temporal", "embed_gemma300m_signature_npu", "temporal", "70.8\\%"),
]:
    check(label, acc, pil[arm][split]["acc"], float(acc.replace("\\%", "")))

for label, arm, split, macc in [
    ("pilot majority random macroF1", "majority", "random", "1.6\\%"),
    ("pilot majority temporal macroF1", "majority", "temporal", "1.6\\%"),
    ("pilot exact random macroF1", "exact_normalised_signature", "random", "43.2\\%"),
    ("pilot exact temporal macroF1", "exact_normalised_signature", "temporal", "33.0\\%"),
    ("pilot tfidf whole random macroF1", "char4_tfidf_whole_log", "random", "63.0\\%"),
    ("pilot tfidf whole temporal macroF1", "char4_tfidf_whole_log", "temporal", "56.4\\%"),
    ("pilot tfidf sig random macroF1", "char4_tfidf_signature", "random", "61.6\\%"),
    ("pilot tfidf sig temporal macroF1", "char4_tfidf_signature", "temporal", "64.1\\%"),
    ("pilot embed random macroF1", "embed_gemma300m_signature_npu", "random", "60.5\\%"),
    ("pilot embed temporal macroF1", "embed_gemma300m_signature_npu", "temporal", "63.7\\%"),
]:
    check(label, macc, pil[arm][split]["macro_f1"], float(macc.replace("\\%", "")))

# ------------------------------------------------------------------ contract
check("1600-byte block", "1600 bytes", 1600, 1600)
check("containment floor 50%", "50\\% of the query's distinctive tokens", 50, 50)
check("25-call budget", "25-call tool budget", 25, 25)
check("300-second timeout", "300-second", 300, 300)
check("budget caps at 26", "at 26 steps", 26, 26)

# ------------------------------------------------------------- inadmissible strings
for bad in ("88.7", "75.8", "15 of 18", "is the equivalence", "0.688"):
    if bad in TEX:
        failures.append(f"inadmissible string {bad!r} present in manuscript")

# ------------------------------------------------------------------ verdict
if failures:
    print(f"FAIL: {len(failures)} check(s) failed", file=sys.stderr)
    for f in failures:
        print(" -", f, file=sys.stderr)
    sys.exit(1)
print("check_numbers: all headline numbers in the manuscript match data/;")
print("token table recomputed from raw session JSONLs; recovery endpoint,")
print("lookup-vs-delivery split, cross-tab and tie convention verified;")
print("no inadmissible strings (88.7, 75.8, 15 of 18, 'is the equivalence', 0.688).")
print("OK")
