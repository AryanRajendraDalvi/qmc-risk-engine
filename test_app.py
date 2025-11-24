import requests
import json
import threading
import time
from app import app

def run_server():
    app.run(port=5000)

def test_api():
    # Start server in a thread (not ideal for unit tests but good for quick integration check)
    # Actually, for this environment, let's just use app.test_client()
    
    client = app.test_client()
    
    payload = {
        "tickers": ["AAPL", "MSFT"],
        "quantities": [10, 20],
        "horizon": 5,
        "n_sims": 1024
    }
    
    print("Sending request to /api/simulate...")
    response = client.post('/api/simulate', json=payload)
    
    if response.status_code == 200:
        # Werkzeug 2.1+ uses .json as a property, older uses .json as None or we might need .get_json()
        # Flask test client response usually has .json property or .get_json() method
        try:
            data = response.json
            if callable(data):
                data = data()
        except:
            data = response.get_json()
            
        print("Success!")
        print(f"VaR 95%: {data['var_95']}")
        print(f"CVaR 95%: {data['cvar_95']}")
        print(f"P&L Data Points: {len(data['pnl_data'])}")
        print(f"Stats: {data.get('stats')}")
        print(f"Correlation Matrix Size: {len(data.get('correlation_matrix', []))}x{len(data.get('correlation_matrix', [])[0]) if data.get('correlation_matrix') else 0}")
        print(f"Simulation Paths: {len(data.get('simulation_paths', []))}")
    else:
        print("Failed!")
        print(response.status_code)
        print(response.data)

if __name__ == "__main__":
    test_api()
