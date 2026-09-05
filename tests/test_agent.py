import unittest
import pandas as pd
import numpy as np
import os
import sys

# Ensure services module can be imported
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from services.semantic_classifier import classify_dataset_columns
from services.ai_agent import ask_ai_analyst, validate_and_route_question


class TestAIAgent(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Create store dataset matching directory.csv structure
        cls.store_df = pd.DataFrame({
            "Brand": ["Starbucks", "Starbucks", "Starbucks", "Teavana", "Starbucks"],
            "Store Number": [101, 102, 103, 104, 105],
            "Store Name": ["Store A", "Store B", "Store C", "Store D", "Store E"],
            "Country": ["US", "US", "CA", "US", "CA"],
            "City": ["Seattle", "Seattle", "Vancouver", "New York", "Toronto"],
            "Longitude": [-122.33, -122.34, -123.12, -74.00, -79.38],
            "Latitude": [47.60, 47.61, 49.28, 40.71, 43.65]
        })

        # Create sales dataset matching sales structure
        cls.sales_df = pd.DataFrame({
            "Product": ["Widget A", "Widget B", "Widget A", "Widget C", "Widget B"],
            "Region": ["North", "South", "North", "East", "West"],
            "Sales": [1500.0, 2300.0, 1800.0, 950.0, 3100.0],
            "Profit": [300.0, 450.0, 380.0, 120.0, 620.0]
        })

    def test_semantic_classification(self):
        sem = classify_dataset_columns(self.store_df)
        self.assertIn("Longitude", sem["geographic_columns"])
        self.assertIn("Latitude", sem["geographic_columns"])
        self.assertIn("Store Number", sem["identifier_columns"])
        self.assertIn("Brand", sem["categorical_columns"])

    def test_1_sum_longitude_guardrail(self):
        """Test 1: Which Brand has the highest total Longitude? -> DO NOT SUM longitude."""
        res = ask_ai_analyst(self.store_df, "Which Brand has the highest total Longitude?")
        self.assertFalse(res.get("is_valid", True))
        self.assertIn("Longitude", res.get("answer", ""))
        self.assertEqual(res.get("mode"), "semantic_guardrail")

    def test_2_brand_most_stores(self):
        """Test 2: Which Brand has the most stores? -> COUNT grouped by Brand."""
        res = ask_ai_analyst(self.store_df, "Which Brand has the most stores?")
        self.assertTrue(res.get("is_valid"))
        self.assertIn("Starbucks", res.get("answer"))
        self.assertEqual(res.get("tool_used"), "group_and_aggregate")

    def test_3_country_most_stores(self):
        """Test 3: Which Country has the most stores? -> COUNT grouped by Country."""
        res = ask_ai_analyst(self.store_df, "Which Country has the most stores?")
        self.assertTrue(res.get("is_valid"))
        self.assertIn("US", res.get("answer"))

    def test_4_how_many_stores_each_brand(self):
        """Test 4: How many stores does each Brand have? -> COUNT by Brand."""
        res = ask_ai_analyst(self.store_df, "How many stores does each Brand have?")
        self.assertTrue(res.get("is_valid"))
        self.assertIn("Starbucks", res.get("answer"))

    def test_5_average_longitude_by_brand(self):
        """Test 5: What is the average longitude by Brand? -> Valid average coordinate."""
        res = ask_ai_analyst(self.store_df, "What is the average longitude by Brand?")
        self.assertTrue(res.get("is_valid"))
        self.assertIn("average", res.get("answer").lower())
        self.assertEqual(res.get("tool_used"), "calculate_average")

    def test_6_highest_store_number_guardrail(self):
        """Test 6: Which store has the highest Store Number? -> Identifier warning."""
        res = ask_ai_analyst(self.store_df, "Which store has the highest Store Number?")
        self.assertFalse(res.get("is_valid", True))
        self.assertIn("Store Number", res.get("answer"))
        self.assertEqual(res.get("mode"), "semantic_guardrail")

    def test_7_geographic_distribution(self):
        """Test 7: Show the geographic distribution of stores. -> Geographic analysis."""
        res = ask_ai_analyst(self.store_df, "Show the geographic distribution of stores.")
        self.assertTrue(res.get("is_valid"))
        self.assertIn("geographic", res.get("answer").lower())

    def test_8_product_highest_total_sales(self):
        """Test 8: Which product has the highest total sales? -> SUM(Sales) grouped by Product."""
        res = ask_ai_analyst(self.sales_df, "Which product has the highest total sales?")
        self.assertTrue(res.get("is_valid"))
        self.assertIn("Widget B", res.get("answer"))

    def test_9_region_highest_average_profit(self):
        """Test 9: Which region has the highest average profit? -> MEAN(Profit) grouped by Region."""
        res = ask_ai_analyst(self.sales_df, "Which region has the highest average profit?")
        self.assertTrue(res.get("is_valid"))
        self.assertIn("profit", res.get("answer").lower())

    def test_10_sales_profit_relationship(self):
        """Test 10: Show the relationship between Sales and Profit. -> Correlation analysis."""
        res = ask_ai_analyst(self.sales_df, "Show the relationship between Sales and Profit.")
        self.assertTrue(res.get("is_valid"))
        self.assertIn("Correlation", res.get("answer"))


if __name__ == "__main__":
    unittest.main()
