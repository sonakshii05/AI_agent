import pandas as pd
import numpy as np
import logging
from services.semantic_classifier import classify_dataset_columns
from services.visualizer import get_base_dark_layout

logger = logging.getLogger("analytics_engine")

# ==========================================
# 1. ANOMALY DETECTION SYSTEM
# ==========================================

def detect_anomalies(df, column=None, method="iqr", threshold=None):
    """
    Detects anomalies in numeric measure columns.
    Excludes identifiers, coordinates, phone numbers, postcodes, etc.
    """
    sem = classify_dataset_columns(df)
    valid_measures = sem["numeric_measures"]

    if not valid_measures:
        return {
            "success": False,
            "error": "This dataset does not contain suitable numeric measures for anomaly detection."
        }

    target_col = column if (column and column in valid_measures) else valid_measures[0]
    series = df[target_col].dropna()

    if len(series) < 4:
        return {
            "success": False,
            "error": f"Column '{target_col}' has insufficient non-null numeric rows for anomaly detection."
        }

    total_rows = len(df)
    non_null_cnt = len(series)
    min_val = float(series.min())
    max_val = float(series.max())
    method_upper = str(method).upper()

    anomalous_indices = []
    lower_bound = None
    upper_bound = None
    applied_method = "IQR"

    if method_upper == "ZSCORE" or method_upper == "Z-SCORE":
        std_val = float(series.std())
        mean_val = float(series.mean())
        
        # Check if Z-score is appropriate (avoid if std is 0 or data is extremely skewed)
        if std_val > 0:
            z_thresh = float(threshold) if threshold is not None else 3.0
            z_scores = (series - mean_val) / std_val
            anomalous_mask = z_scores.abs() > z_thresh
            anomalous_indices = series[anomalous_mask].index.tolist()
            lower_bound = round(mean_val - z_thresh * std_val, 2)
            upper_bound = round(mean_val + z_thresh * std_val, 2)
            applied_method = f"Z-Score (|Z| > {z_thresh})"
        else:
            # Fall back to IQR if Z-score is inappropriate
            method_upper = "IQR"

    if method_upper == "IQR" or applied_method == "IQR":
        q1 = float(series.quantile(0.25))
        q3 = float(series.quantile(0.75))
        iqr = q3 - q1
        mult = float(threshold) if threshold is not None else 1.5
        lower_bound = round(q1 - mult * iqr, 2)
        upper_bound = round(q3 + mult * iqr, 2)
        anomalous_mask = (series < lower_bound) | (series > upper_bound)
        anomalous_indices = series[anomalous_mask].index.tolist()
        applied_method = f"IQR (1.5x IQR)"

    anomaly_cnt = len(anomalous_indices)
    anomaly_pct = round((anomaly_cnt / non_null_cnt) * 100, 2)

    # Get sample anomalous records (first 20)
    anomalous_df = df.loc[anomalous_indices].head(20)
    anomalous_records = anomalous_df.to_dict(orient="records")
    clean_records = []
    for r in anomalous_records:
        clean_r = {}
        for k, v in r.items():
            if pd.isna(v):
                clean_r[str(k)] = None
            elif isinstance(v, (int, float, np.number)):
                clean_r[str(k)] = float(v) if not isinstance(v, (int, np.integer)) else int(v)
            else:
                clean_r[str(k)] = str(v)
        clean_records.append(clean_r)

    # Build Plotly visualization highlighting anomalies
    normal_indices = [i for i in series.index if i not in set(anomalous_indices)]
    normal_series = series.loc[normal_indices].head(1000)
    anomaly_series = series.loc[anomalous_indices].head(500)

    chart_spec = {
        "id": f"anomaly_chart_{target_col}",
        "title": f"Anomaly Detection for {target_col} ({applied_method})",
        "type": "scatter",
        "data": [
            {
                "x": list(range(len(normal_series))),
                "y": [round(float(v), 2) for v in normal_series],
                "name": "Normal Value",
                "type": "scatter",
                "mode": "markers",
                "marker": {"color": "#06b6d4", "size": 6, "opacity": 0.7}
            },
            {
                "x": list(range(len(anomaly_series))),
                "y": [round(float(v), 2) for v in anomaly_series],
                "name": "Statistical Outlier",
                "type": "scatter",
                "mode": "markers",
                "marker": {"color": "#ef4444", "size": 10, "symbol": "diamond"}
            }
        ],
        "layout": get_base_dark_layout(
            f"Anomalies in {target_col} ({applied_method})",
            xaxis_title="Record Index",
            yaxis_title=target_col
        )
    }

    explanation = (
        f"{anomaly_cnt} record{'s were' if anomaly_cnt != 1 else ' was'} detected as unusual "
        f"or statistical outlier{'s' if anomaly_cnt != 1 else ''} based on the {applied_method} method."
    )

    return {
        "success": True,
        "column": target_col,
        "available_columns": valid_measures,
        "method": applied_method,
        "total_rows": total_rows,
        "non_null_rows": non_null_cnt,
        "anomaly_count": anomaly_cnt,
        "anomaly_percentage": anomaly_pct,
        "lower_bound": lower_bound,
        "upper_bound": upper_bound,
        "min_value": round(min_val, 2),
        "max_value": round(max_val, 2),
        "explanation": explanation,
        "anomalous_rows": clean_records,
        "column_names": [str(c) for c in df.columns],
        "chart": chart_spec
    }


# ==========================================
# 2. CORRELATION ANALYSIS SYSTEM
# ==========================================

def calculate_correlation_matrix(df, columns=None, x_axis=None, y_axis=None):
    """
    Calculates Pearson correlation matrix for meaningful numeric measures.
    Excludes identifiers, coordinates, phone numbers, postcodes, etc.
    """
    sem = classify_dataset_columns(df)
    valid_measures = sem["numeric_measures"]

    if len(valid_measures) < 2:
        return {
            "success": False,
            "error": "Dataset requires at least two valid numeric measure columns for correlation analysis."
        }

    target_cols = [c for c in columns if c in valid_measures] if columns else valid_measures[:10]
    if len(target_cols) < 2:
        target_cols = valid_measures[:10]

    clean_df = df[target_cols].dropna()
    if len(clean_df) < 3:
        return {
            "success": False,
            "error": "Insufficient complete rows across numeric measures to calculate correlations."
        }

    corr_df = clean_df.corr(method="pearson").round(3).replace({np.nan: 0, np.inf: 0, -np.inf: 0})
    
    # Extract pairs
    pairs = []
    cols = corr_df.columns.tolist()
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            c1, c2 = cols[i], cols[j]
            val = float(corr_df.loc[c1, c2])
            pairs.append({
                "column_a": c1,
                "column_b": c2,
                "correlation": val,
                "abs_corr": abs(val)
            })

    sorted_pairs = sorted(pairs, key=lambda x: x["correlation"], reverse=True)
    strongest_pos = [p for p in sorted_pairs if p["correlation"] > 0][:5]
    strongest_neg = [p for p in sorted_pairs if p["correlation"] < 0][-5:]
    strongest_neg.reverse()

    # Matrix for heatmap visualization
    z_data = [[float(v) for v in row] for row in corr_df.values.tolist()]
    axis_labels = [str(c) for c in corr_df.columns]

    heatmap_layout = get_base_dark_layout("Pearson Correlation Matrix")
    heatmap_layout["margin"] = {"l": 80, "r": 30, "t": 50, "b": 80}

    heatmap_spec = {
        "id": "correlation_heatmap",
        "title": "Correlation Matrix Heatmap",
        "type": "heatmap",
        "data": [{
            "z": z_data, "x": axis_labels, "y": axis_labels,
            "type": "heatmap", "colorscale": "Viridis", "showscale": True
        }],
        "layout": heatmap_layout
    }

    # Selected scatter plot pair
    col_x = x_axis if (x_axis and x_axis in valid_measures) else (strongest_pos[0]["column_a"] if strongest_pos else valid_measures[0])
    col_y = y_axis if (y_axis and y_axis in valid_measures and y_axis != col_x) else (
        strongest_pos[0]["column_b"] if (strongest_pos and strongest_pos[0]["column_b"] != col_x) else (
            valid_measures[1] if len(valid_measures) > 1 else valid_measures[0]
        )
    )

    scatter_df = df[[col_x, col_y]].dropna().head(500)
    r_val = round(float(df[col_x].corr(df[col_y])), 3) if not scatter_df.empty else 0.0

    # Trendline calculation (linear regression y = mx + b)
    x_vals = [float(v) for v in scatter_df[col_x]]
    y_vals = [float(v) for v in scatter_df[col_y]]
    
    trend_x = []
    trend_y = []
    if len(x_vals) > 1:
        try:
            m, b = np.polyfit(x_vals, y_vals, 1)
            min_x, max_x = min(x_vals), max(x_vals)
            trend_x = [min_x, max_x]
            trend_y = [round(float(m * min_x + b), 2), round(float(m * max_x + b), 2)]
        except Exception:
            pass

    scatter_data = [{
        "x": x_vals,
        "y": y_vals,
        "name": "Data Points",
        "type": "scatter",
        "mode": "markers",
        "marker": {"size": 8, "color": "#6366f1", "opacity": 0.7}
    }]

    if trend_x:
        scatter_data.append({
            "x": trend_x,
            "y": trend_y,
            "name": f"Trendline (r = {r_val})",
            "type": "scatter",
            "mode": "lines",
            "line": {"color": "#f59e0b", "width": 3, "dash": "dash"}
        })

    scatter_spec = {
        "id": f"corr_scatter_{col_x}_{col_y}",
        "title": f"Scatter Plot: {col_x} vs {col_y} (r = {r_val})",
        "type": "scatter",
        "data": scatter_data,
        "layout": get_base_dark_layout(f"{col_x} vs {col_y} (Pearson r = {r_val})", xaxis_title=col_x, yaxis_title=col_y)
    }

    ai_statement = (
        f"**{col_x}** and **{col_y}** show a "
        f"{'strong positive' if r_val > 0.6 else ('moderate positive' if r_val > 0.3 else ('strong negative' if r_val < -0.6 else ('moderate negative' if r_val < -0.3 else 'weak or no')))} "
        f"correlation (r = {r_val}). Note that correlation indicates statistical association and does not imply causation."
    )

    return {
        "success": True,
        "available_columns": valid_measures,
        "selected_x": col_x,
        "selected_y": col_y,
        "correlation_r": r_val,
        "matrix": corr_df.to_dict(),
        "strongest_positive": strongest_pos,
        "strongest_negative": strongest_neg,
        "heatmap_chart": heatmap_spec,
        "scatter_chart": scatter_spec,
        "ai_explanation": ai_statement
    }


# ==========================================
# 3. TIME-SERIES ANALYSIS ENGINE
# ==========================================

def analyze_time_series(df, date_col=None, measure_col=None, aggregation="sum", granularity="monthly"):
    """
    Builds time-series intelligence. Automatically detects datetime columns.
    Returns clear fallback message if no datetime column exists.
    """
    sem = classify_dataset_columns(df)
    valid_measures = sem["numeric_measures"]
    detected_dates = sem["datetime_columns"]

    # Secondary check for datetime columns if semantic classifier missed object strings
    if not detected_dates:
        for c in df.columns:
            if any(k in str(c).lower() for k in ["date", "time", "year", "month", "timestamp", "created", "order_date"]):
                try:
                    pd.to_datetime(df[c].dropna().head(20))
                    detected_dates.append(str(c))
                except Exception:
                    pass

    if not detected_dates:
        return {
            "success": False,
            "has_time_series": False,
            "error": "No suitable date/time column was detected in this dataset."
        }

    target_date = date_col if (date_col and date_col in detected_dates) else detected_dates[0]
    target_measure = measure_col if (measure_col and measure_col in valid_measures) else (valid_measures[0] if valid_measures else None)

    # Convert date column to pandas Datetime
    try:
        temp_df = df[[target_date] + ([target_measure] if target_measure else [])].dropna().copy()
        temp_df["parsed_datetime"] = pd.to_datetime(temp_df[target_date], errors="coerce")
        temp_df = temp_df.dropna(subset=["parsed_datetime"]).sort_values("parsed_datetime")
    except Exception as e:
        return {
            "success": False,
            "has_time_series": False,
            "error": f"Failed to parse date column '{target_date}': {str(e)}"
        }

    if temp_df.empty:
        return {
            "success": False,
            "has_time_series": False,
            "error": f"No valid date rows could be parsed from '{target_date}'."
        }

    # Map Granularity Resample Rules
    gran_lower = str(granularity).lower()
    freq_map = {
        "daily": "D",
        "weekly": "W",
        "monthly": "ME",
        "quarterly": "QE",
        "yearly": "YE"
    }
    freq_rule = freq_map.get(gran_lower, "ME")

    agg_func = str(aggregation).lower()
    if agg_func not in ["sum", "mean", "median", "min", "max", "count"]:
        agg_func = "sum"

    # Perform Resampling & Aggregation
    temp_df.set_index("parsed_datetime", inplace=True)
    
    if target_measure and agg_func != "count":
        resampled = temp_df[target_measure].resample(freq_rule).agg(agg_func).dropna()
    else:
        resampled = temp_df[target_date].resample(freq_rule).count().dropna()
        target_measure = "Record Count"
        agg_func = "count"

    if resampled.empty:
        return {
            "success": False,
            "has_time_series": True,
            "error": "No aggregated time-series periods resulted from current settings."
        }

    # Format Date Labels
    date_labels = [dt.strftime("%Y-%m-%d") for dt in resampled.index]
    values = [round(float(v), 2) for v in resampled.values]

    # Trend Metrics Calculations
    first_val = values[0]
    last_val = values[-1]
    abs_change = round(last_val - first_val, 2)
    pct_change = round(((last_val - first_val) / first_val * 100), 2) if first_val != 0 else 0.0

    min_val = min(values)
    max_val = max(values)
    avg_val = round(float(np.mean(values)), 2)

    min_date = date_labels[values.index(min_val)]
    max_date = date_labels[values.index(max_val)]

    direction = "increasing" if pct_change > 2 else ("decreasing" if pct_change < -2 else "stable")
    trend_text = f"{target_measure} {'increased' if pct_change >= 0 else 'decreased'} by {abs(pct_change)}% over the selected period."

    # Detect Peaks and Sudden Changes
    std_val = float(np.std(values)) if len(values) > 1 else 0.0
    peaks = []
    valleys = []
    for idx, (dt_str, val) in enumerate(zip(date_labels, values)):
        if std_val > 0 and (val - avg_val) > (1.5 * std_val):
            peaks.append({"date": dt_str, "value": val})
        elif std_val > 0 and (avg_val - val) > (1.5 * std_val):
            valleys.append({"date": dt_str, "value": val})

    # Build Interactive Plotly Line Chart
    chart_spec = {
        "id": f"time_series_{target_date}_{target_measure}",
        "title": f"{agg_func.capitalize()} of {target_measure} ({granularity.capitalize()})",
        "type": "line",
        "data": [{
            "x": date_labels,
            "y": values,
            "type": "scatter",
            "mode": "lines+markers",
            "line": {"color": "#10b981", "width": 3},
            "marker": {"size": 6, "color": "#34d399"}
        }],
        "layout": get_base_dark_layout(
            f"{agg_func.capitalize()} of {target_measure} over Time",
            xaxis_title="Date Period",
            yaxis_title=f"{target_measure}"
        )
    }

    return {
        "success": True,
        "has_time_series": True,
        "date_column": target_date,
        "measure_column": target_measure,
        "available_dates": detected_dates,
        "available_measures": valid_measures,
        "granularity": granularity,
        "aggregation": agg_func,
        "periods_count": len(values),
        "first_value": first_val,
        "last_value": last_val,
        "absolute_change": abs_change,
        "percentage_change": pct_change,
        "min_value": min_val,
        "min_date": min_date,
        "max_value": max_val,
        "max_date": max_date,
        "average_value": avg_val,
        "trend_direction": direction,
        "trend_summary": trend_text,
        "peaks": peaks[:5],
        "valleys": valleys[:5],
        "chart": chart_spec
    }


# ==========================================
# 4. GEOGRAPHIC ANALYSIS ENGINE
# ==========================================

def analyze_geography(df, group_col=None):
    """
    Builds geographic intelligence.
    Automatically detects latitude, longitude, and geographic categories (Country, State, City).
    Guards against SUM(Latitude) or SUM(Longitude).
    """
    sem = classify_dataset_columns(df)
    lat_cols = [c for c, t in sem["semantic_map"].items() if t == "latitude"]
    lng_cols = [c for c, t in sem["semantic_map"].items() if t == "longitude"]

    country_col = next((c for c in df.columns if any(k in str(c).lower() for k in ["country", "nation"])), None)
    state_col = next((c for c in df.columns if any(k in str(c).lower() for k in ["state", "province", "region", "territory"])), None)
    city_col = next((c for c in df.columns if any(k in str(c).lower() for k in ["city", "town", "municipality"])), None)

    has_coords = bool(lat_cols and lng_cols)
    has_geo_cats = bool(country_col or state_col or city_col)

    if not has_coords and not has_geo_cats:
        return {
            "success": False,
            "error": "No geographic attributes (Latitude/Longitude coordinates or Country/State/City columns) were detected in this dataset."
        }

    total_locations = len(df)
    geo_metrics = {
        "total_records": total_locations,
        "has_coordinates": has_coords,
        "has_categories": has_geo_cats
    }

    # Grouping Breakdown
    active_group = group_col if (group_col and group_col in df.columns) else (country_col or state_col or city_col or sem["categorical_columns"][0] if sem["categorical_columns"] else df.columns[0])

    # Distribution summaries
    if country_col:
        c_counts = df[country_col].value_counts()
        geo_metrics["distinct_countries"] = int(df[country_col].nunique())
        geo_metrics["top_countries"] = {str(k): int(v) for k, v in c_counts.head(10).items()}

    if state_col:
        s_counts = df[state_col].value_counts()
        geo_metrics["distinct_states"] = int(df[state_col].nunique())
        geo_metrics["top_states"] = {str(k): int(v) for k, v in s_counts.head(10).items()}

    if city_col:
        ct_counts = df[city_col].value_counts()
        geo_metrics["distinct_cities"] = int(df[city_col].nunique())
        geo_metrics["top_cities"] = {str(k): int(v) for k, v in ct_counts.head(10).items()}

    # Selected Group Distribution
    group_counts = df[active_group].value_counts().head(10)
    top_region = str(group_counts.index[0]) if not group_counts.empty else "N/A"
    top_region_count = int(group_counts.iloc[0]) if not group_counts.empty else 0

    group_breakdown = []
    for k, v in group_counts.items():
        group_breakdown.append({
            "region": str(k),
            "count": int(v),
            "percentage": round((int(v) / total_locations) * 100, 2)
        })

    geo_metrics["active_group_column"] = active_group
    geo_metrics["top_region"] = top_region
    geo_metrics["top_region_count"] = top_region_count
    geo_metrics["group_breakdown"] = group_breakdown

    # Build Plotly Geographic Scatter Map / Coordinate Chart
    chart_spec = None
    if has_coords:
        lat_c = lat_cols[0]
        lng_c = lng_cols[0]

        clean_geo = df[[lng_c, lat_c, active_group]].dropna().head(1000)
        
        # Color by active group category
        unique_groups = clean_geo[active_group].value_counts().head(8).index.tolist()
        data_traces = []
        for g in unique_groups:
            sub = clean_geo[clean_geo[active_group] == g]
            data_traces.append({
                "x": [float(v) for v in sub[lng_c]],
                "y": [float(v) for v in sub[lat_c]],
                "name": str(g),
                "type": "scatter",
                "mode": "markers",
                "marker": {"size": 7, "opacity": 0.8}
            })

        chart_layout = get_base_dark_layout(
            f"Geographic Coordinates Map (Grouped by {active_group})",
            xaxis_title="Longitude",
            yaxis_title="Latitude"
        )
        chart_layout["xaxis"]["range"] = [-180, 180]
        chart_layout["yaxis"]["range"] = [-90, 90]

        chart_spec = {
            "id": f"geo_map_{lat_c}_{lng_c}",
            "title": f"Geographic Distribution by {active_group}",
            "type": "scatter",
            "data": data_traces,
            "layout": chart_layout
        }

    summary_text = (
        f"The dataset contains {total_locations:,} location records "
        f"across {geo_metrics.get('distinct_countries', 1)} countries and "
        f"{geo_metrics.get('distinct_cities', len(group_breakdown))} cities/regions. "
        f"The most represented region is '{top_region}' with {top_region_count:,} locations."
    )

    return {
        "success": True,
        "metrics": geo_metrics,
        "summary": summary_text,
        "latitude_column": lat_cols[0] if lat_cols else None,
        "longitude_column": lng_cols[0] if lng_cols else None,
        "available_group_columns": [c for c in [country_col, state_col, city_col] if c] + sem["categorical_columns"],
        "chart": chart_spec
    }
