import os
import json
import re
import logging
from dotenv import load_dotenv

# Load environment variables from .env if present
load_dotenv()

logger = logging.getLogger("gemini_service")
logger.setLevel(logging.INFO)

HAS_GEMINI_SDK = False
try:
    import google.generativeai as genai
    HAS_GEMINI_SDK = True
except ImportError:
    HAS_GEMINI_SDK = False


def get_api_key():
    """Retrieve Gemini API Key securely without logging or exposing it."""
    return os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")


def check_gemini_connection():
    """
    Checks if Gemini SDK is installed and API key is configured.
    Returns dict with connection state and user-friendly mode string.
    """
    api_key = get_api_key()
    if HAS_GEMINI_SDK and api_key and len(api_key.strip()) > 5:
        return {
            "connected": True,
            "mode": "Gemini Connected",
            "provider": "Google Gemini API"
        }
    return {
        "connected": False,
        "mode": "Local Analytical Engine",
        "provider": "Deterministic Pandas Engine"
    }


def _get_configured_model():
    """Helper to configure and return GenerativeModel instance."""
    api_key = get_api_key()
    if not HAS_GEMINI_SDK or not api_key:
        return None
    try:
        genai.configure(api_key=api_key)
        # Using active Gemini model
        return genai.GenerativeModel("gemini-3.6-flash")
    except Exception as e:
        logger.error(f"Failed to configure Gemini SDK: {e}")
        return None


def generate_analytical_plan(question, semantic_schema, conversation_history=None):
    """
    Asks Gemini to determine analytical intent and pick appropriate tool + arguments.
    Returns structured JSON dict or None if API unavailable.
    """
    model = _get_configured_model()
    if not model:
        return None

    history_str = ""
    if conversation_history:
        recent = conversation_history[-4:]
        history_str = "\nRecent Conversation Context:\n" + "\n".join(
            [f"User: {h.get('question')}\nAI: {h.get('answer_summary')}" for h in recent]
        ) + "\n"

    system_prompt = f"""You are an AI Data Analyst Planner. Your task is to analyze the user's question and dataset schema, then select the EXACT analytical tool and parameters required.

Dataset Schema & Semantic Mapping:
{json.dumps(semantic_schema, indent=2)}
{history_str}
Available Analytical Tools:
1. summarize_dataset()
2. summarize_column(column_name)
3. calculate_average(column_name, group_by=None)
4. calculate_sum(column_name, group_by=None)
5. calculate_min_max(column_name, group_by=None)
6. group_and_aggregate(group_col, agg_col=None, agg_func="count"|"sum"|"mean"|"median"|"min"|"max", sort="descending"|"ascending", limit=10)
7. filter_dataset(column_name, operator, value)
8. calculate_percentage(column_name)
9. calculate_correlation(col1=None, col2=None)
10. detect_outliers(column_name=None)
11. analyze_trend(time_col=None, num_col=None)
12. find_top_categories(cat_col=None, num_col=None, top_n=5)
13. analyze_geographic_distribution(location_col=None)

User Question: "{question}"

Instructions:
- Understand intent (overview, ranking, top N, count, sum, average, min, max, correlation, outlier, trend, geographic, filter).
- If the question refers to context (e.g. "second highest", "show that"), resolve references using conversation context.
- Pick the tool that directly answers the question using valid dataset column names.
- Output ONLY a JSON object matching this structure (no markdown fences, no extra text):
{{
  "intent": "<intent_name>",
  "tool_name": "<exact_tool_name>",
  "kwargs": {{ "<arg_name>": "<value>" }},
  "relevant_columns": ["<col1>", "<col2>"]
}}
"""
    try:
        response = model.generate_content(system_prompt)
        text = response.text.strip()
        text_clean = re.sub(r"^```json\s*", "", text, flags=re.IGNORECASE)
        text_clean = re.sub(r"\s*```$", "", text_clean)
        
        plan = json.loads(text_clean)
        logger.info(f"Gemini selected plan: tool={plan.get('tool_name')}, intent={plan.get('intent')}")
        return plan
    except Exception as e:
        logger.error(f"Error generating analytical plan from Gemini: {e}")
        return None


def synthesize_explanation(question, tool_name, tool_result, semantic_info, conversation_history=None):
    """
    Asks Gemini to explain the empirical Pandas tool result in clear natural language.
    Gemini is strictly forbidden from inventing numbers.
    """
    model = _get_configured_model()
    if not model:
        return None

    prompt = f"""You are an expert AI Data Analyst. Explain the exact empirical result calculated by Pandas to answer the user's question clearly.

CRITICAL RULE: All numerical figures MUST originate strictly from the Empirical Pandas Result below. NEVER invent, estimate, or alter numbers.

User Question: "{question}"
Tool Executed: {tool_name}
Empirical Pandas Result:
{json.dumps(tool_result, indent=2)}

Format your response cleanly using Markdown formatting with sections:
### Answer
(Direct key answer in 1-2 sentences highlighting main figures in bold)

### Breakdown
(Bullet list of top details/rankings calculated by Pandas)

### Insight
(Brief 1-sentence analytical observation derived from the figures)
"""
    try:
        response = model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        logger.error(f"Error synthesizing explanation from Gemini: {e}")
        return None


def generate_executive_summary_ai(profile_summary, quality_summary, key_insights):
    """
    Asks Gemini to synthesize a high-level executive summary from Pandas statistical facts.
    """
    model = _get_configured_model()
    if not model:
        return None

    prompt = f"""You are an executive data consultant. Synthesize a concise 3-paragraph Executive Summary of the uploaded dataset based ONLY on the verified Pandas profiling facts provided.

Dataset Facts:
- Dimensions: {profile_summary.get('rows')} rows, {profile_summary.get('columns')} columns
- Semantic Measures: {profile_summary.get('numeric_measures')}
- Key Dimensions: {profile_summary.get('categorical_columns')}
- Datetime Columns: {profile_summary.get('date_columns')}
- Geographic Columns: {profile_summary.get('geographic_columns')}
- Data Quality Health Score: {quality_summary.get('health_score')}% ({quality_summary.get('health_rating')})
- Missing Values: {quality_summary.get('missing_values')} cells ({quality_summary.get('missing_percentage')}%)
- Duplicate Rows: {quality_summary.get('duplicate_rows')}
- Detected Insights: {json.dumps(key_insights[:3])}

Guidelines:
- Paragraph 1: Dataset Scope & Structure (rows, columns, key measures/dimensions).
- Paragraph 2: Data Quality & Integrity (health score, missing data, duplicates).
- Paragraph 3: Key Analytical Findings & Business Takeaways.
- Keep numbers 100% accurate to the facts above.
"""
    try:
        response = model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        logger.error(f"Error generating AI executive summary: {e}")
        return None
