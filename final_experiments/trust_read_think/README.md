# Trust / Read / Think

When does a judge need to reason? Three reads of the same judge on every item: its one-token verdict (gut), a probe on its hidden state (read), and full reasoning (think). The router keeps the more confident fast read and sends only the least-sure items to reasoning.

- Scripts run in order, `step1.py` … `step22_knows.py`; each file's docstring says what that step tests. `paths.py` and `charts.py` are shared.
- Reports: `results/trust_read_think.html` (steps 0–9), `results/gut_read_think.html` (the router), `results/read_think_benchmarks.html`, `results/cost_labels.html`, `results/rmbench_compare.html`, `results/belief_story.html`. Download and open in a browser.
- `fig_budget.py`: the budget figure.

Raw generations and activations are not included.
