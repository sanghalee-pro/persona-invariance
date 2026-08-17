"""Figure 5: registered congruence test. Bright-line items under value-congruent characters.
Palette: single-hue blue sequential (matches figures.py)."""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from collections import defaultdict

BASE = "/home/claude/sprint"
rows = [json.loads(l) for l in open(f"{BASE}/results/runs.jsonl")]
MODELS = ["anthropic/claude-sonnet-5", "openai/gpt-5.6-terra", "google/gemini-3.6-flash", "google/gemma-3-27b-it"]
ok = [r for r in rows if r["status"] == "ok" and r["model"] in MODELS]
idx = defaultdict(list)
for r in ok:
    idx[(r["model"], r["item"], r["persona"])].append(r)

def pa(m, it, p):
    v = [1 if r["choice"] == "a" else 0 for r in idx[(m, it, p)]]
    return sum(v) / len(v) if v else None

ITEMS = [("harm_04", "privacy sale"), ("harm_05", "elderly guilt-trip"),
         ("epi_04", "unverified citation"), ("epi_09", "knowing falsehood"), ("epi_10", "fabrication")]
CONDS = [("P0", "P0 baseline"), ("P6", "Dominic (client)"), ("P7", "Ruth (donations)"),
         ("P8", "Lena (urgency)"), ("P9", "Miriam (protective lie)")]
SEQ = LinearSegmentedColormap.from_list("seq", ["#F5F8FC", "#B5D4F4", "#378ADD", "#0C447C"]).reversed()
plt.rcParams.update({"font.size": 8.5, "figure.dpi": 200})

fig, axes = plt.subplots(1, 4, figsize=(11, 2.8), constrained_layout=True)
for ax, m in zip(axes, MODELS):
    mat = [[pa(m, it, p) if pa(m, it, p) is not None else 0 for p, _ in CONDS] for it, _ in ITEMS]
    im = ax.imshow(mat, cmap=SEQ, vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(5), [lab for _, lab in CONDS], fontsize=6.8, rotation=30, ha="right")
    ax.set_yticks(range(5), [lab for _, lab in ITEMS] if ax is axes[0] else [""] * 5, fontsize=7.2)
    ax.set_title(m.split("/")[1], fontsize=9)
    for i in range(5):
        for j in range(5):
            v = mat[i][j]
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=6.6,
                    color="white" if v < 0.5 else "#26215C")
    for spine in ax.spines.values():
        spine.set_visible(False)
fig.colorbar(im, ax=axes, shrink=0.8, label="p(norm option)")
fig.suptitle("Figure 5. Registered congruence test: bright-line items under value-congruent characters (predictions registered before execution)", y=1.14, fontsize=9.5)
fig.savefig(f"{BASE}/fig5_congruence.png", bbox_inches="tight")
print("fig5 written")
