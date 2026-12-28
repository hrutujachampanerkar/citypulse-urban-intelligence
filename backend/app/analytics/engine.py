"""
CityPulse AI-Powered Urban Analytics & Forecasting Engine.
Uses Pandas, NumPy, and Scikit-learn:
1. Weather-Pollution Correlation Matrix (Pearson)
2. Traffic Corridor Pattern Clustering (KMeans + Silhouette Score)
3. Unusual Condition / Anomaly Detection (IsolationForest)
4. Short-Term Forecasting (Ridge Regression with cyclical time & lag features, evaluated with MAE, RMSE, R²)
All results transparently report sample sizes, model metrics, and limitations.
"""
import json
import math
from datetime import timedelta
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

# Optional scikit-learn imports (graceful pure-NumPy fallback if OS App Control blocks a .pyd DLL)
try:
    from sklearn.cluster import KMeans
    from sklearn.ensemble import IsolationForest
    from sklearn.linear_model import Ridge
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score, silhouette_score
    from sklearn.preprocessing import StandardScaler
    _HAS_SKLEARN = True
except Exception:
    _HAS_SKLEARN = False


def _np_kmeans(X: np.ndarray, k: int, n_iter: int = 25, seed: int = 42) -> np.ndarray:
    rng = np.random.default_rng(seed)
    idx = rng.choice(len(X), size=k, replace=False)
    centers = X[idx].copy()
    labels = np.zeros(len(X), dtype=int)
    for _ in range(n_iter):
        dists = np.linalg.norm(X[:, None, :] - centers[None, :, :], axis=2)
        new_labels = np.argmin(dists, axis=1)
        if np.array_equal(new_labels, labels):
            break
        labels = new_labels
        for j in range(k):
            pts = X[labels == j]
            if len(pts) > 0:
                centers[j] = pts.mean(axis=0)
    return labels


def _np_silhouette(X: np.ndarray, labels: np.ndarray) -> Optional[float]:
    unique = np.unique(labels)
    if len(unique) < 2 or len(X) <= len(unique):
        return None
    scores = []
    for i in range(len(X)):
        same = X[labels == labels[i]]
        a = float(np.mean(np.linalg.norm(same - X[i], axis=1))) if len(same) > 1 else 0.0
        b = min(
            float(np.mean(np.linalg.norm(X[labels == lbl] - X[i], axis=1)))
            for lbl in unique if lbl != labels[i]
        )
        denom = max(a, b)
        scores.append((b - a) / denom if denom > 1e-9 else 0.0)
    return round(float(np.mean(scores)), 3)


def _np_ridge_fit(X: np.ndarray, y: np.ndarray, alpha: float = 1.5) -> Tuple[np.ndarray, float]:
    ones = np.ones((X.shape[0], 1))
    Xb = np.hstack([X, ones])
    reg = alpha * np.eye(Xb.shape[1])
    reg[-1, -1] = 0.0  # do not regularize intercept
    w = np.linalg.solve(Xb.T @ Xb + reg, Xb.T @ y)
    return w[:-1], float(w[-1])


def _np_ridge_predict(X: np.ndarray, w: np.ndarray, b: float) -> np.ndarray:
    return X @ w + b


def _np_mae(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.mean(np.abs(y_true - y_pred)))


def _np_rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def _np_r2(y_true: np.ndarray, y_pred: np.ndarray) -> Optional[float]:
    if len(y_true) < 2 or np.var(y_true) <= 1e-6:
        return None
    ss_res = np.sum((y_true - y_pred) ** 2)
    ss_tot = np.sum((y_true - np.mean(y_true)) ** 2)
    return float(1.0 - ss_res / max(ss_tot, 1e-9))

from app.core.utils import IST, to_iso_ist, to_iso_utc, utc_now
from app.models.entities import (
    AirQualityObservation,
    AnalyticsResult,
    ForecastResult,
    GeographicLocation,
    TrafficObservation,
    WeatherObservation,
)


def _load_weather_df(db: Session, days: int = 7) -> pd.DataFrame:
    cutoff = utc_now() - timedelta(days=days)
    rows = (
        db.query(WeatherObservation, GeographicLocation.name, GeographicLocation.code)
        .join(GeographicLocation, WeatherObservation.location_id == GeographicLocation.id)
        .filter(WeatherObservation.observed_at >= cutoff)
        .all()
    )
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([
        {
            "observed_at": w.observed_at,
            "location_id": w.location_id,
            "location_name": name,
            "location_code": code,
            "temperature_c": w.temperature_c,
            "humidity_pct": w.humidity_pct,
            "rainfall_mm": w.rainfall_mm or 0.0,
            "wind_speed_kmh": w.wind_speed_kmh,
            "pressure_hpa": w.pressure_hpa,
            "data_classification": w.data_classification,
        }
        for w, name, code in rows
    ])


def _load_aq_df(db: Session, days: int = 7) -> pd.DataFrame:
    cutoff = utc_now() - timedelta(days=days)
    rows = (
        db.query(AirQualityObservation, GeographicLocation.name, GeographicLocation.code)
        .join(GeographicLocation, AirQualityObservation.location_id == GeographicLocation.id)
        .filter(AirQualityObservation.observed_at >= cutoff)
        .all()
    )
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([
        {
            "observed_at": a.observed_at,
            "location_id": a.location_id,
            "location_name": name,
            "location_code": code,
            "aqi_value": a.aqi_value,
            "pm2_5": a.pm2_5,
            "pm10": a.pm10,
            "no2": a.no2,
            "ozone": a.ozone,
            "data_classification": a.data_classification,
        }
        for a, name, code in rows
    ])


def _load_traffic_df(db: Session, days: int = 7) -> pd.DataFrame:
    cutoff = utc_now() - timedelta(days=days)
    rows = (
        db.query(TrafficObservation, GeographicLocation.name, GeographicLocation.code)
        .join(GeographicLocation, TrafficObservation.location_id == GeographicLocation.id)
        .filter(TrafficObservation.observed_at >= cutoff)
        .all()
    )
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([
        {
            "observed_at": t.observed_at,
            "location_id": t.location_id,
            "location_name": name,
            "location_code": code,
            "road_segment": t.road_segment,
            "avg_speed_kmh": t.avg_speed_kmh,
            "free_flow_speed_kmh": t.free_flow_speed_kmh,
            "congestion_index": t.congestion_index,
            "travel_time_min": t.travel_time_min,
            "delay_min": t.delay_min,
            "traffic_intensity": t.traffic_intensity or 0.0,
            "data_classification": t.data_classification,
        }
        for t, name, code in rows
    ])


def compute_weather_pollution_correlation(db: Session, days: int = 7) -> Dict[str, Any]:
    w_df = _load_weather_df(db, days)
    a_df = _load_aq_df(db, days)
    if w_df.empty or a_df.empty:
        return {"status": "insufficient_data", "sample_size": 0, "pairs": [], "matrix": {}}

    w_df["hour_bucket"] = pd.to_datetime(w_df["observed_at"], utc=True).dt.floor("h")
    a_df["hour_bucket"] = pd.to_datetime(a_df["observed_at"], utc=True).dt.floor("h")

    merged = pd.merge(
        w_df.groupby(["location_id", "hour_bucket"])[["temperature_c", "humidity_pct", "rainfall_mm", "wind_speed_kmh"]].mean().reset_index(),
        a_df.groupby(["location_id", "hour_bucket"])[["pm2_5", "pm10", "no2", "ozone"]].mean().reset_index(),
        on=["location_id", "hour_bucket"],
    ).dropna()

    if len(merged) < 10:
        return {"status": "insufficient_data", "sample_size": len(merged), "pairs": [], "matrix": {}}

    cols = ["temperature_c", "humidity_pct", "rainfall_mm", "wind_speed_kmh", "pm2_5", "pm10", "no2", "ozone"]
    corr = merged[cols].corr(method="pearson").round(3).fillna(0.0)

    weather_vars = ["temperature_c", "humidity_pct", "rainfall_mm", "wind_speed_kmh"]
    pollutant_vars = ["pm2_5", "pm10", "no2", "ozone"]
    pairs = []
    for wv in weather_vars:
        for pv in pollutant_vars:
            r = float(corr.loc[wv, pv])
            strength = "Strong" if abs(r) >= 0.6 else ("Moderate" if abs(r) >= 0.35 else "Weak")
            direction = "Positive" if r > 0 else "Negative"
            pairs.append({
                "weather_variable": wv,
                "pollutant": pv,
                "correlation": round(r, 3),
                "strength": strength,
                "direction": direction,
            })
    pairs.sort(key=lambda x: abs(x["correlation"]), reverse=True)

    result = {
        "status": "ok",
        "sample_size": int(len(merged)),
        "pairs": pairs,
        "matrix": corr.to_dict(),
        "data_classification": "derived",
        "limitations": "Pearson correlation measures linear association only and does not imply causation.",
        "generated_at_utc": to_iso_utc(utc_now()),
    }
    db.add(AnalyticsResult(
        analysis_type="weather_pollution_correlation",
        summary_json=json.dumps({"sample_size": len(merged), "top_pair": pairs[0] if pairs else None}),
        metrics_json=json.dumps(pairs[:6]),
    ))
    db.commit()
    return result


def compute_traffic_clustering(db: Session, days: int = 7) -> Dict[str, Any]:
    t_df = _load_traffic_df(db, days)
    if t_df.empty or t_df["location_id"].nunique() < 3:
        return {"status": "insufficient_data", "clusters": []}

    agg = t_df.groupby(["location_id", "location_name", "location_code", "road_segment"]).agg(
        avg_congestion=("congestion_index", "mean"),
        peak_congestion=("congestion_index", "quantile"),
        avg_speed=("avg_speed_kmh", "mean"),
        avg_delay=("delay_min", "mean"),
        samples=("congestion_index", "count"),
    ).reset_index()

    features = agg[["avg_congestion", "avg_speed", "avg_delay"]].values
    k = min(3, len(agg))
    if _HAS_SKLEARN:
        scaler = StandardScaler()
        scaled = scaler.fit_transform(features)
        km = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = km.fit_predict(scaled)
        sil = round(float(silhouette_score(scaled, labels)), 3) if (len(agg) > k and k >= 2) else None
    else:
        means = features.mean(axis=0)
        stds = np.where(features.std(axis=0) > 1e-9, features.std(axis=0), 1.0)
        scaled = (features - means) / stds
        labels = _np_kmeans(scaled, k=k, seed=42)
        sil = _np_silhouette(scaled, labels)
    agg["cluster_id"] = labels

    # Order clusters by average congestion so labels are meaningful
    cluster_means = agg.groupby("cluster_id")["avg_congestion"].mean().sort_values()
    name_map = {}
    ordered_names = ["Low Congestion / Free-Flow", "Moderate Commuter Corridor", "High Congestion Hotspot"]
    for idx, cid in enumerate(cluster_means.index):
        name_map[int(cid)] = ordered_names[min(idx, len(ordered_names) - 1)]

    clusters = []
    for _, row in agg.sort_values("avg_congestion", ascending=False).iterrows():
        cid = int(row["cluster_id"])
        clusters.append({
            "location_id": int(row["location_id"]),
            "location_name": row["location_name"],
            "location_code": row["location_code"],
            "road_segment": row["road_segment"],
            "cluster_id": cid,
            "cluster_label": name_map[cid],
            "avg_congestion": round(float(row["avg_congestion"]), 1),
            "avg_speed_kmh": round(float(row["avg_speed"]), 1),
            "avg_delay_min": round(float(row["avg_delay"]), 1),
            "samples": int(row["samples"]),
        })

    return {
        "status": "ok",
        "k": k,
        "silhouette_score": sil,
        "clusters": clusters,
        "data_classification": "derived",
        "limitations": "Clusters reflect historical averages across available observations. Traffic source is simulated when TOMTOM_API_KEY is absent.",
        "generated_at_utc": to_iso_utc(utc_now()),
    }


def detect_anomalies(db: Session, days: int = 7) -> Dict[str, Any]:
    anomalies: List[Dict[str, Any]] = []

    # Traffic anomalies
    t_df = _load_traffic_df(db, days)
    if len(t_df) >= 20:
        feats = t_df[["congestion_index", "avg_speed_kmh", "delay_min"]].fillna(0)
        if _HAS_SKLEARN:
            iso = IsolationForest(contamination=0.05, random_state=42)
            preds = iso.fit_predict(feats)
            scores = iso.decision_function(feats)
        else:
            arr = feats.values
            z = np.abs((arr - arr.mean(axis=0)) / np.where(arr.std(axis=0) > 1e-9, arr.std(axis=0), 1.0))
            max_z = z.max(axis=1)
            thr = float(np.quantile(max_z, 0.95))
            preds = np.where(max_z >= thr, -1, 1)
            scores = -max_z
        t_df["anomaly"] = preds
        t_df["score"] = scores
        for _, row in t_df[t_df["anomaly"] == -1].sort_values("score").head(12).iterrows():
            anomalies.append({
                "domain": "Traffic",
                "location_name": row["location_name"],
                "metric": "congestion_index",
                "value": round(float(row["congestion_index"]), 1),
                "context": f"Speed {row['avg_speed_kmh']:.1f} km/h | Delay {row['delay_min']:.1f} min",
                "anomaly_score": round(float(row["score"]), 3),
                "data_classification": row["data_classification"],
                "observed_at_utc": to_iso_utc(row["observed_at"]),
                "observed_at_ist": to_iso_ist(row["observed_at"]),
            })

    # Air quality anomalies
    a_df = _load_aq_df(db, days)
    if len(a_df) >= 20:
        feats = a_df[["pm2_5", "pm10", "no2"]].fillna(a_df[["pm2_5", "pm10", "no2"]].median()).fillna(0)
        if _HAS_SKLEARN:
            iso = IsolationForest(contamination=0.05, random_state=42)
            preds = iso.fit_predict(feats)
            scores = iso.decision_function(feats)
        else:
            arr = feats.values
            z = np.abs((arr - arr.mean(axis=0)) / np.where(arr.std(axis=0) > 1e-9, arr.std(axis=0), 1.0))
            max_z = z.max(axis=1)
            thr = float(np.quantile(max_z, 0.95))
            preds = np.where(max_z >= thr, -1, 1)
            scores = -max_z
        a_df["anomaly"] = preds
        a_df["score"] = scores
        for _, row in a_df[a_df["anomaly"] == -1].sort_values("score").head(12).iterrows():
            anomalies.append({
                "domain": "Air Quality",
                "location_name": row["location_name"],
                "metric": "pm2_5",
                "value": round(float(row["pm2_5"] or 0), 1),
                "context": f"PM10 {row['pm10'] or 0:.1f} µg/m³ | AQI {row['aqi_value'] or 0:.0f}",
                "anomaly_score": round(float(row["score"]), 3),
                "data_classification": row["data_classification"],
                "observed_at_utc": to_iso_utc(row["observed_at"]),
                "observed_at_ist": to_iso_ist(row["observed_at"]),
            })

    anomalies.sort(key=lambda x: x["anomaly_score"])
    return {
        "status": "ok",
        "method": "IsolationForest (contamination=0.05)" if _HAS_SKLEARN else "Multivariate Z-Score (top 5% outlier cutoff)",
        "total_detected": len(anomalies),
        "anomalies": anomalies[:20],
        "data_classification": "derived",
        "limitations": "Unsupervised anomaly detection flags statistical outliers relative to recent window; validate operationally before acting.",
        "generated_at_utc": to_iso_utc(utc_now()),
    }


def _run_time_series_forecast(
    series_df: pd.DataFrame,
    value_col: str,
    metric_type: str,
    horizon_hours: int = 24,
) -> Dict[str, Any]:
    if series_df.empty or len(series_df) < 18:
        return {
            "status": "insufficient_data",
            "metric_type": metric_type,
            "message": f"At least 18 hourly points required; found {len(series_df)}.",
            "points": [],
        }

    df = series_df.copy()
    df["hour_bucket"] = pd.to_datetime(df["observed_at"], utc=True).dt.floor("h")
    hourly = df.groupby("hour_bucket")[value_col].mean().sort_index().reset_index()
    hourly = hourly.rename(columns={value_col: "y"}).dropna()

    if len(hourly) < 18:
        return {
            "status": "insufficient_data",
            "metric_type": metric_type,
            "message": f"Insufficient aggregated hourly observations ({len(hourly)}).",
            "points": [],
        }

    def _featurize(ts_series: pd.Series, lag1: np.ndarray, lag2: np.ndarray) -> np.ndarray:
        ist_hours = ts_series.dt.tz_convert(IST).dt.hour.values
        is_wknd = (ts_series.dt.tz_convert(IST).dt.weekday.values >= 5).astype(float)
        return np.column_stack([
            np.sin(2 * np.pi * ist_hours / 24.0),
            np.cos(2 * np.pi * ist_hours / 24.0),
            is_wknd,
            lag1,
            lag2,
        ])

    hourly["lag1"] = hourly["y"].shift(1)
    hourly["lag2"] = hourly["y"].shift(2)
    model_df = hourly.dropna().reset_index(drop=True)

    X = _featurize(model_df["hour_bucket"], model_df["lag1"].values, model_df["lag2"].values)
    y = model_df["y"].values

    split = max(10, int(len(X) * 0.8))
    if split >= len(X) - 2:
        split = len(X) - 3
    X_train, X_test = X[:split], X[split:]
    y_train, y_test = y[:split], y[split:]

    if _HAS_SKLEARN:
        model = Ridge(alpha=1.5)
        model.fit(X_train, y_train)
        preds_test = model.predict(X_test)
        mae = round(float(mean_absolute_error(y_test, preds_test)), 2)
        rmse = round(float(math.sqrt(mean_squared_error(y_test, preds_test))), 2)
        r2 = round(float(r2_score(y_test, preds_test)), 3) if len(y_test) > 1 and np.var(y_test) > 1e-6 else None
        model.fit(X, y)
        predict_fn = lambda xf: float(model.predict(xf)[0])
    else:
        w, b = _np_ridge_fit(X_train, y_train, alpha=1.5)
        preds_test = _np_ridge_predict(X_test, w, b)
        mae = round(_np_mae(y_test, preds_test), 2)
        rmse = round(_np_rmse(y_test, preds_test), 2)
        r2_raw = _np_r2(y_test, preds_test)
        r2 = round(r2_raw, 3) if r2_raw is not None else None
        w, b = _np_ridge_fit(X, y, alpha=1.5)
        predict_fn = lambda xf: float(_np_ridge_predict(xf, w, b)[0])

    # Refit on full series for forward horizon forecast
    last_ts = model_df["hour_bucket"].iloc[-1]
    prev1 = float(y[-1])
    prev2 = float(y[-2])
    forecast_points = []
    for h in range(1, horizon_hours + 1):
        fut_ts = last_ts + timedelta(hours=h)
        ist_h = fut_ts.tz_convert(IST).hour
        is_wknd = 1.0 if fut_ts.tz_convert(IST).weekday() >= 5 else 0.0
        xf = np.array([[
            np.sin(2 * np.pi * ist_h / 24.0),
            np.cos(2 * np.pi * ist_h / 24.0),
            is_wknd,
            prev1,
            prev2,
        ]])
        yhat = predict_fn(xf)
        if metric_type == "traffic_congestion":
            yhat = max(5.0, min(98.0, yhat))
        elif metric_type == "pm2_5":
            yhat = max(5.0, min(400.0, yhat))
        elif metric_type == "temperature_c":
            yhat = max(12.0, min(48.0, yhat))

        forecast_points.append({
            "timestamp_utc": to_iso_utc(fut_ts.to_pydatetime()),
            "label_ist": fut_ts.tz_convert(IST).strftime("%d %b %H:%M"),
            "predicted": round(yhat, 2),
            "lower_bound": round(max(0.0, yhat - 1.5 * rmse), 2),
            "upper_bound": round(yhat + 1.5 * rmse, 2),
        })
        prev2, prev1 = prev1, yhat

    recent_history = [
        {
            "timestamp_utc": to_iso_utc(row["hour_bucket"].to_pydatetime()),
            "label_ist": row["hour_bucket"].tz_convert(IST).strftime("%d %b %H:%M"),
            "actual": round(float(row["y"]), 2),
        }
        for _, row in model_df.tail(24).iterrows()
    ]

    return {
        "status": "ok",
        "metric_type": metric_type,
        "model_name": "Ridge Regression (Cyclical IST Hour + Lag-1/Lag-2)",
        "training_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "metrics": {
            "mae": mae,
            "rmse": rmse,
            "r2": r2,
        },
        "history": recent_history,
        "points": forecast_points,
        "data_classification": "derived",
        "limitations": "Short-term statistical baseline trained on recent window; sudden monsoon events, festivals, or road closures are not captured.",
        "generated_at_utc": to_iso_utc(utc_now()),
    }


def generate_forecasts(db: Session, horizon_hours: int = 24) -> Dict[str, Any]:
    t_df = _load_traffic_df(db, days=7)
    a_df = _load_aq_df(db, days=7)
    w_df = _load_weather_df(db, days=7)

    results = {
        "traffic_congestion": _run_time_series_forecast(t_df, "congestion_index", "traffic_congestion", horizon_hours),
        "pm2_5": _run_time_series_forecast(a_df, "pm2_5", "pm2_5", horizon_hours),
        "temperature_c": _run_time_series_forecast(w_df, "temperature_c", "temperature_c", horizon_hours),
    }

    for k, res in results.items():
        if res.get("status") == "ok":
            db.add(ForecastResult(
                metric_type=k,
                model_name=res["model_name"],
                horizon_hours=horizon_hours,
                model_metrics_json=json.dumps(res["metrics"]),
                forecast_points_json=json.dumps(res["points"]),
                limitations=res["limitations"],
            ))
    db.commit()
    return results
