import unittest
from pathlib import Path

from finwise.scanner import find_amount, find_date, parse_lines

TODAY = "2026-12-02"
SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample_screenshot.png"


class TestScannerParsing(unittest.TestCase):
    def test_upi_list_with_date_headers(self):
        lines = ["Transaction history", "25 Nov 2026", "Paid to Swiggy   450.00",
                 "Paid to BigBasket   1,250.00", "24 Nov 2026", "Received from Rahul   + 500.00",
                 "Paid to Netflix   499.00"]
        df, notes = parse_lines(lines, TODAY)
        self.assertEqual(list(df["description"]), ["Swiggy", "BigBasket", "Netflix"])
        self.assertEqual(list(df["amount"]), [450.0, 1250.0, 499.0])
        self.assertEqual(df["date"].iloc[0], "2026-11-25")
        self.assertEqual(df["date"].iloc[2], "2026-11-24")
        self.assertTrue(any("credit" in n for n in notes))

    def test_merchant_and_amount_on_separate_lines(self):
        df, _ = parse_lines(["Zomato", "₹ 320", "Uber ride", "Rs. 150.50"], TODAY)
        self.assertEqual(list(df["description"]), ["Zomato", "Uber ride"])
        self.assertEqual(list(df["amount"]), [320.0, 150.5])

    def test_ignores_times_ids_and_balances(self):
        df, _ = parse_lines(["Paid to Dominos 10:45 PM  299.00", "UPI Ref 412345678901", "Available balance 12,000.00"], TODAY)
        self.assertEqual(list(df["amount"]), [299.0])

    def test_date_formats(self):
        self.assertEqual(find_date("12/11/2026 Swiggy", TODAY)[0].strftime("%Y-%m-%d"), "2026-11-12")
        self.assertEqual(find_date("Nov 5, 2026", TODAY)[0].strftime("%Y-%m-%d"), "2026-11-05")
        self.assertEqual(find_date("Yesterday", TODAY)[0].strftime("%Y-%m-%d"), "2026-12-01")
        self.assertIsNone(find_date("Paid to Swiggy", TODAY)[0])

    def test_amount_prefers_marked_value(self):
        amt, credit, _ = find_amount("Order 7 items  ₹ 1,299.00")
        self.assertEqual(amt, 1299.0)
        self.assertFalse(credit)


@unittest.skipUnless(SAMPLE.exists(), "needs a sample screenshot")
class TestOCR(unittest.TestCase):
    def test_scan_mock_screenshot(self):
        from finwise.scanner import OCRUnavailable, scan_images
        try:
            df, _, _ = scan_images([SAMPLE.read_bytes()], TODAY)
        except OCRUnavailable:
            self.skipTest("OCR engine not installed")
        self.assertEqual(len(df), 4)


if __name__ == "__main__":
    unittest.main()
