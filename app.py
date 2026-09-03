import os
import logging
from flask import Flask, render_template, request, jsonify
from werkzeug.utils import secure_filename

from services.data_analyzer import (
    load_dataset,
    analyze_full_dataset,
    get_dataset_profile,
    get_data_quality,
    generate_automated_insights,
    generate_visualizations,
    create_custom_chart,
    ask_ai_analyst
)


app = Flask(__name__)

# Configure upload directory
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50MB file size limit

# Ensure uploads directory exists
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
            "visualizations": analysis["visualizations"]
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
            "visualizations": analysis["visualizations"]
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


@app.route("/api/ask", methods=["POST"])
def ask_question():
    data = request.get_json() or {}
    filename = data.get("filename")
    question = data.get("question")

    if not filename or not question:
        return jsonify({"success": False, "error": "Missing filename or question parameter."}), 400

    clean_name, file_path = get_safe_file_path(filename)
    if not file_path:
        return jsonify({"success": False, "error": "Dataset file not found."}), 404

    try:
        df = load_dataset(file_path)
        response = ask_ai_analyst(df, question)
        return jsonify({"success": True, "filename": clean_name, "ai_response": response})
    except Exception as e:
        app.logger.error(f"Error processing AI question: {e}")
        return jsonify({
            "success": False,
            "error": "Failed to process question. Please try rephrasing or check your dataset."
        }), 500


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)