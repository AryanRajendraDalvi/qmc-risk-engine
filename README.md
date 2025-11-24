@"
# QMC Risk Engine

A Quasi-Monte Carlo based portfolio risk analysis tool with Value at Risk (VaR) and Conditional Value at Risk (CVaR) calculations.

## Features
- Portfolio risk simulation using Quasi-Monte Carlo methods
- Real-time market data for top 50 Indian companies (NIFTY 50)
- Interactive visualizations
- Support for stock quantity-based portfolio input

## Installation

1. Clone the repository
2. Install dependencies: \`pip install -r requirements.txt\`
3. Run the app: \`python app.py\`
4. Open http://127.0.0.1:5000 in your browser

## Technologies
- Backend: Flask, NumPy, Pandas, SciPy, yfinance
- Frontend: HTML, CSS, JavaScript, Chart.js
"@ | Out-File -FilePath README.md -Encoding utf8