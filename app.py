import os
# Fix for joblib on Windows (avoids wmic error)
os.environ['LOKY_MAX_CPU_COUNT'] = '1'

from flask import Flask, render_template, request, jsonify
from qmc_engine import QMCRiskEngine
from ml_engine import MLEngine
import numpy as np
import pandas as pd
import yfinance as yf

app = Flask(__name__)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/simulate', methods=['POST'])
def simulate():
    try:
        data = request.json
        tickers = data.get('tickers', [])
        quantities = data.get('quantities', [])
        weights = data.get('weights', [])
        capital = float(data.get('capital', 100000))
        horizon = int(data.get('horizon', 5))
        n_sims = int(data.get('n_sims', 4096))

        if not tickers:
             return jsonify({'error': 'Invalid tickers'}), 400

        # If quantities are provided, use them. Otherwise fallback to weights/capital
        if quantities:
             quantities = [float(q) for q in quantities]
             engine = QMCRiskEngine(tickers, quantities=quantities)
        else:
             if not weights or len(tickers) != len(weights):
                 return jsonify({'error': 'Invalid weights'}), 400
             weights = np.array(weights)
             if not np.isclose(np.sum(weights), 1.0):
                  weights = weights / np.sum(weights)
             engine = QMCRiskEngine(tickers, weights=weights.tolist(), capital=capital)
        
        engine.fetch_data()
        
        final_values = engine.simulate(horizon, n_sims)
        
        # Get comprehensive risk metrics
        all_metrics = engine.get_all_risk_metrics()
        
        # Prepare data for histogram
        # We'll send the raw P&L data or a histogram representation. 
        # Sending raw data allows the frontend to bin it as needed, but might be large.
        # Let's send raw P&L for now, 4096 floats is small.
        pnl_data = engine.pnl.tolist()
        
        # Get additional insights
        stats = engine.get_portfolio_stats()
        correlation_matrix = engine.get_correlation_matrix()
        simulation_paths = engine.simulated_paths.tolist() if engine.simulated_paths is not None else []
        
        response_data = {
            # Legacy metrics for backward compatibility
            'var_95': all_metrics['var_95'],
            'cvar_95': all_metrics['cvar_95'],
            # All risk metrics
            'risk_metrics': all_metrics,
            'pnl_data': pnl_data,
            'capital': engine.capital,
            'horizon': horizon,
            'stats': stats,
            'correlation_matrix': correlation_matrix,
            'simulation_paths': simulation_paths,
            'tickers': tickers,
            'weights': engine.weights.tolist()
        }
        
        # Sanitize response to replace NaNs with None (null in JSON)
        def sanitize(obj):
            if isinstance(obj, float):
                if np.isnan(obj) or np.isinf(obj):
                    return None
                return obj
            elif isinstance(obj, dict):
                return {k: sanitize(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [sanitize(v) for v in obj]
            return obj
            
        return jsonify(sanitize(response_data))

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/market-data', methods=['GET'])
def market_data():
    try:
        # Import the utility function
        from nse_utils import get_nifty50_tickers
        
        # Fetch current NIFTY 50 tickers dynamically
        tickers = get_nifty50_tickers()
        
        # Fetch data using yfinance
        # We use '1d' period to get the latest close. 
        # Using threads=True for faster batch download
        data = yf.download(tickers, period="1d", progress=False)
        
        # Extract latest prices and calculate change
        market_data = []
        
        # Handle the MultiIndex columns if present (Price, Ticker) or just (Ticker)
        # yfinance structure varies by version. 
        # Usually it returns a DataFrame with columns like ('Adj Close', 'AAPL'), etc.
        
        # Let's try to get 'Close' and 'Open' (or previous close) to calculate change
        if 'Close' in data.columns:
            closes = data['Close'].iloc[-1]
            
            # Try to get previous close for % change. 
            # If we only fetched 1d, we might not have previous close easily unless we fetch 2d or use 'Open' as proxy for intraday
            # Let's fetch 2d to be safe for % change calculation
            pass

        # Re-fetch 5 days to ensure we have enough data for change calculation and to handle weekends/holidays
        data = yf.download(tickers, period="5d", progress=False)
        
        if 'Close' in data.columns:
            # Get last two rows
            last_rows = data['Close'].tail(2)
            if len(last_rows) >= 1:
                current_prices = last_rows.iloc[-1]
                prev_prices = last_rows.iloc[-2] if len(last_rows) > 1 else last_rows.iloc[-1] # Fallback
                
                for ticker in tickers:
                    try:
                        price = float(current_prices[ticker])
                        prev = float(prev_prices[ticker])
                        
                        if np.isnan(price) or np.isnan(prev):
                            continue

                        change = price - prev
                        change_pct = (change / prev) * 100 if prev != 0 else 0
                        
                        market_data.append({
                            'ticker': ticker.replace('.NS', ''),
                            'price': round(price, 2),
                            'change': round(change, 2),
                            'change_pct': round(change_pct, 2)
                        })
                    except Exception as e:
                        # Ticker might be missing in data
                        continue
        
        return jsonify(market_data)

    except Exception as e:
        print(f"Error fetching market data: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/ml-insights', methods=['POST'])
def ml_insights():
    try:
        data = request.json
        tickers = data.get('tickers', [])
        
        if not tickers:
            return jsonify({'error': 'No tickers provided'}), 400
            
        # Fetch data for ML (need longer history for training)
        # Fetch 2 years of data
        print(f"Fetching ML data for {tickers}...")
        df = yf.download(tickers, period="2y", progress=False)
        
        if 'Adj Close' in df.columns:
            df = df['Adj Close']
        elif 'Close' in df.columns:
            df = df['Close']
            
        # Handle single ticker case (Series -> DataFrame)
        if len(tickers) == 1 and isinstance(df, pd.Series):
            df = df.to_frame(name=tickers[0])
            
        # Initialize ML Engine
        ml_engine = MLEngine(df)
        
        results = {}
        
        # Parallel Execution using ThreadPoolExecutor
        # This simulates a "Serverless" scatter-gather pattern where each model run 
        # could ideally be a separate cloud function invocation.
        import concurrent.futures
        
        # Helper functions for parallel execution
        def run_garch(ticker):
            try:
                return ticker, ml_engine.forecast_volatility(ticker)
            except Exception as e:
                print(f"GARCH error for {ticker}: {e}")
                return ticker, {"error": str(e)}

        def run_lstm(ticker):
            try:
                return ticker, ml_engine.predict_returns_lstm(ticker)
            except Exception as e:
                print(f"LSTM error for {ticker}: {e}")
                return ticker, {"error": str(e)}

        # 1. Volatility Forecasting (GARCH) - Parallel
        vol_forecasts = {}
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future_to_ticker = {executor.submit(run_garch, t): t for t in tickers}
            for future in concurrent.futures.as_completed(future_to_ticker):
                ticker, res = future.result()
                vol_forecasts[ticker] = res
        results['volatility_forecasts'] = vol_forecasts
        
        # 2. Return Prediction (LSTM) - Parallel
        lstm_predictions = {}
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future_to_ticker = {executor.submit(run_lstm, t): t for t in tickers}
            for future in concurrent.futures.as_completed(future_to_ticker):
                ticker, res = future.result()
                lstm_predictions[ticker] = res
        results['return_predictions'] = lstm_predictions
        
        # 3. Regime Detection (HMM)
        regimes = {}
        for ticker in tickers:
            try:
                regimes[ticker] = ml_engine.detect_market_regime(ticker)
            except Exception as e:
                print(f"HMM error for {ticker}: {e}")
                regimes[ticker] = {"error": str(e)}
        results['market_regimes'] = regimes
        
        # 4. Clustering (K-Means)
        if len(tickers) >= 3:
            try:
                results['clustering'] = ml_engine.cluster_assets(n_clusters=min(3, len(tickers)))
            except Exception as e:
                print(f"Clustering error: {e}")
                results['clustering'] = {"error": str(e)}
        
        return jsonify(results)

    except Exception as e:
        print(f"ML API Error: {e}")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True)
