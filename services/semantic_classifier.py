import pandas as pd
import numpy as np
import re


def classify_single_column(series, col_name, total_rows):
    """
    Classifies a Pandas series into a semantic type:
    - 'latitude'
    - 'longitude'
    - 'identifier'
    - 'numeric_measure'
    - 'datetime'
    - 'phone'
    - 'postcode'
    - 'address'
    - 'email'
    - 'categorical'
    - 'boolean'
    - 'text'
    """
    col_str = str(col_name).strip()
    col_lower = col_str.lower()
    clean_name = re.sub(r'[^a-z0-9]', '', col_lower)

    # 1. Boolean check
    if pd.api.types.is_bool_dtype(series):
        return "boolean"

    # 2. Datetime check
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"

    if any(k in col_lower for k in ["date", "time", "timestamp"]) and not any(k in col_lower for k in ["update", "timezone"]):
        return "datetime"

    non_null_series = series.dropna()
    if len(non_null_series) == 0:
        return "text"

    n_unique = non_null_series.nunique()
    unique_ratio = n_unique / total_rows if total_rows > 0 else 0.0

    # 3. Numeric Column Classification
    if pd.api.types.is_numeric_dtype(series):
        # A. Latitude Check
        is_lat_keyword = any(k in clean_name for k in ["latitude", "lat", "geolat", "ycoordinate", "ycoord"])
        if is_lat_keyword:
            try:
                min_val = float(non_null_series.min())
                max_val = float(non_null_series.max())
                if -90.5 <= min_val <= 90.5 and -90.5 <= max_val <= 90.5:
                    return "latitude"
            except Exception:
                pass

        # B. Longitude Check
        is_lng_keyword = any(k in clean_name for k in ["longitude", "lng", "lon", "geolong", "geolng", "xcoordinate", "xcoord"])
        if is_lng_keyword:
            try:
                min_val = float(non_null_series.min())
                max_val = float(non_null_series.max())
                if -180.5 <= min_val <= 180.5 and -180.5 <= max_val <= 180.5:
                    return "longitude"
            except Exception:
                pass

        # Value range checks for latitude/longitude if column name contains lat/lng/lon
        if "lat" in clean_name:
            try:
                if -90.5 <= float(non_null_series.min()) <= 90.5 and -90.5 <= float(non_null_series.max()) <= 90.5:
                    return "latitude"
            except Exception:
                pass

        if "lng" in clean_name or "lon" in clean_name:
            try:
                if -180.5 <= float(non_null_series.min()) <= 180.5 and -180.5 <= float(non_null_series.max()) <= 180.5:
                    return "longitude"
            except Exception:
                pass

        # C. Identifier Check for Numeric Columns
        is_id_name = any(k in col_lower for k in [
            "store number", "store_number", "store_num", "store_no",
            "customer_id", "user_id", "product_id", "emp_id", "employee_id",
            "order_id", "account_id", "id", "sku", "uuid", "code", "index"
        ])
        
        is_measure_name = any(k in col_lower for k in [
            "sales", "profit", "price", "cost", "salary", "amount", "revenue",
            "count", "qty", "quantity", "age", "score", "value", "margin", "weight", "height"
        ])

        if is_id_name and not is_measure_name:
            return "identifier"

        if unique_ratio > 0.8 and pd.api.types.is_integer_dtype(series) and not is_measure_name:
            return "identifier"

        # D. Default Numeric Measure
        return "numeric_measure"

    # 4. String / Object Column Classification
    if any(k in col_lower for k in ["phone", "mobile", "contact", "fax", "tel"]):
        return "phone"

    if any(k in col_lower for k in ["postcode", "zip", "postal", "postal_code", "zipcode"]):
        return "postcode"

    if any(k in col_lower for k in ["address", "street"]):
        return "address"

    if "email" in col_lower:
        return "email"

    # String Identifiers
    is_id_name = any(k in col_lower for k in [
        "store number", "store_number", "store_num", "store_no",
        "customer_id", "user_id", "product_id", "emp_id", "employee_id",
        "order_id", "account_id", "id", "sku", "uuid", "code", "key", "number"
    ])
    if is_id_name:
        return "identifier"

    if unique_ratio > 0.9 and total_rows > 10 and not any(k in col_lower for k in ["name", "city", "brand", "country"]):
        return "text"

    return "categorical"


def classify_dataset_columns(df):
    """
    Classifies all columns of a dataframe and produces a structured semantic profile.
    """
    total_rows = len(df)
    semantic_map = {}

    measures = []
    geographic = []
    identifiers = []
    categoricals = []
    datetimes = []

    for col in df.columns:
        sem_type = classify_single_column(df[col], col, total_rows)
        semantic_map[str(col)] = sem_type

        if sem_type == "numeric_measure":
            measures.append(str(col))
        elif sem_type in ["latitude", "longitude"]:
            geographic.append(str(col))
        elif sem_type == "identifier":
            identifiers.append(str(col))
        elif sem_type in ["categorical", "phone", "postcode", "address", "email", "text", "boolean"]:
            categoricals.append(str(col))
        elif sem_type == "datetime":
            datetimes.append(str(col))

    return {
        "semantic_map": semantic_map,
        "numeric_measures": measures,
        "geographic_columns": geographic,
        "identifier_columns": identifiers,
        "categorical_columns": categoricals,
        "datetime_columns": datetimes
    }
