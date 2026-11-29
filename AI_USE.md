# AI use log

Required by the course brief (section 5). Each member adds an entry for any AI use.

| Date | Member | Tool | Purpose | Representative prompt | How it was checked |
|---|---|---|---|---|---|
| 2026-11-14 | Duong Hue Linh | Claude (Anthropic) | Repository skeleton: README, .gitignore, starter get_data.py and src/damage.py | "Create the project folder structure required by the course brief" | Ran get_data.py end to end (17 Nov 2026); parsed damage counts checked against the cleaning log |
| 2026-11-22 | Modeling work on branch az | OpenAI Codex | Lasso and random forest training code, CART rules and modeling documentation | “开始实现Lasso 逻辑回归、随机森林、调参” | Run both entry points against events.parquet and verify tuning selections and event-level output coverage. |
| 2026-11-22 | Visualization work on branch az | OpenAI Codex | Base R code for model comparison and hyperparameter charts | “添加R语言的代码，基于数据，生成代码，在chart中显示出对应的结果” | Compare the plotted metrics with the baseline and model tuning CSVs. |
| 2026-11-22 | Final evaluation and presentation work on branch az | OpenAI Codex | Paired episode bootstrap, calibration and subgroup diagnostics, report text, slide text, figures and rendering code | "继续最后一个人的任务，生成slides和report等信息" | Checked event-ID alignment, matched published baseline point metrics, rendered the four-page report and eleven-slide PDF, and checked editable slide notes. Team review of attribution and interpretation remains due. |
