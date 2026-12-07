"""Generates realistic sample expense data (Indian student/young professional)."""
import numpy as np
import pandas as pd


def generate_sample_data(end_date="2026-12-02", months=6, seed=42):
    rng = np.random.default_rng(seed)
    end = pd.Timestamp(end_date)
    start = (end - pd.DateOffset(months=months)).replace(day=1)
    rows = []

    def add(d, desc, amt):
        if d <= end:
            rows.append((d.strftime("%Y-%m-%d"), desc, round(float(amt), 2)))

    for m in pd.period_range(start, end, freq="M"):
        first = m.to_timestamp()
        add(first + pd.Timedelta(days=1), "Rent to landlord", 9000)
        add(first + pd.Timedelta(days=4), "BESCOM electricity bill", rng.normal(900, 80))
        add(first + pd.Timedelta(days=5), "Jio broadband recharge", 799)
        add(first + pd.Timedelta(days=6), "Netflix subscription", 499)
        add(first + pd.Timedelta(days=6), "Spotify subscription", 119)
        add(first + pd.Timedelta(days=9), "Education loan EMI", 2500)
        for _ in range(4):
            add(first + pd.Timedelta(days=int(rng.integers(0, 28))),
                rng.choice(["BigBasket groceries", "DMart groceries", "Zepto vegetables"]),
                rng.normal(850, 150))
        for _ in range(int(rng.integers(8, 12))):
            add(first + pd.Timedelta(days=int(rng.integers(0, 28))),
                rng.choice(["Swiggy dinner", "Zomato lunch", "Starbucks coffee", "Dominos pizza"]),
                abs(rng.normal(320, 80)))
        for _ in range(int(rng.integers(8, 14))):
            add(first + pd.Timedelta(days=int(rng.integers(0, 28))),
                rng.choice(["Uber ride", "Rapido auto", "Namma metro", "Petrol fuel"]),
                abs(rng.normal(150, 50)))
        for _ in range(int(rng.integers(1, 3))):
            add(first + pd.Timedelta(days=int(rng.integers(0, 28))),
                rng.choice(["Amazon order", "Myntra clothes", "Flipkart electronics"]),
                abs(rng.normal(1200, 300)))
        for _ in range(int(rng.integers(1, 3))):
            add(first + pd.Timedelta(days=int(rng.integers(0, 28))),
                rng.choice(["PVR movie", "BookMyShow concert", "Steam game"]),
                abs(rng.normal(450, 100)))
        add(first + pd.Timedelta(days=int(rng.integers(10, 25))), "Apollo pharmacy", abs(rng.normal(400, 100)))

    # Deliberately injected unusual transactions for the agent to catch.
    add(pd.Timestamp("2026-09-18"), "Croma electronics", 18500)
    add(pd.Timestamp("2026-10-22"), "Swiggy dinner", 2650)
    add(pd.Timestamp("2026-11-12"), "Uber ride", 2100)
    add(pd.Timestamp("2026-11-12"), "Uber ride", 2100)  # duplicate charge
    add(pd.Timestamp("2026-11-25"), "Zomato lunch", 3100)

    df = pd.DataFrame(rows, columns=["date", "description", "amount"])
    return df.sort_values("date").reset_index(drop=True)
