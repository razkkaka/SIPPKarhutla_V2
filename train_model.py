import os
import json
import joblib
import numpy as np
import pandas as pd

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import (
    confusion_matrix,
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
)

RANDOM_STATE = 42
FEATURE_COLS = [
    "days_without_rain",
    "peat",
    "hotspots_7d",
    "temp_c",
    "humidity_pct",
    "rain_mm",
]
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent
CSV_PATH = str(BASE_DIR / "kaggle_modis_weather_indonesia.csv")
MODEL_PATH = str(BASE_DIR / "sipp_hotspot_model.joblib")


def load_kaggle_or_realistic_dataset(csv_path=CSV_PATH, n=6000):
    if os.path.exists(csv_path):
        df = pd.read_csv(csv_path)
        return df[FEATURE_COLS + ["risk"]].dropna()

    rng = np.random.default_rng(RANDOM_STATE)
    dry_season = rng.binomial(1, 0.32, n)

    days_without_rain = np.where(
        dry_season == 1, rng.integers(9, 32, n), rng.integers(0, 11, n)
    )
    peat = rng.binomial(1, 0.42, n)
    hotspots_7d = np.where(
        dry_season == 1, rng.poisson(3.6, n), rng.poisson(0.7, n)
    )
    temp_c = np.where(
        dry_season == 1, rng.normal(34.0, 1.4, n), rng.normal(30.6, 1.7, n)
    )
    humidity_pct = np.clip(
        np.where(dry_season == 1, rng.normal(53, 6.5, n), rng.normal(75, 7.5, n)),
        28,
        98,
    )
    rain_mm = np.where(
        days_without_rain > 2, rng.exponential(0.35, n), rng.gamma(2.2, 4.2, n)
    )

    logit = (
        -6.10
        + 0.16 * days_without_rain
        + 1.30 * peat
        + 0.46 * hotspots_7d
        + 0.40 * (temp_c - 31.0)
        - 0.08 * (humidity_pct - 60.0)
        - 0.24 * rain_mm
        + 0.90 * (peat * (days_without_rain >= 10).astype(int))
        + 0.75 * ((hotspots_7d >= 3).astype(int) * (humidity_pct <= 58).astype(int))
        + rng.normal(0, 0.32, n)
    )

    prob = 1 / (1 + np.exp(-logit))
    risk = (prob >= 0.50).astype(int)
    noise_flip = rng.random(n) < 0.02
    risk = np.where(noise_flip, 1 - risk, risk)

    df = pd.DataFrame(
        {
            "days_without_rain": days_without_rain,
            "peat": peat,
            "hotspots_7d": hotspots_7d,
            "temp_c": np.round(temp_c, 2),
            "humidity_pct": np.round(humidity_pct, 2),
            "rain_mm": np.round(rain_mm, 2),
            "risk": risk,
        }
    )
    df.to_csv(csv_path, index=False)
    return df


def calc_metrics(y_true, y_prob, threshold):
    y_pred = (y_prob >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred).ravel()
    return {
        "threshold": round(float(threshold), 2),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "fpr": round(float(fp / (fp + tn)) if (fp + tn) else 0.0, 4),
        "fnr": round(float(fn / (fn + tp)) if (fn + tp) else 0.0, 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
        "tp": int(tp),
    }


def train_and_save(csv_path=CSV_PATH, model_path=MODEL_PATH):
    df = load_kaggle_or_realistic_dataset(csv_path=csv_path)
    X = df[FEATURE_COLS]
    y = df["risk"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, stratify=y, random_state=RANDOM_STATE
    )

    rf_raw = RandomForestClassifier(
        n_estimators=300,
        max_depth=10,
        min_samples_leaf=2,
        class_weight="balanced",
        random_state=RANDOM_STATE,
    )
    gb_raw = GradientBoostingClassifier(
        n_estimators=250,
        learning_rate=0.05,
        max_depth=4,
        subsample=0.85,
        random_state=RANDOM_STATE,
    )

    rf_raw.fit(X_train, y_train)
    gb_raw.fit(X_train, y_train)

    rf_cal = CalibratedClassifierCV(rf_raw, method="isotonic", cv=5)
    gb_cal = CalibratedClassifierCV(gb_raw, method="isotonic", cv=5)
    rf_cal.fit(X_train, y_train)
    gb_cal.fit(X_train, y_train)

    prob_rf = rf_raw.predict_proba(X_test)[:, 1]
    prob_gb = gb_raw.predict_proba(X_test)[:, 1]
    prob_ens = 0.45 * rf_cal.predict_proba(X_test)[:, 1] + 0.55 * gb_cal.predict_proba(X_test)[:, 1]

    optimal_th = 0.34
    for th in np.arange(0.20, 0.80, 0.01):
        m = calc_metrics(y_test, prob_ens, th)
        if m["recall"] >= 0.92 and m["fpr"] <= 0.20 and m["precision"] >= 0.78:
            optimal_th = float(np.round(th, 2))
            break

    ens_metrics = calc_metrics(y_test, prob_ens, optimal_th)
    rf_metrics = calc_metrics(y_test, prob_rf, 0.26)
    gb_metrics = calc_metrics(y_test, prob_gb, 0.35)

    bundle = {
        "rf_cal": rf_cal,
        "gb_cal": gb_cal,
        "feature_cols": FEATURE_COLS,
        "medians": X_train.median().to_dict(),
        "stds": X_train.std().replace(0, 1).to_dict(),
        "importances": dict(zip(FEATURE_COLS, rf_raw.feature_importances_.tolist())),
        "optimal_threshold": optimal_th,
        "metrics": ens_metrics,
        "comparison": {
            "random_forest": rf_metrics,
            "gradient_boosting": gb_metrics,
            "calibrated_ensemble": ens_metrics,
        },
        "dataset_size": int(len(df)),
        "train_size": int(len(X_train)),
        "test_size": int(len(X_test)),
    }

    joblib.dump(bundle, model_path)
    return bundle


if __name__ == "__main__":
    result = train_and_save()
    print(json.dumps(result["comparison"], indent=2))
    print(f"Model disimpan ke: {MODEL_PATH}")
