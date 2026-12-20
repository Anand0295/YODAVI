# YODAVI: Himalayan Command, Surveillance & Tactical Intelligence

## About Dataset

YODAVI (originally developed as a Smart India Hackathon 2024 Finalist solution for the Indo-Tibetan Border Police) has been expanded into a high-altitude Himalayan Command and Control (C2) intelligence platform. It combines multi-spectrum computer vision (daylight optical, night vision IR, and thermal FLIR) with geospatial reconnaissance, weather- and terrain-aware patrol corridor prediction, and predictive armory maintenance.

All machine learning models in this repository are trained directly on publicly available real-world datasets downloaded from the web:
- **Himalayan Expeditions & Peaks Database** (`himalayan_expeditions.csv` — 10,364 expeditions, `himalayan_peaks.csv` — 468 peaks, sourced from the TidyTuesday / Elizabeth Hawley Himalayan Database archive)
- **High Mountain Asia Avalanches Database** (`hiaval_avalanches.csv`, sourced from `fidelsteiner/HiAVAL`)
- **UCI AI4I 2020 Predictive Maintenance Dataset** (`ai4i2020_maintenance.csv` — 10,000 equipment telemetry records, sourced from the UCI Machine Learning Repository)

## Dataset Features

- **year & season:** Expedition/patrol year and Himalayan season (`Spring`, `Autumn`, `Winter`, `Summer`)
- **highpoint_metres & height_metres:** Maximum reached elevation and peak summit elevation in meters
- **members & hired_staff:** Squad size and high-altitude support personnel count
- **oxygen_used:** Whether supplemental oxygen was deployed (`True` / `False`)
- **patrol_feasibility:** Derived target from real termination outcomes (`Optimal`, `Caution`, `High Risk`)
- **Type:** Equipment duty tier (`L`, `M`, `H`)
- **Air temperature [K] & Process temperature [K]:** Ambient and operating core temperatures in Kelvin
- **Rotational speed [rpm] & Torque [Nm]:** Mechanical cycling speed and torque load
- **Tool wear [min]:** Cumulative component wear in minutes
- **service_status:** Derived maintenance target (`Operational`, `Service Due`, `Critical Maintenance`)

## Potential Applications

- Multi-spectrum CCTV surveillance with YOLOv11 object detection and biometric watchlist matching
- Open-source Himalayan geospatial situational awareness using OpenStreetMap, OpenTopoMap contours, and Esri World Imagery satellite layers
- Terrain- and weather-weighted A* patrol corridor routing paired with ML feasibility scoring trained on real Himalayan expedition outcomes
- Predictive armory and equipment maintenance forecasting trained on UCI AI4I telemetry
- Real-time tactical alert dispatch, acknowledgment, and SQLite audit logging

## Learning Objectives

- Build reproducible `ColumnTransformer` + `Pipeline` workflows comparing `LogisticRegression`, `RandomForestClassifier`, and `XGBClassifier` on real-world tabular datasets
- Combine geospatial pathfinding (A* over elevation and weather cost grids) with tabular ML risk classification
- Design a high-contrast tactical dark-mode Streamlit C2 interface with automatic `sklearn_version` pickle fallback retraining
- Integrate computer vision inference with graceful fallback handling for cloud deployments

## Dataset Characteristics

- **Himalayan Expeditions Dataset:** 10,364 records merged with 468 peak records
- **High Mountain Asia Avalanches Dataset:** Historical Himalayan avalanche impact records (`HiAVALDB.csv`)
- **UCI AI4I 2020 Maintenance Dataset:** 10,000 telemetry records across 14 features
- **Format:** CSV (`data/`, `cleaned_patrol_routes.csv`, `cleaned_weapons_inventory.csv`) and `yodavi_models.pkl`
- **Domain:** High-Altitude Border Surveillance, Tactical Routing, and Predictive Maintenance

Together, these components provide an end-to-end, cloud-ready defense intelligence dashboard grounded in real downloadable datasets.

## Live App

- Streamlit Community Cloud: [https://share.streamlit.io/deploy?repository=Anand0295/YODAVI&branch=main&mainModule=app.py](https://share.streamlit.io/deploy?repository=Anand0295/YODAVI&branch=main&mainModule=app.py)
