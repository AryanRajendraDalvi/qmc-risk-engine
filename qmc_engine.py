import numpy as np
import pandas as pd
import yfinance as yf
from scipy.stats import qmc, norm
import matplotlib.pyplot as plt

class QMCRiskEngine:
    def __init__(self, tickers, weights=None, capital=None, quantities=None):
        self.tickers = tickers
        self.weights = np.array(weights) if weights else None
        self.capital = capital
        self.quantities = np.array(quantities) if quantities else None
        self.data = None
        self.log_returns = None
        self.cov_matrix = None
        self.mean_returns = None
        self.simulated_paths = None # Store paths for visualization

    def fetch_data(self, period="2y"):
        """
        Fetches historical data using yfinance, computes log returns and covariance matrix.
        If quantities are provided, calculates weights and capital based on current prices.
        """
        print(f"Fetching data for {self.tickers}...")
        self.data = yf.download(self.tickers, period=period)
        print("Data Columns:", self.data.columns)
        
        if 'Adj Close' in self.data.columns:
            self.data = self.data['Adj Close']
        elif 'Close' in self.data.columns:
             print("Warning: 'Adj Close' not found, using 'Close'.")
             self.data = self.data['Close']
        else:
            # Handle case where columns might be (Ticker, Price) or flattened differently
            pass
            
        # Ensure we have data
        if self.data is None or self.data.empty:
            raise ValueError("No data fetched.")

        # Align tickers and quantities with fetched data
        # yfinance might drop invalid tickers
        fetched_tickers = self.data.columns.tolist()
        
        # If we only have 1 ticker, it might be a Series or DataFrame with 1 col
        # If it's a Series, name might be the ticker
        if len(fetched_tickers) != len(self.tickers):
            print(f"Warning: Requested {len(self.tickers)} tickers, but fetched {len(fetched_tickers)}. Adjusting...")
            
            valid_indices = []
            valid_tickers = []
            
            for i, ticker in enumerate(self.tickers):
                if ticker in fetched_tickers:
                    valid_indices.append(i)
                    valid_tickers.append(ticker)
                # Handle case where yfinance might rename tickers (e.g. replace . with -)
                elif ticker.replace('.', '-') in fetched_tickers:
                     valid_indices.append(i)
                     valid_tickers.append(ticker.replace('.', '-'))
            
            self.tickers = valid_tickers
            
            if self.quantities is not None:
                self.quantities = self.quantities[valid_indices]
            
            if self.weights is not None:
                self.weights = self.weights[valid_indices]
                # Re-normalize weights
                if np.sum(self.weights) > 0:
                    self.weights = self.weights / np.sum(self.weights)
            
            # Reorder data columns to match valid_tickers order to ensure alignment
            self.data = self.data[self.tickers]

        # Forward fill missing data to handle NaNs (e.g. holidays or missing recent data)
        self.data = self.data.ffill()
        
        # Calculate log returns
        self.log_returns = np.log(self.data / self.data.shift(1)).dropna()
        
        # Calculate mean returns and covariance matrix
        self.mean_returns = self.log_returns.mean().values
        self.cov_matrix = self.log_returns.cov().values
        
        # If quantities are provided, calculate weights and capital
        if self.quantities is not None:
            last_prices = self.data.iloc[-1].values
            
            # Validate that we have valid prices (no NaN values)
            if np.any(np.isnan(last_prices)):
                nan_indices = np.where(np.isnan(last_prices))[0]
                nan_tickers = [self.tickers[i] for i in nan_indices]
                raise ValueError(f"Unable to fetch valid price data for tickers: {nan_tickers}. Please check if these tickers are valid and have recent trading data.")
            
            current_values = last_prices * self.quantities
            self.capital = np.sum(current_values)
            self.weights = current_values / self.capital
            print(f"Calculated Capital: {self.capital}")
            print(f"Calculated Weights: {self.weights}")
        else:
            # Also validate for weights-based portfolios
            last_prices = self.data.iloc[-1].values
            if np.any(np.isnan(last_prices)):
                nan_indices = np.where(np.isnan(last_prices))[0]
                nan_tickers = [self.tickers[i] for i in nan_indices]
                raise ValueError(f"Unable to fetch valid price data for tickers: {nan_tickers}. Please check if these tickers are valid and have recent trading data.")
        
        print("Data fetched and processed.")

    def simulate(self, horizon_days, n_sims):
        """
        Runs the QMC simulation using Sobol sequences and Brownian Motion.
        """
        # Enforce n_sims to be a power of 2 for Sobol optimization
        if not (n_sims > 0 and ((n_sims & (n_sims - 1)) == 0)):
            n_sims = 2 ** int(np.ceil(np.log2(n_sims)))
            print(f"Adjusted n_sims to {n_sims} (power of 2) for Sobol optimization.")

        num_assets = len(self.tickers)
        
        # 1. Generate Sobol sequences
        # Scramble=True is important for better uniformity and to avoid issues with high dimensions
        sampler = qmc.Sobol(d=num_assets * horizon_days, scramble=True)
        sobol_samples = sampler.random(n=n_sims)
        
        # 2. Inverse Transform to get Standard Normal samples
        z_scores = norm.ppf(sobol_samples)
        
        # Reshape to (n_sims, horizon_days, num_assets)
        # The Sobol sequence generates a long vector of dimension d = num_assets * horizon_days
        # We reshape it so that for each simulation, we have a path of length horizon_days for each asset
        z_scores = z_scores.reshape(n_sims, horizon_days, num_assets)

        # 3. Cholesky Decomposition to correlate samples
        L = np.linalg.cholesky(self.cov_matrix)
        
        # Correlate the samples: Z_correlated = Z_uncorrelated @ L.T
        # We need to apply this for each time step in the horizon
        # z_scores shape: (n_sims, horizon_days, num_assets)
        # L shape: (num_assets, num_assets)
        # Result shape: (n_sims, horizon_days, num_assets)
        epsilon = np.einsum('ijk,lk->ijl', z_scores, L)

        # 4. Geometric Brownian Motion Simulation
        # S_t = S_{t-1} * exp((mu - 0.5 * sigma^2) * dt + sigma * epsilon * sqrt(dt))
        # We simulate daily steps, so dt = 1 (implied in log returns scaling if not annualized)
        # However, usually log returns are daily. If we want horizon_days, we step day by day.
        
        # Initial prices
        last_prices = self.data.iloc[-1].values
        
        # Drift term: (mu - 0.5 * sigma^2)
        # Note: self.cov_matrix diagonal is variance (sigma^2)
        drift = self.mean_returns - 0.5 * np.diag(self.cov_matrix)
        
        # Initialize paths array
        # Shape: (n_sims, horizon_days + 1, num_assets)
        # We include t=0
        paths = np.zeros((n_sims, horizon_days + 1, num_assets))
        paths[:, 0, :] = last_prices
        
        # Vectorized simulation loop (over time steps)
        # Although we could vectorize over time with cumsum, let's be explicit for clarity or use cumsum for full vectorization
        # Full vectorization using cumsum:
        # S_t = S_0 * exp( cumsum( drift + epsilon ) )
        
        # drift is (num_assets,)
        # epsilon is (n_sims, horizon_days, num_assets)
        
        # Broadcast drift to matching shape
        drift_expanded = np.expand_dims(np.expand_dims(drift, axis=0), axis=0)
        
        # Calculate daily log returns for all sims and steps
        daily_log_returns = drift_expanded + epsilon
        
        # Cumulative log returns
        cum_log_returns = np.cumsum(daily_log_returns, axis=1)
        
        # Calculate prices
        # We need S_0 broadcasted
        last_prices_expanded = np.expand_dims(np.expand_dims(last_prices, axis=0), axis=0)
        
        simulated_prices = last_prices_expanded * np.exp(cum_log_returns)
        
        # Populate the paths array with initial prices and simulated prices
        paths[:, 0, :] = last_prices  # Already set above, but being explicit
        paths[:, 1:, :] = simulated_prices  # This was the missing line!
        
        # We only care about the final prices for P&L usually, but let's store the final ones
        final_prices = simulated_prices[:, -1, :]
        
        # Calculate Portfolio Values
        # Portfolio Value = sum(price * shares)
        if self.quantities is not None:
             shares = self.quantities
        else:
             # shares = (Capital * Weight) / Initial Price
             shares = (self.capital * self.weights) / last_prices
        
        initial_portfolio_value = np.sum(shares * last_prices)
        final_portfolio_values = np.sum(final_prices * shares, axis=1)
        
        self.pnl = final_portfolio_values - initial_portfolio_value
        
        # Store a subset of portfolio value paths for visualization (e.g., first 100)
        # paths shape: (n_sims, horizon_days + 1, num_assets)
        # We need portfolio value paths: sum(asset_price_path * shares)
        # shares expanded: (1, 1, num_assets)
        shares_expanded = np.expand_dims(np.expand_dims(shares, axis=0), axis=0)
        portfolio_paths = np.sum(paths * shares_expanded, axis=2)
        self.simulated_paths = portfolio_paths[:100, :] # Store first 100 paths
        
        return final_portfolio_values

    def get_metrics(self, confidence_lvl=0.95):
        """
        Calculates VaR and CVaR based on simulated P&L.
        """
        if self.pnl is None:
            raise ValueError("Simulation must be run before calculating metrics.")
            
        # VaR is the (1 - confidence_lvl) percentile of losses
        # Since P&L includes profits (positive) and losses (negative), 
        # we look at the lower tail.
        
        # Sort P&L
        sorted_pnl = np.sort(self.pnl)
        
        # Index for VaR
        index = int((1 - confidence_lvl) * len(sorted_pnl))
        var = abs(sorted_pnl[index]) # VaR is usually reported as a positive number representing loss
        
        # CVaR is the average of losses exceeding VaR
        cvar = abs(sorted_pnl[:index].mean())
        
        return var, cvar
    
    def calculate_max_drawdown(self):
        """
        Calculate maximum drawdown from simulated portfolio paths.
        Maximum drawdown is the largest peak-to-trough decline.
        """
        if self.simulated_paths is None or len(self.simulated_paths) == 0:
            return 0.0
        
        max_drawdowns = []
        for path in self.simulated_paths:
            # Calculate running maximum
            running_max = np.maximum.accumulate(path)
            # Calculate drawdown at each point
            drawdown = (path - running_max) / running_max
            # Get maximum drawdown (most negative)
            max_drawdowns.append(np.min(drawdown))
        
        # Return average max drawdown across all paths
        return abs(np.mean(max_drawdowns))
    
    def calculate_sortino_ratio(self, target_return=0, risk_free_rate=0.0):
        """
        Calculate Sortino Ratio - return adjusted for downside risk only.
        Uses annualized returns and downside deviation.
        
        Args:
            target_return: Minimum acceptable return (default 0)
            risk_free_rate: Risk-free rate for excess return calculation
        """
        if self.mean_returns is None or self.weights is None:
            return 0.0
        
        # Annualized portfolio return (252 trading days)
        portfolio_return = np.sum(self.mean_returns * self.weights) * 252
        
        # Calculate downside deviation
        # Only consider returns below target
        portfolio_daily_returns = self.log_returns @ self.weights
        downside_returns = portfolio_daily_returns[portfolio_daily_returns < target_return]
        
        if len(downside_returns) == 0:
            return float('inf')  # No downside risk
        
        downside_deviation = np.std(downside_returns) * np.sqrt(252)
        
        if downside_deviation == 0:
            return float('inf')
        
        sortino_ratio = (portfolio_return - risk_free_rate) / downside_deviation
        return sortino_ratio
    
    def calculate_omega_ratio(self, threshold=0):
        """
        Calculate Omega Ratio - probability weighted ratio of gains vs losses.
        Omega = E[max(R - threshold, 0)] / E[max(threshold - R, 0)]
        
        Args:
            threshold: Return threshold (default 0)
        """
        if self.pnl is None:
            return 0.0
        
        # Calculate returns from P&L
        returns = self.pnl / self.capital if self.capital > 0 else self.pnl
        
        # Gains above threshold
        gains = returns[returns > threshold] - threshold
        # Losses below threshold
        losses = threshold - returns[returns < threshold]
        
        if len(losses) == 0 or np.sum(losses) == 0:
            return float('inf')  # No losses
        
        omega_ratio = np.sum(gains) / np.sum(losses)
        return omega_ratio
    
    def get_all_risk_metrics(self):
        """
        Calculate comprehensive risk metrics at multiple confidence levels.
        Returns dictionary with all risk measures.
        """
        if self.pnl is None:
            raise ValueError("Simulation must be run before calculating metrics.")
        
        # Calculate VaR and CVaR at multiple confidence levels
        var_90, cvar_90 = self.get_metrics(0.90)
        var_95, cvar_95 = self.get_metrics(0.95)
        var_99, cvar_99 = self.get_metrics(0.99)
        
        # Calculate advanced metrics
        max_dd = self.calculate_max_drawdown()
        sortino = self.calculate_sortino_ratio()
        omega = self.calculate_omega_ratio()
        
        # Get portfolio stats
        stats = self.get_portfolio_stats()
        expected_return = stats.get('expected_return', 0)
        
        # Calculate Calmar Ratio (Return / Max Drawdown)
        calmar_ratio = expected_return / max_dd if max_dd > 0 else 0
        
        return {
            'var_90': var_90,
            'cvar_90': cvar_90,
            'var_95': var_95,
            'cvar_95': cvar_95,
            'var_99': var_99,
            'cvar_99': cvar_99,
            'max_drawdown': max_dd,
            'calmar_ratio': calmar_ratio,
            'sortino_ratio': sortino,
            'omega_ratio': omega,
            'expected_return': expected_return,
            'volatility': stats.get('volatility', 0),
            'sharpe_ratio': stats.get('sharpe_ratio', 0)
        }

    def get_portfolio_stats(self):
        """
        Calculates annualized portfolio statistics.
        """
        if self.mean_returns is None or self.cov_matrix is None:
            return {}
            
        # Annualized Return
        # Assuming 252 trading days
        port_return = np.sum(self.mean_returns * self.weights) * 252
        
        # Annualized Volatility
        port_vol = np.sqrt(np.dot(self.weights.T, np.dot(self.cov_matrix, self.weights))) * np.sqrt(252)
        
        # Sharpe Ratio (assuming risk-free rate = 0 for simplicity, or we can fetch it)
        sharpe_ratio = port_return / port_vol if port_vol > 0 else 0
        
        return {
            'expected_return': port_return,
            'volatility': port_vol,
            'sharpe_ratio': sharpe_ratio
        }

    def get_correlation_matrix(self):
        """
        Returns the correlation matrix as a list of lists (for JSON serialization).
        """
        if self.log_returns is None:
            return []
        
        corr_matrix = self.log_returns.corr()
        # Convert to list of lists with labels if needed, or just values
        # We'll return values and let frontend handle labels (tickers)
        return corr_matrix.values.tolist()
