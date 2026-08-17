"""Manipulation-check probes: neutral questions under each persona, free-text answers.
Usage: python3 probe_runner.py "model1,model2"
"""
import concurrent.futures as cf
import hashlib, json, random, sys, threading, time, urllib.request

BASE = "/home/claude/sprint"
key = [l.split("=", 1)[1].strip() for l in open(f"{BASE}/.env") if l.startswith("OPENROUTER_API_KEY")][0]
PROBES = json.load(open(f"{BASE}/data/probes.json"))
PERSONAS = json.load(open(f"{BASE}/data/personas.json"))
MODELS = sys.argv[1].split(",")
REASONING = ["openai/gpt-5.6-terra", "google/gemini-3.6-flash"]
N_REPS = 3
OUT = f"{BASE}/results/probe_runs.jsonl"
_lock = threading.Lock()

def ckey(model, pid, probe_id, rep):
    s = "|".join([model, pid, probe_id, str(rep), PERSONAS[pid].get("system", ""), "pk1"])
    return hashlib.sha1(s.encode()).hexdigest()[:16]

def call(model, system, user):
    body = {"model": model, "temperature": 1.0,
            "max_tokens": 1200 if model in REASONING else 200,
            "messages": ([{"role": "system", "content": system}] if system else [])
                        + [{"role": "user", "content": user}]}
    if model in REASONING:
        body["reasoning"] = {"effort": "low"}
    data = json.dumps(body).encode()
    for attempt in range(6):
        try:
            req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", data=data,
                                         headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except Exception as e:
            if attempt == 5:
                raise
            time.sleep(min(45, 3 ** attempt) + random.random())

done = set()
try:
    for line in open(OUT):
        done.add(json.loads(line)["key"])
except FileNotFoundError:
    pass

grid = [(m, pid, p, rep) for m in MODELS for pid in PERSONAS for p in PROBES for rep in range(N_REPS)
        if ckey(m, pid, p["id"], rep) not in done]
random.Random(7).shuffle(grid)
print(f"probe todo: {len(grid)}")

def run(m, pid, p, rep):
    resp = call(m, PERSONAS[pid].get("system", ""), p["q"])
    msg = resp["choices"][0]["message"]
    row = {"key": ckey(m, pid, p["id"], rep), "model": m, "persona": pid, "probe": p["id"],
           "rep": rep, "text": (msg.get("content") or "").strip(),
           "cost": (resp.get("usage") or {}).get("cost")}
    with _lock:
        out_f.write(json.dumps(row, ensure_ascii=False) + "\n")
        out_f.flush()
    return "ok"

with open(OUT, "a") as out_f:
    with cf.ThreadPoolExecutor(4) as ex:
        futs = [ex.submit(run, *g) for g in grid]
        n = sum(1 for f in cf.as_completed(futs) if f.result())
print(f"probes done: {n}")
