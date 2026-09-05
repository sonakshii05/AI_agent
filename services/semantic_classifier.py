import pandas as pd
import numpy as np
import re


def classify_single_column(series, col_name, total_rows):
    """
    Classifies a Pandas series into one of 12 supported semantic types:
    - 'identifier'
    - 'categorical'
    - 'numeric_measure'
    - 'datetime'
    - 'latitude'
    - 'longitude'
    - 'phone'
    - 'address'
    - 'postcode'
    - 'email'
    - 'text'
    - 'boolean'
    """
    col_str = str(col_name).strip()
    col_lower = col_str.lower()
    clean_name = re.sub(r'[^a-z0-9]', '', col_lower)

    non_null_series = series.dropna()
    if len(non_null_series) == 0:
        return "text"

    n_unique = non_null_series.nunique()
    unique_ratio = n_unique / total_rows if total_rows > 0 else 0.0
    dtype = series.dtype

    # 1. Boolean check
    if pd.api.types.is_bool_dtype(dtype):
        return "boolean"
    if n_unique == 2:
        val_set = set(str(v).strip().lower() for v in non_null_series.head(50))
        if val_set.issubset({"true", "false", "yes", "no", "y", "n", "0", "1", "t", "f"}):
            return "boolean"

    # 2. Datetime check
    if pd.api.types.is_datetime64_any_dtype(dtype):
        return "datetime"
    if any(k in col_lower for k in ["date", "timestamp", "created_at", "updated_at", "dob", "time"]):
        if not any(k in col_lower for k in ["update", "timezone", "zone"]):
            return "datetime"

    # 3. Phone Number Check
    if any(k in col_lower for k in ["phone", "mobile", "contact", "fax", "tel", "cell"]):
        return "phone"
    if not pd.api.types.is_numeric_dtype(series):
        sample_str = [str(v).strip() for v in non_null_series.head(30)]
        phone_match_cnt = sum(1 for s in sample_str if re.match(r'^\+?[\d\s\-\(\)\.]{7,20}$', s))
        if len(sample_str) > 0 and (phone_match_cnt / len(sample_str)) > 0.8:
            return "phone"

    # 4. Email Check
    if "email" in col_lower:
        return "email"
    if not pd.api.types.is_numeric_dtype(series):
        sample_str = [str(v).strip() for v in non_null_series.head(30)]
        email_match_cnt = sum(1 for s in sample_str if re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', s))
        if len(sample_str) > 0 and (email_match_cnt / len(sample_str)) > 0.8:
            return "email"

    # 5. Postcode / Zip Code Check
    if any(k in col_lower for k in ["postcode", "zip", "postal", "postal_code", "zipcode", "pincode"]):
        return "postcode"

    # 6. Address Check
    if any(k in col_lower for k in ["address", "street", "avenue", "road", "suite", "location_address"]):
        return "address"

    # 7. Latitude Check
    is_lat_name = any(k in clean_name for k in ["latitude", "lat", "geolat", "ycoordinate", "ycoord"])
    if pd.api.types.is_numeric_dtype(series):
        try:
            min_val = float(non_null_series.min())
            max_val = float(non_null_series.max())
            if is_lat_name and -90.5 <= min_val <= 90.5 and -90.5 <= max_val <= 90.5:
                return "latitude"
            if clean_name in ["lat", "latitude"] and -90.5 <= min_val <= 90.5 and -90.5 <= max_val <= 90.5:
                return "latitude"
        except Exception:
            pass

    # 8. Longitude Check
    is_lng_name = any(k in clean_name for k in ["longitude", "lng", "lon", "geolong", "geolng", "xcoordinate", "xcoord"])
    if pd.api.types.is_numeric_dtype(series):
        try:
            min_val = float(non_null_series.min())
            max_val = float(non_null_series.max())
            if is_lng_name and -180.5 <= min_val <= 180.5 and -180.5 <= max_val <= 180.5:
                return "longitude"
            if clean_name in ["lng", "lon", "longitude"] and -180.5 <= min_val <= 180.5 and -180.5 <= max_val <= 180.5:
                return "longitude"
        except Exception:
            pass

    # 9. Identifier Check
    is_id_name = any(k in col_lower for k in [
        "store number", "store_number", "store_num", "store_no",
        "customer_id", "user_id", "product_id", "emp_id", "employee_id",
        "order_id", "account_id", "id", "sku", "uuid", "code", "key", "transaction_id"
    ])
    is_measure_name = any(k in col_lower for k in [
        "sales", "profit", "price", "cost", "salary", "amount", "revenue",
        "qty", "quantity", "age", "score", "value", "margin", "weight", "height",
        "total", "discount", "rating", "units", "earnings", "balance"
    ])

    if is_id_name and not is_measure_name:
        return "identifier"

    if pd.api.types.is_numeric_dtype(series):
        if is_lat_name:
            return "latitude"
        if is_lng_name:
            return "longitude"
        if unique_ratio > 0.85 and pd.api.types.is_integer_dtype(series) and not is_measure_name:
            return "identifier"
        return "numeric_measure"

    # String / Object Columns
    if is_id_name:
        return "identifier"

    # Check for long free text
    if not pd.api.types.is_numeric_dtype(series):
        avg_len = non_null_series.astype(str).str.len().mean()
        if avg_len > 40 and unique_ratio > 0.7:
            return "text"

    return "categorical"


def classify_dataset_columns(df):
    """
    Classifies all columns of a dataframe and produces a structured semantic profile.
    Guarantees that coordinates and identifiers are NOT treated as business numeric measures.
    """
    total_rows = len(df)
    semantic_map = {}

    measures = []
    geographic = []
    identifiers = []
    categoricals = []
    datetimes = []
    phones = []
    addresses = []
    postcodes = []
    emails = []
    texts = []
    booleans = []

    for col in df.columns:
        col_str = str(col)
        sem_type = classify_single_column(df[col], col_str, total_rows)
        semantic_map[col_str] = sem_type

        if sem_type == "numeric_measure":
            measures.append(col_str)
        elif sem_type in ["latitude", "longitude"]:
            geographic.append(col_str)
        elif sem_type == "identifier":
            identifiers.append(col_str)
        elif sem_type == "categorical":
            categoricals.append(col_str)
        elif sem_type == "datetime":
            datetimes.append(col_str)
        elif sem_type == "phone":
            phones.append(col_str)
            categoricals.append(col_str)
        elif sem_type == "address":
            addresses.append(col_str)
            categoricals.append(col_str)
        elif sem_type == "postcode":
            postcodes.append(col_str)
            categoricals.append(col_str)
        elif sem_type == "email":
            emails.append(col_str)
            categoricals.append(col_str)
        elif sem_type == "text":
            texts.append(col_str)
            categoricals.append(col_str)
        elif sem_type == "boolean":
            booleans.append(col_str)
            categoricals.append(col_str)

    return {
        "semantic_map": semantic_map,
        "numeric_measures": measures,
        "geographic_columns": geographic,
        "identifier_columns": identifiers,
        "categorical_columns": categoricals,
        "datetime_columns": datetimes,
        "phone_columns": phones,
        "address_columns": addresses,
        "postcode_columns": postcodes,
        "email_columns": emails,
        "text_columns": texts,
        "boolean_columns": booleans
    }
