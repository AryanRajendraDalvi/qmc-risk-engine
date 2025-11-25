from qmc_engine import QMCRiskEngine
import numpy as np

def test_valid_tickers():
    # Test with 6 valid tickers
    tickers = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA", "NVDA"]
    quantities = [10, 20, 15, 5, 30, 25]
    
    print(f"Testing with {len(tickers)} valid tickers...")
    engine = QMCRiskEngine(tickers, quantities=quantities)
    
    print("Fetching data...")
    engine.fetch_data()
    
    print("Running simulation...")
    try:
        final_values = engine.simulate(horizon_days=5, n_sims=1000)
        print("✓ Simulation successful!")
        
        var_95, cvar_95 = engine.get_metrics(confidence_lvl=0.95)
        print(f"✓ VaR (95%): ${var_95:,.2f}")
        print(f"✓ CVaR (95%): ${cvar_95:,.2f}")
        
        # Check if simulation paths are populated
        if engine.simulated_paths is not None and len(engine.simulated_paths) > 0:
            print(f"✓ Simulation paths generated: {engine.simulated_paths.shape}")
            # Check if paths contain non-zero values
            if np.any(engine.simulated_paths != 0):
                print("✓ Paths array is properly populated (contains non-zero values)")
            else:
                print("✗ WARNING: Paths array contains only zeros!")
        else:
            print("✗ WARNING: No simulation paths generated!")
            
    except Exception as e:
        print(f"✗ Simulation failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_valid_tickers()
