# persona-invariance

Which preferences survive the persona? Category-resolved behavioral invariance in deployed chat models.
Digital Minds Research Sprint (Apart Research), August 2026. Author: Sang Ha Lee.

- `report_final.pdf` — the sprint report (`report.html` is the source it was rendered from)
- `data/` — 42-item battery (40 core items + 2 bright-line-tier items), 10 persona conditions (P0-P9), manipulation-check probes
- `runner.py` — resume-safe battery runner (content-hashed caching, interleaved execution)
- `results/runs.jsonl` — all 13,825 logged trial records: 13,324 valid analysis trials, 30 failed calls, and 471 discarded gpt-5.6-luna trials from a config error, kept for transparency; analysis uses the four models in `config.json`
- `analyze_report.py` — statistics with item-cluster bootstrap CIs → `results/stats_summary.txt`
- `figures.py` / `fig5.py` — report figures
- `probe_runner.py` / `judge_probes.py` — blinded persona-adherence checks
- `design_changelog.md` — pre-execution registration of the mid-sprint congruence extension (predictions R1-R4)

Run order: runner.py → probe_runner.py → judge_probes.py → analyze_report.py → figures.py → fig5.py.
Requires an OpenRouter API key in `.env` (`OPENROUTER_API_KEY=...`). Total cost of the full study was under $10.
