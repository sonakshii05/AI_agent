import os
import io
import logging
from flask import Flask, render_template, request, jsonify, send_file
from werkzeug.utils import secure_filename

from services.data_analyzer import (
    load_dataset,
    analyze_full_dataset,
    get_dataset_profile,
    get_data_quality,
    generate_automated_insights,
    generate_visualizations,
    create_custom_chart,
    recommend_visualization,
    ask_ai_analyst,
    generate_smart_question_suggestions
)
from services.gemini_service import check_gemini_connection
from services.analytics_engine import (
    detect_anomalies,
    calculate_correlation_matrix,
    analyze_time_series,
    analyze_geography
)
from services.cleaner import clean_dataset, export_dataset_bytes
from services.pdf_generator import generate_pdf_report
from services.comparator import compare_datasets

logging.basicConfig(level=logging.INFO)
app = Flask(__name__)

# Configure upload directory
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50MB file size limit

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
ALLOWED_EXTENSIONS = {"csv", "xlsx", "xls"}


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def get_safe_file_path(filename):
    """Utility to secure filename and build full path within UPLOAD_FOLDER."""
    clean_name = secure_filename(filename)
    if not clean_name:
        return None, None
    file_path = os.path.join(app.config["UPLOAD_FOLDER"], clean_name)
    if not os.path.exists(file_path):
        return clean_name, None
    return clean_name, file_path


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/api/status", methods=["GET"])
def get_ai_status():
    """Returns runtime AI engine status (Gemini Connected vs Local Analytical Engine)."""
    status = check_gemini_connection()
    return jsonify({"success": True, "status": status})


@app.route("/upload", methods=["POST"])
def upload():
    if "file" not in request.files:
        return jsonify({
            "success": False,
            "error": "No file payload received. Please select a file to upload."
        }), 400

    file = request.files["file"]

    if file.filename == "":
        return jsonify({
            "success": False,
            "error": "No file selected. Please choose a valid CSV or Excel file."
        }), 400

    if not allowed_file(file.filename):
        return jsonify({
            "success": False,
            "error": "Upload failed: Unsupported file type. Please upload a .csv or .xlsx file."
        }), 400

    filename = secure_filename(file.filename)
    if not filename:
        filename = "dataset.csv"

    file_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)

    try:
        file.save(file_path)
    except Exception as e:
        app.logger.error(f"Failed to save file: {e}")
        return jsonify({
            "success": False,
            "error": "Upload failed: Unable to save the file on the server."
        }), 500

    try:
        df = load_dataset(file_path)
        analysis = analyze_full_dataset(df)

        return jsonify({
            "success": True,
            "filename": filename,
            "profile": analysis["profile"],
            "quality": analysis["quality"],
            "insights": analysis["insights"],
            "executive_summary": analysis["executive_summary"],
            "visualizations": analysis["visualizations"],
            "suggested_questions": analysis["suggested_questions"],
            "ai_status": analysis["ai_status"]
        })

    except ValueError as ve:
        return jsonify({
            "success": False,
            "error": f"Upload failed: {str(ve)}"
        }), 400

    except Exception as e:
        app.logger.error(f"Error analyzing dataset: {e}")
        return jsonify({
            "success": False,
            "error": "Upload failed: Unable to read this file. Please check that it is a valid CSV or Excel file."
        }), 400


@app.route("/dashboard/<filename>", methods=["GET"])
@app.route("/api/dashboard/<filename>", methods=["GET"])
def get_dashboard_data(filename):
    clean_name, file_path = get_safe_file_path(filename)
    if not file_path:
        return jsonify({"success": False, "error": "Dataset file not found."}), 404

    try:
        df = load_dataset(file_path)
        analysis = analyze_full_dataset(df)
        return jsonify({
            "success": True,
            "filename": clean_name,
            "profile": analysis["profile"],
            "quality": analysis["quality"],
            "insights": analysis["insights"],
            "executive_summary": analysis["executive_summary"],
            "visualizations": analysis["visualizations"],
            "suggested_questions": analysis["suggested_questions"],
            "ai_status": analysis["ai_status"]
        })
    except Exception as e:
        app.logger.error(f"Error retrieving dashboard for {filename}: {e}")
        return jsonify({"success": False, "error": "Unable to process requested dataset."}), 500


@app.route("/profile/<filename>", methods=["GET"])
@app.route("/api/profile/<filename>", methods=["GET"])
def get_profile_data(filename):
    clean_name, file_path = get_safe_file_path(filename)
    if not file_path:
        return jsonify({"success": False, "error": "Dataset file not found."}), 404

    try:
        df = load_dataset(file_path)
        profile = get_dataset_profile(df)
        return jsonify({"success": True, "filename": clean_name, "profile": profile})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/quality/<filename>", methods=["GET"])
@app.route("/api/quality/<filename>", methods=["GET"])
def get_quality_data(filename):
    clean_name, file_path = get_safe_file_path(filename)
    if not file_path:
        return jsonify({"success": False, "error": "Dataset file not found."}), 404

    try:
        df = load_dataset(file_path)
        quality = get_data_quality(df)
        return jsonify({"success": True, "filename": clean_name, "quality": quality})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/insights/<filename>", methods=["GET"])
def get_insights_data(filename):
    clean_name, file_path = get_safe_file_path(filename)
    if not file_path:
        return jsonify({"success": False, "error": "Dataset file not found."}), 404

    try:
        df = load_dataset(file_path)
        profile = get_dataset_profile(df)
        insights = generate_automated_insights(df, profile)
        return jsonify({"success": True, "filename": clean_name, "insights": insights})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/visualizations/<filename>", methods=["GET"])
@app.route("/api/visualizations/<filename>", methods=["GET"])
def get_visualizations_data(filename):
    clean_name, file_path = get_safe_file_path(filename)
    if not file_path:
        return jsonify({"success": False, "error": "Dataset file not found."}), 404

    try:
        df = load_dataset(file_path)
        profile = get_dataset_profile(df)
        visualizations = generate_visualizations(df, profile)
        return jsonify({"success": True, "filename": clean_name, "visualizations": visualizations})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/visualize", methods=["POST"])
def custom_visualize():
    data = request.get_json() or {}
    filename = data.get("filename")
    chart_type = data.get("chart_type", "bar")
    x_axis = data.get("x_axis")
    y_axis = data.get("y_axis")
    aggregation = data.get("aggregation", "sum")

    if not filename or not x_axis:
        return jsonify({"success": False, "error": "Missing filename or x_axis parameter."}), 400

    clean_name, file_path = get_safe_file_path(filename)
    if not file_path:
        return jsonify({"success": False, "error": "Dataset file not found."}), 404

    try:
        df = load_dataset(file_path)
        chart_spec = create_custom_chart(df, chart_type, x_axis, y_axis, aggregation)
        return jsonify({"success": True, "filename": clean_name, "chart": chart_spec})
    except ValueError as ve:
        return jsonify({"success": False, "error": str(ve)}), 400
    except Exception as e:
        app.logger.error(f"Error generating custom chart: {e}")
        return jsonify({"success": False, "error": f"Failed to generate {chart_type} chart."}), 500


@app.route("/api/recommend-chart", methods=["POST"])
def recommend_chart_endpoint():
    data = request.get_json() or {}
    filename = data.get("filename")
    intent = data.get("intent")

    if not filename:
        return jsonify({"success": False, "error": "Missing filename parameter."}), 400

    clean_name, file_path = get_safe_file_path(filename)
    if not file_path:
        return jsonify({"success": False, "error": "Dataset file not found."}), 404

    try:
        df = load_dataset(file_path)
        rec = recommend_visualization(df, intent)
        return jsonify({"success": True, "filename": clean_name, "recommendation": rec})
    except Exception as e:
        app.logger.error(f"Error recommending visualization: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/ask", methods=["POST"])
def ask_question():
    data = request.get_json() or {}
    filename = data.get("filename")
    question = data.get("question")
    history = data.get("history", [])

    if not filename or not question:
        return jsonify({"success": False, "error": "Missing filename or question parameter."}), 400

    clean_name, file_path = get_safe_file_path(filename)
    if not file_path:
        return jsonify({"success": False, "error": "Dataset file not found."}), 404

    try:
        df = load_dataset(file_path)
        response = ask_ai_analyst(df, question, conversation_history=history)
        ai_status = check_gemini_connection()
        return jsonify({
            "success": True,
            "filename": clean_name,
            "ai_response": response,
            "ai_status": ai_status
        })
    except Exception as e:
        app.logger.error(f"Error processing AI question: {e}")
        return jsonify({
            "success": False,
            "error": "Failed to process question. Please try rephrasing or check your dataset."
        }), 500


# ==========================================
# PHASE 2 & PHASE 4 ANALYTICS & POLISH ROUTES
# ==========================================

@app.route("/api/analytics/anomalies", methods=["POST"])
def get_anomalies_route():
    data = request.get_json() or {}
    filename = data.get("filename")
    column = data.get("column")
    method = data.get("method", "iqr")
    threshold = data.get("threshold")

    if not filename:
        return jsonify({"success": False, "error": "Missing filename parameter."}), 400

    clean_name, file_path = get_safe_file_path(filename)
    if not file_path:
        return jsonify({"success": False, "error": "Dataset file not found."}), 404

    try:
        df = load_dataset(file_path)
        res = detect_anomalies(df, column=column, method=method, threshold=threshold)
        return jsonify(res)
    except Exception as e:
        app.logger.error(f"Error in anomaly detection: {e}")
        return jsonify({"success": False, "error": "Failed to calculate anomaly detection."}), 500


@app.route("/api/analytics/correlation", methods=["POST"])
def get_correlation_route():
    data = request.get_json() or {}
    filename = data.get("filename")
    columns = data.get("columns")
    x_axis = data.get("x_axis")
    y_axis = data.get("y_axis")

    if not filename:
        return jsonify({"success": False, "error": "Missing filename parameter."}), 400

    clean_name, file_path = get_safe_file_path(filename)
    if not file_path:
        return jsonify({"success": False, "error": "Dataset file not found."}), 404

    try:
        df = load_dataset(file_path)
        res = calculate_correlation_matrix(df, columns=columns, x_axis=x_axis, y_axis=y_axis)
        return jsonify(res)
    except Exception as e:
        app.logger.error(f"Error in correlation analysis: {e}")
        return jsonify({"success": False, "error": "Failed to calculate correlation analysis."}), 500


@app.route("/api/analytics/timeseries", methods=["POST"])
def get_timeseries_route():
    data = request.get_json() or {}
    filename = data.get("filename")
    date_col = data.get("date_col")
    measure_col = data.get("measure_col")
    aggregation = data.get("aggregation", "sum")
    granularity = data.get("granularity", "monthly")

    if not filename:
        return jsonify({"success": False, "error": "Missing filename parameter."}), 400

    clean_name, file_path = get_safe_file_path(filename)
    if not file_path:
        return jsonify({"success": False, "error": "Dataset file not found."}), 404

    try:
        df = load_dataset(file_path)
        res = analyze_time_series(df, date_col=date_col, measure_col=measure_col, aggregation=aggregation, granularity=granularity)
        return jsonify(res)
    except Exception as e:
        app.logger.error(f"Error in time-series analysis: {e}")
        return jsonify({"success": False, "error": "Failed to execute time-series analysis."}), 500


@app.route("/api/analytics/geography", methods=["POST"])
def get_geography_route():
    data = request.get_json() or {}
    filename = data.get("filename")
    group_col = data.get("group_col")

    if not filename:
        return jsonify({"success": False, "error": "Missing filename parameter."}), 400

    clean_name, file_path = get_safe_file_path(filename)
    if not file_path:
        return jsonify({"success": False, "error": "Dataset file not found."}), 404

    try:
        df = load_dataset(file_path)
        res = analyze_geography(df, group_col=group_col)
        return jsonify(res)
    except Exception as e:
        app.logger.error(f"Error in geographic analysis: {e}")
        return jsonify({"success": False, "error": "Failed to execute geographic analysis."}), 500


@app.route("/api/clean", methods=["POST"])
def clean_dataset_route():
    data = request.get_json() or {}
    filename = data.get("filename")
    operations = data.get("operations", {})

    if not filename:
        return jsonify({"success": False, "error": "Missing filename parameter."}), 400

    clean_name, file_path = get_safe_file_path(filename)
    if not file_path:
        return jsonify({"success": False, "error": "Dataset file not found."}), 404

    try:
        df = load_dataset(file_path)
        res = clean_dataset(df, operations=operations)

        # Save cleaned dataset copy to server
        cleaned_filename = f"cleaned_{clean_name}"
        cleaned_path = os.path.join(app.config["UPLOAD_FOLDER"], cleaned_filename)
        res["cleaned_df"].to_csv(cleaned_path, index=False)

        return jsonify({
            "success": True,
            "cleaned_filename": cleaned_filename,
            "initial_rows": res["initial_rows"],
            "initial_cols": res["initial_cols"],
            "final_rows": res["final_rows"],
            "final_cols": res["final_cols"],
            "removed_rows": res["removed_rows"],
            "removed_cols": res["removed_cols"],
            "audit_summary": res["audit_summary"]
        })
    except Exception as e:
        app.logger.error(f"Error cleaning dataset: {e}")
        return jsonify({"success": False, "error": "Failed to execute dataset cleaning operations."}), 500


@app.route("/download/cleaned/<fmt>/<filename>", methods=["GET"])
def download_cleaned_route(fmt, filename):
    clean_name, file_path = get_safe_file_path(filename)
    if not file_path:
        return jsonify({"success": False, "error": "File not found."}), 404

    try:
        df = load_dataset(file_path)
        content_bytes, mime_type, out_filename = export_dataset_bytes(df, format=fmt)

        return send_file(
            io.BytesIO(content_bytes),
            mimetype=mime_type,
            as_attachment=True,
            download_name=out_filename
        )
    except Exception as e:
        app.logger.error(f"Error exporting cleaned dataset: {e}")
        return jsonify({"success": False, "error": "Failed to prepare export download."}), 500


@app.route("/download/pdf/<filename>", methods=["GET"])
def download_pdf_route(filename):
    clean_name, file_path = get_safe_file_path(filename)
    if not file_path:
        return jsonify({"success": False, "error": "Dataset file not found."}), 404

    try:
        df = load_dataset(file_path)
        pdf_bytes = generate_pdf_report(df, filename=clean_name)
        out_name = f"{os.path.splitext(clean_name)[0]}_report.pdf"

        return send_file(
            io.BytesIO(pdf_bytes),
            mimetype="application/pdf",
            as_attachment=True,
            download_name=out_name
        )
    except Exception as e:
        app.logger.error(f"Error generating PDF report: {e}")
        return jsonify({"success": False, "error": f"PDF report generation failed: {str(e)}"}), 500


@app.route("/upload/secondary", methods=["POST"])
def upload_secondary_route():
    if "file" not in request.files:
        return jsonify({"success": False, "error": "No file uploaded."}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"success": False, "error": "No file selected."}), 400

    if not allowed_file(file.filename):
        return jsonify({"success": False, "error": "Unsupported file format."}), 400

    filename = secure_filename(file.filename)
    if not filename:
        filename = "dataset_b.csv"

    file_path = os.path.join(app.config["UPLOAD_FOLDER"], f"sec_{filename}")
    try:
        file.save(file_path)
        df = load_dataset(file_path)
        profile = get_dataset_profile(df)
        return jsonify({
            "success": True,
            "filename": f"sec_{filename}",
            "original_name": filename,
            "rows": profile["rows"],
            "columns": profile["columns"]
        })
    except Exception as e:
        app.logger.error(f"Secondary upload error: {e}")
        return jsonify({"success": False, "error": "Failed to read secondary dataset."}), 400


@app.route("/api/compare", methods=["POST"])
def compare_route():
    data = request.get_json() or {}
    filename_a = data.get("filename_a")
    filename_b = data.get("filename_b")

    if not filename_a or not filename_b:
        return jsonify({"success": False, "error": "Missing filename_a or filename_b parameter."}), 400

    clean_a, path_a = get_safe_file_path(filename_a)
    clean_b, path_b = get_safe_file_path(filename_b)

    if not path_a or not path_b:
        return jsonify({"success": False, "error": "One or both dataset files were not found on the server."}), 404

    try:
        df_a = load_dataset(path_a)
        df_b = load_dataset(path_b)
        res = compare_datasets(df_a, clean_a, df_b, clean_b)
        return jsonify(res)
    except Exception as e:
        app.logger.error(f"Error comparing datasets: {e}")
        return jsonify({"success": False, "error": "Failed to compare datasets."}), 500


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)