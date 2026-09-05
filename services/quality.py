import pandas as pd
import numpy as np
from services.semantic_classifier import classify_dataset_columns


def detect_invalid_inconsistent_values(df):
    """Detects empty strings, whitespace-only strings, and placeholder strings across object columns."""
    invalid_count = 0
    invalid_per_column = {}

    for col in df.columns:
        col_invalid = 0
        series = df[col]

        if pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series):
            for val in series.dropna():
                if isinstance(val, str) and (val.strip() == "" or val.lower() in ["n/a", "na", "null", "none", "?", "-"]):
                    col_invalid += 1

        if col_invalid > 0:
            invalid_per_column[str(col)] = col_invalid
            invalid_count += col_invalid

    return invalid_count, invalid_per_column


def detect_coordinate_issues(df, semantic_info):
    """Checks whether latitude/longitude columns contain values outside valid geographical ranges."""
    lat_cols = semantic_info.get("latitude_columns", []) or [c for c, t in semantic_info.get("semantic_map", {}).items() if t == "latitude"]
    lng_cols = semantic_info.get("longitude_columns", []) or [c for c, t in semantic_info.get("semantic_map", {}).items() if t == "longitude"]

    invalid_coords = []
    for col in lat_cols:
        invalid = df[(df[col] < -90) | (df[col] > 90)]
        if len(invalid) > 0:
            invalid_coords.append(f"Latitude column '{col}' contains {len(invalid)} values outside [-90, 90].")

    for col in lng_cols:
        invalid = df[(df[col] < -180) | (df[col] > 180)]
        if len(invalid) > 0:
            invalid_coords.append(f"Longitude column '{col}' contains {len(invalid)} values outside [-180, 180].")

    return invalid_coords


def detect_identifier_issues(df, semantic_info):
    """Checks whether identifier columns contain non-unique values."""
    id_cols = semantic_info.get("identifier_columns", [])
    id_issues = []

    for col in id_cols:
        dups = df[col].duplicated().sum()
        if dups > 0:
            id_issues.append(f"Identifier column '{col}' contains {dups} non-unique/duplicate values.")

    return id_issues


def detect_outliers_measures_only(df, semantic_info):
    """Calculates total IQR outliers exclusively across numeric_measures columns."""
    measures = semantic_info.get("numeric_measures", [])
    if not measures:
        return 0, 0, {}

    total_outliers = 0
    total_num_cells = len(df) * len(measures)
    outliers_per_column = {}

    for col in measures:
        series = df[col].dropna()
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

    return total_outliers, total_num_cells, outliers_per_column


def detect_constant_columns(df):
    """Detects columns where all non-null values are constant."""
    constant_cols = []
    for col in df.columns:
        if df[col].nunique(dropna=True) <= 1:
            constant_cols.append(str(col))
    return constant_cols


def get_data_quality(df):
    """
    Calculates transparent 0-100 data health score, grade, component metrics, and actionable recommendations.
    Leverages semantic metadata to avoid false outlier flags on coordinates/identifiers.
    """
    rows = int(df.shape[0])
    cols = int(df.shape[1])
    total_cells = rows * cols

    if total_cells == 0:
        return {
            "health_score": 0.0,
            "quality_grade": "F",
            "health_rating": "Critical",
            "issues_count": 1,
            "recommendations": ["Upload a dataset containing valid rows and columns."]
        }

    sem_info = classify_dataset_columns(df)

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

    # 3. Invalid/Placeholder Values
    invalid_count, invalid_per_column = detect_invalid_inconsistent_values(df)

    # 4. Outliers (Measures Only)
    total_outliers, total_num_cells, outliers_per_column = detect_outliers_measures_only(df, sem_info)

    # 5. Constant Columns
    constant_cols = detect_constant_columns(df)

    # 6. Coordinate & Identifier Issues
    coord_issues = detect_coordinate_issues(df, sem_info)
    id_issues = detect_identifier_issues(df, sem_info)

    # Component Scores (0 to 100)
    score_missing = max(0.0, 100.0 * (1.0 - missing_values / total_cells))
    score_duplicate = max(0.0, 100.0 * (1.0 - duplicate_rows / rows)) if rows > 0 else 100.0
    score_invalid = max(0.0, 100.0 * (1.0 - invalid_count / total_cells))

    outlier_ratio = (total_outliers / total_num_cells) if total_num_cells > 0 else 0.0
    score_outliers = max(0.0, 100.0 - (outlier_ratio * 100 * 2.0))
    score_constant = max(0.0, 100.0 * (1.0 - len(constant_cols) / cols)) if cols > 0 else 100.0

    raw_health = (
        0.35 * score_missing +
        0.25 * score_duplicate +
        0.20 * score_invalid +
        0.10 * score_outliers +
        0.10 * score_constant
    )
    health_score = round(max(0.0, min(100.0, raw_health)), 1)

    # Letter Grade & Rating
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

    # Actionable Recommendations
    recommendations = []
    if missing_values == 0:
        recommendations.append("✓ Excellent: No missing values detected across dataset.")
    else:
        recommendations.append(f"⚠ Warning: {missing_values:,} missing cells detected ({missing_percentage}% of total dataset). Consider imputation or row filtering.")

    if duplicate_rows == 0:
        recommendations.append("✓ Excellent: No duplicate rows detected.")
    else:
        recommendations.append(f"⚠ Action Needed: Remove {duplicate_rows:,} duplicate rows ({duplicate_percentage}% of total) to avoid biased aggregation.")

    if invalid_count > 0:
        recommendations.append(f"⚠ Quality Alert: {invalid_count:,} whitespace/empty placeholder string values ('N/A', 'null', '-') found.")

    if total_outliers > 0:
        recommendations.append(f"ℹ Notice: {total_outliers:,} statistical outliers detected across business measures using 1.5x IQR rule.")

    if constant_cols:
        recommendations.append(f"⚠ Optimization: Columns {', '.join(constant_cols)} contain single constant values and can be dropped.")

    for issue in coord_issues:
        recommendations.append(f"📍 Coordinate Alert: {issue}")

    for issue in id_issues:
        recommendations.append(f"🔑 Identifier Notice: {issue}")

    return {
        "health_score": health_score,
        "quality_grade": quality_grade,
        "health_rating": health_rating,
        "issues_count": len(recommendations),
        "component_scores": {
            "missing": round(score_missing, 1),
            "duplicate": round(score_duplicate, 1),
            "invalid": round(score_invalid, 1),
            "outliers": round(score_outliers, 1),
            "constant": round(score_constant, 1)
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
        "clean_columns_count": clean_columns_count,
        "clean_columns_list": clean_columns_list,
        "recommendations": recommendations,
        "warnings": recommendations
    }
