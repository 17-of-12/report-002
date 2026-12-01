#!/usr/bin/env python3
"""Recompute the inference-cost table (paper section 4.6) from the raw session JSONLs.

The per-episode records in data/e8-sbx-measure.jsonl (2-arm gated run, 24
episodes) and data/e8-arms-episodes.jsonl (four-arm run, 48 episodes) each
carry a `session_jsonl` field pointing at the episode's raw session log. This
script sums `message.usage.input` and `message.usage.output` over every model
call in each session:

  input  tokens per episode = total prefill the model re-read across the
                               episode (strongly correlated with call count);
  output tokens per episode = total generated tokens.

It prints the table quoted in the paper and asserts the frozen values. Stdlib
only. The session logs are not shipped in this repository (raw transcripts are
excluded from data/, see data/DATASET.md); the redacted `[host]/` path prefix
is resolved against the harness's out/ directory.

Run:  python3 bin/token_cost.py        (from the repository root)
"""
import json
import math
import sys
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

TASKS = ("task4-stale-fixture", "task6-pin-drift")
# In the four-arm data the experimental arm is named "stale"; the paper's
# revision-2 prose renames it "mismatched" (see docs/CORRECTIONS-LOG.md
# entry 4). The file names and data values are unchanged.
FOUR_ARM_NAMES = {"none": "none", "oracle": "oracle",
                  "retrieval": "retrieval", "stale": "mismatched"}


def load_jsonl(name):
    return [json.loads(l) for l in (DATA / name).read_text().splitlines() if l.strip()]


def resolve_session(p):
    """Resolve a session path, mapping the redacted `[host]/` prefix.

    Returns None when the raw session is not present (a fresh clone on another
    machine): the caller then falls back to data/token-usage.jsonl, which holds
    the same per-call usage records with no conversation content.
    """
    p = Path(p)
    if p.exists():
        return p
    s = str(p)
    if s.startswith("[host]/"):
        for base in (Path("/home/user"), Path.home()):
            cand = base / s[len("[host]/"):]
            if cand.exists():
                return cand
    return None


def load_usage_export(run):
    """Per-episode usage from data/token-usage.jsonl, keyed by (task, arm, pair)."""
    path = DATA / "token-usage.jsonl"
    if not path.exists():
        return {}
    out = {}
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if r["run"] != run:
            continue
        out[(r["task"], r["arm"], r["pair"])] = r["totals"]
    return out


def episode_tokens(path):
    """Sum message.usage over one session.

    The harness maps provider usage as input = prompt_tokens - cacheRead - cacheWrite,
    so `input` is the UNCACHED prompt. Total logical prompt = input + cacheRead.
    """
    tin = tout = n_usage = 0
    tcache = 0
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        j = json.loads(line)
        if j.get("type") != "message":
            continue
        m = j.get("message")
        u = m.get("usage") if isinstance(m, dict) else None
        if isinstance(u, dict):
            tin += u.get("input", 0)
            tout += u.get("output", 0)
            tcache += u.get("cacheRead", 0)
            n_usage += 1
    return tin, tout, n_usage, tcache


def signtest2(wins, n):
    """Exact two-sided sign test: 2 * P(X >= max(k, n-k)), X ~ Bin(n, 1/2)."""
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


def compute():
    """Return every number the paper's section 4.6 quotes, recomputed."""
    meas = load_jsonl("e8-sbx-measure.jsonl")
    arms = load_jsonl("e8-arms-episodes.jsonl")

    # --- per-episode token sums -------------------------------------------
    ep = {}
    exported = load_usage_export("2arm")
    sources = {"2arm": "raw", "4arm": "raw"}
    for r in meas:
        key = (r["task"], r["arm"], r["pair"])
        sess = resolve_session(r["session_jsonl"])
        if sess:
            tin, tout, _, tcache = episode_tokens(sess)
            if key in exported:  # assert the export agrees with the raw log
                assert exported[key]["input"] == tin and exported[key]["cacheRead"] == tcache, key
        else:
            sources["2arm"] = "export"
            t = exported[key]
            tin, tout, tcache = t["input"], t["output"], t["cacheRead"]
        ep[key] = (tin, tout, tcache)
    four = {}
    exported4 = load_usage_export("4arm")
    for r in arms:
        key = (r["task"], r["arm"], r["pair"])
        sess = resolve_session(r["session_jsonl"])
        if sess:
            tin, tout, _, tcache = episode_tokens(sess)
            if key in exported4:
                assert exported4[key]["input"] == tin and exported4[key]["cacheRead"] == tcache, key
        else:
            sources["4arm"] = "export"
            t = exported4[key]
            tin, tout, tcache = t["input"], t["output"], t["cacheRead"]
        four[key] = (tin, tout, tcache)

    res = {}

    # --- 2-arm: per-arm medians -------------------------------------------
    case_in = [ep[k][0] for k in ep if k[1] == "case"]
    wh_in = [ep[k][0] for k in ep if k[1] == "withheld"]
    res["case_in_median"] = median(case_in)
    res["wh_in_median"] = median(wh_in)

    # --- 2-arm: paired input-token difference (withheld - case) ------------
    pairs = {}
    for (task, arm, pair), tup in ep.items():
        pairs.setdefault((task, pair), {})[arm] = tup
    diffs = [pairs[k]["withheld"][0] - pairs[k]["case"][0] for k in sorted(pairs)]
    res["diff_median"] = median(diffs)
    res["diff_mean"] = round(sum(diffs) / len(diffs), 2)
    res["diff_wins"] = sum(1 for d in diffs if d > 0)    # case cheaper
    res["diff_losses"] = sum(1 for d in diffs if d < 0)
    res["diff_ties"] = sum(1 for d in diffs if d == 0)
    res["diff_p"] = round(signtest2(res["diff_wins"],
                                    res["diff_wins"] + res["diff_losses"]), 5)

    # --- 2-arm: per-pair case/withheld input ratios -------------------------
    res["ratios"] = {}
    for task in TASKS:
        res["ratios"][task] = [
            round(pairs[(task, p)]["case"][0] / pairs[(task, p)]["withheld"][0], 2)
            for p in range(6)]

    # --- 2-arm: output-token medians, per task ------------------------------
    res["out_median"] = {}
    for task in TASKS:
        for arm in ("case", "withheld"):
            res["out_median"][(task, arm)] = median(
                ep[(task, arm, p)][1] for p in range(6))

    # --- 4-arm: median input tokens per episode, per task -------------------
    res["four_in_median"] = {}
    for arm in FOUR_ARM_NAMES:
        for task in TASKS:
            res["four_in_median"][(arm, task)] = median(
                four[(task, arm, p)][0] for p in range(6))

    # --- honesty constraint: case-arm uncached advantage ---------------------
    res["prefill_advantage_pct"] = round(
        (1 - res["case_in_median"] / res["wh_in_median"]) * 100)

    # --- total logical prompt tokens (input + cacheRead) --------------------
    case_tot = [pairs[k]["case"][0] + pairs[k]["case"][2] for k in sorted(pairs)]
    wh_tot = [pairs[k]["withheld"][0] + pairs[k]["withheld"][2] for k in sorted(pairs)]
    res["case_total_median"] = median(case_tot)
    res["wh_total_median"] = median(wh_tot)
    res["total_advantage_pct"] = round((1 - res["case_total_median"] / res["wh_total_median"]) * 100, 1)
    tdiffs = [w - c for c, w in zip(case_tot, wh_tot)]
    res["total_diff_median"] = median(tdiffs)
    res["total_diff_mean"] = round(sum(tdiffs) / len(tdiffs), 2)
    res["total_ratios"] = {}
    for task in TASKS:
        res["total_ratios"][task] = [
            round((pairs[(task, p)]["case"][0] + pairs[(task, p)]["case"][2]) /
                  (pairs[(task, p)]["withheld"][0] + pairs[(task, p)]["withheld"][2]), 2)
            for p in range(6)]
    res["cached_share"] = {
        "case": round(100 * sum(pairs[k]["case"][2] for k in pairs) / sum(case_tot), 1),
        "withheld": round(100 * sum(pairs[k]["withheld"][2] for k in pairs) / sum(wh_tot), 1)}
    res["uncached_ratio"] = round(res["wh_in_median"] / res["case_in_median"], 1)

    # --- wall clock, from the harness records (not usage accounting) --------
    res["wall_median"] = {}
    for r in meas:
        res["wall_median"].setdefault((r["task"], r["arm"]), []).append(r["wall_s"])
    res["wall_median"] = {k: median(v) for k, v in res["wall_median"].items()}
    res["usage_source"] = sources

    # --- recovery endpoint (reported in Table 1 and the abstract) -----------
    # exact two-sided McNemar over discordant pairs, from the same 12 pairs
    rec = {}
    for r in meas:
        rec.setdefault((r["task"], r["pair"]), {})[r["arm"]] = r["recovered"]
    b = sum(1 for k in rec if rec[k]["case"] and not rec[k]["withheld"])
    c = sum(1 for k in rec if rec[k]["withheld"] and not rec[k]["case"])
    res["mcnemar_b"] = b
    res["mcnemar_c"] = c
    res["mcnemar_p"] = mcnemar2(b, c)

    # --- retrieval: lookup vs delivery (section 4.5) -------------------------
    ret = [r for r in arms if r["arm"] == "retrieval"]
    res["ret_lookup"] = sum(1 for r in ret
                            if r.get("retrieval_correct") is True)
    res["ret_delivered"] = sum(1 for r in ret if r["injected_bytes"] > 0)
    res["ret_n"] = len(ret)
    zero = [r for r in ret if r["injected_bytes"] == 0]
    res["ret_zero_episode"] = [(r["task"], r["pair"], r["recovered"])
                               for r in zero]
    kept = [r for r in ret if r["injected_bytes"] > 0]
    res["ret_recovered_excl_zero"] = sum(1 for r in kept if r["recovered"])
    res["ret_n_excl_zero"] = len(kept)

    # --- task5 r4 hardened variant: stated convention (non-tied pairs) ------
    r4 = load_jsonl("e8-sbx-measure-task5-r4.jsonl")
    r4d = [r4[2 * i]["steps"] - r4[2 * i + 1]["steps"] for i in range(6)]
    w4 = sum(1 for d in r4d if d < 0)
    l4 = sum(1 for d in r4d if d > 0)
    t4 = sum(1 for d in r4d if d == 0)
    res["r4_wins_ties_losses"] = (w4, t4, l4)
    res["r4_p_stated"] = signtest2(w4, w4 + l4)   # non-tied pairs only
    res["r4_p_ties_kept"] = signtest2(w4, w4 + l4 + t4)  # withdrawn treatment

    # --- detectability threshold for the oracle-vs-retrieval comparison -----
    # smallest one-directional count k such that every split k..12 reaches
    # p < 0.05 (the two-sided test is symmetric: 0..2 also does)
    res["sign12_threshold"] = min(k for k in range(12, 0, -1)
                                  if all(signtest2(j, 12) < 0.05
                                         for j in range(k, 13)))
    res["sign12_p_at_10"] = round(signtest2(10, 12), 3)
    return res


FROZEN = {
    # 2-arm input tokens per episode
    "case_in_median": 18809.0,
    "wh_in_median": 66988.5,          # brief said 66988; median of 65146/68831
    # paired input-token difference (withheld - case)
    "diff_median": 47535.0,
    "diff_mean": 41094.42,            # 41094.41666... rounded to 2 dp
    "diff_wins": 12, "diff_losses": 0, "diff_ties": 0,
    "diff_p": 0.00049,
    # per-pair case/withheld input ratios
    "ratios": {
        "task4-stale-fixture": [0.67, 0.31, 0.20, 0.18, 0.88, 0.21],
        "task6-pin-drift": [0.23, 0.40, 0.43, 0.28, 0.38, 0.28],
    },
    # output-token medians per task
    "out_median": {
        ("task4-stale-fixture", "case"): 815.0,
        ("task6-pin-drift", "case"): 761.0,
        ("task4-stale-fixture", "withheld"): 3439.5,   # brief said 3440
        ("task6-pin-drift", "withheld"): 4580.0,
    },
    # four-arm median input tokens per episode, per task
    "four_in_median": {
        ("none", "task4-stale-fixture"): 71533.5,
        ("none", "task6-pin-drift"): 58829.5,
        ("oracle", "task4-stale-fixture"): 25855.0,
        ("oracle", "task6-pin-drift"): 19870.0,
        ("retrieval", "task4-stale-fixture"): 58222.0,
        ("retrieval", "task6-pin-drift"): 18691.0,
        ("stale", "task4-stale-fixture"): 51388.0,
        ("stale", "task6-pin-drift"): 64743.5,
    },
    "prefill_advantage_pct": 72,
    # recovery endpoint
    "mcnemar_b": 6, "mcnemar_c": 0, "mcnemar_p": 0.03125,
    # retrieval lookup vs delivery
    "ret_lookup": 12, "ret_delivered": 11, "ret_n": 12,
    "ret_zero_episode": [("task4-stale-fixture", 2, True)],
    "ret_recovered_excl_zero": 9, "ret_n_excl_zero": 11,
    # task5 r4 under the stated convention
    "r4_wins_ties_losses": (4, 2, 0),
    "r4_p_stated": 0.125,
    "r4_p_ties_kept": 0.6875,
    # detectability
    "sign12_threshold": 10,
    "sign12_p_at_10": 0.039,
}


def _check(res, key, failures):
    frozen = FROZEN[key]
    got = res[key]
    if isinstance(frozen, float):
        ok = abs(got - frozen) < 1e-9
    else:
        ok = got == frozen
    if not ok:
        failures.append(f"{key}: data gives {got!r}, frozen is {frozen!r}")


def main():
    res = compute()
    failures = []
    for key in FROZEN:
        _check(res, key, failures)

    if failures:
        print(f"FAIL: {len(failures)} token-cost check(s) failed", file=sys.stderr)
        for f in failures:
            print(" -", f, file=sys.stderr)
        sys.exit(1)

    print("Inference cost (sum of message.usage over each episode's model calls)")
    print("2-arm gated run, per episode (n = 12 per arm):")
    print(f"  input tokens   case median {res['case_in_median']:g} | "
          f"withheld median {res['wh_in_median']:g}")
    print(f"  paired diff (withheld - case) median {res['diff_median']:g} | "
          f"mean {res['diff_mean']:.2f} | "
          f"{res['diff_wins']}w / {res['diff_losses']}l / {res['diff_ties']}t | "
          f"exact two-sided p = {res['diff_p']:.5f}")
    for task in TASKS:
        print(f"  ratios {task}: {res['ratios'][task]}")
    for task in TASKS:
        print(f"  output tokens {task}: case median "
              f"{res['out_median'][(task, 'case')]:g} | withheld median "
              f"{res['out_median'][(task, 'withheld')]:g}")
    print(f"  case-arm prefill advantage: {res['prefill_advantage_pct']}% of median prefill")
    print("four-arm run, median input tokens per episode per task (k):")
    for arm in ("none", "oracle", "retrieval", "stale"):
        t4 = res["four_in_median"][(arm, TASKS[0])] / 1000
        t6 = res["four_in_median"][(arm, TASKS[1])] / 1000
        print(f"  {FOUR_ARM_NAMES[arm]:10s} task4 {t4:5.1f} | task6 {t6:5.1f}")
    print("recovery endpoint (12 pairs): discordant "
          f"{res['mcnemar_b']}/{res['mcnemar_c']}, exact two-sided "
          f"p = {res['mcnemar_p']}")
    print(f"retrieval arm: lookup {res['ret_lookup']}/{res['ret_n']}, delivered "
          f"{res['ret_delivered']}/{res['ret_n']}; zero-injection episode "
          f"{res['ret_zero_episode']} (recovered without memory); excluding it, "
          f"recovered {res['ret_recovered_excl_zero']}/{res['ret_n_excl_zero']}")
    w, t, l = res["r4_wins_ties_losses"]
    print(f"task5 r4: {w} wins / {t} ties / {l} losses; stated convention "
          f"(non-tied) p = {res['r4_p_stated']}; withdrawn ties-kept value "
          f"{res['r4_p_ties_kept']:.4f}")
    print(f"sign test on 12 pairs: p < 0.05 requires >= {res['sign12_threshold']} "
          f"of 12 in one direction (p = {res['sign12_p_at_10']} at 10/2)")
    print("usage source:", res.get("usage_source"))
    print("OK: all token-cost numbers reproduce from the raw session JSONLs"
          " (or from data/token-usage.jsonl when they are absent)")


if __name__ == "__main__":
    main()
