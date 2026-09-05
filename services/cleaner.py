import io
import re
import pandas as pd
import numpy as np
import logging

logger = logging.getLogger("cleaner")

def clean_dataset(df, operations=None):
    """
    Applies user-selected cleaning operations to a copy of the dataset.
    Returns the cleaned dataframe and audit metrics.
    """
    if operations is None:
        operations = {
            "remove_duplicates": True,
            "drop_empty_columns": True,
            "normalize_column_names": True,
            "handle_missing": "drop_missing"  # "none", "drop_missing", "impute_numeric"
        }

    cleaned_df = df.copy()
    initial_rows = len(cleaned_df)
    initial_cols = len(cleaned_df.columns)

    audit_summary = []

    # 1. Normalize Column Names
    if operations.get("normalize_column_names"):
        new_cols = []
        for col in cleaned_df.columns:
            clean_name = str(col).strip()
            clean_name = re.sub(r'\s+', '_', clean_name)
            clean_name = re.sub(r'[^a-zA-Z0-9_]', '', clean_name)
            new_cols.append(clean_name if clean_name else "col")
        cleaned_df.columns = new_cols
        audit_summary.append("Normalized column names to clean snake_case format.")

    # 2. Remove Empty Columns
    if operations.get("drop_empty_columns"):
        empty_cols = [c for c in cleaned_df.columns if cleaned_df[c].isnull().all()]
        if empty_cols:
            cleaned_df.drop(columns=empty_cols, inplace=True)
            audit_summary.append(f"Removed {len(empty_cols)} completely empty columns ({', '.join(empty_cols)}).")

    # 3. Remove Duplicate Rows
    if operations.get("remove_duplicates"):
        dup_cnt = int(cleaned_df.duplicated().sum())
        if dup_cnt > 0:
            cleaned_df.drop_duplicates(inplace=True)
            audit_summary.append(f"Removed {dup_cnt} duplicate rows.")

    # 4. Handle Missing Values
    missing_mode = operations.get("handle_missing", "none")
    if missing_mode == "drop_missing":
        before_cnt = len(cleaned_df)
        cleaned_df.dropna(inplace=True)
        dropped_cnt = before_cnt - len(cleaned_df)
        if dropped_cnt > 0:
            audit_summary.append(f"Dropped {dropped_cnt} rows containing missing values.")
    elif missing_mode == "impute_numeric":
        imputed_cols = []
        for col in cleaned_df.columns:
            if pd.api.types.is_numeric_dtype(cleaned_df[col]):
                if cleaned_df[col].isnull().any():
                    median_val = cleaned_df[col].median()
                    cleaned_df[col].fillna(median_val, inplace=True)
                    imputed_cols.append(col)
            else:
                if cleaned_df[col].isnull().any():
                    cleaned_df[col].fillna("Unknown", inplace=True)
                    imputed_cols.append(col)
        if imputed_cols:
            audit_summary.append(f"Imputed missing values across {len(imputed_cols)} columns using median/default.")

    final_rows = len(cleaned_df)
    final_cols = len(cleaned_df.columns)

    return {
        "cleaned_df": cleaned_df,
        "initial_rows": initial_rows,
        "initial_cols": initial_cols,
        "final_rows": final_rows,
        "final_cols": final_cols,
        "removed_rows": initial_rows - final_rows,
        "removed_cols": initial_cols - final_cols,
        "audit_summary": audit_summary
    }


def export_dataset_bytes(df, format="csv"):
    """
    Serializes a DataFrame to bytes buffer for CSV or XLSX download.
    """
    fmt = str(format).lower()

    if fmt == "csv":
        buf = io.StringIO()
        df.to_csv(buf, index=False)
        return buf.getvalue().encode("utf-8"), "text/csv", "cleaned_dataset.csv"

    elif fmt in ["xlsx", "excel"]:
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Cleaned Data")
        buf.seek(0)
        return buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "cleaned_dataset.xlsx"

    else:
        raise ValueError(f"Unsupported export format: {format}")
