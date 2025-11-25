import numpy as np
import pandas as pd
from arch import arch_model
from hmmlearn.hmm import GaussianHMM
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler, MinMaxScaler
from sklearn.decomposition import PCA
import tensorflow as tf
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense
import warnings

# Suppress warnings
warnings.filterwarnings("ignore")

class MLEngine:
    def __init__(self, data):
        """
        Initialize with historical price data.
        Args:
            data (pd.DataFrame): DataFrame with tickers as columns and dates as index.
        """
        self.data = data
        self.returns = data.pct_change().dropna()
        self.log_returns = np.log(data / data.shift(1)).dropna()

    def forecast_volatility(self, ticker, horizon=5):
        """
        GARCH(1,1) model for volatility forecasting.
        Args:
            ticker (str): Ticker symbol.
            horizon (int): Forecast horizon in days.
        Returns:
            dict: Forecasted volatility (annualized) and model summary.
        """
        if ticker not in self.returns.columns:
            return {"error": f"Ticker {ticker} not found in data."}

        # Scale returns for better convergence (GARCH models prefer returns * 100)
        r = self.returns[ticker] * 100
        
        # Fit GARCH(1,1)
        model = arch_model(r, vol='Garch', p=1, q=1)
        res = model.fit(disp='off')
        
        # Forecast
        forecasts = res.forecast(horizon=horizon)
        variance_forecast = forecasts.variance.iloc[-1].values
        volatility_forecast = np.sqrt(variance_forecast)
        
        # Annualize volatility (assuming daily data)
        annualized_vol = volatility_forecast * np.sqrt(252) / 100 # Scale back down

        return {
            "current_volatility": float(annualized_vol[0]),
            "forecast_horizon": horizon,
            "forecast_volatility": [float(v) for v in annualized_vol],
            "model_aic": res.aic
        }

    def predict_returns_lstm(self, ticker, lookback=60, forecast_days=5):
        """
        LSTM model for return prediction.
        Trains on Log Returns for stationarity, then reconstructs prices.
        Args:
            ticker (str): Ticker symbol.
            lookback (int): Number of past days to use for prediction.
            forecast_days (int): Number of days to predict.
        Returns:
            dict: Predicted returns.
        """
        if ticker not in self.data.columns:
            return {"error": f"Ticker {ticker} not found in data."}

        # Use Log Returns for training (better stationarity)
        if ticker not in self.log_returns.columns:
             # Calculate if missing
             self.log_returns[ticker] = np.log(self.data[ticker] / self.data[ticker].shift(1))
        
        # Drop NaNs created by shift
        series = self.log_returns[ticker].dropna().values.reshape(-1, 1)
        
        if len(series) < lookback + 20:
             return {"error": "Insufficient data for LSTM training"}

        # Scale returns (StandardScaler is better for neural networks on returns)
        scaler = StandardScaler()
        scaled_data = scaler.fit_transform(series)

        # Create sequences
        X, y = [], []
        for i in range(lookback, len(scaled_data)):
            X.append(scaled_data[i-lookback:i, 0])
            y.append(scaled_data[i, 0])
        
        X, y = np.array(X), np.array(y)
        X = np.reshape(X, (X.shape[0], X.shape[1], 1))

        # Build LSTM model
        model = Sequential()
        model.add(LSTM(units=50, return_sequences=True, input_shape=(X.shape[1], 1)))
        model.add(LSTM(units=25, return_sequences=False))
        model.add(Dense(units=1))
        model.compile(optimizer='adam', loss='mean_squared_error')

        # Train model
        model.fit(X, y, epochs=30, batch_size=32, verbose=0)

        # Predict future returns
        inputs = scaled_data[len(scaled_data) - lookback:]
        inputs = inputs.reshape(-1, 1)
        
        predicted_log_returns = []
        current_batch = inputs.reshape(1, lookback, 1)
        
        for i in range(forecast_days):
            pred = model.predict(current_batch, verbose=0)[0, 0]
            predicted_log_returns.append(pred)
            
            # Update batch with prediction
            current_batch = np.append(current_batch[:, 1:, :], [[[pred]]], axis=1)

        # Inverse transform predictions to get actual log returns
        predicted_log_returns = scaler.inverse_transform(np.array(predicted_log_returns).reshape(-1, 1))
        
        # Reconstruct Prices
        last_real_price = self.data[ticker].iloc[-1]
        predicted_prices = []
        current_price = last_real_price
        
        for log_ret in predicted_log_returns:
            next_price = current_price * np.exp(log_ret[0])
            predicted_prices.append(float(next_price))
            current_price = next_price

        # Calculate percentage returns for the frontend
        predicted_pct_returns = []
        prev = last_real_price
        for p in predicted_prices:
            ret = (p - prev) / prev
            predicted_pct_returns.append(ret)
            prev = p

        return {
            "predicted_prices": predicted_prices,
            "predicted_returns": predicted_pct_returns
        }

    def detect_market_regime(self, ticker):
        """
        Gaussian HMM to detect market states (Bull, Bear, Sideways).
        Args:
            ticker (str): Ticker symbol.
        Returns:
            dict: Current state and state description.
        """
        if ticker not in self.returns.columns:
            return {"error": f"Ticker {ticker} not found in data."}

        # Prepare data: Returns and Volatility (rolling std dev)
        r_series = self.returns[ticker]
        vol_series = r_series.rolling(window=10).std().dropna()
        
        # Align data by index to ensure matching dates
        common_index = r_series.index.intersection(vol_series.index)
        
        if len(common_index) < 20:
             return {"error": f"Insufficient data for HMM (need >20 points, got {len(common_index)})"}
             
        r = r_series.loc[common_index].values.reshape(-1, 1)
        vol = vol_series.loc[common_index].values.reshape(-1, 1)
        
        X = np.column_stack([r, vol])

        # Fit HMM
        # Increase iterations to ensure convergence
        model = GaussianHMM(n_components=3, covariance_type="full", n_iter=1000, tol=0.01, random_state=42)
        model.fit(X)
        
        # Predict states
        hidden_states = model.predict(X)
        current_state = int(hidden_states[-1])
        
        # Analyze states to label them
        means = model.means_
        # means column 0 is return, column 1 is volatility
        
        state_labels = {}
        sorted_indices = np.argsort(means[:, 0]) # Sort by return
        
        # Lowest return is Bear, Highest is Bull, Middle is Sideways
        state_labels[sorted_indices[0]] = "Bear"
        state_labels[sorted_indices[1]] = "Sideways"
        state_labels[sorted_indices[2]] = "Bull"

        return {
            "current_state": current_state,
            "state_label": state_labels[current_state],
            "state_probs": model.predict_proba(X)[-1].tolist(),
            "all_states": hidden_states.tolist()[-100:] # Last 100 days
        }

    def cluster_assets(self, n_clusters=3):
        """
        K-Means clustering based on returns and volatility.
        Args:
            n_clusters (int): Number of clusters.
        Returns:
            dict: Cluster assignments.
        """
        # Calculate mean returns and volatility for all assets
        mean_returns = self.returns.mean()
        volatility = self.returns.std()
        
        features = pd.DataFrame({'returns': mean_returns, 'volatility': volatility})
        
        # Scale features
        scaler = StandardScaler()
        scaled_features = scaler.fit_transform(features)
        
        # K-Means
        kmeans = KMeans(n_clusters=n_clusters, random_state=42)
        kmeans.fit(scaled_features)
        
        features['cluster'] = kmeans.labels_
        
        clusters = {}
        for i in range(n_clusters):
            clusters[i] = features[features['cluster'] == i].index.tolist()
            
        return {
            "clusters": clusters,
            "asset_data": features.to_dict(orient='index')
        }
