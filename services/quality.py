import pandas as pd
import numpy as np


def detect_invalid_inconsistent_values(df):
    """Detects empty strings, whitespace-only strings, and mixed/invalid values across columns."""
    invalid_count = 0
    invalid_per_column = {}

    for col in df.columns:
        col_invalid = 0
        series = df[col]

        # Check empty or whitespace-only strings for object/string columns
        if pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series):
            for val in series.dropna():
                if isinstance(val, str) and (val.strip() == "" or val.lower() in ["n/a", "na", "null", "none", "?", "-"]):
                    col_invalid += 1

        if col_invalid > 0:
            invalid_per_column[str(col)] = col_invalid
            invalid_count += col_invalid

    return invalid_count, invalid_per_column


def detect_outliers_count(df):
    """Calculates total IQR outliers across numeric columns."""
    numeric_df = df.select_dtypes(include=["number"])
    if numeric_df.empty:
        return 0, 0, {}

    total_outliers = 0
    total_numeric_cells = numeric_df.shape[0] * numeric_df.shape[1]
    outliers_per_column = {}

    for col in numeric_df.columns:
        series = numeric_df[col].dropna()
        if len(series) < 4:
            continue

        q1 = series.quantile(0.25)
        q3 = series.quantile(0.75)
        iqr = q3 - q1
        if iqr == 0:
            continue

        fence_low = q1 - 1.5 * iqr
        fence_high = q3 + 1.5 * iqr

        outliers = series[(series < fence_low) | (series > fence_high)]
        cnt = len(outliers)
        if cnt > 0:
            outliers_per_column[str(col)] = cnt
            total_outliers += cnt

    return total_outliers, total_numeric_cells, outliers_per_column


def detect_constant_columns(df):
    """Detects columns where all values are identical or empty."""
    constant_cols = []
    for col in df.columns:
        if df[col].nunique(dropna=True) <= 1:
            constant_cols.append(str(col))
    return constant_cols


def detect_high_cardinality_columns(df):
    """Detects categorical columns with unusually high unique ratio (e.g. unique values > 90% of rows)."""
    rows = len(df)
    if rows <= 5:
        return []

    high_card_cols = []
    object_cols = df.select_dtypes(include=["object", "category", "string"]).columns
    for col in object_cols:
        col_str = str(col)
        # Exclude columns ending with ID or Key which are expected to be unique
        if any(col_str.lower().endswith(k) for k in ["id", "key", "code", "uuid"]):
            continue
        n_unique = df[col].nunique()
        if n_unique / rows > 0.85:
            high_card_cols.append(col_str)

    return high_card_cols


def get_data_quality(df):
    """Calculates comprehensive data health metrics, transparent 0-100 score, quality grade, and recommendations."""
    rows = int(df.shape[0])
    cols = int(df.shape[1])
    total_cells = rows * cols

    if total_cells == 0:
        return {
            "health_score": 0.0,
            "quality_grade": "F",
            "health_rating": "Critical",
            "issues_count": 1,
            "component_scores": {
                "missing": 0.0, "duplicate": 0.0, "invalid": 0.0,
                "outliers": 0.0, "constant": 0.0, "cardinality": 0.0
            },
            "missing_values": 0, "missing_percentage": 0.0, "missing_per_column": {},
            "duplicate_rows": 0, "duplicate_percentage": 0.0,
            "invalid_values_count": 0, "invalid_per_column": {},
            "outliers_count": 0, "outliers_per_column": {},
            "constant_columns": [], "high_cardinality_columns": [],
            "clean_columns_count": 0, "clean_columns_list": [],
            "recommendations": ["Upload a dataset containing valid rows and columns."]
        }

    # 1. Missing values
    missing_series = df.isnull().sum()
    missing_values = int(missing_series.sum())
    missing_percentage = round((missing_values / total_cells) * 100, 2)
    missing_per_column = {str(col): int(val) for col, val in missing_series.items() if val > 0}
    clean_columns_list = [str(col) for col, val in missing_series.items() if val == 0]
    clean_columns_count = len(clean_columns_list)

    # 2. Duplicate rows
    duplicate_rows = int(df.duplicated().sum())
    duplicate_percentage = round((duplicate_rows / rows) * 100, 2) if rows > 0 else 0.0

    # 3. Invalid / Inconsistent data
    invalid_count, invalid_per_column = detect_invalid_inconsistent_values(df)

    # 4. Outliers
    total_outliers, total_num_cells, outliers_per_column = detect_outliers_count(df)

    # 5. Constant & High Cardinality Columns
    constant_cols = detect_constant_columns(df)
    high_card_cols = detect_high_cardinality_columns(df)

    # Component Scores (0 to 100)
    score_missing = max(0.0, 100.0 * (1.0 - missing_values / total_cells))
    score_duplicate = max(0.0, 100.0 * (1.0 - duplicate_rows / rows)) if rows > 0 else 100.0
    score_invalid = max(0.0, 100.0 * (1.0 - invalid_count / total_cells))
    
    outlier_ratio = (total_outliers / total_num_cells) if total_num_cells > 0 else 0.0
    score_outliers = max(0.0, 100.0 - (outlier_ratio * 100 * 2.0))

    score_constant = max(0.0, 100.0 * (1.0 - len(constant_cols) / cols)) if cols > 0 else 100.0
    score_cardinality = max(0.0, 100.0 * (1.0 - len(high_card_cols) / cols)) if cols > 0 else 100.0

    # Weighted Overall Score
    raw_health = (
        0.30 * score_missing +
        0.20 * score_duplicate +
        0.20 * score_invalid +
        0.15 * score_outliers +
        0.10 * score_constant +
        0.05 * score_cardinality
    )
    health_score = round(max(0.0, min(100.0, raw_health)), 1)

    # Letter Grade & Rating Classification
    if health_score >= 95.0:
        quality_grade, health_rating = "A+", "Excellent"
    elif health_score >= 90.0:
        quality_grade, health_rating = "A", "Very Good"
    elif health_score >= 80.0:
        quality_grade, health_rating = "B", "Good"
    elif health_score >= 70.0:
        quality_grade, health_rating = "C", "Fair"
    elif health_score >= 60.0:
        quality_grade, health_rating = "D", "Poor"
    else:
        quality_grade, health_rating = "F", "Critical"

    # Count issues & build actionable recommendations
    issues_count = (
        (1 if missing_values > 0 else 0) +
        (1 if duplicate_rows > 0 else 0) +
        (1 if invalid_count > 0 else 0) +
        (1 if total_outliers > 0 else 0) +
        len(constant_cols) +
        len(high_card_cols)
    )

    recommendations = []
    if missing_values == 0:
        recommendations.append("✓ Excellent: No missing values detected across dataset.")
    else:
        recommendations.append(f"⚠ Warning: {missing_values} missing cells detected ({missing_percentage}% of total). Consider imputation or removing incomplete rows.")

    if duplicate_rows == 0:
        recommendations.append("✓ Excellent: No duplicate rows detected.")
    else:
        recommendations.append(f"⚠ Action Needed: Remove {duplicate_rows} duplicate rows ({duplicate_percentage}% of dataset) to avoid biased statistics.")

    if invalid_count > 0:
        recommendations.append(f"⚠ Quality Alert: {invalid_count} whitespace/empty placeholder values found in string columns.")

    if total_outliers > 0:
        recommendations.append(f"ℹ Notice: {total_outliers} statistical outliers detected across numeric columns using 1.5x IQR rule.")

    if constant_cols:
        recommendations.append(f"⚠ Optimization: Columns {', '.join(constant_cols)} contain constant single values; consider dropping them.")

    if high_card_cols:
        recommendations.append(f"ℹ Notice: Categorical columns {', '.join(high_card_cols)} have very high cardinality.")

    return {
        "health_score": health_score,
        "quality_grade": quality_grade,
        "health_rating": health_rating,
        "issues_count": issues_count,
        "component_scores": {
            "missing": round(score_missing, 1),
            "duplicate": round(score_duplicate, 1),
            "invalid": round(score_invalid, 1),
            "outliers": round(score_outliers, 1),
            "constant": round(score_constant, 1),
            "cardinality": round(score_cardinality, 1)
        },
        "missing_values": missing_values,
        "missing_percentage": missing_percentage,
        "missing_per_column": missing_per_column,
        "duplicate_rows": duplicate_rows,
        "duplicate_percentage": duplicate_percentage,
        "invalid_values_count": invalid_count,
        "invalid_per_column": invalid_per_column,
        "outliers_count": total_outliers,
        "outliers_per_column": outliers_per_column,
        "constant_columns": constant_cols,
        "high_cardinality_columns": high_card_cols,
        "clean_columns_count": clean_columns_count,
        "clean_columns_list": clean_columns_list,
        "recommendations": recommendations,
        "warnings": recommendations
    }

