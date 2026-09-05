import unittest
import pandas as pd
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from services.data_analyzer import load_dataset, analyze_full_dataset, ask_ai_analyst, recommend_visualization


class TestFullDatasetIntegration(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.csv_path = os.path.join(os.path.dirname(__file__), "..", "uploads", "directory.csv")
        if os.path.exists(cls.csv_path):
            cls.df = load_dataset(cls.csv_path)
        else:
            cls.df = pd.DataFrame({
                "Brand": ["Starbucks"] * 10,
                "Store Number": range(101, 111),
                "Store Name": [f"Store {i}" for i in range(10)],
                "Country": ["US"] * 6 + ["CA"] * 4,
                "City": ["Seattle"] * 6 + ["Vancouver"] * 4,
                "Longitude": [-122.33] * 6 + [-123.12] * 4,
                "Latitude": [47.60] * 6 + [49.28] * 4
            })

    def test_full_analysis(self):
        analysis = analyze_full_dataset(self.df)
        self.assertIn("profile", analysis)
        self.assertIn("quality", analysis)
        self.assertIn("insights", analysis)
        self.assertIn("executive_summary", analysis)
        self.assertIn("visualizations", analysis)
        self.assertIn("suggested_questions", analysis)
        self.assertIn("ai_status", analysis)

        self.assertTrue(len(analysis["suggested_questions"]) > 0)
        self.assertIsNotNone(analysis["executive_summary"]["summary"])

    def test_guardrail_rejection(self):
        res = ask_ai_analyst(self.df, "Which Brand has the highest total Longitude?")
        self.assertFalse(res.get("is_valid", True))
        self.assertIn("Why this isn't dataframe-meaningful", res.get("answer"))

    def test_store_count_query(self):
        res = ask_ai_analyst(self.df, "Which Brand has the most stores?")
        self.assertTrue(res.get("is_valid"))
        self.assertIn("Answer", res.get("answer"))

    def test_context_awareness(self):
        # 1st question
        q1_res = ask_ai_analyst(self.df, "Which Country has the most stores?")
        history = [{
            "question": "Which Country has the most stores?",
            "answer_summary": q1_res.get("answer"),
            "tool_result": q1_res.get("tool_result")
        }]

        # 2nd follow-up question
        q2_res = ask_ai_analyst(self.df, "What about the second highest?", history)
        self.assertTrue(q2_res.get("is_valid"))
        self.assertIn("ranks #2", q2_res.get("answer"))

        # 3rd follow-up chart question
        history.append({
            "question": "What about the second highest?",
            "answer_summary": q2_res.get("answer"),
            "tool_result": q2_res.get("tool_result")
        })
        q3_res = ask_ai_analyst(self.df, "Show that as a chart.", history)
        self.assertTrue(q3_res.get("is_valid"))
        self.assertIn("chart", q3_res.get("answer").lower())
        self.assertIn("chart", q3_res)

    def test_smart_visualization_recommendation(self):
        rec = recommend_visualization(self.df)
        self.assertIn("chart_spec", rec)
        self.assertIn("chart_type", rec)


if __name__ == "__main__":
    unittest.main()
