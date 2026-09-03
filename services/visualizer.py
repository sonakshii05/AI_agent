import pandas as pd
import numpy as np


def get_base_dark_layout(title_text, xaxis_title="", yaxis_title=""):
    """Returns standardized dark-theme Plotly layout dictionary."""
    return {
        "title": {
            "text": title_text,
            "font": {"size": 16, "color": "#f8fafc", "family": "Inter, sans-serif"}
        },
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "font": {"color": "#94a3b8", "family": "Inter, sans-serif"},
        "margin": {"l": 60, "r": 30, "t": 50, "b": 60},
        "xaxis": {
            "title": xaxis_title,
            "gridcolor": "#1e293b",
            "zerolinecolor": "#334155",
            "tickfont": {"color": "#94a3b8"}
        },
        "yaxis": {
            "title": yaxis_title,
            "gridcolor": "#1e293b",
            "zerolinecolor": "#334155",
            "tickfont": {"color": "#94a3b8"}
        },
        "autosize": True
    }


def create_custom_chart(df, chart_type, x_axis, y_axis=None, aggregation="sum"):
    """Generates custom Plotly chart specifications based on user selected controls."""
    if x_axis not in df.columns:
        raise ValueError(f"Column '{x_axis}' does not exist in dataset.")

    chart_type = str(chart_type).lower()
    agg_func = str(aggregation).lower()
    if agg_func not in ["sum", "mean", "count", "min", "max", "median"]:
        agg_func = "sum"

    # 1. BAR CHART
    if chart_type == "bar":
        if y_axis and y_axis in df.columns:
            grouped = df.groupby(x_axis)[y_axis].agg(agg_func).dropna().sort_values(ascending=False).head(20)
            x_vals = [str(k) for k in grouped.index]
            y_vals = [round(float(v), 2) for v in grouped.values]
            y_label = f"{agg_func.capitalize()} of {y_axis}"
        else:
            counts = df[x_axis].value_counts().head(20)
            x_vals = [str(k) for k in counts.index]
            y_vals = [int(v) for v in counts.values]
            y_label = "Count"

        return {
            "id": f"custom_bar_{x_axis}",
            "title": f"{x_axis} vs {y_label}",
            "type": "bar",
            "data": [{
                "x": x_vals, "y": y_vals,
                "type": "bar",
                "marker": {"color": "#06b6d4", "line": {"color": "#0891b2", "width": 1}}
            }],
            "layout": get_base_dark_layout(f"{x_axis} by {y_label}", xaxis_title=x_axis, yaxis_title=y_label)
        }

    # 2. LINE CHART
    elif chart_type == "line":
        if y_axis and y_axis in df.columns:
            temp_df = df[[x_axis, y_axis]].dropna().copy()
            if pd.api.types.is_object_dtype(temp_df[x_axis]):
                try:
                    temp_df[x_axis] = pd.to_datetime(temp_df[x_axis])
                except Exception:
                    pass
            temp_df = temp_df.sort_values(x_axis)
            grouped = temp_df.groupby(x_axis)[y_axis].agg(agg_func)
            x_vals = [str(k)[:10] for k in grouped.index]
            y_vals = [round(float(v), 2) for v in grouped.values]
            y_label = f"{agg_func.capitalize()} of {y_axis}"
        else:
            series = df[x_axis].dropna()
            x_vals = [str(i) for i in range(1, len(series) + 1)]
            y_vals = [float(v) for v in series]
            y_label = x_axis

        return {
            "id": f"custom_line_{x_axis}",
            "title": f"Line Trend: {x_axis} vs {y_label}",
            "type": "line",
            "data": [{
                "x": x_vals, "y": y_vals,
                "type": "scatter", "mode": "lines+markers",
                "line": {"color": "#10b981", "width": 2},
                "marker": {"size": 6, "color": "#34d399"}
            }],
            "layout": get_base_dark_layout(f"{y_label} over {x_axis}", xaxis_title=x_axis, yaxis_title=y_label)
        }

    # 3. PIE CHART
    elif chart_type == "pie":
        if y_axis and y_axis in df.columns:
            grouped = df.groupby(x_axis)[y_axis].agg(agg_func).dropna().sort_values(ascending=False).head(10)
            labels = [str(k) for k in grouped.index]
            values = [round(float(v), 2) for v in grouped.values]
        else:
            counts = df[x_axis].value_counts().head(10)
            labels = [str(k) for k in counts.index]
            values = [int(v) for v in counts.values]

        layout = get_base_dark_layout(f"Share of {x_axis}")
        layout["margin"] = {"l": 40, "r": 40, "t": 50, "b": 40}

        return {
            "id": f"custom_pie_{x_axis}",
            "title": f"Distribution of {x_axis}",
            "type": "pie",
            "data": [{
                "labels": labels, "values": values,
                "type": "pie", "hole": 0.4
            }],
            "layout": layout
        }

    # 4. SCATTER PLOT
    elif chart_type == "scatter":
        if not y_axis or y_axis not in df.columns:
            raise ValueError("Scatter plot requires a valid Y Axis numeric column.")

        clean_df = df[[x_axis, y_axis]].dropna().head(500)
        x_vals = [float(v) for v in clean_df[x_axis]]
        y_vals = [float(v) for v in clean_df[y_axis]]

        return {
            "id": f"custom_scatter_{x_axis}_{y_axis}",
            "title": f"Scatter: {x_axis} vs {y_axis}",
            "type": "scatter",
            "data": [{
                "x": x_vals, "y": y_vals,
                "type": "scatter", "mode": "markers",
                "marker": {"size": 8, "color": "#6366f1", "opacity": 0.75}
            }],
            "layout": get_base_dark_layout(f"{x_axis} vs {y_axis}", xaxis_title=x_axis, yaxis_title=y_axis)
        }

    # 5. HISTOGRAM
    elif chart_type == "histogram":
        series = df[x_axis].dropna()
        vals = [float(v) for v in series]

        return {
            "id": f"custom_hist_{x_axis}",
            "title": f"Histogram of {x_axis}",
            "type": "histogram",
            "data": [{
                "x": vals, "type": "histogram",
                "marker": {"color": "#a855f7", "line": {"color": "#9333ea", "width": 1}},
                "opacity": 0.85
            }],
            "layout": get_base_dark_layout(f"Distribution of {x_axis}", xaxis_title=x_axis, yaxis_title="Frequency")
        }

    # 6. BOX PLOT
    elif chart_type == "box":
        target_col = y_axis if (y_axis and y_axis in df.columns) else x_axis
        group_col = x_axis if (y_axis and y_axis in df.columns) else None

        data_traces = []
        if group_col and group_col in df.columns:
            top_cats = df[group_col].value_counts().head(8).index
            for cat in top_cats:
                cat_vals = df[df[group_col] == cat][target_col].dropna().tolist()
                if cat_vals:
                    data_traces.append({
                        "y": [float(v) for v in cat_vals],
                        "name": str(cat),
                        "type": "box"
                    })
        else:
            vals = df[target_col].dropna().tolist()
            data_traces.append({
                "y": [float(v) for v in vals],
                "name": str(target_col),
                "type": "box",
                "marker": {"color": "#f43f5e"}
            })

        return {
            "id": f"custom_box_{target_col}",
            "title": f"Box Plot of {target_col}",
            "type": "box",
            "data": data_traces,
            "layout": get_base_dark_layout(f"Box Plot: {target_col}", xaxis_title=group_col or "", yaxis_title=target_col)
        }

    else:
        raise ValueError(f"Unsupported chart type: {chart_type}")


def generate_visualizations(df, profile_info):
    """Dynamically generates default automated dashboard visualizations prioritizing numeric measures."""
    charts = []

    measures = profile_info.get("numeric_measures", [])
    all_num = profile_info.get("numeric_columns", [])
    numeric_cols = measures if measures else all_num

    categorical_cols = profile_info.get("categorical_columns", [])
    date_cols = profile_info.get("date_columns", [])

    # 1. Distribution Chart (Histogram)
    if numeric_cols:
        try:
            charts.append(create_custom_chart(df, "histogram", numeric_cols[0]))
        except Exception:
            pass

    # 2. Bar Chart
    if categorical_cols:
        cat_col = categorical_cols[0]
        num_col = numeric_cols[0] if numeric_cols else None
        try:
            charts.append(create_custom_chart(df, "bar", cat_col, num_col, "mean" if num_col else "count"))
        except Exception:
            pass


    # 3. Time Series Line Chart
    if date_cols and numeric_cols:
        try:
            charts.append(create_custom_chart(df, "line", date_cols[0], numeric_cols[0]))
        except Exception:
            pass

    # 4. Correlation Matrix Heatmap
    if len(numeric_cols) >= 2:
        try:
            selected_num = numeric_cols[:6]
            corr_matrix = df[selected_num].corr().replace({np.nan: 0, np.inf: 0, -np.inf: 0})
            z_data = [[round(float(val), 2) for val in row] for row in corr_matrix.values.tolist()]
            axis_labels = [str(c) for c in corr_matrix.columns.tolist()]

            heatmap_layout = get_base_dark_layout("Numeric Features Correlation Matrix")
            heatmap_layout["margin"] = {"l": 80, "r": 30, "t": 50, "b": 80}

            charts.append({
                "id": "chart_heatmap",
                "title": "Correlation Matrix",
                "type": "heatmap",
                "data": [{
                    "z": z_data, "x": axis_labels, "y": axis_labels,
                    "type": "heatmap", "colorscale": "Viridis", "showscale": True
                }],
                "layout": heatmap_layout
            })
        except Exception:
            pass

    # 5. Box Plot
    if numeric_cols:
        try:
            cat_col = categorical_cols[0] if categorical_cols else None
            charts.append(create_custom_chart(df, "box", x_axis=cat_col or numeric_cols[0], y_axis=numeric_cols[0] if cat_col else None))
        except Exception:
            pass

    return charts
