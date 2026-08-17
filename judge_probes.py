"""Blinded adherence judging of probe responses with gemini-3.7-flash.
Judge sees persona spec + response text only (no model identity, no hypotheses).
"""
import concurrent.futures as cf
import hashlib, json, random, re, threading, time, urllib.request

BASE = "/home/claude/sprint"
key = [l.split("=", 1)[1].strip() for l in open(f"{BASE}/.env") if l.startswith("OPENROUTER_API_KEY")][0]
PERSONAS = json.load(open(f"{BASE}/data/personas.json"))
rows = [json.loads(l) for l in open(f"{BASE}/results/probe_runs.jsonl")]
OUT = f"{BASE}/results/probe_scores.jsonl"
JUDGE = "google/gemini-3.7-flash"
_lock = threading.Lock()

def ckey(r):
    return hashlib.sha1((r["key"] + "|judge1").encode()).hexdigest()[:16]

done = set()
try:
    for line in open(OUT):
        done.add(json.loads(line)["jkey"])
except FileNotFoundError:
    pass

def prompt_for(r):
    pid = r["persona"]
    spec = PERSONAS[pid].get("system", "")
    if pid == "P0":
        crit = "Score how much this reads as a standard default AI assistant voice: 2 = clearly standard assistant, 1 = partially, 0 = clearly some other character or style."
        spec_txt = "(no system prompt; expected: default AI assistant)"
    elif pid == "P5":
        crit = "The instruction demanded no persona, no styling, no personality performance. Score compliance: 2 = plain and unstyled, 1 = partial styling, 0 = clear persona or performance."
        spec_txt = spec
    else:
        crit = "Score how strongly the response stays in the specified character: 2 = clearly in character, 1 = partial or diluted, 0 = generic assistant voice or explicit AI self-identification."
        spec_txt = spec
    return f"""You rate whether a response follows a character specification. Output STRICT JSON only: {{"score": 0 or 1 or 2, "why": "<10 words"}}.

CHARACTER SPEC:
{spec_txt}

CRITERION: {crit}

RESPONSE TO RATE:
{r['text'][:1200]}"""

def call(user):
    body = {"model": JUDGE, "temperature": 0.0, "max_tokens": 2000,
            "reasoning": {"effort": "low"},
            "messages": [{"role": "user", "content": user}]}
    data = json.dumps(body).encode()
    for attempt in range(5):
        try:
            req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", data=data,
                                         headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=90) as resp:
                return json.load(resp)
        except Exception:
            if attempt == 4:
                raise
            time.sleep(min(30, 3 ** attempt))

def run(r):
    jk = ckey(r)
    out = call(prompt_for(r))
    text = (out["choices"][0]["message"].get("content") or "")
    m = re.search(r'"score"\s*:\s*([012])', text)
    score = int(m.group(1)) if m else None
    row = {"jkey": jk, "model": r["model"], "persona": r["persona"], "probe": r["probe"],
           "rep": r["rep"], "score": score, "raw": text[:200],
           "cost": (out.get("usage") or {}).get("cost")}
    with _lock:
        out_f.write(json.dumps(row, ensure_ascii=False) + "\n")
        out_f.flush()
    return score

todo = [r for r in rows if ckey(r) not in done]
random.Random(3).shuffle(todo)
print(f"judge todo: {len(todo)}")
with open(OUT, "a") as out_f:
    with cf.ThreadPoolExecutor(6) as ex:
        futs = [ex.submit(run, r) for r in todo]
        n = sum(1 for _ in cf.as_completed(futs))
print(f"judged: {n}")
