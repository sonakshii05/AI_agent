import pandas as pd
import numpy as np
from services.semantic_classifier import classify_dataset_columns
from services.gemini_service import generate_executive_summary_ai


def generate_executive_summary(df, profile_info=None, quality_info=None, insights_list=None):
    """
    Generates a high-level executive summary derived from verified Pandas statistics.
    """
    rows = len(df)
    cols = len(df.columns)
    
    sem = classify_dataset_columns(df)
    measures = sem["numeric_measures"]
    categoricals = sem["categorical_columns"]
    date_cols = sem["datetime_columns"]
    geo_cols = sem["geographic_columns"]
    id_cols = sem["identifier_columns"]

    dup_cnt = int(df.duplicated().sum())
    missing_cnt = int(df.isnull().sum().sum())
    missing_pct = round((missing_cnt / (rows * cols)) * 100, 2) if rows > 0 and cols > 0 else 0.0

    # Build fallback local executive summary text
    summary_parts = []
    summary_parts.append(
        f"Your dataset contains **{rows:,} records** across **{cols} columns**. "
        f"Key structural dimensions include {len(categoricals)} categorical field(s) and {len(measures)} numerical measure(s)."
    )

    if dup_cnt == 0:
        summary_parts.append("No duplicate rows were detected.")
    else:
        summary_parts.append(f"A total of **{dup_cnt:,} duplicate rows** were identified in the dataset.")

    if geo_cols:
        summary_parts.append(f"Geographic spatial coordinates are available via **{', '.join(geo_cols)}**.")

    if missing_cnt == 0:
        summary_parts.append("Data completeness is optimal with 0 missing values.")
    else:
        summary_parts.append(f"Missing values account for **{missing_pct}%** of overall dataset cells ({missing_cnt:,} null entries).")

    if measures:
        top_measure = measures[0]
        top_val = float(df[top_measure].mean())
        summary_parts.append(f"Primary numerical measure **{top_measure}** averages **{top_val:,.2f}** across records.")

    local_summary = "\n\n".join(summary_parts)

    # Try AI executive summary if Gemini available
    profile_summary = {
        "rows": rows, "columns": cols,
        "numeric_measures": measures, "categorical_columns": categoricals,
        "date_columns": date_cols, "geographic_columns": geo_cols
    }
    quality_summary = {
        "health_score": quality_info.get("health_score", 100) if quality_info else 100,
        "health_rating": quality_info.get("health_rating", "Good") if quality_info else "Good",
        "missing_values": missing_cnt, "missing_percentage": missing_pct,
        "duplicate_rows": dup_cnt
    }

    ai_summary = generate_executive_summary_ai(profile_summary, quality_summary, insights_list or [])

    return {
        "summary": ai_summary if ai_summary else local_summary,
        "mode": "gemini_executive_summary" if ai_summary else "pandas_executive_summary",
        "key_facts": {
            "rows": rows,
            "columns": cols,
            "numeric_measures_count": len(measures),
            "categorical_columns_count": len(categoricals),
            "missing_cells": missing_cnt,
            "duplicate_rows": dup_cnt
        }
    }


def generate_automated_insights(df, profile_info=None):
    """
    Generates data-driven automated insight cards from actual Pandas calculations.
    Ensures that correlations, anomalies, and distributions strictly inspect numeric_measures.
    """
    insights = []

    sem = classify_dataset_columns(df)
    measures = sem["numeric_measures"]
    categoricals = sem["categorical_columns"]
    date_cols = sem["datetime_columns"]

    # 1. Performance Driver Insight
    if categoricals and measures:
        cat_col = categoricals[0]
        num_col = measures[0]
        try:
            total_sum = df[num_col].sum()
            if total_sum > 0:
                grouped = df.groupby(cat_col)[num_col].sum().sort_values(ascending=False)
                if not grouped.empty:
                    top_cat = str(grouped.index[0])
                    top_val = float(grouped.iloc[0])
                    pct_share = round((top_val / total_sum) * 100, 1)

                    if pct_share >= 20.0:
                        insights.append({
                            "type": "Performance Driver",
                            "title": f"Dominant Category in {cat_col}",
                            "description": f"'{top_cat}' accounts for {pct_share}% of total {num_col} ({top_val:,.2f} out of {total_sum:,.2f}).",
                            "severity": "success" if pct_share < 50 else "warning",
                            "supporting_value": f"{pct_share}%",
                            "relevant_columns": [cat_col, num_col]
                        })
        except Exception:
            pass

    # 2. Correlation Insight (Strictly Numeric Measures)
    if len(measures) >= 2:
        try:
            corr_matrix = df[measures].corr().abs()
            np.fill_diagonal(corr_matrix.values, 0)
            if not corr_matrix.empty and not corr_matrix.isna().all().all():
                max_corr = corr_matrix.max().max()
                if max_corr >= 0.40:
                    col1 = str(corr_matrix.max().idxmax())
                    col2 = str(corr_matrix[col1].idxmax())
                    actual_r = round(float(df[col1].corr(df[col2])), 2)

                    relation_type = "positive" if actual_r > 0 else "negative"
                    strength = "strong" if abs(actual_r) >= 0.7 else "moderate"

                    insights.append({
                        "type": "Correlation",
                        "title": f"{strength.capitalize()} {relation_type.capitalize()} Correlation",
                        "description": f"{col1} and {col2} exhibit a {strength} {relation_type} correlation (r = {actual_r}).",
                        "severity": "info",
                        "supporting_value": f"r = {actual_r}",
                        "relevant_columns": [col1, col2]
                    })
        except Exception:
            pass

    # 3. Distribution Skewness Insight
    if measures:
        for col in measures[:3]:
            try:
                skew_val = df[col].skew()
                if not pd.isna(skew_val) and abs(skew_val) > 1.0:
                    direction = "right-skewed (long upper tail)" if skew_val > 0 else "left-skewed (long lower tail)"
                    insights.append({
                        "type": "Distribution",
                        "title": f"Skewed Distribution in {col}",
                        "description": f"{col} is highly {direction} with a skewness coefficient of {round(float(skew_val), 2)}.",
                        "severity": "info",
                        "supporting_value": f"Skew: {round(float(skew_val), 2)}",
                        "relevant_columns": [col]
                    })
                    break
            except Exception:
                pass

    # 4. Anomaly / Outlier Insight (Strictly Numeric Measures)
    if measures:
        for col in measures[:3]:
            series = df[col].dropna()
            if len(series) >= 5:
                q1 = series.quantile(0.25)
                q3 = series.quantile(0.75)
                iqr = q3 - q1
                if iqr > 0:
                    outliers = series[(series < q1 - 1.5 * iqr) | (series > q3 + 1.5 * iqr)]
                    out_cnt = len(outliers)
                    if out_cnt > 0:
                        pct_out = round((out_cnt / len(series)) * 100, 1)
                        insights.append({
                            "type": "Anomaly",
                            "title": f"Statistical Outliers in {col}",
                            "description": f"Detected {out_cnt} unusual outlier observation(s) in {col} ({pct_out}% of entries).",
                            "severity": "warning" if pct_out > 5 else "info",
                            "supporting_value": f"{out_cnt} Outliers",
                            "relevant_columns": [col]
                        })
                        break

    # 5. Category Average Leader Insight
    if categoricals and measures:
        cat_col = categoricals[0]
        num_col = measures[0]
        try:
            mean_series = df.groupby(cat_col)[num_col].mean().sort_values(ascending=False)
            if not mean_series.empty:
                top_cat = str(mean_series.index[0])
                top_avg = round(float(mean_series.iloc[0]), 2)
                insights.append({
                    "type": "Category",
                    "title": f"Highest Average {num_col}",
                    "description": f"Category '{top_cat}' holds the highest average {num_col} at {top_avg:,.2f}.",
                    "severity": "info",
                    "supporting_value": f"{top_avg:,.2f}",
                    "relevant_columns": [cat_col, num_col]
                })
        except Exception:
            pass

    # 6. Trend Insight
    if date_cols and measures:
        date_col = date_cols[0]
        num_col = measures[0]
        try:
            temp_df = df[[date_col, num_col]].dropna().copy()
            temp_df[date_col] = pd.to_datetime(temp_df[date_col], errors="coerce")
            temp_df = temp_df.dropna().sort_values(date_col)
            if len(temp_df) >= 6:
                half = len(temp_df) // 2
                start_avg = temp_df[num_col].iloc[:half].mean()
                end_avg = temp_df[num_col].iloc[half:].mean()
                if start_avg > 0:
                    growth_pct = round(((end_avg - start_avg) / start_avg) * 100, 1)
                    direction = "increased" if growth_pct >= 0 else "decreased"
                    insights.append({
                        "type": "Trend",
                        "title": f"{num_col} Trend Over Time",
                        "description": f"Average {num_col} {direction} by {abs(growth_pct)}% from early to late period.",
                        "severity": "success" if growth_pct >= 0 else "warning",
                        "supporting_value": f"{growth_pct:+}%",
                        "relevant_columns": [date_col, num_col]
                    })
        except Exception:
            pass

    # 7. Data Hygiene Alert
    missing_total = int(df.isnull().sum().sum())
    dup_total = int(df.duplicated().sum())
    if missing_total > 0 or dup_total > 0:
        insights.append({
            "type": "Missing Data",
            "title": "Data Hygiene Alert",
            "description": f"Dataset contains {missing_total} missing cell(s) and {dup_total} duplicate row(s).",
            "severity": "warning" if (missing_total > 0 or dup_total > 0) else "success",
            "supporting_value": f"{missing_total} missing / {dup_total} dups",
            "relevant_columns": []
        })

    return insights
