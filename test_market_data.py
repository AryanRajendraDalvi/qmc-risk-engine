import requests
import time

def test_market_data():
    url = "http://127.0.0.1:5000/api/market-data"
    print(f"Testing {url}...")
    
    start_time = time.time()
    try:
        response = requests.get(url)
        end_time = time.time()
        
        print(f"Status Code: {response.status_code}")
        print(f"Time Taken: {end_time - start_time:.2f} seconds")
        
        if response.status_code == 200:
            data = response.json()
            print(f"Data received: {len(data)} items")
            if len(data) > 0:
                print("First item:", data[0])
        else:
            print("Error:", response.text)
            
    except Exception as e:
        print(f"Request failed: {e}")

if __name__ == "__main__":
    test_market_data()
