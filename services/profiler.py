import pandas as pd
import numpy as np


def format_memory_size(bytes_val):
    """Formats byte count to human-readable string (KB/MB/GB)."""
    if bytes_val < 1024:
        return f"{bytes_val} Bytes"
    elif bytes_val < 1024 * 1024:
        return f"{bytes_val / 1024:.2f} KB"
    elif bytes_val < 1024 * 1024 * 1024:
        return f"{bytes_val / (1024 * 1024):.2f} MB"
    else:
        return f"{bytes_val / (1024 * 1024 * 1024):.2f} GB"


def detect_column_types(df):
    """Dynamically categorizes columns into Numeric, Categorical, Date, Boolean, and Unique ID types."""
    numeric_cols = []
    categorical_cols = []
    date_cols = []
    boolean_cols = []
    unique_id_cols = []
    column_type_map = {}

    rows = len(df)

    for col in df.columns:
        col_str = str(col)
        series = df[col]
        dtype = series.dtype

        # Unique ID detection (high cardinality unique identifiers)
        if rows > 0 and series.nunique() == rows:
            unique_id_cols.append(col_str)

        if pd.api.types.is_bool_dtype(dtype):
            boolean_cols.append(col_str)
            column_type_map[col_str] = "Boolean"
        elif pd.api.types.is_datetime64_any_dtype(dtype):
            date_cols.append(col_str)
            column_type_map[col_str] = "Date/Time"
        elif pd.api.types.is_numeric_dtype(dtype):
            col_lower = col_str.lower()
            if col_lower in ["year", "yr"] or ("date" in col_lower and not col_lower.endswith("id")):
                date_cols.append(col_str)
                column_type_map[col_str] = "Date/Time"
            else:
                numeric_cols.append(col_str)
                column_type_map[col_str] = "Numeric"
        else:
            col_lower = col_str.lower()
            is_date = False
            if any(k in col_lower for k in ["date", "time", "timestamp", "created_at", "updated_at", "day"]):
                try:
                    sample = series.dropna().head(20)
                    if not sample.empty:
                        pd.to_datetime(sample, errors="raise")
                        is_date = True
                except Exception:
                    is_date = False

            if is_date:
                date_cols.append(col_str)
                column_type_map[col_str] = "Date/Time"
            else:
                categorical_cols.append(col_str)
                column_type_map[col_str] = "Categorical"

    return {
        "numeric": numeric_cols,
        "categorical": categorical_cols,
        "date": date_cols,
        "boolean": boolean_cols,
        "unique_ids": unique_id_cols,
        "map": column_type_map
    }


def analyze_missing_data(df):
    """Calculates per-column missing values, missing percentage, and non-null counts."""
    rows = len(df)
    result = {}
    for col in df.columns:
        col_str = str(col)
        missing_cnt = int(df[col].isnull().sum())
        non_null_cnt = rows - missing_cnt
        missing_pct = round((missing_cnt / rows * 100), 2) if rows > 0 else 0.0
        result[col_str] = {
            "missing_count": missing_cnt,
            "missing_percentage": missing_pct,
            "non_null_count": non_null_cnt
        }
    return result


def analyze_duplicates(df):
    """Calculates duplicate rows, percentage, and unique rows count."""
    rows = len(df)
    dup_cnt = int(df.duplicated().sum())
    dup_pct = round((dup_cnt / rows * 100), 2) if rows > 0 else 0.0
    return {
        "total_duplicate_rows": dup_cnt,
        "duplicate_percentage": dup_pct,
        "unique_rows": rows - dup_cnt
    }


def analyze_numeric_statistics(df, numeric_cols):
    """Calculates count, mean, median, mode, std, min, max, Q1, Q3, IQR, skewness, and kurtosis."""
    stats = {}
    for col in numeric_cols:
        series = df[col].dropna()
        if series.empty:
            continue

        q1 = float(series.quantile(0.25))
        q3 = float(series.quantile(0.75))
        iqr = float(q3 - q1)
        mode_val = series.mode()
        mode_first = float(mode_val.iloc[0]) if not mode_val.empty else None

        stats[col] = {
            "count": int(series.count()),
            "mean": round(float(series.mean()), 4),
            "median": round(float(series.median()), 4),
            "mode": round(mode_first, 4) if mode_first is not None else None,
            "std": round(float(series.std()), 4) if len(series) > 1 else 0.0,
            "min": float(series.min()),
            "max": float(series.max()),
            "q1": round(q1, 4),
            "q3": round(q3, 4),
            "iqr": round(iqr, 4),
            "skewness": round(float(series.skew()), 4) if len(series) > 2 else 0.0,
            "kurtosis": round(float(series.kurt()), 4) if len(series) > 3 else 0.0
        }
    return stats


def analyze_categorical_statistics(df, categorical_cols):
    """Calculates unique values count, mode, mode frequency, % frequency, and cardinality."""
    rows = len(df)
    stats = {}
    for col in categorical_cols:
        series = df[col].dropna()
        if series.empty:
            continue

        n_unique = int(series.nunique())
        value_counts = series.value_counts()
        most_freq_val = str(value_counts.index[0]) if not value_counts.empty else "N/A"
        most_freq_cnt = int(value_counts.iloc[0]) if not value_counts.empty else 0
        most_freq_pct = round((most_freq_cnt / rows * 100), 2) if rows > 0 else 0.0
        cardinality = round((n_unique / rows), 4) if rows > 0 else 0.0

        stats[col] = {
            "unique_count": n_unique,
            "most_frequent_value": most_freq_val,
            "most_frequent_count": most_freq_cnt,
            "most_frequent_percentage": most_freq_pct,
            "cardinality_ratio": cardinality
        }
    return stats


def calculate_numeric_distributions(df, numeric_cols):
    """Calculates histogram bins/counts and box plot 5-number summary + outliers for numeric columns."""
    distributions = {}
    for col in numeric_cols:
        series = df[col].dropna()
        if series.empty or len(series) < 2:
            continue

        # 1. Histogram Bins (10 bins)
        counts, bin_edges = np.histogram(series, bins=10)
        hist_bins = [round(float(b), 2) for b in bin_edges]
        hist_counts = [int(c) for c in counts]

        # 2. Box Plot Statistics
        min_val = float(series.min())
        q1 = float(series.quantile(0.25))
        median_val = float(series.median())
        q3 = float(series.quantile(0.75))
        max_val = float(series.max())
        iqr = q3 - q1

        fence_low = q1 - 1.5 * iqr
        fence_high = q3 + 1.5 * iqr

        outlier_values = series[(series < fence_low) | (series > fence_high)].tolist()
        outliers_clean = [float(v) for v in outlier_values[:50]]  # cap at 50 for JSON efficiency

        distributions[col] = {
            "histogram": {
                "bins": hist_bins,
                "counts": hist_counts
            },
            "box_plot": {
                "min": min_val,
                "q1": q1,
                "median": median_val,
                "q3": q3,
                "max": max_val,
                "lower_fence": fence_low,
                "upper_fence": fence_high,
                "outliers_count": len(outlier_values),
                "outliers": outliers_clean
            }
        }
    return distributions


from services.semantic_classifier import classify_dataset_columns


def get_dataset_profile(df):
    """Calculates complete statistical profiling and column semantic classification for the dataset."""
    rows = int(df.shape[0])
    cols = int(df.shape[1])
    column_names = [str(c) for c in df.columns]
    memory_bytes = int(df.memory_usage(deep=True).sum())
    memory_str = format_memory_size(memory_bytes)

    types = detect_column_types(df)
    semantic_profile = classify_dataset_columns(df)

    missing_analysis = analyze_missing_data(df)
    duplicate_analysis = analyze_duplicates(df)
    numeric_stats = analyze_numeric_statistics(df, types["numeric"])
    categorical_stats = analyze_categorical_statistics(df, types["categorical"])
    distributions = calculate_numeric_distributions(df, types["numeric"])

    # 10-row dataset preview
    preview_df = df.head(10).copy()
    preview_df.columns = [str(c) for c in preview_df.columns]
    preview_df = preview_df.replace({np.nan: None, np.inf: None, -np.inf: None})
    preview_records = preview_df.to_dict(orient="records")

    return {
        "overview": {
            "rows": rows,
            "columns": cols,
            "memory_bytes": memory_bytes,
            "memory_str": memory_str,
            "numeric_columns_count": len(types["numeric"]),
            "categorical_columns_count": len(types["categorical"]),
            "datetime_columns_count": len(types["date"]),
            "boolean_columns_count": len(types["boolean"]),
            "unique_id_columns_count": len(types["unique_ids"])
        },
        "column_names": column_names,
        "column_types": types["map"],
        "semantic_map": semantic_profile["semantic_map"],
        "numeric_measures": semantic_profile["numeric_measures"],
        "geographic_columns": semantic_profile["geographic_columns"],
        "identifier_columns": semantic_profile["identifier_columns"],
        "numeric_columns": types["numeric"],
        "categorical_columns": types["categorical"],
        "date_columns": types["date"],
        "boolean_columns": types["boolean"],
        "unique_id_columns": types["unique_ids"],
        "missing_analysis": missing_analysis,
        "duplicate_analysis": duplicate_analysis,
        "numeric_stats": numeric_stats,
        "categorical_stats": categorical_stats,
        "distributions": distributions,
        "preview": preview_records,
        "rows": rows,
        "columns": cols,
        "memory_str": memory_str
    }

