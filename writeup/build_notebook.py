import nbformat as nbf
src = open("tools/make_figures.py").read()
nb = nbf.v4.new_notebook()
nb.cells = [
  nbf.v4.new_markdown_cell(
"""# PLE writeup figures

This notebook **does not run the harness**. The PLE harness needs Docker and the
evaluator's proxy, which Kaggle notebooks do not provide. Run the harness on your
own machine with `eval/run.py` (see the repo README), then upload your
`results/ablation.csv` and `results/failures.csv` as a Kaggle dataset named
`ple-results` and run all cells. It writes the three figures the writeup requires,
plus the architecture diagram and the 560x280 cover image."""),
  nbf.v4.new_code_cell(
"""import os
RESULTS = "/kaggle/input/ple-results" if os.path.isdir("/kaggle/input/ple-results") else "results"
print("reading results from", RESULTS)"""),
  nbf.v4.new_code_cell(src.replace('if __name__ == "__main__":', 'if False:')),
  nbf.v4.new_code_cell(
"""os.makedirs(FIG, exist_ok=True)
architecture()
cover()
score_vs_cost(RESULTS)
failures(RESULTS)
print("done:", sorted(os.listdir(FIG)))"""),
]
nbf.write(nb, "writeup/ple_writeup_figures.ipynb")
print("notebook written")
