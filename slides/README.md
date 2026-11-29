# Slides

`storm-damage-slides.pptx` is the presentation (11 slides, about 13-14 minutes,
speaker notes on every slide). `storm-damage-slides.pdf` is the same deck as a PDF.

## Rebuild
From the repository root:

    npm install
    node slides/build-slides.js

The script writes the PowerPoint and, if LibreOffice is installed, exports the PDF
automatically (add `--no-pdf` to skip it, or export from PowerPoint: File > Export > PDF).
It reads the model results from `figures/final-results.csv`,
`figures/final-subgroups.csv` and `figures/final-calibration.csv`
(written by `analysis/06_evaluate.py`), so rerun the analysis first if the
models change.

## Speakers
| Slides | Speaker | Part |
|---|---|---|
| 1-3 | Duong Hue Linh | The problem, the data, two data traps |
| 4-6 | Zhang Yakun | How the ranking works, the three methods, main result |
| 7-11 | Nguyen Le Quynh Nhu | Who is missed, calibration, the West, sensitivity, recommendation |
