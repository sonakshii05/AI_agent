import os
import pandas as pd
import numpy as np

from services.profiler import get_dataset_profile
from services.quality import get_data_quality
from services.insights import generate_automated_insights, generate_executive_summary
from services.visualizer import generate_visualizations, create_custom_chart, recommend_visualization
from services.ai_agent import ask_ai_analyst, generate_smart_question_suggestions
from services.gemini_service import check_gemini_connection


def load_dataset(file_path):
    """Loads a CSV or Excel file into a Pandas DataFrame."""
    if not os.path.exists(file_path):
        raise FileNotFoundError("Uploaded file was not found on the server.")

    if os.path.getsize(file_path) == 0:
        raise ValueError("The uploaded file is empty (0 bytes).")

    ext = os.path.splitext(file_path)[1].lower()

    if ext == ".csv":
        try:
            df = pd.read_csv(file_path)
        except UnicodeDecodeError:
            df = pd.read_csv(file_path, encoding="latin1")
    elif ext in [".xlsx", ".xls"]:
        df = pd.read_excel(file_path)
    else:
        raise ValueError("Unsupported file format. Please upload a CSV or XLSX file.")

    if df.empty:
        raise ValueError("The uploaded dataset contains no rows or data.")

    return df


def basic_profile(df):
    """Calculates dataset summary metrics using profiler module."""
    return get_dataset_profile(df)


def analyze_full_dataset(df):
    """
    Generates complete dataset analysis including profile, quality audit, automated insights,
    AI executive summary, smart question suggestions, and default visualizations.
    """
    profile = get_dataset_profile(df)
    quality = get_data_quality(df)
    insights = generate_automated_insights(df, profile)
    exec_summary = generate_executive_summary(df, profile, quality, insights)
    visualizations = generate_visualizations(df, profile)
    suggestions = generate_smart_question_suggestions(df)
    ai_status = check_gemini_connection()

    return {
        "profile": profile,
        "quality": quality,
        "insights": insights,
        "executive_summary": exec_summary,
        "visualizations": visualizations,
        "suggested_questions": suggestions,
        "ai_status": ai_status
    }