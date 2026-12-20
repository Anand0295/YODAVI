# YODAVI: Himalayan Command, Surveillance & Tactical Intelligence

## About Dataset

YODAVI (originally developed as a Smart India Hackathon 2024 Finalist solution for the Indo-Tibetan Border Police) has been expanded into a high-altitude Himalayan Command and Control (C2) intelligence platform. It combines multi-spectrum computer vision (daylight optical, night vision IR, and thermal FLIR) with geospatial reconnaissance, weather- and terrain-aware patrol corridor prediction, and predictive armory maintenance.

To support reproducible machine learning training and operational simulation in classified high-altitude environments, the repository includes two structured operational datasets: `patrol_routes_himalaya.csv` (1,500 Himalayan patrol corridor records across six northern and eastern command sectors) and `weapons_inventory_himalaya.csv` (1,200 high-altitude weapons, optics, UAV, and communications asset records). Both datasets are cleaned, imputed, and used to train scikit-learn and XGBoost pipelines exported in `yodavi_models.pkl`.

## Dataset Features

- **sector:** Himalayan operational sector (`Ladakh - Pangong Tso`, `Siachen - Nubra`, `Galwan - DBO`, `Sikkim - Nathu La`, `Arunachal - Tawang`, `Uttarakhand - Mana Pass`)
- **terrain_type:** Dominant route morphology (`Glacier`, `Alpine Ridge`, `Scree Slope`, `Mountain Pass`, `River Valley`)
- **elevation_m / altitude_m:** Operating elevation in meters above sea level (2,800 m to 6,400 m)
- **slope_deg:** Mean route gradient in degrees
- **temp_c / ambient_temp_c:** Ambient Himalayan temperature in degrees Celsius
- **wind_kmh:** Ridge wind speed in kilometers per hour
- **snowfall_cm:** 24-hour snowfall accumulation in centimeters
- **visibility_km:** Optical visibility range in kilometers
- **avalanche_index:** Composite avalanche hazard score (0.05 to 1.0)
- **distance_km:** Patrol corridor distance in kilometers
- **patrol_feasibility:** Target route classification (`Optimal`, `Caution`, `High Risk`)
- **weapon_system & category:** Tactical asset identifier and class (`Small Arms`, `Heavy Weapons`, `Anti-Armor`, `Optics & Thermal`, `Tactical UAV`, `Communications`)
- **rounds_fired & days_since_service:** Usage volume and days elapsed since last overhaul
- **barrel_wear_pct & cold_battery_health_pct:** Component wear and sub-zero battery retention metrics
- **moisture_exposure_hrs:** Cumulative snow/moisture exposure hours
- **service_status:** Target maintenance classification (`Operational`, `Service Due`, `Critical Maintenance`)

## Potential Applications

- Multi-spectrum CCTV surveillance with YOLOv11 object detection and biometric watchlist matching
- Open-source Himalayan geospatial situational awareness using OpenStreetMap, OpenTopoMap contours, and Esri World Imagery satellite layers
- Terrain- and weather-weighted A* patrol corridor routing paired with ML feasibility scoring
- Predictive armory maintenance and cold-weather readiness forecasting across Forward Operating Bases
- Real-time tactical alert dispatch, acknowledgment, and SQLite audit logging

## Learning Objectives

- Build modular, resilient `ColumnTransformer` + `Pipeline` workflows comparing `LogisticRegression`, `RandomForestClassifier`, and `XGBClassifier`
- Combine geospatial pathfinding (A* over synthetic elevation and weather cost grids) with tabular ML risk classification
- Design a high-contrast tactical dark-mode Streamlit C2 interface with automatic `sklearn_version` pickle fallback retraining
- Integrate computer vision inference with graceful fallback handling for cloud deployments

## Dataset Characteristics

- **Patrol Routes Dataset:** 1,500 records, 11 features (8 numeric, 2 categorical, 1 target)
- **Weapons Inventory Dataset:** 1,200 records, 12 features (7 numeric, 3 categorical, 1 asset ID, 1 target)
- **Format:** CSV (`data/`, `cleaned_patrol_routes.csv`, `cleaned_weapons_inventory.csv`) and `yodavi_models.pkl`
- **Domain:** High-Altitude Border Surveillance, Tactical Routing, and Defense Logistics

Together, these components provide an end-to-end, cloud-ready defense intelligence dashboard tailored for Himalayan operations.

## Live App

- Streamlit Community Cloud: [https://share.streamlit.io/deploy?repository=Anand0295/YODAVI&branch=main&mainModule=app.py](https://share.streamlit.io/deploy?repository=Anand0295/YODAVI&branch=main&mainModule=app.py)
