---
name: interview-card
description: Write a one-page interview card for a finished model or pipeline step so the owner can defend it. Use after any model, backtest or major data decision is completed.
---

# Interview card

The owner will be questioned by senior engineers. Write `docs/cards/<model-name>.md` in plain English, one page, using exactly these headings:

1. **What it does** (two sentences, no jargon).
2. **Why this method** (and one alternative considered and why it was rejected).
3. **Data and window** (source, rows, date range, units, known gaps).
4. **Baseline and result** (the baseline, the skill score, the bootstrap interval, the number of test windows). State plainly if the model did not beat the baseline.
5. **How it could be wrong** (leakage risks checked, assumptions, short history, data quality).
6. **Learned or assumed?** (for simulator links: what the data actually supports).
7. **Three hard questions with short honest answers.** Include one about why this is not deep learning if relevant, and one about causality.
8. **The 30-second version** the owner can say out loud.

Rules:
- Numbers come from files in `models/out/`, with the path cited. No number from memory.
- No claims stronger than the evidence. "No detectable gain" is an acceptable result.
- End with one line: "To reproduce: <exact command>".
