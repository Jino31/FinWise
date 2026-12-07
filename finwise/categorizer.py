"""Perception module: turns raw transaction text into a spending category.

Uses keyword scoring and *learns* from user corrections (stored in memory),
so the agent improves with feedback.
"""
import re

KEYWORDS = {
    "Rent": ["rent", "landlord", "pg ", "hostel fee", "maintenance charge"],
    "Groceries": ["bigbasket", "dmart", "grocery", "vegetable", "milk", "reliance fresh",
                  "zepto", "blinkit", "supermarket", "fruits"],
    "Dining": ["swiggy", "zomato", "restaurant", "cafe", "pizza", "burger", "biryani",
               "dominos", "kfc", "starbucks", "tea", "coffee", "dinner", "lunch"],
    "Transport": ["uber", "ola", "rapido", "metro", "bus", "petrol", "diesel", "fuel",
                  "auto", "irctc", "train"],
    "Utilities": ["electricity", "bescom", "water bill", "wifi", "broadband", "jio",
                  "airtel", "recharge", "gas", "lpg"],
    "Shopping": ["amazon", "flipkart", "myntra", "ajio", "mall", "clothes", "shoes",
                 "electronics", "croma"],
    "Entertainment": ["movie", "pvr", "inox", "bookmyshow", "game", "concert", "steam"],
    "Subscriptions": ["netflix", "spotify", "prime", "hotstar", "youtube premium",
                      "subscription", "chatgpt", "icloud"],
    "Health": ["pharmacy", "medical", "doctor", "hospital", "apollo", "medicine",
               "clinic", "gym"],
    "Education": ["tuition", "course", "udemy", "coursera", "books", "exam fee", "college"],
    "Travel": ["flight", "hotel", "makemytrip", "goibibo", "trip", "airbnb", "resort"],
    "EMI": ["emi", "loan", "credit card bill", "insurance premium"],
}

CATEGORIES = list(KEYWORDS) + ["Other"]


class Categorizer:
    def __init__(self, learned=None):
        # learned: {normalised description -> category} supplied by agent memory
        self.learned = dict(learned or {})

    @staticmethod
    def _norm(text):
        return re.sub(r"\s+", " ", str(text).lower().strip())

    def predict(self, text):
        """Return (category, confidence between 0 and 1)."""
        t = self._norm(text)
        if t in self.learned:
            return self.learned[t], 0.99
        scores = {c: sum(1 for k in kws if k in t) for c, kws in KEYWORDS.items()}
        best = max(scores, key=scores.get)
        hits = scores[best]
        if hits == 0:
            return "Other", 0.30
        return best, min(0.95, 0.65 + 0.15 * (hits - 1))

    def learn(self, text, category):
        self.learned[self._norm(text)] = category
