# 模型训练与调参

本文说明如何复现获批提案的 Lasso、随机森林和 CART，以及如何将预测交给最终评估。

## 训练设计

以单次风暴结束为回顾性评估的时间锚点。特征包括类型、地区、季节、开始小时、持续时长、强度和县州人口。历史强度和人口版本的当时可用性仍需在解释实际部署时说明。

| 模型 | 特征与调参 |
|---|---|
| Lasso 逻辑回归 | 数值特征填补后标准化，加入事件类型与地区的组合，以及强度与这些类别的交互。使用 SAGA 求解，比较 `C` 为 0.001、0.01、0.1、1.0。 |
| 随机森林 | 使用 100 棵树，比较最大深度与最小叶节点样本数组合 (12, 50)、(18, 25)、(24, 10)。 |
| CART | 用主分析训练数据拟合深度为 3 的单棵树，输出易读规则。 |

所有模型单独用 2010–2019 年拟合。候选参数按 2020–2021 年的**前 5% 召回率**选出，并列时使用**平均精确率**。2022–2024 年的记录用于生成测试评分。缺失数值用训练集的中位数填补，并加入训练中出现过的缺失标记。主分析与西部留出分别选参。

## 评分场景

| 场景 | 训练与评分口径 |
|---|---|
| `main` | 损失已知，排除 EF 等级和龙卷风路径尺寸 |
| `west_holdout` | 损失已知，西部完全排除在拟合和调参之外，只导出西部评分 |
| `with_ef` | 沿用主分析超参数，纳入 EF 后重训，用于估计潜在泄漏的影响 |
| `missing_as_zero` | 沿用主分析超参数，将缺失标签视为零后重训 |

## 运行与输出

从项目根目录运行两个入口脚本。

```powershell
.\.venv\Scripts\python.exe analysis/04_lasso.py
.\.venv\Scripts\python.exe analysis/05_random_forest.py
```

| 输出 | 用途 |
|---|---|
| `data_processed/lasso_scores.parquet` 和 `data_processed/random_forest_scores.parquet` | 按 `scenario` 和 `event_id` 对齐两种模型。另有 `split`、`region` 和 `score`，包含调参和测试行。 |
| `figures/lasso_tuning.csv` 和 `figures/random_forest_tuning.csv` | 每组参数的调参指标及是否入选 |
| `figures/lasso_coefficients.csv` | 主分析中非零的 Lasso 系数 |
| `figures/cart_rules.txt` | 用于报告解释的浅层决策规则。每个叶节点的两个计数分别对应低损失和高损失事件。 |

## 用 R 生成调参图

从项目根目录运行 `Rscript Rscript/plot-model-results.R`。脚本使用 **Base R**，读取基线和两种模型的现有 CSV，无需额外 R 包。

| 图表 | 用途 |
|---|---|
| `figures/model-tuning-comparison.png` | 在 2020–2021 年主要调参样本中，比较基线、Lasso 和随机森林的前 5% 召回率、平均精确率和前 5% 精确率。 |
| `figures/model-tuning-candidates.png` | 展示各候选参数的前 5% 召回率，标出选中参数和基线水平。 |

## 交接验收

- [x] 两个模型同一场景的事件 ID 一致，评分在 0 到 1 之间。
- [x] 西部场景的评分只包含西部事件。
- [x] 最终评估按场景从事件表读取标签，并在对应样本上构建基线比较。
