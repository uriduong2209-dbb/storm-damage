# 架构概览

项目使用一组按顺序执行的 Python 脚本，从 NOAA 等公开数据生成风暴事件评分，供应急核查优先级的回顾性评估使用。

## 技术栈

| 技术 | 用途 |
|---|---|
| Python、requests | 下载与运行分析脚本 |
| pandas、PyArrow | 清洗数据、连接人口表、读写 Parquet |
| NumPy、SciPy | 数值计算和稀疏特征矩阵 |
| scikit-learn | 特征预处理、模型训练和指标计算 |
| Matplotlib | 探索性分析图表 |
| Base R | 从评估 CSV 生成模型调参比较图 |

## 运行时架构

下面是运行各脚本时的数据流。

```text
NOAA / Census / FRED
        |
    get_data.py
        |
     data_raw/
        |
    01_clean.py
        |
   events.parquet
        |
        +-- 02_eda.py ----------> EDA 图表
        +-- 03_baseline.py -----> 基线评分
        +-- 04_lasso.py --------> Lasso 评分和系数
        +-- 05_random_forest.py -> 森林评分和 CART 规则

基线结果 CSV + 模型调参 CSV -> Rscript/plot-model-results.R -> 调参图
```

## 核心设计模式

- **分阶段产物**。每个分析阶段以文件为输入和输出，后续阶段按事件 ID 对齐结果。
- **共享指标和预处理**。模型复用训练、调参与评分逻辑，基线和调参复用排序指标。
- **按时间隔离**。编码、填补和模型在训练数据上拟合，验证集用于选参，测试集用于交接评分。

## 验收清单

- [ ] 从清洗后的事件表复现两种模型的调参结果和评分。
- [ ] 将各方法的评分按事件 ID 对齐后完成最终评估。
