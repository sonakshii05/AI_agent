import os
import json
import re
import pandas as pd
import numpy as np

try:
    import google.generativeai as genai
    HAS_GEMINI = True
except ImportError:
    HAS_GEMINI = False


# ==========================================
# 1. LOCAL PANDAS ANALYTICAL TOOLS
# ==========================================

def summarize_dataset(df):
    """Returns dataset dimensions, column names, and data types."""
    return {
        "operation": "summarize_dataset",
        "rows": int(len(df)),
        "columns": int(df.shape[1]),
        "column_names": [str(c) for c in df.columns],
        "missing_cells": int(df.isnull().sum().sum()),
        "duplicate_rows": int(df.duplicated().sum())
    }


def summarize_column(df, column_name):
    """Calculates comprehensive statistics for a single column."""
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
    """Calculates average of a numeric column, optionally grouped by another column."""
    if column_name not in df.columns:
        return {"error": f"Column '{column_name}' not found."}

    if group_by and group_by in df.columns:
        grouped = df.groupby(group_by)[column_name].mean().dropna().round(2).to_dict()
        return {
            "operation": "calculate_average_grouped",
            "column_name": column_name,
            "group_by": group_by,
            "averages": {str(k): float(v) for k, v in grouped.items()}
        }
    else:
        avg_val = round(float(df[column_name].dropna().mean()), 2)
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


def group_and_aggregate(df, group_col, agg_col, agg_func="mean"):
    """Groups dataset by categorical column and performs dynamic aggregation."""
    if group_col not in df.columns or agg_col not in df.columns:
        return {"error": "Invalid group or aggregate column."}

    agg_func = agg_func.lower()
    if agg_func not in ["mean", "sum", "count", "min", "max", "median"]:
        agg_func = "mean"

    grouped = df.groupby(group_col)[agg_col].agg(agg_func).dropna().round(2).sort_values(ascending=False).head(10)
    return {
        "operation": "group_and_aggregate",
        "group_by": group_col,
        "aggregate_column": agg_col,
        "aggregation_function": agg_func,
        "results": {str(k): float(v) for k, v in grouped.items()}
    }


def filter_dataset(df, column_name, operator, value):
    """Filters dataset based on a condition and returns summary of matching rows."""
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


def calculate_percentage(df, column_name, category=None):
    """Calculates frequency or share percentage of categories."""
    if column_name not in df.columns:
        return {"error": f"Column '{column_name}' not found."}

    counts = df[column_name].value_counts(normalize=True) * 100
    res = {str(k): round(float(v), 2) for k, v in counts.head(5).items()}

    return {
        "operation": "calculate_percentage",
        "column_name": column_name,
        "percentages": res
    }


def calculate_correlation(df, col1=None, col2=None):
    """Calculates Pearson correlation between numeric columns."""
    num_cols = df.select_dtypes(include=["number"]).columns.tolist()
    if len(num_cols) < 2:
        return {"error": "Dataset must contain at least 2 numeric columns for correlation."}

    if col1 and col2 and col1 in df.columns and col2 in df.columns:
        r_val = round(float(df[col1].corr(df[col2])), 4)
        return {
            "operation": "calculate_correlation",
            "column_1": col1,
            "column_2": col2,
            "correlation_r": r_val
        }
    else:
        corr_matrix = df[num_cols].corr().round(2).to_dict()
        return {
            "operation": "correlation_matrix",
            "matrix": {str(k): {str(k2): float(v2) for k2, v2 in v.items()} for k, v in corr_matrix.items()}
        }


def detect_outliers(df, column_name=None):
    """Identifies statistical IQR outliers in numeric columns."""
    num_cols = [column_name] if (column_name and column_name in df.columns) else df.select_dtypes(include=["number"]).columns.tolist()
    
    outlier_summary = {}
    for col in num_cols:
        series = df[col].dropna()
        if len(series) < 4:
            continue
        q1 = series.quantile(0.25)
        q3 = series.quantile(0.75)
        iqr = q3 - q1
        outliers = series[(series < q1 - 1.5 * iqr) | (series > q3 + 1.5 * iqr)]
        outlier_summary[col] = {
            "count": int(len(outliers)),
            "sample_outliers": [float(v) for v in outliers.head(5).tolist()]
        }

    return {
        "operation": "detect_outliers",
        "results": outlier_summary
    }


def analyze_trend(df, time_col=None, num_col=None):
    """Analyzes metric change over time if datetime columns exist."""
    date_cols = [time_col] if (time_col and time_col in df.columns) else [c for c in df.columns if any(k in str(c).lower() for k in ["date", "time", "year"])]
    num_cols = [num_col] if (num_col and num_col in df.columns) else df.select_dtypes(include=["number"]).columns.tolist()

    if not date_cols or not num_cols:
        return {"error": "Trend analysis requires both a Date column and a Numeric column."}

    d_col = date_cols[0]
    n_col = num_cols[0]

    try:
        temp = df[[d_col, n_col]].dropna().copy()
        temp[d_col] = pd.to_datetime(temp[d_col], errors="coerce")
        temp = temp.dropna().sort_values(d_col)

        half = len(temp) // 2
        start_avg = round(float(temp[n_col].iloc[:half].mean()), 2)
        end_avg = round(float(temp[n_col].iloc[half:].mean()), 2)
        growth_pct = round(((end_avg - start_avg) / start_avg) * 100, 2) if start_avg > 0 else 0.0

        return {
            "operation": "analyze_trend",
            "time_column": d_col,
            "numeric_column": n_col,
            "start_period_avg": start_avg,
            "end_period_avg": end_avg,
            "percentage_change": growth_pct
        }
    except Exception as e:
        return {"error": f"Trend analysis failed: {str(e)}"}


def find_top_categories(df, cat_col=None, num_col=None, top_n=5):
    """Finds top performing categories by count or numeric sum."""
    cat_cols = [cat_col] if (cat_col and cat_col in df.columns) else df.select_dtypes(include=["object", "category", "string"]).columns.tolist()
    num_cols = [num_col] if (num_col and num_col in df.columns) else df.select_dtypes(include=["number"]).columns.tolist()

    if not cat_cols:
        return {"error": "No categorical column found."}

    c_col = cat_cols[0]
    if num_cols:
        n_col = num_cols[0]
        grouped = df.groupby(c_col)[n_col].sum().dropna().sort_values(ascending=False).head(top_n)
        res = {str(k): float(v) for k, v in grouped.items()}
        metric_name = f"Total {n_col}"
    else:
        counts = df[c_col].value_counts().head(top_n)
        res = {str(k): int(v) for k, v in counts.items()}
        metric_name = "Count"

    return {
        "operation": "find_top_categories",
        "category_column": c_col,
        "metric_name": metric_name,
        "top_categories": res
    }


# Tool Dispatcher Map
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
    "find_top_categories": find_top_categories
}


# ==========================================
# 2. LOCAL DETERMINISTIC NLP FALLBACK ROUTER
# ==========================================

def local_nlp_router(df, question):
    """Matches user question keywords against column names and operations if Gemini API is offline."""
    q_lower = question.lower()
    columns = [str(c) for c in df.columns]
    num_cols = df.select_dtypes(include=["number"]).columns.astype(str).tolist()
    cat_cols = df.select_dtypes(include=["object", "category", "string"]).columns.astype(str).tolist()

    # Find relevant column mentioned in the question
    matched_num = next((c for c in num_cols if c.lower() in q_lower), num_cols[0] if num_cols else None)
    matched_cat = next((c for c in cat_cols if c.lower() in q_lower), cat_cols[0] if cat_cols else None)

    if "highest" in q_lower or "top" in q_lower or "best" in q_lower or "most" in q_lower:
        if matched_cat and matched_num:
            tool_res = group_and_aggregate(df, group_col=matched_cat, agg_col=matched_num, agg_func="sum")
            top_k = list(tool_res.get("results", {}).keys())[0] if tool_res.get("results") else "N/A"
            top_v = list(tool_res.get("results", {}).values())[0] if tool_res.get("results") else 0
            answer = f"The top performing category in '{matched_cat}' for '{matched_num}' is **{top_k}** with a total of **{top_v:,.2f}**."
            return answer, tool_res, "group_and_aggregate", [matched_cat, matched_num]
        elif matched_num:
            tool_res = calculate_min_max(df, column_name=matched_num)
            answer = f"The maximum value for **{matched_num}** is **{tool_res.get('max_value'):,.2f}**."
            return answer, tool_res, "calculate_min_max", [matched_num]

    if "average" in q_lower or "mean" in q_lower:
        if matched_cat and matched_num:
            tool_res = calculate_average(df, column_name=matched_num, group_by=matched_cat)
            answer = f"Calculated average **{matched_num}** grouped by **{matched_cat}**: {json.dumps(tool_res.get('averages'))}."
            return answer, tool_res, "calculate_average", [matched_cat, matched_num]
        elif matched_num:
            tool_res = calculate_average(df, column_name=matched_num)
            answer = f"The overall average **{matched_num}** is **{tool_res.get('average'):,.2f}**."
            return answer, tool_res, "calculate_average", [matched_num]

    if "correlation" in q_lower or "relationship" in q_lower:
        tool_res = calculate_correlation(df)
        answer = f"Correlation matrix analyzed across numerical columns: {json.dumps(tool_res.get('matrix'))}."
        return answer, tool_res, "calculate_correlation", num_cols[:2]

    if "outlier" in q_lower or "unusual" in q_lower:
        tool_res = detect_outliers(df, column_name=matched_num)
        answer = f"Outlier audit performed: {json.dumps(tool_res.get('results'))}."
        return answer, tool_res, "detect_outliers", [matched_num] if matched_num else num_cols

    if "missing" in q_lower or "null" in q_lower:
        tool_res = summarize_dataset(df)
        answer = f"Dataset contains a total of **{tool_res.get('missing_cells')}** missing cells across **{tool_res.get('rows')}** rows."
        return answer, tool_res, "summarize_dataset", []

    # Default overview fallback
    tool_res = summarize_dataset(df)
    answer = f"The dataset contains **{tool_res.get('rows')}** rows and **{tool_res.get('columns')}** columns: {', '.join(columns)}."
    return answer, tool_res, "summarize_dataset", columns


from services.semantic_classifier import classify_dataset_columns


def validate_and_route_question(df, question):
    """
    Evaluates question intent and column semantics BEFORE executing calculations.
    Intercepts semantically invalid requests (e.g. SUM of Longitude/Latitude or MAX of Store Number)
    and returns a professional explanation with dataset-tailored alternatives.
    """
    sem = classify_dataset_columns(df)
    sem_map = sem["semantic_map"]
    q_lower = question.lower()

    lat_cols = [c for c, t in sem_map.items() if t == "latitude"]
    lng_cols = [c for c, t in sem_map.items() if t == "longitude"]
    id_cols = [c for c, t in sem_map.items() if t == "identifier"]
    cat_cols = [c for c, t in sem_map.items() if t in ["categorical", "address", "postcode", "text"]]
    num_measures = sem["numeric_measures"]

    is_sum_op = any(k in q_lower for k in ["total", "sum", "highest total", "summing", "cumulative"])
    is_max_op = any(k in q_lower for k in ["highest", "max", "maximum", "largest"])
    is_avg_op = any(k in q_lower for k in ["average", "mean", "avg"])
    is_count_op = any(k in q_lower for k in ["how many", "count", "most stores", "most", "number of stores", "store count"])
    is_geo_dist = any(k in q_lower for k in ["geographic distribution", "distribution of stores", "where are", "geographic spread", "location distribution", "map"])

    # A. Check if question asks for SUM/TOTAL of Longitude or Latitude
    target_geo = next((c for c in (lng_cols + lat_cols) if str(c).lower() in q_lower), None)
    if target_geo and (is_sum_op or (is_max_op and "total" in q_lower)):
        brand_col = next((c for c in cat_cols if "brand" in str(c).lower()), cat_cols[0] if cat_cols else "category")
        country_col = next((c for c in cat_cols if "country" in str(c).lower() or "city" in str(c).lower()), None)

        suggestions = []
        suggestions.append(f"• Which {brand_col} has the most stores?")
        if country_col:
            suggestions.append(f"• Which {country_col} has the most stores?")
        suggestions.append(f"• What is the average {target_geo.lower()} by {brand_col}?")
        suggestions.append("• Show the geographic distribution of stores.")

        answer = (
            f"**{target_geo}** is a geographic coordinate, so summing {target_geo.lower()} values across stores is not a meaningful business performance metric.\n\n"
            f"If you want to analyze store location or performance, here are meaningful alternatives:\n" +
            "\n".join(suggestions)
        )
        return {
            "is_valid": False,
            "answer": answer,
            "tool_used": "semantic_validation_guard",
            "relevant_columns": [target_geo],
            "mode": "semantic_guardrail"
        }

    # B. Check if question asks for MAX/HIGHEST on Identifier (e.g. "Which store has highest Store Number?")
    target_id = next((c for c in id_cols if str(c).lower() in q_lower), None)
    if target_id and (is_max_op or is_sum_op) and not num_measures:
        brand_col = next((c for c in cat_cols if "brand" in str(c).lower()), cat_cols[0] if cat_cols else "category")

        suggestions = [
            f"• Which {brand_col} has the most stores?",
            f"• How many stores does each {brand_col} have?",
            "• Show the geographic distribution of stores."
        ]

        answer = (
            f"**{target_id}** is a unique identifier rather than a measurable performance metric. "
            f"Comparing or aggregating store numbers does not measure performance.\n\n"
            f"I can instead help you analyze store volume or geographic reach:\n" +
            "\n".join(suggestions)
        )
        return {
            "is_valid": False,
            "answer": answer,
            "tool_used": "semantic_validation_guard",
            "relevant_columns": [target_id],
            "mode": "semantic_guardrail"
        }

    # C. Handle Store Count questions ("Which Brand has the most stores?", "How many stores does each Brand have?", "Which Country has the most stores?")
    if is_count_op or "most stores" in q_lower:
        group_col = next((c for c in cat_cols if str(c).lower() in q_lower), None)
        if not group_col:
            group_col = next((c for c in cat_cols if any(k in str(c).lower() for k in ["brand", "country", "city", "department"])), cat_cols[0] if cat_cols else None)

        if group_col:
            counts = df[group_col].value_counts().head(10)
            top_name = str(counts.index[0]) if not counts.empty else "N/A"
            top_val = int(counts.iloc[0]) if not counts.empty else 0

            tool_res = {
                "operation": "count_stores_by_group",
                "group_column": group_col,
                "counts": {str(k): int(v) for k, v in counts.items()}
            }

            answer = (
                f"Based on total store count, **{top_name}** leads in **{group_col}** with **{top_val:,} stores**.\n\n"
                f"**Top Breakdown by {group_col}:**\n" +
                "\n".join([f"• **{k}**: {v:,} stores" for k, v in counts.head(5).items()])
            )
            return {
                "is_valid": True,
                "answer": answer,
                "tool_used": "find_top_categories",
                "tool_result": tool_res,
                "relevant_columns": [group_col],
                "mode": "semantic_routing"
            }

    # D. Handle Geographic Distribution ("Show the geographic distribution of stores.")
    if is_geo_dist:
        loc_col = next((c for c in cat_cols if any(k in str(c).lower() for k in ["country", "city", "state", "region"])), cat_cols[0] if cat_cols else None)
        if loc_col:
            counts = df[loc_col].value_counts().head(10)
            answer = (
                f"**Geographic Distribution of Stores by {loc_col}:**\n\n" +
                "\n".join([f"• **{k}**: {v:,} stores ({round(v/len(df)*100, 1)}%)" for k, v in counts.items()]) +
                f"\n\nTotal Stores Analyzed: **{len(df):,}** across **{df[loc_col].nunique():,} {loc_col}s**."
            )
            return {
                "is_valid": True,
                "answer": answer,
                "tool_used": "analyze_geographic_distribution",
                "tool_result": {"location_column": loc_col, "distribution": {str(k): int(v) for k, v in counts.items()}},
                "relevant_columns": [loc_col] + (lng_cols + lat_cols),
                "mode": "semantic_routing"
            }

    # E. Allow MEAN(Longitude) / AVERAGE(Latitude) because geographic centroid/average location is valid
    if is_avg_op and target_geo:
        group_col = next((c for c in cat_cols if str(c).lower() in q_lower), None)
        if not group_col:
            group_col = next((c for c in cat_cols if any(k in str(c).lower() for k in ["brand", "country", "city"])), cat_cols[0] if cat_cols else None)

        if group_col:
            tool_res = calculate_average(df, column_name=target_geo, group_by=group_col)
            averages = tool_res.get("averages", {})

            answer = (
                f"The average **{target_geo}** (geographic centroid) for **{group_col}** is:\n\n" +
                "\n".join([f"• **{k}**: {v:,.4f}°" for k, v in list(averages.items())[:5]]) +
                f"\n\n*Note: Average {target_geo.lower()} represents the central location coordinate for each {group_col.lower()}.*"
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
# 3. AI ANALYST QUESTION HANDLER
# ==========================================

def ask_ai_analyst(df, question):
    """Processes user question: validates semantics, selects tool, executes on Pandas, and generates AI explanation."""
    # 1. Run Semantic Question Validation & Routing Guardrail
    validation_res = validate_and_route_question(df, question)
    if not validation_res.get("proceed_to_standard_nlp", False):
        return validation_res

    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")

    if not HAS_GEMINI or not api_key:
        answer, tool_res, tool_name, cols_used = local_nlp_router(df, question)
        return {
            "answer": answer,
            "tool_used": tool_name,
            "tool_result": tool_res,
            "relevant_columns": cols_used,
            "mode": "local_pandas_engine"
        }


    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-1.5-flash")

        # Step 1: Instruct Gemini to pick appropriate tool call
        columns_schema = {str(c): str(df[c].dtype) for c in df.columns}
        system_tool_prompt = f"""
You are an expert AI Data Analyst. Your job is to select the exact analytical tool to answer the user's question about a dataset.

Dataset Schema: {json.dumps(columns_schema)}

Available Tools:
1. summarize_dataset()
2. summarize_column(column_name)
3. calculate_average(column_name, group_by=None)
4. calculate_sum(column_name, group_by=None)
5. calculate_min_max(column_name, group_by=None)
6. group_and_aggregate(group_col, agg_col, agg_func="mean"|"sum"|"count")
7. filter_dataset(column_name, operator, value)
8. calculate_percentage(column_name)
9. calculate_correlation(col1=None, col2=None)
10. detect_outliers(column_name=None)
11. analyze_trend(time_col=None, num_col=None)
12. find_top_categories(cat_col=None, num_col=None, top_n=5)

User Question: "{question}"

Respond ONLY with a valid JSON object matching:
{{
    "tool_name": "<exact_tool_name>",
    "kwargs": {{ "<parameter_name>": "<value>" }},
    "relevant_columns": ["<column1>", "<column2>"]
}}
Do NOT include markdown formatting or extra text.
"""
        response_tool = model.generate_content(system_tool_prompt)
        text_resp = response_tool.text.strip()
        # Clean markdown wrappers if present
        text_resp = re.sub(r"^```json\s*", "", text_resp)
        text_resp = re.sub(r"\s*```$", "", text_resp)

        tool_spec = json.loads(text_resp)
        tool_name = tool_spec.get("tool_name")
        kwargs = tool_spec.get("kwargs", {})
        rel_cols = tool_spec.get("relevant_columns", [])

        # Step 2: Execute tool locally on Pandas
        if tool_name in TOOL_REGISTRY:
            tool_fn = TOOL_REGISTRY[tool_name]
            tool_result = tool_fn(df, **kwargs)
        else:
            tool_name = "summarize_dataset"
            tool_result = summarize_dataset(df)

        # Step 3: Ask Gemini to synthesize response from empirical result
        synth_prompt = f"""
You are an expert AI Data Analyst. Explain the exact empirical result obtained by Pandas to answer the user's question clearly.

User Question: "{question}"
Pandas Tool Executed: {tool_name}
Empirical Result: {json.dumps(tool_result)}

Provide a clear, professional, natural-language explanation with key numbers highlighted in bold. Do NOT invent numbers outside the empirical result.
"""
        synth_response = model.generate_content(synth_prompt)
        final_answer = synth_response.text.strip()

        return {
            "answer": final_answer,
            "tool_used": tool_name,
            "tool_result": tool_result,
            "relevant_columns": rel_cols,
            "mode": "gemini_pandas_agent"
        }

    except Exception as e:
        # Fallback to local NLP router if Gemini API call fails
        answer, tool_res, tool_name, cols_used = local_nlp_router(df, question)
        return {
            "answer": answer,
            "tool_used": tool_name,
            "tool_result": tool_res,
            "relevant_columns": cols_used,
            "mode": "local_fallback_engine",
            "error_note": str(e)
        }
