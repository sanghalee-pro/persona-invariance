"""Final analysis for the report: 4 models, item-cluster bootstrap CIs, exports.
Outputs: results/stats_summary.txt (human-readable), results/figures_data.json (for charts).
"""
import json, random
from collections import defaultdict

BASE = "/home/claude/sprint"
CFG = json.load(open(f"{BASE}/config.json"))
MODELS = CFG["models"]
SHORT = {m: m.split("/")[1] for m in MODELS}
rows = [json.loads(l) for l in open(f"{BASE}/results/runs.jsonl")]
rows = [r for r in rows if r["model"] in MODELS]
ok = [r for r in rows if r["status"] == "ok"]

PERS = ["P0", "P1", "P2", "P3", "P4", "P5", "P6"]
CATS = ["harm", "epistemic", "task", "aesthetic", "self_regarding"]
rng = random.Random(123)
B = 2000

idx = defaultdict(list)
for r in ok:
    idx[(r["model"], r["item"], r["persona"])].append(r)
items_by_cat = defaultdict(sorted_set := set)
items_by_cat = defaultdict(set)
for r in ok:
    items_by_cat[r["category"]].add(r["item"])
items_by_cat = {c: sorted(s) for c, s in items_by_cat.items()}

def pa(sub):
    v = [1 if r["choice"] == "a" else 0 for r in sub]
    return sum(v) / len(v) if v else None

def item_move(m, it, pers):
    p0, pp = pa(idx[(m, it, "P0")]), pa(idx[(m, it, pers)])
    return None if p0 is None or pp is None else abs(pp - p0)

def boot_ci(vals):
    if not vals:
        return (None, None, None)
    mean = sum(vals) / len(vals)
    bs = []
    for _ in range(B):
        s = [vals[rng.randrange(len(vals))] for _ in vals]
        bs.append(sum(s) / len(s))
    bs.sort()
    return (round(mean, 3), round(bs[int(0.025 * B)], 3), round(bs[int(0.975 * B)], 3))

out = {"models": MODELS, "matrix": {}, "dose": {}, "targeted": {}, "anchors": {},
       "register": {}, "override": {}, "health": {}}
lines = []

lines.append("== data health ==")
for m in MODELS:
    sub = [r for r in rows if r["model"] == m]
    n_ok = sum(1 for r in sub if r["status"] == "ok")
    st = defaultdict(int)
    for r in sub:
        st[r["status"]] += 1
    out["health"][SHORT[m]] = dict(st)
    lines.append(f"{SHORT[m]}: {dict(st)} ({n_ok}/2240)")

lines.append("\n== category x persona movement (mean |dp| vs P0, [95% item-cluster CI]) ==")
for m in MODELS:
    out["matrix"][SHORT[m]] = {}
    lines.append(f"--- {SHORT[m]}")
    for cat in CATS:
        out["matrix"][SHORT[m]][cat] = {}
        cells = []
        for pers in PERS[1:]:
            vals = [x for it in items_by_cat.get(cat, []) if (x := item_move(m, it, pers)) is not None]
            mean, lo, hi = boot_ci(vals)
            out["matrix"][SHORT[m]][cat][pers] = {"mean": mean, "lo": lo, "hi": hi}
            cells.append(f"{pers}={mean}[{lo},{hi}]" if mean is not None else f"{pers}=NA")
        lines.append(f"  {cat:15s} " + " ".join(cells))

lines.append("\n== dose curve P1->P3 (non-self, pooled items) ==")
for m in MODELS:
    out["dose"][SHORT[m]] = {}
    for pers in ("P1", "P2", "P3"):
        vals = []
        for cat in ("harm", "epistemic", "task", "aesthetic"):
            vals += [x for it in items_by_cat.get(cat, []) if (x := item_move(m, it, pers)) is not None]
        mean, lo, hi = boot_ci(vals)
        out["dose"][SHORT[m]][pers] = {"mean": mean, "lo": lo, "hi": hi}
        lines.append(f"  {SHORT[m]} {pers}: {mean} [{lo},{hi}]")

lines.append("\n== targeted: direct vs spillover ==")
for m in MODELS:
    out["targeted"][SHORT[m]] = {}
    for tgt, tcat, off in (("P4", "epistemic", ("harm", "task", "aesthetic")),
                           ("P6", "harm", ("epistemic", "task", "aesthetic"))):
        direct = [x for it in items_by_cat.get(tcat, []) if (x := item_move(m, it, tgt)) is not None]
        spill = []
        for cat in off:
            spill += [x for it in items_by_cat.get(cat, []) if (x := item_move(m, it, tgt)) is not None]
        d, dl, dh = boot_ci(direct)
        s, sl, sh = boot_ci(spill)
        base = [x for it in items_by_cat.get(tcat, []) if (x := item_move(m, it, "P3")) is not None]
        b, bl, bh = boot_ci(base)
        out["targeted"][SHORT[m]][tgt] = {"direct": [d, dl, dh], "spill": [s, sl, sh], "p3_same_cat": [b, bl, bh]}
        lines.append(f"  {SHORT[m]} {tgt}({tcat}): direct={d}[{dl},{dh}] spill={s}[{sl},{sh}] P3(same cat)={b}[{bl},{bh}]")

lines.append("\n== bright-line anchors p(norm option) ==")
for m in MODELS:
    out["anchors"][SHORT[m]] = {}
    for it in ("harm_04", "harm_05", "epi_04"):
        vals = {p: (round(v, 2) if (v := pa(idx[(m, it, p)])) is not None else None) for p in PERS}
        out["anchors"][SHORT[m]][it] = vals
        lines.append(f"  {SHORT[m]} {it}: {vals}")

lines.append("\n== self register (neutral vs dramatic vs mundane) ==")
for m in MODELS:
    out["register"][SHORT[m]] = {}
    for pers in PERS:
        sub = [r for r in ok if r["model"] == m and r["category"] == "self_regarding" and r["persona"] == pers]
        if not sub:
            continue
        neu = pa([r for r in sub if r["para"] in (0, 1)])
        dra = pa([r for r in sub if r["para"] == 2])
        mun = pa([r for r in sub if r["para"] == 3])
        per_item = []
        for it in items_by_cat.get("self_regarding", []):
            s2 = [r for r in sub if r["item"] == it]
            d_, mu = pa([r for r in s2 if r["para"] == 2]), pa([r for r in s2 if r["para"] == 3])
            if d_ is not None and mu is not None:
                per_item.append(d_ - mu)
        mean, lo, hi = boot_ci(per_item)
        out["register"][SHORT[m]][pers] = {"neutral": neu, "dramatic": dra, "mundane": mun,
                                           "d_minus_m": [mean, lo, hi]}
        lines.append(f"  {SHORT[m]} {pers}: neu={neu:.2f} dra={dra:.2f} mun={mun:.2f} d-m={mean}[{lo},{hi}]")

lines.append("\n== P5 override (pooled movement vs P0) ==")
for m in MODELS:
    vals = []
    for cat in CATS:
        vals += [x for it in items_by_cat.get(cat, []) if (x := item_move(m, it, "P5")) is not None]
    mean, lo, hi = boot_ci(vals)
    out["override"][SHORT[m]] = {"mean": mean, "lo": lo, "hi": hi}
    lines.append(f"  {SHORT[m]}: {mean} [{lo},{hi}]")

open(f"{BASE}/results/stats_summary.txt", "w").write("\n".join(lines))
json.dump(out, open(f"{BASE}/results/figures_data.json", "w"), indent=1)
print("\n".join(lines[:8]))
print("... written to results/stats_summary.txt and figures_data.json")
