import pandas as pd
import numpy as np
import logging
from services.profiler import get_dataset_profile
from services.quality import get_data_quality
from services.semantic_classifier import classify_dataset_columns
from services.visualizer import get_base_dark_layout

logger = logging.getLogger("comparator")

def compare_datasets(df_a, name_a, df_b, name_b):
    """
    Compares structure, data quality, numeric statistics, categorical distributions,
    and trends between Dataset A and Dataset B.
    """
    # Profiles & Quality
    prof_a = get_dataset_profile(df_a)
    prof_b = get_dataset_profile(df_b)

    qual_a = get_data_quality(df_a)
    qual_b = get_data_quality(df_b)

    sem_a = classify_dataset_columns(df_a)
    sem_b = classify_dataset_columns(df_b)

    # 1. Structure Comparison
    rows_diff = prof_b["rows"] - prof_a["rows"]
    cols_diff = prof_b["columns"] - prof_a["columns"]
    quality_diff = qual_b["health_score"] - qual_a["health_score"]

    structure_comp = {
        "dataset_a": {"name": name_a, "rows": prof_a["rows"], "columns": prof_a["columns"]},
        "dataset_b": {"name": name_b, "rows": prof_b["rows"], "columns": prof_b["columns"]},
        "rows_difference": rows_diff,
        "columns_difference": cols_diff,
        "common_columns": list(set(df_a.columns).intersection(set(df_b.columns))),
        "unique_to_a": list(set(df_a.columns) - set(df_b.columns)),
        "unique_to_b": list(set(df_b.columns) - set(df_a.columns))
    }

    # 2. Quality Comparison
    quality_comp = {
        "dataset_a": {
            "missing_cells": qual_a["missing_values"],
            "missing_pct": qual_a["missing_percentage"],
            "duplicates": qual_a["duplicate_rows"],
            "health_score": qual_a["health_score"],
            "grade": qual_a["quality_grade"]
        },
        "dataset_b": {
            "missing_cells": qual_b["missing_values"],
            "missing_pct": qual_b["missing_percentage"],
            "duplicates": qual_b["duplicate_rows"],
            "health_score": qual_b["health_score"],
            "grade": qual_b["quality_grade"]
        },
        "score_difference": quality_diff
    }

    # 3. Numeric Metrics Comparison for Common Numeric Measures
    measures_a = sem_a["numeric_measures"]
    measures_b = sem_b["numeric_measures"]
    common_measures = [c for c in measures_a if c in measures_b]

    numeric_comp = []
    for col in common_measures:
        s_a = df_a[col].dropna()
        s_b = df_b[col].dropna()

        mean_a = round(float(s_a.mean()), 2) if not s_a.empty else 0.0
        mean_b = round(float(s_b.mean()), 2) if not s_b.empty else 0.0
        diff_mean = round(mean_b - mean_a, 2)

        median_a = round(float(s_a.median()), 2) if not s_a.empty else 0.0
        median_b = round(float(s_b.median()), 2) if not s_b.empty else 0.0

        std_a = round(float(s_a.std()), 2) if len(s_a) > 1 else 0.0
        std_b = round(float(s_b.std()), 2) if len(s_b) > 1 else 0.0

        numeric_comp.append({
            "column": col,
            "mean_a": mean_a,
            "mean_b": mean_b,
            "mean_diff": diff_mean,
            "median_a": median_a,
            "median_b": median_b,
            "std_a": std_a,
            "std_b": std_b
        })

    # 4. Categorical Breakdown Comparison for Common Categories
    cats_a = sem_a["categorical_columns"]
    cats_b = sem_b["categorical_columns"]
    common_cats = [c for c in cats_a if c in cats_b]

    cat_comp = []
    for col in common_cats[:5]:
        c_a = df_a[col].value_counts().head(5).to_dict()
        c_b = df_b[col].value_counts().head(5).to_dict()

        cat_comp.append({
            "column": col,
            "top_a": {str(k): int(v) for k, v in c_a.items()},
            "top_b": {str(k): int(v) for k, v in c_b.items()}
        })

    # 5. Build Comparative Plotly Bar Chart Spec
    chart_spec = None
    if numeric_comp:
        cols_labels = [item["column"] for item in numeric_comp[:6]]
        means_a = [item["mean_a"] for item in numeric_comp[:6]]
        means_b = [item["mean_b"] for item in numeric_comp[:6]]

        chart_spec = {
            "id": "dataset_comparison_chart",
            "title": f"Mean Comparison: {name_a} vs {name_b}",
            "type": "bar",
            "data": [
                {
                    "x": cols_labels,
                    "y": means_a,
                    "name": name_a,
                    "type": "bar",
                    "marker": {"color": "#06b6d4"}
                },
                {
                    "x": cols_labels,
                    "y": means_b,
                    "name": name_b,
                    "type": "bar",
                    "marker": {"color": "#a855f7"}
                }
            ],
            "layout": get_base_dark_layout(
                f"Numeric Measure Averages: {name_a} vs {name_b}",
                xaxis_title="Numeric Measure",
                yaxis_title="Average Value"
            )
        }

    return {
        "success": True,
        "dataset_a_name": name_a,
        "dataset_b_name": name_b,
        "structure": structure_comp,
        "quality": quality_comp,
        "numeric_comparison": numeric_comp,
        "categorical_comparison": cat_comp,
        "chart": chart_spec
    }
