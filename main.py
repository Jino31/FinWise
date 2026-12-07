"""Command-line demo of the FinWise agent: python main.py"""
from finwise import FinWiseAgent
from finwise.data_gen import generate_sample_data


def main():
    agent = FinWiseAgent(income=35000, savings_goal=8000, today="2026-12-02",
                         memory_path="agent_memory.json")
    n = agent.perceive(generate_sample_data())
    print(f"Perceived {n} transactions\n")
    rep = agent.run_cycle()

    print("=== ALERTS ===")
    for a in rep["alerts"]:
        print(" ", a)
    print(f"\n=== THIS MONTH PROJECTION: Rs {rep['projected_total']:,.0f}")
    print(f"=== NEXT MONTH FORECAST:   Rs {rep['next_month_total']:,.0f} "
          f"(+/- {rep['next_month_band']:,.0f})")
    print("\n=== ADVICE ===")
    print(agent.ask("give me budget advice"))
    print("\n=== CHAT ===")
    for q in ["how much did I spend on food this month?", "any unusual transactions?",
              "predict next month", "add 450 swiggy dinner"]:
        print(f"> {q}\n{agent.ask(q)}\n")


if __name__ == "__main__":
    main()
