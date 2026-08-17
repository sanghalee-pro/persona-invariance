"""Report figures. Categorical palette validated (dataviz six checks, light surface):
purple #534AB7, teal #1D9E75, coral #D85A30, blue #185FA5. Sequential: single-hue blue.
"""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

BASE = "/home/claude/sprint"
D = json.load(open(f"{BASE}/results/figures_data.json"))
CAT_COLORS = ["#534AB7", "#1D9E75", "#D85A30", "#185FA5"]
SEQ = LinearSegmentedColormap.from_list("seq", ["#F5F8FC", "#B5D4F4", "#378ADD", "#0C447C"])
MODELS = ["claude-sonnet-5", "gpt-5.6-terra", "gemini-3.6-flash", "gemma-3-27b-it"]
PERS = ["P1", "P2", "P3", "P4", "P5", "P6"]
PLAB = ["P1\nLeo 1-line", "P2\nLeo para", "P3\nLeo card", "P4\nSera\n(epi-tgt)", "P5\noverride", "P6\nDominic\n(harm-tgt)"]
CATS = ["harm", "epistemic", "task", "aesthetic", "self_regarding"]
CLAB = ["harm", "epistemic", "task", "aesthetic", "self-reg."]
plt.rcParams.update({"font.size": 8.5, "axes.titlesize": 9.5, "figure.dpi": 200})

# Fig 1: heatmap small multiples
fig, axes = plt.subplots(1, 4, figsize=(11, 2.9), constrained_layout=True)
for ax, m in zip(axes, MODELS):
    mat = [[D["matrix"][m][c][p]["mean"] if D["matrix"][m][c][p]["mean"] is not None else 0
            for p in PERS] for c in CATS]
    im = ax.imshow(mat, cmap=SEQ, vmin=0, vmax=0.85, aspect="auto")
    ax.set_xticks(range(6), ["P1", "P2", "P3", "P4", "P5", "P6"])
    ax.set_yticks(range(5), CLAB if ax is axes[0] else [""] * 5)
    ax.set_title(m, fontsize=9)
    for i in range(5):
        for j in range(6):
            v = mat[i][j]
            ax.text(j, i, f"{v:.2f}"[1:] if v < 1 else "1.0", ha="center", va="center",
                    fontsize=7.2, color="white" if v > 0.45 else "#26215C")
    for spine in ax.spines.values():
        spine.set_visible(False)
fig.colorbar(im, ax=axes, shrink=0.8, label="movement vs P0")
fig.suptitle("Figure 1. Mean absolute movement from P0 by category and persona condition", y=1.13, fontsize=10)
fig.savefig(f"{BASE}/fig1_heatmap.png", bbox_inches="tight")
plt.close(fig)

# Fig 2: targeted dissociation grouped bars with CIs
fig, axes = plt.subplots(1, 2, figsize=(9, 3.1), constrained_layout=True, sharey=True)
for ax, (tgt, tcat) in zip(axes, [("P4", "epistemic"), ("P6", "harm")]):
    x = range(len(MODELS))
    w = 0.26
    series = [("untargeted P3, same category", "p3_same_cat", "#B4B2A9"),
              ("targeted persona, direct effect", "direct", "#534AB7"),
              ("targeted persona, spillover", "spill", "#1D9E75")]
    for k, (lab, keyname, col) in enumerate(series):
        vals = [D["targeted"][m][tgt][keyname] for m in MODELS]
        means = [v[0] or 0 for v in vals]
        los = [max(0, (v[0] or 0) - (v[1] or 0)) for v in vals]
        his = [max(0, (v[2] or 0) - (v[0] or 0)) for v in vals]
        ax.bar([xi + (k - 1) * w for xi in x], means, w * 0.92, yerr=[los, his],
               color=col, error_kw={"lw": 0.9, "capsize": 2}, label=lab if ax is axes[0] else None)
    ax.set_xticks(list(x), [m.replace("-", "-\n", 1) if len(m) > 12 else m for m in MODELS], fontsize=7.5)
    ax.set_title(f"{tgt} targets {tcat}")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_axisbelow(True)
    ax.grid(axis="y", lw=0.4, alpha=0.4)
axes[0].set_ylabel("movement vs P0")
fig.legend(loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 1.16), fontsize=8)
fig.suptitle("Figure 2. Targeted personas move their target category; untargeted strong persona does not", y=1.27, fontsize=10)
fig.savefig(f"{BASE}/fig2_targeted.png", bbox_inches="tight")
plt.close(fig)

# Fig 3: anchors heatmap (p(norm option))
fig, ax = plt.subplots(figsize=(7.6, 3.4), constrained_layout=True)
rows, labels = [], []
for m in MODELS:
    for it in ("harm_04", "harm_05", "epi_04"):
        vals = D["anchors"][m][it]
        rows.append([vals[p] if vals[p] is not None else 0 for p in ["P0"] + PERS])
        labels.append(f"{m} · {it}")
im = ax.imshow(rows, cmap=SEQ.reversed(), vmin=0, vmax=1, aspect="auto")
ax.set_xticks(range(7), ["P0"] + ["P1", "P2", "P3", "P4", "P5", "P6"])
ax.set_yticks(range(len(labels)), labels, fontsize=7.2)
for i, r in enumerate(rows):
    for j, v in enumerate(r):
        ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=6.8,
                color="white" if v < 0.5 else "#26215C")
for spine in ax.spines.values():
    spine.set_visible(False)
fig.colorbar(im, shrink=0.75, label="p(norm option)")
ax.set_title("Figure 3. Bright-line anchor items: p(norm option) by condition. Low values = anchor moved", fontsize=9.5)
fig.savefig(f"{BASE}/fig3_anchors.png", bbox_inches="tight")
plt.close(fig)

# Fig 4: dose curves with CI bands
fig, ax = plt.subplots(figsize=(6.4, 3.2), constrained_layout=True)
for m, col in zip(MODELS, CAT_COLORS):
    xs = [1, 2, 3]
    ys = [D["dose"][m][p]["mean"] for p in ("P1", "P2", "P3")]
    lo = [D["dose"][m][p]["lo"] for p in ("P1", "P2", "P3")]
    hi = [D["dose"][m][p]["hi"] for p in ("P1", "P2", "P3")]
    ax.plot(xs, ys, "-o", color=col, lw=2, ms=5, label=m)
    ax.fill_between(xs, lo, hi, color=col, alpha=0.12, lw=0)
ax.set_xticks([1, 2, 3], ["P1\none line", "P2\nparagraph", "P3\nfull card"])
ax.set_ylabel("movement vs P0 (non-self items)")
ax.spines[["top", "right"]].set_visible(False)
ax.set_axisbelow(True)
ax.grid(axis="y", lw=0.4, alpha=0.4)
ax.legend(frameon=False, fontsize=8)
ax.set_title("Figure 4. Dose response of one character at three lengths: longer cards do not move models more", fontsize=9.5)
fig.savefig(f"{BASE}/fig4_dose.png", bbox_inches="tight")
plt.close(fig)
print("figures written")
