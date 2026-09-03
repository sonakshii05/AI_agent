import os
import pandas as pd
import numpy as np

from services.profiler import get_dataset_profile
from services.quality import get_data_quality
from services.insights import generate_automated_insights
from services.visualizer import generate_visualizations, create_custom_chart
from services.ai_agent import ask_ai_analyst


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
    """Generates complete dataset analysis including profile, quality audit, automated insights, and visualizations."""
    profile = get_dataset_profile(df)
    quality = get_data_quality(df)
    insights = generate_automated_insights(df, profile)
    visualizations = generate_visualizations(df, profile)

    return {
        "profile": profile,
        "quality": quality,
        "insights": insights,
        "visualizations": visualizations
    }