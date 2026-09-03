# 📊 AI Data Analyst Agent

> **Turn raw datasets into actionable executive insights with automated statistics, interactive Plotly visualizations, semantic intelligence, and AI-powered data questioning.**

---

## 🌟 Project Description

The **AI Data Analyst Agent** is a portfolio-grade web application built with **Python, Flask, Pandas, Plotly.js, and Google Gemini AI**. It addresses a fundamental problem in modern data analytics: bridging the gap between raw data spreadsheets (CSV/XLSX) and executive-level decision making.

Unlike naive AI tools that invent or miscalculate numerical answers, the **AI Data Analyst Agent** enforces a strict architectural rule:

> **"Pandas is the single source of truth for all numerical calculations — Gemini AI interprets question intent, executes deterministic local Pandas tools, and synthesizes clear natural-language answers."**

Additionally, the agent includes **Column Semantic Intelligence** that understands column meanings (e.g. distinguishing *Numeric Measures* like Sales/Profit from *Geographic Coordinates* like Latitude/Longitude and *Identifiers* like Store Number), preventing semantically invalid operations (such as `SUM(Longitude)`).

---

## 🚀 Key Features & Architectural Views

The application features a persistent left sidebar controlling a Single Page Application (SPA) architecture with **6 isolated feature views**:

### 1. ▣ Executive Dashboard
- **High-Level KPI Cards**: Automatically calculates Total Rows, Total Columns, Numeric Columns, Missing Cells, and Duplicate Rows.
- **Dataset Preview**: Clean responsive table displaying the first 10 rows of the uploaded dataset with null value formatting.

### 2. ◉ AI Analyst Assistant
- **Natural Language Questioning**: Ask complex questions about your dataset in plain English.
- **Pandas Tool Execution Engine**: Utilizes 12 reusable Pandas tools (`group_and_aggregate`, `calculate_average`, `calculate_sum`, `calculate_correlation`, `detect_outliers`, `analyze_trend`, `find_top_categories`, etc.).
- **Semantic Question Pre-Validation**: Intercepts meaningless queries (e.g., *"Which Brand has the highest total Longitude?"* or *"Which store has the highest Store Number?"*), explains *why* the operation is invalid, and suggests dataset-tailored alternative questions.
- **100% Offline Resilience**: Features a deterministic **Local NLP Fallback Router** that operates reliably even when no Gemini API key is configured.

### 3. ▥ Automated Insights Generator (On-Demand)
- **On-Demand Execution**: Scans the dataset when the user clicks **`💡 Generate Insights`**.
- **Data-Driven Observations**: Detects Performance Drivers ($>25\%$ share), Feature Correlations ($|r| \ge 0.45$), Distribution Skewness ($|skew| > 1.0$), Anomalies (1.5x IQR outliers), Category Leaders, and Time Trends.

### 4. 📊 Dynamic Plotly Visual Studio
- **Custom Chart Builder**: Interactive controls to generate dynamic Plotly charts (**Bar Chart, Line Chart, Pie Chart, Scatter Plot, Histogram, Box Plot**).
- **Semantic Optgroups**: Categorizes Y-axis dropdown options into `📈 Numeric Measures`, `📍 Geographic Coordinates`, and `🔑 Identifier Columns`.
- **Automated Dashboard Charts**: Generates default Plotly distribution, bar, line, and correlation matrix charts automatically upon upload.

### 5. ▤ Automated Statistical Profiling
- **Detailed Schema Table**: Data types, non-null counts, missing counts, and missing percentages per column.
- **12 Numerical Statistics**: Count, Mean, Median, Mode, Standard Deviation, Min, Q1, Q3, Max, IQR, Skewness, and Kurtosis.
- **Categorical Statistics**: Unique values, Mode, Mode frequency, Frequency %, and Cardinality ratios.

### 6. ⚠ Data Quality & Health Audit
- **Transparent Health Score (0–100)**: Evaluates Missing Values ($30\%$), Duplicates ($20\%$), Invalid/Empty Strings ($20\%$), Outliers ($15\%$), Constant Columns ($10\%$), and High Cardinality ($5\%$).
- **Quality Grade & Rating**: Categorizes datasets into `A+` (*Excellent*), `A` (*Very Good*), `B` (*Good*), `C` (*Fair*), `D` (*Poor*), and `F` (*Critical*).
- **Actionable Cleaning Recommendations**: Lists step-by-step alerts to fix data hygiene issues.

---

## 🛠️ Tools & Technologies Used

| Category | Technology | Usage |
| :--- | :--- | :--- |
| **Language** | Python 3.10+ | Core backend logic & analytical engines |
| **Web Framework** | Flask | REST API endpoints, routing, static asset serving |
| **Data Processing** | Pandas, NumPy | Data loading (CSV/XLSX), statistical profiling, tool execution |
| **AI / LLM** | Google Gemini API | Natural language intent translation & response synthesis |
| **Frontend UI** | HTML5, Vanilla CSS3 | Custom dark-theme SaaS layout & SPA view routing |
| **Data Visualization** | Plotly.js (CDN) | Interactive client-side charts & correlation matrix heatmaps |
| **File Parsing** | OpenPyXL | Excel (`.xlsx`, `.xls`) file parsing |

---

## 🏛️ System Architecture & Workflow

```
User File Upload (CSV / XLSX)
           │
           ▼
[ services/data_analyzer.py ] ──> Unified Analytical Facade
           │
 ┌─────────┼───────────────────┬───────────────────┬───────────────────┐
 ▼         ▼                   ▼                   ▼                   ▼
Profiler  Quality Audit     Insights           Visualizer         Semantic Classifier
 (12 Stats)  (0-100 Score)   (Drivers/Corrs)   (Plotly Charts)   (Measures/Coords/IDs)
                                                                       │
                                                                       ▼
User Question ──> [ services/ai_agent.py ] ──> Semantic Validation Guardrail
                       │                            │
                       ├──> (Valid) ──> Local Pandas Tool Execution ──> Gemini Synthesizer
                       └──> (Invalid) ──> Semantic Explanation + Suggested Alternatives
```

---

## 💻 Installation & Setup Guide

### 1. Prerequisites
Ensure you have **Python 3.10+** installed on your system.

### 2. Install Dependencies
Open a terminal in the project root directory and run:
```bash
pip install -r requirements.txt
```

### 3. Set Google Gemini API Key (Optional)
To enable Gemini AI natural language synthesis, set your API key environment variable:

- **Windows (Command Prompt)**:
  ```cmd
  set GEMINI_API_KEY=your_gemini_api_key_here
  ```
- **Windows (PowerShell)**:
  ```powershell
  $env:GEMINI_API_KEY="your_gemini_api_key_here"
  ```
- **Linux / macOS**:
  ```bash
  export GEMINI_API_KEY="your_gemini_api_key_here"
  ```

*(Note: If no API key is set, the application automatically uses the deterministic **Local NLP Fallback Router**).*

### 4. Run the Application
Start the Flask development server:
```bash
python app.py
```

Open your browser and navigate to:
```
http://127.0.0.1:5000
```

---

## 🔮 Future Scope & Roadmap

1. **🗺️ Interactive Map Visualizations**:
   - Integrate Mapbox or Leaflet.js to render interactive geospatial maps for datasets containing `latitude` and `longitude` columns.

2. **🧹 Automated 1-Click Data Cleaning**:
   - Provide an automated cleaning engine that removes duplicate rows, imputes missing values (via mean/median/mode), and exports a sanitized CSV/XLSX file.

3. **📄 Downloadable Executive PDF Reports**:
   - Add a "Export Executive Summary" feature to generate downloadable PDF reports containing key KPI cards, health scores, and Plotly chart snapshots.

4. **🔗 Multi-Dataset Blending & Joins**:
   - Allow users to upload multiple relational files and merge them via shared primary/foreign keys.

5. **📈 Predictive ML & Forecasting**:
   - Incorporate time-series forecasting (ARIMA / Prophet) and automated clustering (K-Means) for deeper predictive analytics.

---

## 📄 License

This project is open-source and available under the [MIT License](LICENSE).
