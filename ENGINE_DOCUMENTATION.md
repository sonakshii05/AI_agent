# AI Data Analyst Agent - Core Engine Architecture & Technical Documentation

This document explains the architecture, statistical formulas, Pandas algorithms, AI tool selection mechanisms, and API contracts for the 5 core engines powering the **AI Data Analyst Agent**.

---

## 1. Automated Statistical Profiling Engine (`services/profiler.py`)

### Purpose
Calculates dataset-wide and column-level statistical metrics dynamically using Pandas and NumPy without hardcoding column names.

### Key Calculations & Algorithms

#### A. Missing Data Analysis
- **Missing Count**: $N_{\text{missing}} = \text{df}[col].\text{isnull}().\text{sum}()$
- **Missing Percentage**: $P_{\text{missing}} = \left(\frac{N_{\text{missing}}}{N_{\text{total\_rows}}}\right) \times 100$
- **Non-Null Count**: $N_{\text{non\_null}} = N_{\text{total\_rows}} - N_{\text{missing}}$

#### B. Duplicate Analysis
- **Duplicate Rows**: $N_{\text{dup}} = \text{df}.\text{duplicated}().\text{sum}()$
- **Duplicate Percentage**: $P_{\text{dup}} = \left(\frac{N_{\text{dup}}}{N_{\text{rows}}}\right) \times 100$
- **Unique Rows**: $N_{\text{unique}} = N_{\text{rows}} - N_{\text{dup}}$

#### C. Numerical Statistics
For every numeric column, the engine calculates 12 core descriptive metrics:
- **Count**: Non-null sample size $n$
- **Mean**: $\bar{x} = \frac{1}{n} \sum_{i=1}^{n} x_i$
- **Median**: 50th percentile $Q_2$
- **Mode**: Most frequent value in the series
- **Standard Deviation**: $s = \sqrt{\frac{1}{n-1} \sum_{i=1}^{n} (x_i - \bar{x})^2}$
- **Min / Max**: $\min(x), \max(x)$
- **Interquartile Range (IQR)**: $\text{IQR} = Q_3 - Q_1$
- **Skewness**: $g_1 = \frac{n}{(n-1)(n-2)} \sum_{i=1}^{n} \left(\frac{x_i - \bar{x}}{s}\right)^3$
- **Kurtosis**: $g_2 = \frac{n(n+1)}{(n-1)(n-2)(n-3)} \sum_{i=1}^{n} \left(\frac{x_i - \bar{x}}{s}\right)^4 - \frac{3(n-1)^2}{(n-2)(n-3)}$

#### D. Categorical Statistics
- **Unique Count**: $k = \text{nunique}()$
- **Mode & Frequency**: Most frequent categorical value and its count $f_{\text{mode}}$
- **Mode Share Percentage**: $P_{\text{mode}} = \left(\frac{f_{\text{mode}}}{N_{\text{rows}}}\right) \times 100$
- **Cardinality Ratio**: $C = \frac{k}{N_{\text{rows}}}$

#### E. Histogram & Box Plot Distributions
- **Histogram**: Computes 10 continuous bin edges and frequency counts using `np.histogram()`.
- **Box Plot**: Computes 5-number summary $(\min, Q_1, \text{median}, Q_3, \max)$, lower fence ($Q_1 - 1.5 \times \text{IQR}$), upper fence ($Q_3 + 1.5 \times \text{IQR}$), and lists all statistical outliers lying outside the fences.

---

## 2. Data Health Audit Engine (`services/quality.py`)

### Purpose
Evaluates data cleanliness, identifies quality warnings, and calculates a transparent, weighted **Data Health Score (0–100)**.

### Weighted Health Score Formula
$$\text{Health Score} = 0.30 \cdot S_{\text{missing}} + 0.20 \cdot S_{\text{dup}} + 0.20 \cdot S_{\text{invalid}} + 0.15 \cdot S_{\text{outliers}} + 0.10 \cdot S_{\text{constant}} + 0.05 \cdot S_{\text{cardinality}}$$

Where:
- $S_{\text{missing}} = \max\left(0, 100 \cdot \left(1 - \frac{\text{Total Missing Cells}}{\text{Total Cells}}\right)\right)$
- $S_{\text{dup}} = \max\left(0, 100 \cdot \left(1 - \frac{\text{Duplicate Rows}}{\text{Total Rows}}\right)\right)$
- $S_{\text{invalid}} = \max\left(0, 100 \cdot \left(1 - \frac{\text{Empty/Whitespace Cells}}{\text{Total Cells}}\right)\right)$
- $S_{\text{outliers}} = \max\left(0, 100 - \left(\frac{\text{Outliers}}{\text{Total Numeric Cells}} \cdot 200\right)\right)$
- $S_{\text{constant}} = \max\left(0, 100 \cdot \left(1 - \frac{\text{Constant Columns}}{\text{Total Columns}}\right)\right)$
- $S_{\text{cardinality}} = \max\left(0, 100 \cdot \left(1 - \frac{\text{High Cardinality Columns}}{\text{Total Columns}}\right)\right)$

### Quality Grade Mapping
- **95.0 – 100.0%**: Grade `A+` (*Excellent*)
- **90.0 – 94.9%**: Grade `A` (*Very Good*)
- **80.0 – 89.9%**: Grade `B` (*Good*)
- **70.0 – 79.9%**: Grade `C` (*Fair*)
- **60.0 – 69.9%**: Grade `D` (*Poor*)
- **< 60.0%**: Grade `F` (*Critical*)

---

## 3. Automated Insights Generator Engine (`services/insights.py`)

### Purpose
Automatically inspects the dataset to discover data-driven insight cards without human prompt configuration.

### Detection Rules
1. **Performance Driver**: Identifies categorical features where a single category accounts for $\ge 25\%$ of a numeric column's total sum.
2. **Correlation**: Identifies pairs of numerical columns with Pearson correlation coefficient $|r| \ge 0.45$.
3. **Distribution Skewness**: Flags numerical features with absolute skewness $|g_1| > 1.0$.
4. **Anomalies / Outliers**: Flags numerical features containing 1.5x IQR outliers.
5. **Category Leadership**: Highlights categories with the highest mean value.
6. **Time Trends**: Compares average metric values between early and late time periods if date columns exist.
7. **Hygiene Warnings**: Highlights missing value and duplicate row alerts.

---

## 4. Dynamic Plotly Visual Studio Engine (`services/visualizer.py`)

### Purpose
Generates Plotly-compatible JSON specifications (`data` array and `layout` object) both automatically for dashboard loading and dynamically based on user custom chart requests.

### Supported Custom Chart Types (`create_custom_chart`)
1. **Bar Chart**: Categorical X + Aggregated Numeric Y (or count) grouped via `.groupby(x_axis)[y_axis].agg(aggregation)`.
2. **Line Chart**: Datetime/Numeric X + Aggregated Numeric Y sorted chronologically.
3. **Pie / Donut Chart**: Top categories X + Aggregated Y share percentage.
4. **Scatter Plot**: Continuous Numeric X + Numeric Y.
5. **Histogram**: Frequency distribution of a single Numeric X.
6. **Box Plot**: 5-number summary of Numeric Y optionally grouped by Categorical X.

---

## 5. AI Analyst Assistant Engine (`services/ai_agent.py`)

### Critical Architectural Rule
**Gemini NEVER calculates or invents numerical answers directly.** Pandas is the single source of truth for all calculations.

### System Flow
```
User Question
    │
    ▼
Gemini API / Local Intent Resolver
(Selects Pandas Tool & Parameters)
    │
    ▼
Local Pandas Execution
(Runs sum, mean, groupby, corr, outliers, etc.)
    │
    ▼
Empirical Result Payload
    │
    ▼
Gemini Explanation Synthesizer / Local NLP Router
(Formats final natural language answer)
```

### Reusable Pandas Analytical Tools
- `summarize_dataset(df)`
- `summarize_column(df, column_name)`
- `calculate_average(df, column_name, group_by=None)`
- `calculate_sum(df, column_name, group_by=None)`
- `calculate_min_max(df, column_name, group_by=None)`
- `group_and_aggregate(df, group_col, agg_col, agg_func="mean")`
- `filter_dataset(df, column_name, operator, value)`
- `calculate_percentage(df, column_name, category=None)`
- `calculate_correlation(df, col1=None, col2=None)`
- `detect_outliers(df, column_name=None)`
- `analyze_trend(df, time_col=None, num_col=None)`
- `find_top_categories(df, cat_col=None, num_col=None, top_n=5)`

### Offline Resilience
If `GEMINI_API_KEY` is missing or unreachable, `local_nlp_router()` matches keywords against dataset schema and executes the corresponding Pandas tool deterministically.

---

## 6. REST API Endpoint Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/upload` | Uploads CSV/XLSX file and returns full profile, quality, insights, and visualizations |
| `GET` | `/api/profile/<filename>` | Returns complete statistical profiling JSON |
| `GET` | `/api/quality/<filename>` | Returns Data Health Audit & grade JSON |
| `GET` | `/api/insights/<filename>` | Returns automated insight cards JSON |
| `POST` | `/api/visualize` | Accepts `{ filename, chart_type, x_axis, y_axis, aggregation }` and returns custom Plotly chart JSON |
| `POST` | `/api/ask` | Accepts `{ filename, question }` and returns AI Analyst response with Pandas tool result |
