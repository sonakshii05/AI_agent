import os
import json
import re
import pandas as pd
import numpy as np
import logging

from services.semantic_classifier import classify_dataset_columns
from services.gemini_service import (
    check_gemini_connection,
    generate_analytical_plan,
    synthesize_explanation
)
from services.analytics_engine import (
    detect_anomalies,
    calculate_correlation_matrix,
    analyze_time_series,
    analyze_geography
)

logger = logging.getLogger("ai_agent")

# ==========================================
# 1. DETERMINISTIC PANDAS ANALYTICAL TOOLS
# ==========================================

def summarize_dataset(df):
    """Returns dataset dimensions, column names, and missing/duplicate metrics."""
    return {
        "operation": "summarize_dataset",
        "rows": int(len(df)),
        "columns": int(df.shape[1]),
        "column_names": [str(c) for c in df.columns],
        "missing_cells": int(df.isnull().sum().sum()),
        "duplicate_rows": int(df.duplicated().sum())
    }


def summarize_column(df, column_name):
    """Calculates statistics for a single column."""
    if column_name not in df.columns:
        return {"error": f"Column '{column_name}' not found in dataset."}

    series = df[column_name]
    res = {
        "operation": "summarize_column",
        "column_name": column_name,
        "dtype": str(series.dtype),
        "total_count": int(len(series)),
        "non_null_count": int(series.count()),
        "missing_count": int(series.isnull().sum())
    }

    if pd.api.types.is_numeric_dtype(series):
        clean_s = series.dropna()
        res.update({
            "mean": round(float(clean_s.mean()), 4) if not clean_s.empty else None,
            "median": round(float(clean_s.median()), 4) if not clean_s.empty else None,
            "std": round(float(clean_s.std()), 4) if len(clean_s) > 1 else 0.0,
            "min": float(clean_s.min()) if not clean_s.empty else None,
            "max": float(clean_s.max()) if not clean_s.empty else None
        })
    else:
        counts = series.value_counts().head(5).to_dict()
        res["top_value_counts"] = {str(k): int(v) for k, v in counts.items()}

    return res


def calculate_average(df, column_name, group_by=None):
    """Calculates average of a numeric column, optionally grouped."""
    if column_name not in df.columns:
        return {"error": f"Column '{column_name}' not found."}

    if group_by and group_by in df.columns:
        grouped = df.groupby(group_by)[column_name].mean().dropna().round(4).to_dict()
        return {
            "operation": "calculate_average_grouped",
            "column_name": column_name,
            "group_by": group_by,
            "averages": {str(k): float(v) for k, v in grouped.items()}
        }
    else:
        avg_val = round(float(df[column_name].dropna().mean()), 4)
        return {
            "operation": "calculate_average",
            "column_name": column_name,
            "average": avg_val
        }


def calculate_sum(df, column_name, group_by=None):
    """Calculates sum of a numeric column, optionally grouped."""
    if column_name not in df.columns:
        return {"error": f"Column '{column_name}' not found."}

    if group_by and group_by in df.columns:
        grouped = df.groupby(group_by)[column_name].sum().dropna().round(2).to_dict()
        return {
            "operation": "calculate_sum_grouped",
            "column_name": column_name,
            "group_by": group_by,
            "sums": {str(k): float(v) for k, v in grouped.items()}
        }
    else:
        sum_val = round(float(df[column_name].dropna().sum()), 2)
        return {
            "operation": "calculate_sum",
            "column_name": column_name,
            "total_sum": sum_val
        }


def calculate_min_max(df, column_name, group_by=None):
    """Calculates min and max values of a column."""
    if column_name not in df.columns:
        return {"error": f"Column '{column_name}' not found."}

    series = df[column_name].dropna()
    if series.empty:
        return {"error": f"Column '{column_name}' is empty."}

    min_val = series.min()
    max_val = series.max()

    return {
        "operation": "calculate_min_max",
        "column_name": column_name,
        "min_value": float(min_val) if isinstance(min_val, (int, float, np.number)) else str(min_val),
        "max_value": float(max_val) if isinstance(max_val, (int, float, np.number)) else str(max_val)
    }


def group_and_aggregate(df, group_col, agg_col=None, agg_func="mean", sort="descending", limit=10):
    """Groups dataset by categorical column and performs aggregation."""
    if group_col not in df.columns:
        return {"error": f"Group column '{group_col}' not found."}

    agg_func = str(agg_func).lower()
    if agg_func not in ["mean", "sum", "count", "min", "max", "median"]:
        agg_func = "count"

    ascending = (sort.lower() == "ascending")

    if agg_func == "count" or not agg_col or agg_col not in df.columns:
        counts = df[group_col].value_counts(ascending=ascending).head(limit)
        results = {str(k): int(v) for k, v in counts.items()}
        metric_name = "Store Count" if "store" in group_col.lower() else "Count"
    else:
        grouped = df.groupby(group_col)[agg_col].agg(agg_func).dropna()
        if agg_func in ["mean", "sum", "median"]:
            grouped = grouped.round(2)
        grouped = grouped.sort_values(ascending=ascending).head(limit)
        results = {str(k): float(v) for k, v in grouped.items()}
        metric_name = f"{agg_func.capitalize()} of {agg_col}"

    return {
        "operation": "group_and_aggregate",
        "group_by": group_col,
        "aggregate_column": agg_col,
        "aggregation_function": agg_func,
        "metric_name": metric_name,
        "results": results
    }


def filter_dataset(df, column_name, operator, value):
    """Filters dataset based on a condition."""
    if column_name not in df.columns:
        return {"error": f"Column '{column_name}' not found."}

    try:
        if operator in [">", "gt"]:
            filtered = df[df[column_name] > float(value)]
        elif operator in [">=", "gte"]:
            filtered = df[df[column_name] >= float(value)]
        elif operator in ["<", "lt"]:
            filtered = df[df[column_name] < float(value)]
        elif operator in ["<=", "lte"]:
            filtered = df[df[column_name] <= float(value)]
        elif operator in ["==", "=", "eq"]:
            filtered = df[df[column_name].astype(str) == str(value)]
        else:
            filtered = df[df[column_name].astype(str).str.contains(str(value), case=False, na=False)]

        return {
            "operation": "filter_dataset",
            "column_name": column_name,
            "condition": f"{operator} {value}",
            "matching_rows": int(len(filtered)),
            "percentage_of_total": round((len(filtered) / len(df)) * 100, 2)
        }
    except Exception as e:
        return {"error": f"Failed to filter dataset: {str(e)}"}


def calculate_percentage(df, column_name):
    """Calculates frequency percentage of top categories."""
    if column_name not in df.columns:
        return {"error": f"Column '{column_name}' not found."}

    counts = df[column_name].value_counts(normalize=True) * 100
    res = {str(k): round(float(v), 2) for k, v in counts.head(10).items()}

    return {
        "operation": "calculate_percentage",
        "column_name": column_name,
        "percentages": res
    }


def calculate_correlation(df, col1=None, col2=None, semantic_measures=None):
    """Calculates Pearson correlation strictly for numeric measures."""
    num_cols = semantic_measures if semantic_measures else df.select_dtypes(include=["number"]).columns.tolist()
    if len(num_cols) < 2:
        return {"error": "Dataset requires at least 2 numeric measure columns for correlation."}

    if col1 and col2 and col1 in df.columns and col2 in df.columns:
        r_val = round(float(df[col1].corr(df[col2])), 4)
        return {
            "operation": "calculate_correlation",
            "column_1": col1,
            "column_2": col2,
            "correlation_r": r_val
        }
    else:
        corr_df = df[num_cols].corr().round(2).fillna(0)
        corr_matrix = corr_df.to_dict()

        # Find strongest positive and negative correlations
        unstack_corr = corr_df.unstack()
        unstack_corr = unstack_corr[unstack_corr.index.get_level_values(0) != unstack_corr.index.get_level_values(1)]
        
        strongest_pos = None
        strongest_neg = None

        if not unstack_corr.empty:
            pos_corr = unstack_corr[unstack_corr > 0]
            if not pos_corr.empty:
                max_pos_pair = pos_corr.idxmax()
                strongest_pos = {
                    "pair": [str(max_pos_pair[0]), str(max_pos_pair[1])],
                    "r": float(pos_corr.max())
                }

            neg_corr = unstack_corr[unstack_corr < 0]
            if not neg_corr.empty:
                min_neg_pair = neg_corr.idxmin()
                strongest_neg = {
                    "pair": [str(min_neg_pair[0]), str(min_neg_pair[1])],
                    "r": float(neg_corr.min())
                }

        return {
            "operation": "correlation_matrix",
            "matrix": {str(k): {str(k2): float(v2) for k2, v2 in v.items()} for k, v in corr_matrix.items()},
            "strongest_positive": strongest_pos,
            "strongest_negative": strongest_neg
        }


def detect_outliers(df, column_name=None, semantic_measures=None):
    """Detects IQR outliers exclusively for numeric measure columns."""
    num_cols = [column_name] if (column_name and column_name in df.columns) else (
        semantic_measures if semantic_measures else df.select_dtypes(include=["number"]).columns.tolist()
    )

    outlier_summary = {}
    for col in num_cols:
        series = df[col].dropna()
        if len(series) < 4:
            continue
        q1 = float(series.quantile(0.25))
        q3 = float(series.quantile(0.75))
        iqr = float(q3 - q1)
        if iqr == 0:
            continue

        fence_low = q1 - 1.5 * iqr
        fence_high = q3 + 1.5 * iqr

        outliers = series[(series < fence_low) | (series > fence_high)]
        cnt = int(len(outliers))
        if cnt > 0:
            outlier_summary[col] = {
                "count": cnt,
                "percentage": round((cnt / len(series)) * 100, 2),
                "lower_bound": round(fence_low, 2),
                "upper_bound": round(fence_high, 2),
                "sample_outliers": [float(v) for v in outliers.head(5).tolist()]
            }

    return {
        "operation": "detect_outliers",
        "results": outlier_summary
    }


def analyze_trend(df, time_col=None, num_col=None):
    """Analyzes metric changes over time."""
    date_cols = [time_col] if (time_col and time_col in df.columns) else [c for c in df.columns if "date" in str(c).lower()]
    num_cols = [num_col] if (num_col and num_col in df.columns) else df.select_dtypes(include=["number"]).columns.tolist()

    if not date_cols or not num_cols:
        return {"error": "Trend analysis requires both a Datetime column and a Numeric Measure column."}

    d_col = date_cols[0]
    n_col = num_cols[0]

    try:
        temp = df[[d_col, n_col]].dropna().copy()
        temp[d_col] = pd.to_datetime(temp[d_col], errors="coerce")
        temp = temp.dropna().sort_values(d_col)

        if len(temp) < 4:
            return {"error": "Insufficient dated records for trend calculation."}

        half = len(temp) // 2
        start_avg = round(float(temp[n_col].iloc[:half].mean()), 2)
        end_avg = round(float(temp[n_col].iloc[half:].mean()), 2)
        growth_pct = round(((end_avg - start_avg) / start_avg) * 100, 2) if start_avg > 0 else 0.0

        peak_idx = temp[n_col].idxmax()
        trough_idx = temp[n_col].idxmin()

        return {
            "operation": "analyze_trend",
            "time_column": d_col,
            "numeric_column": n_col,
            "start_period_avg": start_avg,
            "end_period_avg": end_avg,
            "percentage_change": growth_pct,
            "peak_value": float(temp[n_col].max()),
            "peak_date": str(temp.loc[peak_idx, d_col])[:10],
            "lowest_value": float(temp[n_col].min()),
            "lowest_date": str(temp.loc[trough_idx, d_col])[:10]
        }
    except Exception as e:
        return {"error": f"Trend analysis failed: {str(e)}"}


def find_top_categories(df, cat_col=None, num_col=None, top_n=5):
    """Finds top performing categories by row count or measure sum."""
    cat_cols = [cat_col] if (cat_col and cat_col in df.columns) else df.select_dtypes(include=["object", "category", "string"]).columns.tolist()
    
    if not cat_cols:
        return {"error": "No categorical column found."}

    c_col = cat_cols[0]
    if num_col and num_col in df.columns:
        grouped = df.groupby(c_col)[num_col].sum().dropna().sort_values(ascending=False).head(top_n)
        res = {str(k): float(v) for k, v in grouped.items()}
        metric_name = f"Total {num_col}"
    else:
        counts = df[c_col].value_counts().head(top_n)
        res = {str(k): int(v) for k, v in counts.items()}
        metric_name = "Store Count" if "store" in c_col.lower() else "Count"

    return {
        "operation": "find_top_categories",
        "category_column": c_col,
        "metric_name": metric_name,
        "top_categories": res
    }


def analyze_geographic_distribution(df, location_col=None):
    """Analyzes distribution of records across geographic dimensions (Country/City/State)."""
    cat_cols = [c for c in df.columns if any(k in str(c).lower() for k in ["country", "city", "state", "region"])]
    target_col = location_col if (location_col and location_col in df.columns) else (cat_cols[0] if cat_cols else df.columns[0])

    counts = df[target_col].value_counts().head(10)
    total = len(df)

    dist = {}
    for k, v in counts.items():
        dist[str(k)] = {
            "count": int(v),
            "percentage": round((int(v) / total) * 100, 2)
        }

    return {
        "operation": "analyze_geographic_distribution",
        "location_column": target_col,
        "total_records": total,
        "distinct_locations": int(df[target_col].nunique()),
        "top_distribution": dist
    }


# Tool Dispatcher Registry
TOOL_REGISTRY = {
    "summarize_dataset": summarize_dataset,
    "summarize_column": summarize_column,
    "calculate_average": calculate_average,
    "calculate_sum": calculate_sum,
    "calculate_min_max": calculate_min_max,
    "group_and_aggregate": group_and_aggregate,
    "filter_dataset": filter_dataset,
    "calculate_percentage": calculate_percentage,
    "calculate_correlation": calculate_correlation,
    "detect_outliers": detect_outliers,
    "analyze_trend": analyze_trend,
    "find_top_categories": find_top_categories,
    "analyze_geographic_distribution": analyze_geographic_distribution,
    "detect_anomalies": detect_anomalies,
    "calculate_correlation_matrix": calculate_correlation_matrix,
    "analyze_time_series": analyze_time_series,
    "analyze_geography": analyze_geography
}


# ==========================================
# 2. SEMANTIC GUARDRAILS & INTENT ROUTER
# ==========================================

def validate_and_route_question(df, question, conversation_history=None):
    """
    Evaluates question intent and column semantics BEFORE executing calculations.
    Intercepts semantically invalid requests (e.g. SUM of Longitude/Latitude or MAX of Store Number)
    and returns a professional explanation with dataset-tailored alternatives.
    """
    sem = classify_dataset_columns(df)
    sem_map = sem["semantic_map"]
    q_lower = question.lower().strip()

    lat_cols = sem["geographic_columns"]
    id_cols = sem["identifier_columns"]
    cat_cols = sem["categorical_columns"]
    num_measures = sem["numeric_measures"]

    is_sum_op = any(k in q_lower for k in ["total", "sum", "highest total", "summing", "cumulative"])
    is_max_op = any(k in q_lower for k in ["highest", "max", "maximum", "largest"])
    is_avg_op = any(k in q_lower for k in ["average", "mean", "avg"])
    is_count_op = any(k in q_lower for k in ["how many", "count", "most stores", "most", "number of stores", "store count"])
    is_geo_dist = any(k in q_lower for k in ["geographic distribution", "distribution of stores", "where are", "geographic spread", "location distribution", "map"])

    # Resolve Contextual Queries ("What about the second highest?", "Show that as a chart")
    if ("second highest" in q_lower or "2nd highest" in q_lower or "runner up" in q_lower) and conversation_history:
        last_turn = conversation_history[-1]
        last_tool_res = last_turn.get("tool_result", {})
        res_dict = (
            last_tool_res.get("results") or 
            last_tool_res.get("counts") or 
            last_tool_res.get("averages") or 
            last_tool_res.get("sums") or 
            last_tool_res.get("top_categories")
        )
        if res_dict and isinstance(res_dict, dict):
            keys = list(res_dict.keys())
            if len(keys) >= 2:
                second_k = keys[1]
                second_v = res_dict[second_k]
                group_col = last_tool_res.get("group_by") or last_tool_res.get("group_column") or "Category"
                answer = f"### Answer\n\n**{second_k}** ranks #2 in **{group_col}** with **{second_v:,.2f}**.\n\n### Breakdown\n\n1. {keys[0]} — {res_dict[keys[0]]:,.2f}\n2. **{second_k}** — **{second_v:,.2f}**\n3. {keys[2] if len(keys) > 2 else ''}\n\n### Insight\n\n{second_k} is the second highest performing entry in the previous {group_col} analysis."
                return {
                    "is_valid": True,
                    "answer": answer,
                    "tool_used": "context_resolution",
                    "tool_result": {"second_place": {second_k: second_v}, "results": res_dict, "group_by": group_col},
                    "mode": "semantic_context_resolution"
                }

    if ("chart" in q_lower or "plot" in q_lower or "show that" in q_lower) and conversation_history:
        last_turn = conversation_history[-1]
        last_tool_res = last_turn.get("tool_result", {})
        res_dict = (
            last_tool_res.get("results") or 
            last_tool_res.get("counts") or 
            last_tool_res.get("averages") or 
            last_tool_res.get("sums") or 
            last_tool_res.get("percentages") or 
            last_tool_res.get("top_categories")
        )
        group_col = last_tool_res.get("group_by") or last_tool_res.get("group_column") or "Category"
        if res_dict and isinstance(res_dict, dict):
            chart_spec = {
                "id": f"chart_context_{group_col}",
                "title": f"{group_col} Chart View",
                "type": "bar",
                "data": [{
                    "x": list(res_dict.keys())[:10],
                    "y": list(res_dict.values())[:10],
                    "type": "bar",
                    "marker": {"color": "#06b6d4"}
                }],
                "layout": {
                    "title": f"Distribution by {group_col}",
                    "xaxis": {"title": group_col},
                    "yaxis": {"title": "Value"}
                }
            }
            answer = f"### Answer\n\nI have generated a bar chart visualizing the **{group_col}** breakdown from our previous analysis."
            return {
                "is_valid": True,
                "answer": answer,
                "tool_used": "context_chart_generation",
                "tool_result": last_tool_res,
                "chart": chart_spec,
                "mode": "semantic_context_resolution"
            }

    # A. SUM of Longitude or Latitude Guardrail
    target_geo = next((c for c in lat_cols if str(c).lower() in q_lower), None)
    if target_geo and (is_sum_op or (is_max_op and "total" in q_lower)):
        brand_col = next((c for c in cat_cols if "brand" in str(c).lower()), cat_cols[0] if cat_cols else "Category")
        country_col = next((c for c in cat_cols if "country" in str(c).lower() or "city" in str(c).lower()), None)

        suggestions = []
        suggestions.append(f"• Which {brand_col} has the most stores?")
        if country_col:
            suggestions.append(f"• Which {country_col} has the most stores?")
        suggestions.append(f"• What is the average {target_geo.lower()} by {brand_col}?")
        suggestions.append("• Show the geographic distribution of stores.")

        answer = (
            f"### Why this isn't dataframe-meaningful\n\n"
            f"**{target_geo}** is a geographic coordinate, so summing {target_geo.lower()} values across stores is not a meaningful business metric.\n\n"
            f"### Try instead\n\n" +
            "\n".join(suggestions)
        )
        return {
            "is_valid": False,
            "answer": answer,
            "tool_used": "semantic_validation_guard",
            "relevant_columns": [target_geo],
            "mode": "semantic_guardrail"
        }

    # B. MAX/SUM on Identifier Guardrail
    target_id = next((c for c in id_cols if str(c).lower() in q_lower), None)
    if target_id and (is_max_op or is_sum_op) and not num_measures:
        brand_col = next((c for c in cat_cols if "brand" in str(c).lower()), cat_cols[0] if cat_cols else "Category")

        suggestions = [
            f"• Which {brand_col} has the most stores?",
            f"• How many stores does each {brand_col} have?",
            "• Show the geographic distribution of stores."
        ]

        answer = (
            f"### Why this isn't dataframe-meaningful\n\n"
            f"**{target_id}** is a unique identifier rather than a measurable performance metric. "
            f"Comparing or aggregating store numbers does not measure performance.\n\n"
            f"### Try instead\n\n" +
            "\n".join(suggestions)
        )
        return {
            "is_valid": False,
            "answer": answer,
            "tool_used": "semantic_validation_guard",
            "relevant_columns": [target_id],
            "mode": "semantic_guardrail"
        }

    # C. Handle Store Count questions ("Which Brand has the most stores?", "Which Country has the most stores?")
    if is_count_op or "most stores" in q_lower:
        group_col = next((c for c in cat_cols if str(c).lower() in q_lower), None)
        if not group_col:
            group_col = next((c for c in cat_cols if any(k in str(c).lower() for k in ["brand", "country", "city", "department", "category"])), cat_cols[0] if cat_cols else None)

        if group_col:
            counts = df[group_col].value_counts().head(10)
            top_name = str(counts.index[0]) if not counts.empty else "N/A"
            top_val = int(counts.iloc[0]) if not counts.empty else 0

            tool_res = {
                "operation": "group_and_aggregate",
                "group_by": group_col,
                "counts": {str(k): int(v) for k, v in counts.items()},
                "results": {str(k): int(v) for k, v in counts.items()}
            }

            breakdown_lines = [f"{idx+1}. **{k}** — {v:,} stores" for idx, (k, v) in enumerate(counts.head(5).items())]
            total_sum = len(df)
            pct = round((top_val / total_sum) * 100, 1) if total_sum > 0 else 0

            answer = (
                f"### Answer\n\n"
                f"**{top_name}** has the most stores in **{group_col}** with **{top_val:,} stores**.\n\n"
                f"### Breakdown\n\n" +
                "\n".join(breakdown_lines) +
                f"\n\n### Insight\n\n"
                f"**{top_name}** accounts for approximately **{pct}%** of all recorded locations."
            )
            return {
                "is_valid": True,
                "answer": answer,
                "tool_used": "group_and_aggregate",
                "tool_result": tool_res,
                "relevant_columns": [group_col],
                "mode": "semantic_routing"
            }

    # D. Handle Geographic Distribution ("Show the geographic distribution of stores.")
    if is_geo_dist:
        loc_col = next((c for c in cat_cols if any(k in str(c).lower() for k in ["country", "city", "state", "region"])), cat_cols[0] if cat_cols else None)
        if loc_col:
            tool_res = analyze_geographic_distribution(df, loc_col)
            top_dist = tool_res.get("top_distribution", {})

            breakdown_lines = [f"{idx+1}. **{k}** — {v['count']:,} stores ({v['percentage']}%)" for idx, (k, v) in enumerate(top_dist.items())]

            answer = (
                f"### Answer\n\n"
                f"Analyzed geographic distribution across **{tool_res.get('distinct_locations'):,} {loc_col}s** for a total of **{len(df):,} store records**.\n\n"
                f"### Breakdown\n\n" +
                "\n".join(breakdown_lines) +
                f"\n\n### Insight\n\n"
                f"Store density is highest in the top location listed above."
            )
            return {
                "is_valid": True,
                "answer": answer,
                "tool_used": "analyze_geographic_distribution",
                "tool_result": tool_res,
                "relevant_columns": [loc_col] + lat_cols,
                "mode": "semantic_routing"
            }

    # E. Handle MEAN(Longitude) / AVERAGE(Latitude) by Brand
    if is_avg_op and target_geo:
        group_col = next((c for c in cat_cols if str(c).lower() in q_lower), None)
        if not group_col:
            group_col = next((c for c in cat_cols if any(k in str(c).lower() for k in ["brand", "country", "city"])), cat_cols[0] if cat_cols else None)

        if group_col:
            tool_res = calculate_average(df, column_name=target_geo, group_by=group_col)
            averages = tool_res.get("averages", {})

            breakdown_lines = [f"{idx+1}. **{k}** — {v:,.4f}°" for idx, (k, v) in enumerate(list(averages.items())[:5])]

            answer = (
                f"### Answer\n\n"
                f"Calculated average **{target_geo}** (geographic centroid coordinate) grouped by **{group_col}**.\n\n"
                f"### Breakdown\n\n" +
                "\n".join(breakdown_lines) +
                f"\n\n### Insight\n\n"
                f"Average {target_geo.lower()} represents the central geographic coordinate for stores under each {group_col.lower()}."
            )
            return {
                "is_valid": True,
                "answer": answer,
                "tool_used": "calculate_average",
                "tool_result": tool_res,
                "relevant_columns": [target_geo, group_col],
                "mode": "semantic_routing"
            }

    return {"is_valid": True, "proceed_to_standard_nlp": True}


# ==========================================
# 3. AI ANALYST CORE QUESTION HANDLER
# ==========================================

def ask_ai_analyst(df, question, conversation_history=None):
    """
    Main entry point for AI Data Analyst:
    1. Question Understanding & Guardrail check
    2. Intent & Tool Selection (Gemini API or Deterministic Local Engine)
    3. Deterministic Pandas Execution
    4. Empirical Result Validation
    5. Natural Language Explanation Synthesis
    """
    # 1. Semantic Guardrails & Routing Check
    guardrail_res = validate_and_route_question(df, question, conversation_history)
    if not guardrail_res.get("proceed_to_standard_nlp", False):
        return guardrail_res

    semantic_info = classify_dataset_columns(df)
    conn_info = check_gemini_connection()

    # 2. Gemini Analytical Plan or Local Fallback Plan
    plan = None
    if conn_info["connected"]:
        plan = generate_analytical_plan(question, semantic_info, conversation_history)

    # If Gemini returned plan, execute selected Pandas tool
    if plan and plan.get("tool_name") in TOOL_REGISTRY:
        tool_name = plan["tool_name"]
        kwargs = plan.get("kwargs", {})
        rel_cols = plan.get("relevant_columns", [])

        # Validate that kwargs match actual dataset columns
        validated_kwargs = {}
        for k, v in kwargs.items():
            if isinstance(v, str) and v in df.columns:
                validated_kwargs[k] = v
            elif isinstance(v, (int, float, list, bool)):
                validated_kwargs[k] = v

        try:
            tool_res = TOOL_REGISTRY[tool_name](df, **validated_kwargs)
        except Exception as e:
            logger.error(f"Error running Gemini selected tool {tool_name}: {e}")
            tool_name = "summarize_dataset"
            tool_res = summarize_dataset(df)

        explanation = synthesize_explanation(question, tool_name, tool_res, semantic_info, conversation_history)
        if explanation:
            return {
                "is_valid": True,
                "answer": explanation,
                "tool_used": tool_name,
                "tool_result": tool_res,
                "relevant_columns": rel_cols,
                "mode": "gemini_pandas_agent"
            }

    # 3. Local Deterministic NLP Router (Fallback if Gemini offline or returned empty)
    answer, tool_res, tool_name, rel_cols = local_nlp_router(df, question, semantic_info)
    return {
        "is_valid": True,
        "answer": answer,
        "tool_used": tool_name,
        "tool_result": tool_res,
        "relevant_columns": rel_cols,
        "mode": "local_pandas_engine"
    }


def local_nlp_router(df, question, semantic_info):
    """
    Deterministic keyword & semantic pattern matcher if Gemini API is offline.
    """
    q_lower = question.lower()
    num_measures = semantic_info.get("numeric_measures", [])
    cat_cols = semantic_info.get("categorical_columns", [])
    date_cols = semantic_info.get("datetime_columns", [])

    matched_num = next((c for c in num_measures if c.lower() in q_lower), num_measures[0] if num_measures else None)
    matched_cat = next((c for c in cat_cols if c.lower() in q_lower), cat_cols[0] if cat_cols else None)
    matched_date = next((c for c in date_cols if c.lower() in q_lower), date_cols[0] if date_cols else None)

    if any(k in q_lower for k in ["highest", "top", "best", "most"]):
        if matched_cat and matched_num:
            tool_res = group_and_aggregate(df, group_col=matched_cat, agg_col=matched_num, agg_func="sum")
            results = tool_res.get("results", {})
            top_k = list(results.keys())[0] if results else "N/A"
            top_v = list(results.values())[0] if results else 0

            breakdown = [f"{i+1}. **{k}** — {v:,.2f}" for i, (k, v) in enumerate(list(results.items())[:5])]

            answer = (
                f"### Answer\n\n"
                f"**{top_k}** has the highest total **{matched_num}** with **{top_v:,.2f}**.\n\n"
                f"### Breakdown\n\n" +
                "\n".join(breakdown) +
                f"\n\n### Insight\n\n"
                f"'{top_k}' is the leading category in total {matched_num}."
            )
            return answer, tool_res, "group_and_aggregate", [matched_cat, matched_num]

        elif matched_num:
            tool_res = calculate_min_max(df, column_name=matched_num)
            max_v = tool_res.get("max_value", 0)
            answer = f"### Answer\n\nThe maximum value for **{matched_num}** is **{max_v:,.2f}**."
            return answer, tool_res, "calculate_min_max", [matched_num]

    if "average" in q_lower or "mean" in q_lower:
        if matched_cat and matched_num:
            tool_res = calculate_average(df, column_name=matched_num, group_by=matched_cat)
            averages = tool_res.get("averages", {})
            breakdown = [f"{i+1}. **{k}** — {v:,.2f}" for i, (k, v) in enumerate(list(averages.items())[:5])]
            answer = (
                f"### Answer\n\nCalculated average **{matched_num}** grouped by **{matched_cat}**.\n\n"
                f"### Breakdown\n\n" +
                "\n".join(breakdown) +
                f"\n\n### Insight\n\nComparison of mean values across top categories."
            )
            return answer, tool_res, "calculate_average", [matched_cat, matched_num]
        elif matched_num:
            tool_res = calculate_average(df, column_name=matched_num)
            avg_v = tool_res.get("average", 0)
            answer = f"### Answer\n\nThe overall average **{matched_num}** is **{avg_v:,.2f}**."
            return answer, tool_res, "calculate_average", [matched_num]

    if "correlation" in q_lower or "relationship" in q_lower:
        tool_res = calculate_correlation(df, semantic_measures=num_measures)
        pos = tool_res.get("strongest_positive")
        pos_str = f"{pos['pair'][0]} & {pos['pair'][1]} (r = {pos['r']})" if pos else "None"
        answer = (
            f"### Answer\n\nAnalyzed correlation matrix across numerical measures.\n\n"
            f"### Breakdown\n\n• Strongest Positive Correlation: **{pos_str}**\n\n"
            f"### Insight\n\nCorrelation coefficients reflect statistical association without asserting direct causation."
        )
        return answer, tool_res, "calculate_correlation", num_measures[:2]

    if "outlier" in q_lower or "unusual" in q_lower:
        tool_res = detect_outliers(df, column_name=matched_num, semantic_measures=num_measures)
        results = tool_res.get("results", {})
        breakdown = [f"• **{col}**: {info['count']} outliers ({info['percentage']}%)" for col, info in results.items()]
        answer = (
            f"### Answer\n\nIdentified statistical IQR outliers across numeric measures.\n\n"
            f"### Breakdown\n\n" +
            ("\n".join(breakdown) if breakdown else "No major outliers detected.") +
            f"\n\n### Insight\n\nOutliers lie beyond 1.5x IQR from quartile boundaries."
        )
        return answer, tool_res, "detect_outliers", [matched_num] if matched_num else num_measures

    # Default summary fallback
    tool_res = summarize_dataset(df)
    answer = f"### Answer\n\nThe dataset contains **{tool_res.get('rows'):,}** rows and **{tool_res.get('columns')}** columns."
    return answer, tool_res, "summarize_dataset", [str(c) for c in df.columns]


# ==========================================
# 4. SMART QUESTION SUGGESTION GENERATOR
# ==========================================

def generate_smart_question_suggestions(df):
    """
    Generates dataset-tailored suggested questions based on detected semantic schema.
    No hardcoded columns for a single dataset.
    """
    sem = classify_dataset_columns(df)
    sem_map = sem["semantic_map"]

    brand_col = next((c for c in df.columns if "brand" in str(c).lower()), None)
    country_col = next((c for c in df.columns if "country" in str(c).lower()), None)
    city_col = next((c for c in df.columns if "city" in str(c).lower()), None)
    has_geo = len(sem["geographic_columns"]) >= 2

    prod_col = next((c for c in df.columns if any(k in str(c).lower() for k in ["product", "item", "sku", "category"])), None)
    sales_col = next((c for c in sem["numeric_measures"] if any(k in str(c).lower() for k in ["sales", "revenue", "amount"])), None)
    profit_col = next((c for c in sem["numeric_measures"] if any(k in str(c).lower() for k in ["profit", "margin", "earnings"])), None)
    region_col = next((c for c in sem["categorical_columns"] if any(k in str(c).lower() for k in ["region", "state", "department", "territory"])), None)
    date_col = sem["datetime_columns"][0] if sem["datetime_columns"] else None

    suggestions = []

    # Store / Location Dataset Pattern
    if brand_col or country_col or has_geo:
        if brand_col:
            suggestions.append(f"Which {brand_col} has the most stores?")
        if country_col:
            suggestions.append(f"Which {country_col} has the most stores?")
        if brand_col:
            suggestions.append(f"How many stores does each {brand_col} have?")
        if city_col:
            suggestions.append(f"Which {city_col}s have the most stores?")
        if has_geo:
            suggestions.append("Show the geographic distribution of stores.")
            if brand_col and sem["geographic_columns"]:
                suggestions.append(f"What is the average {sem['geographic_columns'][0].lower()} by {brand_col}?")

    # Sales / Business Performance Dataset Pattern
    elif sales_col or prod_col or profit_col:
        if prod_col and sales_col:
            suggestions.append(f"Which {prod_col} generates the highest total {sales_col}?")
        if region_col and sales_col:
            suggestions.append(f"Which {region_col} has the highest total {sales_col}?")
        if date_col and sales_col:
            suggestions.append(f"What is the trend of {sales_col} over time?")
        if region_col and profit_col:
            suggestions.append(f"Which {region_col} has the highest average {profit_col}?")
        if sales_col and profit_col:
            suggestions.append(f"Show the relationship between {sales_col} and {profit_col}.")
        if sales_col:
            suggestions.append(f"Show unusual {sales_col} values.")

    # Generic Fallback Suggestions
    if len(suggestions) < 5:
        if sem["categorical_columns"]:
            suggestions.append(f"Which {sem['categorical_columns'][0]} has the highest frequency?")
        if sem["numeric_measures"]:
            suggestions.append(f"What is the average {sem['numeric_measures'][0]}?")
            suggestions.append(f"Show unusual {sem['numeric_measures'][0]} values.")
        if len(sem["numeric_measures"]) >= 2:
            suggestions.append(f"Show the relationship between {sem['numeric_measures'][0]} and {sem['numeric_measures'][1]}.")

    return suggestions[:6]
