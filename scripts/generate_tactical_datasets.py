#!/usr/bin/env python3
"""
Generate synthetic operational datasets for YODAVI Himalayan C2:
1. data/patrol_routes_himalaya.csv
2. data/weapons_inventory_himalaya.csv
"""

from pathlib import Path
import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


def generate_patrol_dataset(n_samples: int = 1500, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    sectors = [
        "Ladakh - Pangong Tso",
        "Siachen - Nubra",
        "Galwan - DBO",
        "Sikkim - Nathu La",
        "Arunachal - Tawang",
        "Uttarakhand - Mana Pass",
    ]
    terrains = ["Glacier", "Alpine Ridge", "Scree Slope", "Mountain Pass", "River Valley"]

    sector = rng.choice(sectors, size=n_samples)
    terrain_type = rng.choice(terrains, size=n_samples, p=[0.20, 0.25, 0.20, 0.20, 0.15])

    base_elev = {
        "Ladakh - Pangong Tso": 4350,
        "Siachen - Nubra": 5400,
        "Galwan - DBO": 4950,
        "Sikkim - Nathu La": 4310,
        "Arunachal - Tawang": 3650,
        "Uttarakhand - Mana Pass": 4700,
    }
    elevation_m = np.array([base_elev[s] for s in sector]) + rng.normal(0, 420, n_samples)
    elevation_m = np.clip(elevation_m, 2800, 6400).round(0)

    slope_deg = np.clip(
        rng.normal(24, 11, n_samples)
        + np.where(terrain_type == "Alpine Ridge", 8, 0)
        + np.where(terrain_type == "River Valley", -10, 0),
        3,
        62,
    ).round(1)

    temp_c = np.clip(
        10 - (elevation_m - 2500) * 0.0065 + rng.normal(0, 6.5, n_samples),
        -38,
        18,
    ).round(1)

    wind_kmh = np.clip(rng.gamma(shape=2.8, scale=11.0, size=n_samples), 4, 105).round(1)
    snowfall_cm = np.clip(
        rng.exponential(scale=8.0, size=n_samples) + np.where(temp_c < -10, 6.0, 0.0),
        0,
        65,
    ).round(1)
    visibility_km = np.clip(
        14.0 - snowfall_cm * 0.22 - wind_kmh * 0.05 + rng.normal(0, 1.5, n_samples),
        0.2,
        20.0,
    ).round(2)
    avalanche_index = np.clip(
        0.012 * slope_deg + 0.015 * snowfall_cm + 0.004 * wind_kmh + rng.normal(0, 0.08, n_samples),
        0.05,
        1.0,
    ).round(3)
    distance_km = np.clip(rng.uniform(4.5, 34.0, n_samples), 4.5, 34.0).round(1)

    risk_score = (
        0.00045 * (elevation_m - 3000)
        + 0.024 * slope_deg
        + 0.018 * np.maximum(0, -temp_c)
        + 0.016 * wind_kmh
        + 0.028 * snowfall_cm
        + 0.09 * (10.0 - np.minimum(visibility_km, 10.0))
        + 1.6 * avalanche_index
        + rng.normal(0, 0.25, n_samples)
    )

    q1, q2 = np.quantile(risk_score, [0.38, 0.74])
    patrol_feasibility = np.where(
        risk_score <= q1,
        "Optimal",
        np.where(risk_score <= q2, "Caution", "High Risk"),
    )

    df = pd.DataFrame(
        {
            "sector": sector,
            "terrain_type": terrain_type,
            "elevation_m": elevation_m.astype(int),
            "slope_deg": slope_deg,
            "temp_c": temp_c,
            "wind_kmh": wind_kmh,
            "snowfall_cm": snowfall_cm,
            "visibility_km": visibility_km,
            "avalanche_index": avalanche_index,
            "distance_km": distance_km,
            "patrol_feasibility": patrol_feasibility,
        }
    )

    # Inject a small realistic missing-value rate for EDA cleaning demonstration
    for col in ["visibility_km", "wind_kmh", "snowfall_cm"]:
        mask = rng.random(n_samples) < 0.015
        df.loc[mask, col] = np.nan

    return df


def generate_weapons_dataset(n_samples: int = 1200, seed: int = 108) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    sectors = [
        "Ladakh - Pangong Tso",
        "Siachen - Nubra",
        "Galwan - DBO",
        "Sikkim - Nathu La",
        "Arunachal - Tawang",
        "Uttarakhand - Mana Pass",
    ]
    weapon_catalog = [
        ("SIG-716i 7.62mm", "Small Arms"),
        ("AK-203 7.62mm", "Small Arms"),
        ("Negev NG7 LMG", "Heavy Weapons"),
        ("M2 Browning .50 Cal", "Heavy Weapons"),
        ("ATGM Nag / Konkurs", "Anti-Armor"),
        ("Carl Gustaf M4", "Anti-Armor"),
        ("BEL Thermal Sight TI-4", "Optics & Thermal"),
        ("Netra-V4 Recon UAV", "Tactical UAV"),
        ("SDR Tactical Radio Mk-II", "Communications"),
    ]

    idx = rng.integers(0, len(weapon_catalog), size=n_samples)
    weapon_system = [weapon_catalog[i][0] for i in idx]
    category = [weapon_catalog[i][1] for i in idx]
    sector = rng.choice(sectors, size=n_samples)

    altitude_m = np.clip(rng.normal(4550, 750, n_samples), 2900, 6200).round(0).astype(int)
    ambient_temp_c = np.clip(8 - (altitude_m - 2500) * 0.006 + rng.normal(0, 5.5, n_samples), -36, 16).round(1)
    rounds_fired = np.clip(rng.exponential(scale=1650, size=n_samples), 0, 12000).round(0).astype(int)
    days_since_service = np.clip(rng.integers(2, 240, size=n_samples), 2, 240)
    barrel_wear_pct = np.clip(
        rounds_fired / 110.0 + days_since_service * 0.08 + rng.normal(0, 4.0, n_samples),
        1.0,
        98.0,
    ).round(1)
    cold_battery_health_pct = np.clip(
        96.0 - np.maximum(0, -ambient_temp_c) * 1.15 - days_since_service * 0.12 + rng.normal(0, 4.5, n_samples),
        18.0,
        100.0,
    ).round(1)
    moisture_exposure_hrs = np.clip(rng.gamma(2.2, 28.0, n_samples), 2, 320).round(1)

    wear_score = (
        0.032 * barrel_wear_pct
        + 0.008 * days_since_service
        + 0.024 * (100.0 - cold_battery_health_pct)
        + 0.005 * moisture_exposure_hrs
        + 0.00018 * rounds_fired
        + rng.normal(0, 0.22, n_samples)
    )
    q1, q2 = np.quantile(wear_score, [0.55, 0.82])
    service_status = np.where(
        wear_score <= q1,
        "Operational",
        np.where(wear_score <= q2, "Service Due", "Critical Maintenance"),
    )

    asset_ids = [f"IND-ARM-{1000 + i}" for i in range(n_samples)]
    df = pd.DataFrame(
        {
            "asset_id": asset_ids,
            "sector": sector,
            "weapon_system": weapon_system,
            "category": category,
            "altitude_m": altitude_m,
            "ambient_temp_c": ambient_temp_c,
            "rounds_fired": rounds_fired,
            "days_since_service": days_since_service,
            "barrel_wear_pct": barrel_wear_pct,
            "cold_battery_health_pct": cold_battery_health_pct,
            "moisture_exposure_hrs": moisture_exposure_hrs,
            "service_status": service_status,
        }
    )

    for col in ["barrel_wear_pct", "cold_battery_health_pct"]:
        mask = rng.random(n_samples) < 0.015
        df.loc[mask, col] = np.nan

    return df


if __name__ == "__main__":
    patrol_df = generate_patrol_dataset()
    weapons_df = generate_weapons_dataset()
    patrol_df.to_csv(DATA_DIR / "patrol_routes_himalaya.csv", index=False)
    weapons_df.to_csv(DATA_DIR / "weapons_inventory_himalaya.csv", index=False)
    print(f"Saved patrol_routes_himalaya.csv: {patrol_df.shape}")
    print(f"Saved weapons_inventory_himalaya.csv: {weapons_df.shape}")
