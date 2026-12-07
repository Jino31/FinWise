import unittest
import pandas as pd
from finwise import FinWiseAgent
from finwise.categorizer import Categorizer
from finwise.data_gen import generate_sample_data


class TestFinWise(unittest.TestCase):
    def setUp(self):
        self.agent = FinWiseAgent(today="2026-12-02")
        self.agent.perceive(generate_sample_data())

    def test_categorizer(self):
        c = Categorizer()
        self.assertEqual(c.predict("Swiggy dinner")[0], "Dining")
        self.assertEqual(c.predict("Uber ride")[0], "Transport")
        self.assertEqual(c.predict("zzzz unknown")[0], "Other")

    def test_learning(self):
        self.agent.correct_category("Steam game", "Other")
        self.assertEqual(self.agent.categorizer.predict("steam game")[0], "Other")

    def test_anomalies_found(self):
        an = self.agent.anomalies()
        descs = set(an["description"])
        self.assertIn("Croma electronics", descs)
        self.assertTrue(an["reason"].str.contains("duplicate").any())

    def test_forecast_positive_and_clean(self):
        s, total, band = self.agent.forecast()
        self.assertGreater(total, 0)
        self.assertLess(total, 40000)  # outliers excluded

    def test_advice_closes_gap(self):
        a = FinWiseAgent(income=30000, savings_goal=12000, today="2026-12-02")
        a.perceive(generate_sample_data())
        adv = a.advice()
        self.assertIn(adv["status"], {"Recoverable", "Savings goal at risk"})
        self.assertTrue(adv["recommendations"])

    def test_chat_add_expense_and_alert(self):
        out = self.agent.ask("add 9000 swiggy dinner")
        self.assertIn("Dining", out)
        self.assertIn("Warning", out)

    def test_memory_persistence(self, ):
        import tempfile, os
        p = os.path.join(tempfile.mkdtemp(), "m.json")
        a = FinWiseAgent(memory_path=p, today="2026-12-02")
        a.perceive(generate_sample_data())
        a.correct_category("Steam game", "Other")
        b = FinWiseAgent(memory_path=p, today="2026-12-02")
        self.assertEqual(b.categorizer.predict("Steam game")[0], "Other")

    def test_history_logged_and_restored(self):
        import tempfile, os
        p = os.path.join(tempfile.mkdtemp(), "m.json")
        a = FinWiseAgent(memory_path=p, today="2026-12-02")
        a.perceive(generate_sample_data())
        a.add_expense("Chai stall coffee", 40)
        a.ask("predict next month")
        types = [e["type"] for e in a.memory["activity_log"]]
        self.assertIn("expense", types)
        self.assertIn("chat", types)
        b = FinWiseAgent(memory_path=p, today="2026-12-02")
        b.perceive(generate_sample_data())
        self.assertGreater(b.restore_saved(), 100)
        self.assertTrue((b.transactions["description"] == "Chai stall coffee").any())

    def test_batch_add_with_validation(self):
        df = pd.DataFrame({"date": ["2026-12-01", "01-12-2026", None, "2026-12-01"],
                           "description": ["Zepto vegetables", "Ola cab", "Cafe latte", ""],
                           "amount": ["₹ 1,250", 180, 90, 50],
                           "category": ["Auto", "Auto", "Dining", "Auto"]})
        n0 = len(self.agent.transactions)
        res = self.agent.add_expenses(df)
        self.assertEqual(res["added"], 3)
        self.assertEqual(len(res["errors"]), 1)
        self.assertEqual(len(self.agent.transactions), n0 + 3)

    def test_csv_aliases_and_duplicate_skip(self):
        df = pd.DataFrame({"Txn Date": ["2026-12-01"], "Narration": ["Uber ride"], "Debit": [150]})
        self.assertEqual(self.agent.add_expenses(df)["added"], 1)
        self.assertEqual(self.agent.add_expenses(df)["skipped_duplicates"], 1)

    def test_edit_table(self):
        t = self.agent.transactions.copy()
        t = t.drop(index=t.index[0])                       # delete one row
        t.loc[t.index[1], "amount"] = 777.0                # edit one row
        t.loc[t.index[2], "category"] = "Other"            # recategorise -> learned
        res = self.agent.replace_transactions(t)
        self.assertTrue(res["applied"])
        self.assertEqual((res["deleted"], res["edited"], res["learned"]), (1, 2, 1))
        bad = self.agent.transactions.copy(); bad.loc[bad.index[0], "amount"] = -5
        self.assertFalse(self.agent.replace_transactions(bad)["applied"])

    def test_advice_history_not_duplicated(self):
        self.agent.run_cycle(); self.agent.run_cycle()
        self.assertEqual(len(self.agent.memory["advice_history"]), 1)


if __name__ == "__main__":
    unittest.main()
