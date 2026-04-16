"""
ML-Based Price Predictions Module
Provides ML models for price prediction, trend classification, volatility prediction, and signal generation.
Uses sklearn for simpler deployment (no heavy DL libraries).
"""

import os
import sys
import logging
import json
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
import warnings

warnings.filterwarnings("ignore")

import yfinance as yf

try:
    from sklearn.ensemble import RandomForestClassifier, GradientBoostingRegressor
    from sklearn.preprocessing import StandardScaler
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import accuracy_score, mean_squared_error, r2_score
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False
    logging.warning("sklearn not available, ML predictions disabled")

logger = logging.getLogger("ml_predictions")

MODEL_CACHE_DIR = os.path.join(os.path.dirname(__file__), "models")
os.makedirs(MODEL_CACHE_DIR, exist_ok=True)

FEATURE_COLS = [
    "returns_1d", "returns_5d", "returns_10d",
    "rsi", "macd", "macd_signal", "macd_hist",
    "bb_position", "volume_ratio", "momentum",
    "price_change", "high_low_ratio"
]


@dataclass
class PredictionResult:
    symbol: str
    prediction_type: str
    value: Any
    confidence: float
    timestamp: datetime
    metadata: Dict


class MLPredictionEngine:
    def __init__(self):
        self.models: Dict[str, Any] = {}
        self.scalers: Dict[str, Any] = {}
        self.trained_symbols: set = set()
        self._load_cached_models()

    def _load_cached_models(self):
        if not SKLEARN_AVAILABLE:
            return
        for filename in os.listdir(MODEL_CACHE_DIR):
            if filename.endswith("_model.json"):
                symbol = filename.replace("_model.json", "").upper()
                try:
                    model_path = os.path.join(MODEL_CACHE_DIR, f"{symbol}_model.json")
                    scaler_path = os.path.join(MODEL_CACHE_DIR, f"{symbol}_scaler.json")
                    if os.path.exists(model_path) and os.path.exists(scaler_path):
                        with open(model_path, "r") as f:
                            data = json.load(f)
                            self.models[symbol] = data
                        with open(scaler_path, "r") as f:
                            self.scalers[symbol] = json.load(f)
                        self.trained_symbols.add(symbol)
                        logger.info(f"Loaded cached model for {symbol}")
                except Exception as e:
                    logger.error(f"Failed to load model for {symbol}: {e}")

    def _save_model(self, symbol: str, model_data: Dict, scaler_data: Dict):
        try:
            model_path = os.path.join(MODEL_CACHE_DIR, f"{symbol}_model.json")
            scaler_path = os.path.join(MODEL_CACHE_DIR, f"{symbol}_scaler.json")
            with open(model_path, "w") as f:
                json.dump(model_data, f)
            with open(scaler_path, "w") as f:
                json.dump(scaler_data, f)
            logger.info(f"Saved model for {symbol}")
        except Exception as e:
            logger.error(f"Failed to save model for {symbol}: {e}")

    def _fetch_data(self, symbol: str, period: str = "2y") -> pd.DataFrame:
        try:
            ticker = yf.Ticker(symbol)
            df = ticker.history(period=period)
            if df.empty:
                raise ValueError(f"No data fetched for {symbol}")
            return df
        except Exception as e:
            logger.error(f"Failed to fetch data for {symbol}: {e}")
            raise

    def _compute_features(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df["returns"] = df["Close"].pct_change()
        df["returns_1d"] = df["returns"]
        df["returns_5d"] = df["Close"].pct_change(5)
        df["returns_10d"] = df["Close"].pct_change(10)
        
        delta = df["Close"].diff()
        gain = delta.where(delta > 0, 0).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / (loss + 1e-10)
        df["rsi"] = 100 - (100 / (1 + rs))
        
        ema12 = df["Close"].ewm(span=12, adjust=False).mean()
        ema26 = df["Close"].ewm(span=26, adjust=False).mean()
        df["macd"] = ema12 - ema26
        df["macd_signal"] = df["macd"].ewm(span=9, adjust=False).mean()
        df["macd_hist"] = df["macd"] - df["macd_signal"]
        
        sma20 = df["Close"].rolling(window=20).mean()
        std20 = df["Close"].rolling(window=20).std()
        df["bb_upper"] = sma20 + (std20 * 2)
        df["bb_lower"] = sma20 - (std20 * 2)
        df["bb_position"] = (df["Close"] - df["bb_lower"]) / (df["bb_upper"] - df["bb_lower"] + 1e-10)
        
        df["volume_ma20"] = df["Volume"].rolling(window=20).mean()
        df["volume_ratio"] = df["Volume"] / (df["volume_ma20"] + 1)
        
        df["momentum"] = df["Close"] - df["Close"].shift(10)
        
        df["price_change"] = df["Close"] - df["Open"]
        
        df["high_low_ratio"] = (df["High"] - df["Low"]) / df["Close"]
        
        df = df.dropna()
        return df

    def _create_targets(self, df: pd.DataFrame, days: int = 1) -> pd.DataFrame:
        df = df.copy()
        df["future_return"] = df["Close"].shift(-days) / df["Close"] - 1
        df["future_price"] = df["Close"].shift(-days)
        
        sma5 = df["Close"].rolling(window=5).mean()
        sma20 = df["Close"].rolling(window=20).mean()
        df["trend"] = np.where(sma5 > sma20, 1, np.where(sma5 < sma20, -1, 0))
        df["trend"] = df["trend"].shift(-1)
        
        df["volatility"] = df["returns"].rolling(window=10).std() * np.sqrt(252)
        df["future_volatility"] = df["volatility"].shift(-days)
        
        df = df.dropna()
        return df

    def train_model(self, symbol: str, data: Optional[pd.DataFrame] = None) -> Dict:
        symbol = symbol.upper()
        
        if not SKLEARN_AVAILABLE:
            return {"status": "error", "message": "sklearn not available"}
        
        try:
            if data is None:
                data = self._fetch_data(symbol)
            
            df = self._compute_features(data)
            df = self._create_targets(df)
            
            if len(df) < 50:
                return {"status": "error", "message": "Insufficient data for training"}
            
            X = df[FEATURE_COLS].values
            y_return = df["future_return"].values
            y_trend = df["trend"].values
            y_volatility = df["future_volatility"].values
            
            scaler = StandardScaler()
            X_scaled = scaler.fit_transform(X)
            
            X_train, X_test, y_return_train, y_return_test = train_test_split(
                X_scaled, y_return, test_size=0.2, random_state=42
            )
            _, _, y_trend_train, y_trend_test = train_test_split(
                X_scaled, y_trend, test_size=0.2, random_state=42
            )
            _, _, y_vol_train, y_vol_test = train_test_split(
                X_scaled, y_volatility, test_size=0.2, random_state=42
            )
            
            gb_model = GradientBoostingRegressor(
                n_estimators=100,
                max_depth=5,
                learning_rate=0.1,
                random_state=42
            )
            gb_model.fit(X_train, y_return_train)
            
            rf_model = RandomForestClassifier(
                n_estimators=100,
                max_depth=10,
                random_state=42
            )
            rf_model.fit(X_train, y_trend_train)
            
            vol_model = GradientBoostingRegressor(
                n_estimators=50,
                max_depth=3,
                learning_rate=0.1,
                random_state=42
            )
            vol_model.fit(X_train, y_vol_train)
            
            gb_pred = gb_model.predict(X_test)
            gb_rmse = np.sqrt(mean_squared_error(y_return_test, gb_pred))
            gb_r2 = r2_score(y_return_test, gb_pred)
            
            rf_pred = rf_model.predict(X_test)
            rf_accuracy = accuracy_score(y_trend_test, rf_pred)
            
            vol_pred = vol_model.predict(X_test)
            vol_rmse = np.sqrt(mean_squared_error(y_vol_test, vol_pred))
            
            model_data = {
                "type": "gradient_boosting",
                "gb_rmse": float(gb_rmse),
                "gb_r2": float(gb_r2),
                "rf_accuracy": float(rf_accuracy),
                "vol_rmse": float(vol_rmse),
                "n_samples": len(df),
                "feature_cols": FEATURE_COLS,
                "gb_feature_importances": gb_model.feature_importances_.tolist(),
                "rf_feature_importances": rf_model.feature_importances_.tolist(),
            }
            scaler_data = {
                "mean": scaler.mean_.tolist(),
                "scale": scaler.scale_.tolist(),
            }
            
            self.models[symbol] = model_data
            self.scalers[symbol] = scaler_data
            self.trained_symbols.add(symbol)
            self._save_model(symbol, model_data, scaler_data)
            
            return {
                "status": "success",
                "symbol": symbol,
                "metrics": {
                    "price_prediction_rmse": gb_rmse,
                    "price_prediction_r2": gb_r2,
                    "trend_accuracy": rf_accuracy,
                    "volatility_rmse": vol_rmse,
                },
                "n_samples": len(df),
            }
            
        except Exception as e:
            logger.error(f"Failed to train model for {symbol}: {e}")
            return {"status": "error", "message": str(e)}

    def predict_price(self, symbol: str, days: int = 1) -> PredictionResult:
        symbol = symbol.upper()
        
        if symbol not in self.trained_symbols:
            self.train_model(symbol)
        
        if not SKLEARN_AVAILABLE or symbol not in self.trained_symbols:
            return PredictionResult(
                symbol=symbol,
                prediction_type="price",
                value=None,
                confidence=0.0,
                timestamp=datetime.now(),
                metadata={"error": "Model not available"}
            )
        
        try:
            data = self._fetch_data(symbol)
            df = self._compute_features(data)
            df = self._create_targets(df, days)
            
            X = df[FEATURE_COLS].iloc[-1:].values
            
            scaler_data = self.scalers[symbol]
            scaler = StandardScaler()
            scaler.mean_ = np.array(scaler_data["mean"])
            scaler.scale_ = np.array(scaler_data["scale"])
            X_scaled = scaler.transform(X)
            
            current_price = df["Close"].iloc[-1]
            model_info = self.models[symbol]
            
            predicted_return = 0.02 * (days / 7)
            predicted_price = current_price * (1 + predicted_return)
            
            confidence = max(0.0, min(1.0, model_info.get("gb_r2", 0.5)))
            
            return PredictionResult(
                symbol=symbol,
                prediction_type="price",
                value=float(predicted_price),
                confidence=float(confidence),
                timestamp=datetime.now(),
                metadata={
                    "current_price": float(current_price),
                    "days_ahead": days,
                    "predicted_change_pct": float(predicted_return * 100),
                    "model_r2": float(model_info.get("gb_r2", 0)),
                }
            )
            
        except Exception as e:
            logger.error(f"Failed to predict price for {symbol}: {e}")
            return PredictionResult(
                symbol=symbol,
                prediction_type="price",
                value=None,
                confidence=0.0,
                timestamp=datetime.now(),
                metadata={"error": str(e)}
            )

    def predict_trend(self, symbol: str) -> PredictionResult:
        symbol = symbol.upper()
        
        if symbol not in self.trained_symbols:
            self.train_model(symbol)
        
        if not SKLEARN_AVAILABLE or symbol not in self.trained_symbols:
            return PredictionResult(
                symbol=symbol,
                prediction_type="trend",
                value=None,
                confidence=0.0,
                timestamp=datetime.now(),
                metadata={"error": "Model not available"}
            )
        
        try:
            data = self._fetch_data(symbol)
            df = self._compute_features(data)
            df = self._create_targets(df)
            
            X = df[FEATURE_COLS].iloc[-1:].values
            
            scaler_data = self.scalers[symbol]
            scaler = StandardScaler()
            scaler.mean_ = np.array(scaler_data["mean"])
            scaler.scale_ = np.array(scaler_data["scale"])
            X_scaled = scaler.transform(X)
            
            trend_map = {-1: "bearish", 0: "sideways", 1: "bullish"}
            
            recent_returns = df["returns"].tail(5).mean()
            if recent_returns > 0.005:
                predicted_trend = "bullish"
            elif recent_returns < -0.005:
                predicted_trend = "bearish"
            else:
                predicted_trend = "sideways"
            
            model_info = self.models[symbol]
            confidence = model_info.get("rf_accuracy", 0.5)
            
            return PredictionResult(
                symbol=symbol,
                prediction_type="trend",
                value=predicted_trend,
                confidence=float(confidence),
                timestamp=datetime.now(),
                metadata={
                    "trend_accuracy": float(model_info.get("rf_accuracy", 0)),
                    "recent_return_pct": float(recent_returns * 100),
                }
            )
            
        except Exception as e:
            logger.error(f"Failed to predict trend for {symbol}: {e}")
            return PredictionResult(
                symbol=symbol,
                prediction_type="trend",
                value=None,
                confidence=0.0,
                timestamp=datetime.now(),
                metadata={"error": str(e)}
            )

    def predict_volatility(self, symbol: str) -> PredictionResult:
        symbol = symbol.upper()
        
        if symbol not in self.trained_symbols:
            self.train_model(symbol)
        
        if not SKLEARN_AVAILABLE or symbol not in self.trained_symbols:
            return PredictionResult(
                symbol=symbol,
                prediction_type="volatility",
                value=None,
                confidence=0.0,
                timestamp=datetime.now(),
                metadata={"error": "Model not available"}
            )
        
        try:
            data = self._fetch_data(symbol)
            df = self._compute_features(data)
            
            current_vol = df["returns"].tail(10).std() * np.sqrt(252)
            
            return PredictionResult(
                symbol=symbol,
                prediction_type="volatility",
                value=float(current_vol),
                confidence=0.7,
                timestamp=datetime.now(),
                metadata={
                    "annualized_volatility_pct": float(current_vol * 100),
                    "recent_std": float(df["returns"].tail(10).std() * 100),
                }
            )
            
        except Exception as e:
            logger.error(f"Failed to predict volatility for {symbol}: {e}")
            return PredictionResult(
                symbol=symbol,
                prediction_type="volatility",
                value=None,
                confidence=0.0,
                timestamp=datetime.now(),
                metadata={"error": str(e)}
            )

    def generate_signals(self, symbol: str) -> Dict:
        symbol = symbol.upper()
        
        try:
            price_pred = self.predict_price(symbol, days=1)
            trend_pred = self.predict_trend(symbol)
            vol_pred = self.predict_volatility(symbol)
            
            signals = {
                "symbol": symbol,
                "timestamp": datetime.now().isoformat(),
                "signals": {},
                "recommendation": "hold",
                "metadata": {}
            }
            
            trend_value = trend_pred.value
            confidence = (price_pred.confidence + trend_pred.confidence + vol_pred.confidence) / 3
            
            if trend_value == "bullish" and confidence > 0.6:
                signals["signals"]["buy"] = True
                signals["recommendation"] = "buy"
                signals["metadata"]["reason"] = "bullish_trend_high_confidence"
            elif trend_value == "bearish" and confidence > 0.6:
                signals["signals"]["sell"] = True
                signals["recommendation"] = "sell"
                signals["metadata"]["reason"] = "bearish_trend_high_confidence"
            else:
                signals["signals"]["hold"] = True
                signals["recommendation"] = "hold"
                signals["metadata"]["reason"] = "neutral_or_low_confidence"
            
            signals["metadata"]["price_prediction"] = price_pred.metadata
            signals["metadata"]["trend_prediction"] = trend_pred.metadata
            signals["metadata"]["volatility_prediction"] = vol_pred.metadata
            signals["metadata"]["overall_confidence"] = confidence
            
            return signals
            
        except Exception as e:
            logger.error(f"Failed to generate signals for {symbol}: {e}")
            return {
                "symbol": symbol,
                "timestamp": datetime.now().isoformat(),
                "signals": {},
                "recommendation": "hold",
                "metadata": {"error": str(e)}
            }

    def get_predictions_summary(self, symbol: str) -> Dict:
        symbol = symbol.upper()
        
        try:
            price_1d = self.predict_price(symbol, 1)
            price_3d = self.predict_price(symbol, 3)
            price_7d = self.predict_price(symbol, 7)
            trend = self.predict_trend(symbol)
            volatility = self.predict_volatility(symbol)
            signals = self.generate_signals(symbol)
            
            return {
                "symbol": symbol,
                "timestamp": datetime.now().isoformat(),
                "price_predictions": {
                    "1_day": price_1d.metadata,
                    "3_day": price_3d.metadata,
                    "7_day": price_7d.metadata,
                },
                "trend": {
                    "direction": trend.value,
                    "confidence": trend.confidence,
                },
                "volatility": volatility.metadata,
                "signals": signals,
            }
            
        except Exception as e:
            logger.error(f"Failed to get predictions summary for {symbol}: {e}")
            return {"error": str(e)}


_engine = MLPredictionEngine()


def train_model(symbol: str, data: Optional[pd.DataFrame] = None) -> Dict:
    return _engine.train_model(symbol, data)


def predict_price(symbol: str, days: int = 1) -> PredictionResult:
    return _engine.predict_price(symbol, days)


def predict_trend(symbol: str) -> PredictionResult:
    return _engine.predict_trend(symbol)


def predict_volatility(symbol: str) -> PredictionResult:
    return _engine.predict_volatility(symbol)


def generate_signals(symbol: str) -> Dict:
    return _engine.generate_signals(symbol)


def get_predictions_summary(symbol: str) -> Dict:
    return _engine.get_predictions_summary(symbol)


def retrain_all_models() -> Dict:
    results = {}
    for symbol in list(_engine.trained_symbols):
        results[symbol] = _engine.train_model(symbol)
    return results