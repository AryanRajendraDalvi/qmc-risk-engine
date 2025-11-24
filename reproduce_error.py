from qmc_engine import QMCRiskEngine
import numpy as np

def reproduce_issue():
    # Simulate adding a 6th asset
    tickers = ["AAPL", "INV1", "INV2", "INV3", "INV4", "INV5"]
    quantities = [10, 20, 15, 5, 30, 10]
    
    print(f"Initializing engine with {len(tickers)} tickers...")
    engine = QMCRiskEngine(tickers, quantities=quantities)
    
    print("Fetching data...")
    engine.fetch_data()
    
    print("Running simulation...")
    try:
        engine.simulate(horizon_days=5, n_sims=1000)
        print("Simulation successful.")
    except Exception as e:
        print(f"Caught expected error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    reproduce_issue()
