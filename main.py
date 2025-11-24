from qmc_engine import QMCRiskEngine
import matplotlib.pyplot as plt
import numpy as np

def main():
    # Portfolio Definition
    tickers = ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'TSLA']
    weights = [0.2, 0.2, 0.2, 0.2, 0.2]
    capital = 1_000_000  # $1 Million
    
    print("Initializing QMC Risk Engine...")
    engine = QMCRiskEngine(tickers, weights, capital)
    
    # Fetch Data
    engine.fetch_data(period="2y")
    
    # Simulation Parameters
    horizon_days = 5
    n_sims = 4096 # Power of 2
    
    print(f"Running simulation with {n_sims} simulations for {horizon_days} days horizon...")
    final_values = engine.simulate(horizon_days, n_sims)
    
    # Calculate Metrics
    var_95, cvar_95 = engine.get_metrics(confidence_lvl=0.95)
    
    print("\n" + "="*40)
    print(f"Portfolio Capital: ${capital:,.2f}")
    print(f"Value at Risk (95%): ${var_95:,.2f}")
    print(f"Expected Shortfall (CVaR 95%): ${cvar_95:,.2f}")
    print("="*40 + "\n")
    
    # Plotting
    plt.figure(figsize=(10, 6))
    plt.hist(engine.pnl, bins=50, alpha=0.75, color='skyblue', edgecolor='black')
    plt.axvline(-var_95, color='r', linestyle='--', linewidth=2, label=f'VaR 95%: ${var_95:,.0f}')
    plt.axvline(-cvar_95, color='orange', linestyle='--', linewidth=2, label=f'CVaR 95%: ${cvar_95:,.0f}')
    plt.title(f'Portfolio P&L Distribution (Horizon: {horizon_days} Days)')
    plt.xlabel('P&L ($)')
    plt.ylabel('Frequency')
    plt.legend()
    plt.grid(True, alpha=0.3)
    
    # Save the plot
    plt.savefig('pnl_distribution.png')
    print("P&L Distribution plot saved as 'pnl_distribution.png'.")
    # plt.show() # Commented out for non-interactive environments, but can be enabled if needed.

if __name__ == "__main__":
    main()
