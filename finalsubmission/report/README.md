# Final report

The [five-page A4 report](storm-damage-report.pdf) presents the research question, data, methods, test results and limitations. It is written in LaTeX ([source](storm-damage-report.tex)).

To rebuild it from the project root:

1. `python analysis/06_evaluate.py` writes the results and figures.
2. `python report/build-report.py` fills `report/generated/` with the numbers and tables from those results, then compiles the PDF with `pdflatex` (or `tectonic` if `pdflatex` is missing). Use `--tex-only` to skip compiling.

## Submission checklist

- [ ] Confirm the author list, each member's actual contributions, and the AI-use disclosure with the team.

- [ ] After any data or model update, check each number in the text against the new evaluation results.
