"""
Himalayan Geospatial & Patrol Path Prediction Engine:
- OpenStreetMap, OpenTopoMap, Esri World Imagery (Satellite), CartoDB DarkMatter
- Forward Operating Bases (FOBs), CCTV/Thermal Sensor Nodes, Threat Markers
- Terrain & weather-weighted A* patrol corridor optimization
"""

from __future__ import annotations

import heapq
import math
from typing import Any

import folium
import numpy as np
import pandas as pd

HIMALAYAN_SECTORS: dict[str, dict[str, Any]] = {
    "Ladakh - Pangong Tso": {
        "center": [33.7600, 78.6600],
        "zoom": 10,
        "base_elev_m": 4350,
        "fobs": [
            {"id": "FOB-L1", "name": "Dhan Singh Thapa Post", "lat": 33.792, "lon": 78.610, "elev": 4320},
            {"id": "FOB-L2", "name": "Finger-4 Ridge Observation", "lat": 33.758, "lon": 78.735, "elev": 4680},
            {"id": "FOB-L3", "name": "Rezang La Command", "lat": 33.662, "lon": 78.842, "elev": 4890},
        ],
        "sensors": [
            {"id": "CAM-L01", "type": "Thermal FLIR", "lat": 33.776, "lon": 78.685, "status": "ONLINE"},
            {"id": "CAM-L02", "type": "Night Vision IR", "lat": 33.742, "lon": 78.780, "status": "ALERT"},
            {"id": "RAD-L03", "type": "Battlefield Radar", "lat": 33.710, "lon": 78.720, "status": "ONLINE"},
        ],
    },
    "Siachen - Nubra": {
        "center": [35.3500, 77.1200],
        "zoom": 10,
        "base_elev_m": 5400,
        "fobs": [
            {"id": "FOB-S1", "name": "Siachen Base Camp", "lat": 35.175, "lon": 77.215, "elev": 3660},
            {"id": "FOB-S2", "name": "Kumar Post", "lat": 35.390, "lon": 77.080, "elev": 4880},
            {"id": "FOB-S3", "name": "Bana Top Ridge", "lat": 35.485, "lon": 76.970, "elev": 6120},
        ],
        "sensors": [
            {"id": "CAM-S01", "type": "Thermal FLIR", "lat": 35.310, "lon": 77.130, "status": "ONLINE"},
            {"id": "CAM-S02", "type": "EO/IR Mast", "lat": 35.445, "lon": 77.020, "status": "ALERT"},
        ],
    },
    "Galwan - DBO": {
        "center": [34.7800, 78.1800],
        "zoom": 10,
        "base_elev_m": 4950,
        "fobs": [
            {"id": "FOB-G1", "name": "DBO Airfield Command", "lat": 35.395, "lon": 77.925, "elev": 5065},
            {"id": "FOB-G2", "name": "PP-14 Confluence", "lat": 34.760, "lon": 78.190, "elev": 4420},
            {"id": "FOB-G3", "name": "Depsang Bulge Outpost", "lat": 35.120, "lon": 78.080, "elev": 4980},
        ],
        "sensors": [
            {"id": "CAM-G01", "type": "Thermal FLIR", "lat": 34.775, "lon": 78.210, "status": "ALERT"},
            {"id": "CAM-G02", "type": "Night Vision IR", "lat": 35.090, "lon": 78.110, "status": "ONLINE"},
        ],
    },
    "Sikkim - Nathu La": {
        "center": [27.3860, 88.8310],
        "zoom": 11,
        "base_elev_m": 4310,
        "fobs": [
            {"id": "FOB-K1", "name": "Nathu La Border Post", "lat": 27.386, "lon": 88.831, "elev": 4310},
            {"id": "FOB-K2", "name": "Sherathang Staging", "lat": 27.362, "lon": 88.782, "elev": 4050},
            {"id": "FOB-K3", "name": "Jelep La Watch", "lat": 27.369, "lon": 88.875, "elev": 4267},
        ],
        "sensors": [
            {"id": "CAM-K01", "type": "Optical PTZ", "lat": 27.384, "lon": 88.828, "status": "ONLINE"},
            {"id": "CAM-K02", "type": "Thermal FLIR", "lat": 27.374, "lon": 88.855, "status": "ONLINE"},
        ],
    },
    "Arunachal - Tawang": {
        "center": [27.6650, 91.8950],
        "zoom": 11,
        "base_elev_m": 3650,
        "fobs": [
            {"id": "FOB-A1", "name": "Bum La Pass Post", "lat": 27.721, "lon": 91.872, "elev": 4633},
            {"id": "FOB-A2", "name": "Tawang Garrison", "lat": 27.586, "lon": 91.859, "elev": 3048},
            {"id": "FOB-A3", "name": "Yangtse Ridge", "lat": 27.738, "lon": 91.965, "elev": 4510},
        ],
        "sensors": [
            {"id": "CAM-A01", "type": "Night Vision IR", "lat": 27.715, "lon": 91.885, "status": "ONLINE"},
            {"id": "CAM-A02", "type": "Thermal FLIR", "lat": 27.730, "lon": 91.940, "status": "ALERT"},
        ],
    },
    "Uttarakhand - Mana Pass": {
        "center": [30.9450, 79.4200],
        "zoom": 11,
        "base_elev_m": 4700,
        "fobs": [
            {"id": "FOB-U1", "name": "Mana Staging Post", "lat": 30.775, "lon": 79.495, "elev": 3200},
            {"id": "FOB-U2", "name": "Ghastoli Forward", "lat": 30.892, "lon": 79.452, "elev": 4280},
            {"id": "FOB-U3", "name": "Dungri La Ridge", "lat": 31.028, "lon": 79.398, "elev": 5610},
        ],
        "sensors": [
            {"id": "CAM-U01", "type": "Thermal FLIR", "lat": 30.955, "lon": 79.425, "status": "ONLINE"},
        ],
    },
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def synthetic_terrain_elevation(lat: float, lon: float, base_elev: float) -> float:
    """Deterministic Himalayan ridge/valley elevation surface around sector center."""
    ridge = 420.0 * math.sin(lat * 45.0) * math.cos(lon * 42.0)
    spur = 210.0 * math.sin((lat + lon) * 78.0)
    return max(2600.0, base_elev + ridge + spur)


def predict_patrol_corridor(
    sector: str,
    origin_fob: dict[str, Any],
    dest_fob: dict[str, Any],
    wind_kmh: float,
    snowfall_cm: float,
    temp_c: float,
    avalanche_index: float,
    grid_size: int = 18,
) -> dict[str, Any]:
    """
    Compute terrain- and weather-weighted A* patrol path between two FOBs.
    Returns waypoints, elevation profile, distance, and estimated duration.
    """
    base_elev = HIMALAYAN_SECTORS[sector]["base_elev_m"]
    lat_min = min(origin_fob["lat"], dest_fob["lat"]) - 0.04
    lat_max = max(origin_fob["lat"], dest_fob["lat"]) + 0.04
    lon_min = min(origin_fob["lon"], dest_fob["lon"]) - 0.04
    lon_max = max(origin_fob["lon"], dest_fob["lon"]) + 0.04

    lats = np.linspace(lat_min, lat_max, grid_size)
    lons = np.linspace(lon_min, lon_max, grid_size)

    def nearest_idx(lat: float, lon: float) -> tuple[int, int]:
        i = int(np.argmin(np.abs(lats - lat)))
        j = int(np.argmin(np.abs(lons - lon)))
        return i, j

    start = nearest_idx(origin_fob["lat"], origin_fob["lon"])
    goal = nearest_idx(dest_fob["lat"], dest_fob["lon"])

    elev_grid = np.zeros((grid_size, grid_size))
    for i in range(grid_size):
        for j in range(grid_size):
            elev_grid[i, j] = synthetic_terrain_elevation(lats[i], lons[j], base_elev)

    weather_penalty = 1.0 + 0.012 * wind_kmh + 0.025 * snowfall_cm + 0.015 * max(0.0, -temp_c) + 1.8 * avalanche_index

    def step_cost(u: tuple[int, int], v: tuple[int, int]) -> float:
        d_km = haversine_km(lats[u[0]], lons[u[1]], lats[v[0]], lons[v[1]])
        dh = abs(elev_grid[v[0], v[1]] - elev_grid[u[0], u[1]])
        slope_penalty = 1.0 + (dh / max(1.0, d_km * 1000.0)) * 4.5
        ridge_exposure = 1.25 if elev_grid[v[0], v[1]] > base_elev + 350 else 1.0
        return d_km * slope_penalty * ridge_exposure * weather_penalty

    pq: list[tuple[float, tuple[int, int]]] = [(0.0, start)]
    came_from: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
    g_score: dict[tuple[int, int], float] = {start: 0.0}

    neighbors = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
    while pq:
        _, current = heapq.heappop(pq)
        if current == goal:
            break
        for di, dj in neighbors:
            ni, nj = current[0] + di, current[1] + dj
            if 0 <= ni < grid_size and 0 <= nj < grid_size:
                nxt = (ni, nj)
                tentative = g_score[current] + step_cost(current, nxt)
                if tentative < g_score.get(nxt, float("inf")):
                    came_from[nxt] = current
                    g_score[nxt] = tentative
                    h = haversine_km(lats[ni], lons[nj], lats[goal[0]], lons[goal[1]])
                    heapq.heappush(pq, (tentative + h, nxt))

    path_cells: list[tuple[int, int]] = []
    cur: tuple[int, int] | None = goal
    while cur is not None:
        path_cells.append(cur)
        cur = came_from.get(cur)
    path_cells.reverse()

    waypoints: list[dict[str, float]] = []
    total_km = 0.0
    elevations: list[float] = []
    for idx, (ci, cj) in enumerate(path_cells):
        lat_v = float(lats[ci])
        lon_v = float(lons[cj])
        elev_v = float(elev_grid[ci, cj])
        if idx == 0:
            lat_v, lon_v, elev_v = origin_fob["lat"], origin_fob["lon"], float(origin_fob["elev"])
        elif idx == len(path_cells) - 1:
            lat_v, lon_v, elev_v = dest_fob["lat"], dest_fob["lon"], float(dest_fob["elev"])
        if idx > 0:
            total_km += haversine_km(waypoints[-1]["lat"], waypoints[-1]["lon"], lat_v, lon_v)
        waypoints.append({"lat": lat_v, "lon": lon_v, "elev_m": round(elev_v, 1), "cum_km": round(total_km, 2)})
        elevations.append(elev_v)

    avg_speed_kmh = max(1.4, 4.2 - 0.025 * snowfall_cm - 0.015 * wind_kmh - 0.0003 * max(0.0, np.mean(elevations) - 3500))
    eta_hours = total_km / avg_speed_kmh
    elev_gain = sum(max(0.0, elevations[k] - elevations[k - 1]) for k in range(1, len(elevations)))

    return {
        "waypoints": waypoints,
        "total_km": round(total_km, 2),
        "eta_hours": round(eta_hours, 2),
        "max_elev_m": int(max(elevations)),
        "avg_elev_m": int(np.mean(elevations)),
        "elev_gain_m": int(elev_gain),
    }


def build_himalayan_map(
    sector: str,
    basemap: str = "OpenStreetMap",
    patrol_waypoints: list[dict[str, float]] | None = None,
    show_radar: bool = True,
) -> folium.Map:
    """Create interactive multi-layer Folium map for the selected Himalayan sector."""
    info = HIMALAYAN_SECTORS[sector]
    m = folium.Map(location=info["center"], zoom_start=info["zoom"], tiles=None, control_scale=True)

    # Register open-source & satellite layers
    tile_configs = [
        ("OpenStreetMap", "https://tile.openstreetmap.org/{z}/{x}/{y}.png", "OpenStreetMap"),
        ("OpenTopoMap (Himalayan Contours)", "https://tile.opentopomap.org/{z}/{x}/{y}.png", "OpenTopoMap"),
        (
            "Satellite (Esri World Imagery)",
            "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
            "Esri World Imagery",
        ),
        (
            "Tactical Night (CartoDB Dark)",
            "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png",
            "CartoDB DarkMatter",
        ),
    ]

    # Put selected basemap last so it is active by default
    ordered = [t for t in tile_configs if t[0] != basemap] + [t for t in tile_configs if t[0] == basemap]
    for name, url, attr in ordered:
        folium.TileLayer(tiles=url, attr=attr, name=name, overlay=False, control=True).add_to(m)

    # Forward Operating Bases
    fob_group = folium.FeatureGroup(name="Forward Operating Bases (FOB)")
    for fob in info["fobs"]:
        folium.Marker(
            location=[fob["lat"], fob["lon"]],
            tooltip=f"{fob['id']}: {fob['name']} ({fob['elev']} m)",
            popup=f"<b>{fob['id']}</b><br>{fob['name']}<br>Elevation: {fob['elev']} m",
            icon=folium.Icon(color="cadetblue", icon="flag", prefix="fa"),
        ).add_to(fob_group)
    fob_group.add_to(m)

    # Surveillance Sensors & Radar Coverage
    sensor_group = folium.FeatureGroup(name="CCTV / Thermal / Radar Nodes")
    for s in info["sensors"]:
        color = "red" if s["status"] == "ALERT" else "green"
        folium.Marker(
            location=[s["lat"], s["lon"]],
            tooltip=f"{s['id']} [{s['type']}] - {s['status']}",
            popup=f"<b>{s['id']}</b><br>Type: {s['type']}<br>Status: {s['status']}",
            icon=folium.Icon(color=color, icon="video-camera", prefix="fa"),
        ).add_to(sensor_group)
        if show_radar:
            folium.Circle(
                location=[s["lat"], s["lon"]],
                radius=3200,
                color="#EF4444" if s["status"] == "ALERT" else "#38BDF8",
                weight=1.2,
                fill=True,
                fill_opacity=0.08,
            ).add_to(sensor_group)
    sensor_group.add_to(m)

    # Predicted Patrol Corridor
    if patrol_waypoints and len(patrol_waypoints) >= 2:
        coords = [[w["lat"], w["lon"]] for w in patrol_waypoints]
        patrol_group = folium.FeatureGroup(name="Predicted Patrol Corridor")
        folium.PolyLine(
            locations=coords,
            color="#D4AF37",
            weight=4.5,
            opacity=0.92,
            dash_array="8, 6",
            tooltip="Optimal Weather & Terrain Patrol Corridor",
        ).add_to(patrol_group)
        patrol_group.add_to(m)

    folium.LayerControl(collapsed=False).add_to(m)
    return m
