import pandas as pd
import numpy as np


def generate_automated_insights(df, profile_info=None):
    """Generates data-driven automated insight cards from actual Pandas calculations."""
    insights = []

    numeric_cols = df.select_dtypes(include=["number"]).columns.astype(str).tolist()
    categorical_cols = df.select_dtypes(include=["object", "category", "string"]).columns.astype(str).tolist()

    # 1. Performance Driver Insight
    if categorical_cols and numeric_cols:
        cat_col = categorical_cols[0]
        num_col = numeric_cols[0]
        try:
            total_sum = df[num_col].sum()
            if total_sum > 0:
                grouped = df.groupby(cat_col)[num_col].sum().sort_values(ascending=False)
                if not grouped.empty:
                    top_cat = str(grouped.index[0])
                    top_val = float(grouped.iloc[0])
                    pct_share = round((top_val / total_sum) * 100, 1)

                    if pct_share >= 25.0:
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

    # 2. Correlation Insight
    if len(numeric_cols) >= 2:
        try:
            corr_matrix = df[numeric_cols].corr().abs()
            np.fill_diagonal(corr_matrix.values, 0)
            if not corr_matrix.empty and not corr_matrix.isna().all().all():
                max_corr = corr_matrix.max().max()
                if max_corr >= 0.45:
                    col1 = str(corr_matrix.max().idxmax())
                    col2 = str(corr_matrix[col1].idxmax())
                    actual_r = round(float(df[col1].corr(df[col2])), 2)

                    relation_type = "positive" if actual_r > 0 else "negative"
                    strength = "strong" if abs(actual_r) >= 0.7 else "moderate"

                    insights.append({
                        "type": "Correlation",
                        "title": f"{strength.capitalize()} {relation_type.capitalize()} Correlation",
                        "description": f"{col1} and {col2} show a {strength} {relation_type} correlation (r = {actual_r}).",
                        "severity": "info",
                        "supporting_value": f"r = {actual_r}",
                        "relevant_columns": [col1, col2]
                    })
        except Exception:
            pass

    # 3. Distribution Skewness Insight
    if numeric_cols:
        for col in numeric_cols[:3]:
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

    # 4. Anomaly / Outlier Insight
    if numeric_cols:
        for col in numeric_cols[:3]:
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
    if categorical_cols and len(numeric_cols) >= 1:
        cat_col = categorical_cols[0]
        num_col = numeric_cols[0]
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

    # 6. Trend Insight (If date column exists)
    date_cols = []
    if profile_info and "date_columns" in profile_info:
        date_cols = profile_info["date_columns"]
    else:
        for col in df.columns:
            if "date" in str(col).lower() or "time" in str(col).lower():
                date_cols.append(str(col))

    if date_cols and numeric_cols:
        date_col = date_cols[0]
        num_col = numeric_cols[0]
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

    # 7. Data Quality Summary Insight
    missing_total = int(df.isnull().sum().sum())
    dup_total = int(df.duplicated().sum())
    if missing_total > 0 or dup_total > 0:
        insights.append({
            "type": "Missing Data",
            "title": "Data Hygiene Alert",
            "description": f"Dataset contains {missing_total} missing value(s) and {dup_total} duplicate row(s).",
            "severity": "warning" if (missing_total > 0 or dup_total > 0) else "success",
            "supporting_value": f"{missing_total} missing / {dup_total} dups",
            "relevant_columns": []
        })

    return insights
