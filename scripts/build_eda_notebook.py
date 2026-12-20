#!/usr/bin/env python3
"""
Create EDA.ipynb using real downloaded datasets:
- data/himalayan_expeditions.csv + data/himalayan_peaks.csv (TidyTuesday / Himalayan Database)
- data/ai4i2020_maintenance.csv (UCI AI4I 2020 Predictive Maintenance Dataset)
"""

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def code_cell(source: str) -> dict:
    lines = [line + "\n" for line in source.strip().split("\n")]
    if lines:
        lines[-1] = lines[-1].rstrip("\n")
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": lines,
    }


cells = [
    code_cell(
        """
import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
os.environ["OMP_NUM_THREADS"] = "1"

import pickle
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import sklearn
from sklearn import set_config
from sklearn.model_selection import train_test_split
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler, OneHotEncoder, LabelEncoder
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
    classification_report,
)
from xgboost import XGBClassifier
"""
    ),
    code_cell(
        """
expeditions_df = pd.read_csv("data/himalayan_expeditions.csv")
peaks_df = pd.read_csv("data/himalayan_peaks.csv")
patrol_df = expeditions_df.merge(
    peaks_df[["peak_id", "height_metres", "climbing_status"]],
    on="peak_id",
    how="left",
)
patrol_df
"""
    ),
    code_cell(
        """
weapons_df = pd.read_csv("data/ai4i2020_maintenance.csv")
weapons_df
"""
    ),
    code_cell("patrol_df.head()"),
    code_cell("patrol_df.tail()"),
    code_cell("patrol_df.info()"),
    code_cell("patrol_df.isnull().sum()"),
    code_cell("patrol_df = patrol_df.drop_duplicates()\npatrol_df.shape"),
    code_cell("patrol_df.describe()"),
    code_cell("weapons_df.head()"),
    code_cell("weapons_df.info()"),
    code_cell("weapons_df.isnull().sum()"),
    code_cell("weapons_df = weapons_df.drop_duplicates()\nweapons_df.shape"),
    code_cell("weapons_df.describe()"),
    code_cell(
        """
def map_feasibility(reason: object) -> str:
    s = str(reason)
    if "Success" in s:
        return "Optimal"
    if any(k in s for k in ["Bad weather", "Bad conditions", "Illness", "Accident", "too difficult"]):
        return "High Risk"
    return "Caution"

patrol_df["patrol_feasibility"] = patrol_df["termination_reason"].apply(map_feasibility)
patrol_df["oxygen_used"] = patrol_df["oxygen_used"].astype(str)
patrol_df["season"] = patrol_df["season"].astype("object")
"""
    ),
    code_cell(
        """
def map_service_status(row: pd.Series) -> str:
    if row["Machine failure"] == 1:
        return "Critical Maintenance"
    if row["Tool wear [min]"] >= 180:
        return "Service Due"
    return "Operational"

weapons_df["service_status"] = weapons_df.apply(map_service_status, axis=1)
weapons_df["Type"] = weapons_df["Type"].astype("object")
"""
    ),
    code_cell(
        """
plt.figure(figsize=(8, 5))
sns.countplot(data=patrol_df, x="patrol_feasibility", order=["Optimal", "Caution", "High Risk"])
plt.title("Himalayan Expeditions / Patrol Feasibility Distribution")
plt.tight_layout()
plt.show()
"""
    ),
    code_cell(
        """
plt.figure(figsize=(8, 5))
sns.boxplot(data=patrol_df, x="patrol_feasibility", y="highpoint_metres", order=["Optimal", "Caution", "High Risk"])
plt.title("Highpoint Elevation (m) vs Feasibility")
plt.tight_layout()
plt.show()
"""
    ),
    code_cell(
        """
plt.figure(figsize=(8, 5))
sns.countplot(data=weapons_df, x="service_status", order=["Operational", "Service Due", "Critical Maintenance"])
plt.title("AI4I Equipment Service Status Distribution")
plt.tight_layout()
plt.show()
"""
    ),
    code_cell(
        """
plt.figure(figsize=(8, 5))
sns.boxplot(data=weapons_df, x="service_status", y="Tool wear [min]", order=["Operational", "Service Due", "Critical Maintenance"])
plt.title("Component Wear (min) vs Service Status")
plt.tight_layout()
plt.show()
"""
    ),
    code_cell(
        """
patrol_num_cols = ["year", "highpoint_metres", "height_metres", "members", "hired_staff"]
patrol_cat_cols = ["season", "oxygen_used"]

for col in patrol_num_cols:
    patrol_df[col] = pd.to_numeric(patrol_df[col], errors="coerce")
for col in patrol_cat_cols:
    patrol_df[col] = patrol_df[col].astype("object")
"""
    ),
    code_cell(
        """
weapons_num_cols = [
    "Air temperature [K]",
    "Process temperature [K]",
    "Rotational speed [rpm]",
    "Torque [Nm]",
    "Tool wear [min]",
]
weapons_cat_cols = ["Type"]

for col in weapons_num_cols:
    weapons_df[col] = pd.to_numeric(weapons_df[col], errors="coerce")
for col in weapons_cat_cols:
    weapons_df[col] = weapons_df[col].astype("object")
"""
    ),
    code_cell(
        """
X_patrol = patrol_df[patrol_num_cols + patrol_cat_cols]
le_patrol = LabelEncoder()
y_patrol = le_patrol.fit_transform(patrol_df["patrol_feasibility"])

Xp_train, Xp_test, yp_train, yp_test = train_test_split(
    X_patrol, y_patrol, test_size=0.3, random_state=42, stratify=y_patrol
)
"""
    ),
    code_cell(
        """
set_config(display="diagram")
patrol_preprocessor = ColumnTransformer(
    transformers=[
        ("num", Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler())]), patrol_num_cols),
        ("cat", Pipeline([("imputer", SimpleImputer(strategy="most_frequent")), ("ohe", OneHotEncoder(handle_unknown="ignore"))]), patrol_cat_cols),
    ]
)
patrol_preprocessor
"""
    ),
    code_cell(
        """
patrol_candidates = {
    "LogisticRegression": LogisticRegression(max_iter=1000, random_state=42),
    "RandomForestClassifier": RandomForestClassifier(n_estimators=180, random_state=42),
    "XGBClassifier": XGBClassifier(n_estimators=180, max_depth=5, learning_rate=0.08, eval_metric="mlogloss", random_state=42),
}

patrol_results = {}
best_patrol_name, best_patrol_f1, best_patrol_pipe = None, -1.0, None

for name, clf in patrol_candidates.items():
    pipe = Pipeline([("preprocessor", patrol_preprocessor), ("classifier", clf)])
    pipe.fit(Xp_train, yp_train)
    preds = pipe.predict(Xp_test)
    metrics = {
        "accuracy": float(accuracy_score(yp_test, preds)),
        "precision": float(precision_score(yp_test, preds, average="weighted")),
        "recall": float(recall_score(yp_test, preds, average="weighted")),
        "f1": float(f1_score(yp_test, preds, average="weighted")),
    }
    patrol_results[name] = metrics
    print(name, metrics)
    if metrics["f1"] > best_patrol_f1:
        best_patrol_f1 = metrics["f1"]
        best_patrol_name = name
        best_patrol_pipe = pipe
"""
    ),
    code_cell(
        """
yp_pred = best_patrol_pipe.predict(Xp_test)
print("Best Patrol Model:", best_patrol_name)
print(classification_report(yp_test, yp_pred, target_names=le_patrol.classes_))
"""
    ),
    code_cell(
        """
plt.figure(figsize=(6, 4))
cm_patrol = confusion_matrix(yp_test, yp_pred)
sns.heatmap(cm_patrol, annot=True, fmt="d", cmap="Blues", xticklabels=le_patrol.classes_, yticklabels=le_patrol.classes_)
plt.title(f"Himalayan Patrol Feasibility Confusion Matrix ({best_patrol_name})")
plt.tight_layout()
plt.show()
"""
    ),
    code_cell(
        """
X_weapons = weapons_df[weapons_num_cols + weapons_cat_cols]
le_weapons = LabelEncoder()
y_weapons = le_weapons.fit_transform(weapons_df["service_status"])

Xw_train, Xw_test, yw_train, yw_test = train_test_split(
    X_weapons, y_weapons, test_size=0.3, random_state=42, stratify=y_weapons
)
"""
    ),
    code_cell(
        """
weapons_preprocessor = ColumnTransformer(
    transformers=[
        ("num", Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler())]), weapons_num_cols),
        ("cat", Pipeline([("imputer", SimpleImputer(strategy="most_frequent")), ("ohe", OneHotEncoder(handle_unknown="ignore"))]), weapons_cat_cols),
    ]
)
weapons_preprocessor
"""
    ),
    code_cell(
        """
weapons_candidates = {
    "LogisticRegression": LogisticRegression(max_iter=1000, random_state=42),
    "RandomForestClassifier": RandomForestClassifier(n_estimators=180, random_state=42),
    "XGBClassifier": XGBClassifier(n_estimators=180, max_depth=5, learning_rate=0.08, eval_metric="mlogloss", random_state=42),
}

weapons_results = {}
best_weapons_name, best_weapons_f1, best_weapons_pipe = None, -1.0, None

for name, clf in weapons_candidates.items():
    pipe = Pipeline([("preprocessor", weapons_preprocessor), ("classifier", clf)])
    pipe.fit(Xw_train, yw_train)
    preds = pipe.predict(Xw_test)
    metrics = {
        "accuracy": float(accuracy_score(yw_test, preds)),
        "precision": float(precision_score(yw_test, preds, average="weighted")),
        "recall": float(recall_score(yw_test, preds, average="weighted")),
        "f1": float(f1_score(yw_test, preds, average="weighted")),
    }
    weapons_results[name] = metrics
    print(name, metrics)
    if metrics["f1"] > best_weapons_f1:
        best_weapons_f1 = metrics["f1"]
        best_weapons_name = name
        best_weapons_pipe = pipe
"""
    ),
    code_cell(
        """
yw_pred = best_weapons_pipe.predict(Xw_test)
print("Best Weapons/Equipment Model:", best_weapons_name)
print(classification_report(yw_test, yw_pred, target_names=le_weapons.classes_))
"""
    ),
    code_cell(
        """
plt.figure(figsize=(6, 4))
cm_weapons = confusion_matrix(yw_test, yw_pred)
sns.heatmap(cm_weapons, annot=True, fmt="d", cmap="Oranges", xticklabels=le_weapons.classes_, yticklabels=le_weapons.classes_)
plt.title(f"Equipment Service Confusion Matrix ({best_weapons_name})")
plt.tight_layout()
plt.show()
"""
    ),
    code_cell(
        """
patrol_clean = patrol_df[patrol_num_cols + patrol_cat_cols + ["peak_name", "termination_reason", "patrol_feasibility"]].copy()
for col in patrol_num_cols:
    patrol_clean[col] = patrol_clean[col].fillna(patrol_clean[col].median())
patrol_clean.to_csv("cleaned_patrol_routes.csv", index=False)

weapons_clean = weapons_df[["UDI", "Product ID"] + weapons_num_cols + weapons_cat_cols + ["Machine failure", "service_status"]].copy()
for col in weapons_num_cols:
    weapons_clean[col] = weapons_clean[col].fillna(weapons_clean[col].median())
weapons_clean.to_csv("cleaned_weapons_inventory.csv", index=False)
"""
    ),
    code_cell(
        """
bundle = {
    "sklearn_version": sklearn.__version__,
    "patrol_model": best_patrol_pipe,
    "patrol_model_name": best_patrol_name,
    "patrol_classes": list(le_patrol.classes_),
    "patrol_features": patrol_num_cols + patrol_cat_cols,
    "patrol_metrics": patrol_results,
    "weapons_model": best_weapons_pipe,
    "weapons_model_name": best_weapons_name,
    "weapons_classes": list(le_weapons.classes_),
    "weapons_features": weapons_num_cols + weapons_cat_cols,
    "weapons_metrics": weapons_results,
}

with open("yodavi_models.pkl", "wb") as f:
    pickle.dump(bundle, f)

print("Saved yodavi_models.pkl, cleaned_patrol_routes.csv, cleaned_weapons_inventory.csv")
"""
    ),
]

notebook = {
    "cells": cells,
    "metadata": {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.10"},
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}

out_path = BASE_DIR / "EDA.ipynb"
out_path.write_text(json.dumps(notebook, indent=2), encoding="utf-8")
print(f"Wrote {out_path}")
