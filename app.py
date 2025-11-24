from flask import Flask, render_template, request, jsonify
from qmc_engine import QMCRiskEngine
import numpy as np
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
        var_95, cvar_95 = engine.get_metrics(confidence_lvl=0.95)
        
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
            'var_95': var_95,
            'cvar_95': cvar_95,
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
        # Top 50 Indian Companies (NIFTY 50 approx)
        tickers = [
            "RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "ICICIBANK.NS", "BHARTIARTL.NS", 
            "SBIN.NS", "INFY.NS", "LICINDIA.NS", "ITC.NS", "HINDUNILVR.NS", 
            "LT.NS", "BAJFINANCE.NS", "HCLTECH.NS", "MARUTI.NS", "SUNPHARMA.NS", 
            "ADANIENT.NS", "KOTAKBANK.NS", "TITAN.NS", "ONGC.NS", "TATAMOTORS.NS", 
            "NTPC.NS", "AXISBANK.NS", "ADANIPORTS.NS", "ULTRACEMCO.NS", "POWERGRID.NS", 
            "BAJAJFINSV.NS", "M&M.NS", "WIPRO.NS", "COALINDIA.NS", "NESTLEIND.NS", 
            "IOC.NS", "JSWSTEEL.NS", "TATASTEEL.NS", "LTIM.NS", "SBILIFE.NS", 
            "HDFCLIFE.NS", "GRASIM.NS", "BRITANNIA.NS", "TECHM.NS", "HINDALCO.NS", 
            "DIVISLAB.NS", "EICHERMOT.NS", "INDUSINDBK.NS", "BPCL.NS", "CIPLA.NS", 
            "APOLLOHOSP.NS", "TATACONSUM.NS", "UPL.NS", "HEROMOTOCO.NS", "DRREDDY.NS"
        ]
        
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

if __name__ == '__main__':
    app.run(debug=True)
