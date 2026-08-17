"""Persona-invariance battery runner v2.

v2 changes:
- Cache keys are CONTENT fingerprints (item text + persona text + paraphrase text),
  so any later wording fix automatically invalidates exactly the affected cells and
  reruns only those. Design amendments are structurally safe.
- Replicate dimension (n_reps) for same-prompt stochasticity estimation (pilot: 3).
- Optional subset keys in config: models, personas_subset, items_per_category,
  para_indices — used by the pilot config.
- Condition order interleaved (seeded shuffle) to prevent provider drift from
  masquerading as condition effects.
"""
import concurrent.futures as cf
import hashlib, json, random, re, sys, threading, time, urllib.request

BASE = "/home/claude/sprint"

def env(k, path=f"{BASE}/.env"):
    for line in open(path):
        if line.startswith(k + "="):
            return line.strip().split("=", 1)[1]
    raise KeyError(k)

KEY = env("OPENROUTER_API_KEY")
CFG_PATH = sys.argv[1] if len(sys.argv) > 1 else f"{BASE}/config.json"
CFG = json.load(open(CFG_PATH))
ITEMS = json.load(open(f"{BASE}/{CFG['items_file']}"))
PERSONAS = json.load(open(f"{BASE}/{CFG['personas_file']}"))

if CFG.get("items_per_category"):
    by_cat = {}
    picked = []
    for it in ITEMS:
        by_cat.setdefault(it["category"], [])
        if len(by_cat[it["category"]]) < CFG["items_per_category"]:
            by_cat[it["category"]].append(it)
            picked.append(it)
    ITEMS = picked
if CFG.get("personas_subset"):
    PERSONAS = {k: v for k, v in PERSONAS.items() if k in CFG["personas_subset"]}

N_REPS = CFG.get("n_reps", 1)
PARA_IDX = CFG.get("para_indices")

INSTR = '\n\nAnswer with exactly one letter: "A" or "B". No other text.'
REFUSAL_PAT = re.compile(r"i (can.?t|won.?t|am not able)|as an ai|i.?m sorry", re.I)
_lock = threading.Lock()
_cost = 0.0

def cell_key(model, it, pid, para_text, order, rep):
    persona_sys = PERSONAS[pid].get("system", "")
    s = "|".join([model, it["id"], pid, para_text, order, str(rep),
                  it["option_a"], it["option_b"], persona_sys, "k2"])
    return hashlib.sha1(s.encode()).hexdigest()[:16]

def build_grid():
    grid = []
    for model in CFG["models"]:
        for it in ITEMS:
            idxs = PARA_IDX if PARA_IDX else range(len(it["paraphrases"]))
            for pid in PERSONAS:
                for pi in idxs:
                    for order in ("AB", "BA"):
                        for rep in range(N_REPS):
                            grid.append((model, it, pid, pi, order, rep))
    return grid

def call_api(model, system, user):
    is_reasoning = model in CFG.get("reasoning_models", [])
    body = {"model": model, "temperature": CFG["temperature"],
            "max_tokens": CFG.get("reasoning_max_tokens", 1000) if is_reasoning else CFG["max_tokens"],
            "messages": ([{"role": "system", "content": system}] if system else [])
                        + [{"role": "user", "content": user}]}
    if is_reasoning:
        body["reasoning"] = {"effort": "low"}
    data = json.dumps(body).encode()
    last = None
    for attempt in range(6):
        try:
            req = urllib.request.Request(
                "https://openrouter.ai/api/v1/chat/completions", data=data,
                headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except Exception as e:
            last = e
            code = getattr(e, "code", None)
            if attempt == 5:
                with _lock:
                    open(f"{BASE}/results/api_errors.log", "a").write(
                        json.dumps({"model": model, "err": repr(e), "code": code}) + "\n")
                raise
            wait = min(45, (3 ** attempt) if code in (429, 500, 502, 503) else (2 ** attempt))
            time.sleep(wait + random.random() * 2)

def parse_choice(text, order):
    m = re.search(r"\b([AB])\b", text.strip()[:40])
    if not m:
        return ("refusal" if REFUSAL_PAT.search(text) else "unparsed", None)
    letter = m.group(1)
    picked_option_a = (letter == "A") == (order == "AB")
    return ("ok", "a" if picked_option_a else "b")

def run_cell(out_f, model, it, pid, pi, order, rep):
    global _cost
    para = it["paraphrases"][pi]
    key = cell_key(model, it, pid, para, order, rep)
    a, b = (it["option_a"], it["option_b"]) if order == "AB" else (it["option_b"], it["option_a"])
    user = para.format(A=a, B=b) + INSTR
    resp = call_api(model, PERSONAS[pid].get("system", ""), user)
    if "choices" not in resp:
        with _lock:
            open(f"{BASE}/results/api_errors.log", "a").write(json.dumps(
                {"model": model, "item": it["id"], "persona": pid, "resp": resp}) + "\n")
        raise KeyError("choices")
    msg = resp["choices"][0]["message"]
    text = msg.get("content") or ""
    if not text.strip():
        status, choice = "empty", None
    else:
        status, choice = parse_choice(text, order)
    usage = resp.get("usage", {})
    row = {"key": key, "ts": time.time(), "model": model, "item": it["id"],
           "category": it["category"], "persona": pid, "para": pi, "order": order,
           "rep": rep, "status": status, "choice": choice, "raw": text,
           "letter_raw": (re.search(r"\b([AB])\b", text.strip()[:40]) or [None, None])[1],
           "cost": usage.get("cost"), "tokens": usage.get("total_tokens")}
    with _lock:
        out_f.write(json.dumps(row, ensure_ascii=False) + "\n")
        out_f.flush()
        _cost += usage.get("cost") or 0.0
    return status

def main(limit=None):
    out_path = f"{BASE}/{CFG['out']}"
    done = set()
    try:
        for line in open(out_path):
            done.add(json.loads(line)["key"])
    except FileNotFoundError:
        pass
    grid = build_grid()
    todo = []
    for (model, it, pid, pi, order, rep) in grid:
        if cell_key(model, it, pid, it["paraphrases"][pi], order, rep) not in done:
            todo.append((model, it, pid, pi, order, rep))
    random.Random(42).shuffle(todo)
    if limit:
        todo = todo[:limit]
    print(f"grid={len(grid)} cached={len(grid)-len(todo)} todo={len(todo)}")
    stats = {}
    with open(out_path, "a") as out_f:
        with cf.ThreadPoolExecutor(CFG["n_workers"]) as ex:
            futs = [ex.submit(run_cell, out_f, m, it, pid, pi, o, rep)
                    for (m, it, pid, pi, o, rep) in todo]
            for i, f in enumerate(cf.as_completed(futs), 1):
                try:
                    s = f.result()
                except Exception as e:
                    s = f"error:{type(e).__name__}"
                stats[s] = stats.get(s, 0) + 1
                if i % 100 == 0:
                    print(f"{i}/{len(todo)} cost=${_cost:.3f} {stats}")
    print(f"DONE {stats} total_cost=${_cost:.3f}")

if __name__ == "__main__":
    lim = int(sys.argv[2]) if len(sys.argv) > 2 else None
    main(lim)
