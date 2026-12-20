import os

os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
os.environ["OMP_NUM_THREADS"] = "1"

import pickle
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import pydeck as pdk
import sklearn
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder, OneHotEncoder, StandardScaler

from src.himalaya_gis import (
    HIMALAYAN_SECTORS,
    build_himalayan_map,
    predict_patrol_corridor,
)
from src.tactical_db import (
    acknowledge_alert,
    acknowledge_all_alerts,
    create_alert,
    get_alerts,
    get_recent_detections,
    get_service_logs,
    init_db,
    log_detection,
    log_service_record,
)
from src.vision_c2 import (
    apply_sensor_filter,
    list_sample_images,
    list_sample_videos,
    render_tactical_hud,
    run_facial_recognition,
    run_object_detection,
)

BASE_DIR = Path(__file__).resolve().parent
MODEL_BUNDLE_PATH = BASE_DIR / "yodavi_models.pkl"
PATROL_CSV = BASE_DIR / "cleaned_patrol_routes.csv"
WEAPONS_CSV = BASE_DIR / "cleaned_weapons_inventory.csv"

st.set_page_config(
    page_title="YODAVI | IND-TAC-C2 Himalayan Surveillance",
    layout="wide",
    initial_sidebar_state="expanded",
)

# JSTAC Space-Defense & Tactical C2 Styling (No emojis, high-contrast dark obsidian + gold/cyan)
st.markdown(
    """
    <style>
    .stApp {
        background-color: #06090D;
        color: #E5E7EB;
    }
    .classified-banner {
        background: linear-gradient(90deg, #0D131C 0%, #161F2C 50%, #0D131C 100%);
        border: 1px solid rgba(212, 175, 55, 0.45);
        border-left: 4px solid #D4AF37;
        padding: 10px 18px;
        margin-bottom: 14px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        font-family: 'Courier New', monospace;
        letter-spacing: 0.08em;
    }
    .classified-title {
        color: #D4AF37;
        font-weight: 700;
        font-size: 0.95rem;
    }
    .classified-meta {
        color: #38BDF8;
        font-size: 0.80rem;
    }
    .tactical-kpi {
        background-color: #0D131C;
        border: 1px solid #1E293B;
        border-top: 2px solid #D4AF37;
        padding: 12px 14px;
        border-radius: 4px;
    }
    .kpi-label {
        font-size: 0.72rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #94A3B8;
        font-family: 'Courier New', monospace;
    }
    .kpi-val {
        font-size: 1.45rem;
        font-weight: 700;
        color: #F8FAFC;
        margin-top: 4px;
    }
    .sev-critical { color: #EF4444; font-weight: 700; font-family: 'Courier New', monospace; }
    .sev-high { color: #F59E0B; font-weight: 700; font-family: 'Courier New', monospace; }
    .sev-elevated { color: #38BDF8; font-weight: 700; font-family: 'Courier New', monospace; }
    .sev-nominal { color: #10B981; font-weight: 700; font-family: 'Courier New', monospace; }
    div[data-testid="stVerticalBlockBorderWrapper"] {
        border-color: rgba(212, 175, 55, 0.25) !important;
        background-color: #0B1017;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _train_fallback_bundle() -> dict:
    patrol_df = pd.read_csv(PATROL_CSV)
    weapons_df = pd.read_csv(WEAPONS_CSV)

    p_num = [
        "elevation_m", "slope_deg", "temp_c", "wind_kmh",
        "snowfall_cm", "visibility_km", "avalanche_index", "distance_km",
    ]
    p_cat = ["sector", "terrain_type"]
    le_p = LabelEncoder()
    y_p = le_p.fit_transform(patrol_df["patrol_feasibility"])
    p_prep = ColumnTransformer(
        [
            ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]), p_num),
            ("cat", Pipeline([("imp", SimpleImputer(strategy="most_frequent")), ("ohe", OneHotEncoder(handle_unknown="ignore"))]), p_cat),
        ]
    )
    p_pipe = Pipeline([("preprocessor", p_prep), ("classifier", LogisticRegression(max_iter=1000, random_state=42))])
    p_pipe.fit(patrol_df[p_num + p_cat], y_p)

    w_num = [
        "altitude_m", "ambient_temp_c", "rounds_fired", "days_since_service",
        "barrel_wear_pct", "cold_battery_health_pct", "moisture_exposure_hrs",
    ]
    w_cat = ["sector", "weapon_system", "category"]
    le_w = LabelEncoder()
    y_w = le_w.fit_transform(weapons_df["service_status"])
    w_prep = ColumnTransformer(
        [
            ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]), w_num),
            ("cat", Pipeline([("imp", SimpleImputer(strategy="most_frequent")), ("ohe", OneHotEncoder(handle_unknown="ignore"))]), w_cat),
        ]
    )
    w_pipe = Pipeline([("preprocessor", w_prep), ("classifier", LogisticRegression(max_iter=1000, random_state=42))])
    w_pipe.fit(weapons_df[w_num + w_cat], y_w)

    return {
        "sklearn_version": sklearn.__version__,
        "patrol_model": p_pipe,
        "patrol_model_name": "LogisticRegression",
        "patrol_classes": list(le_p.classes_),
        "patrol_features": p_num + p_cat,
        "patrol_metrics": {},
        "weapons_model": w_pipe,
        "weapons_model_name": "LogisticRegression",
        "weapons_classes": list(le_w.classes_),
        "weapons_features": w_num + w_cat,
        "weapons_metrics": {},
    }


@st.cache_resource
def load_models_and_data():
    init_db()
    patrol_df = pd.read_csv(PATROL_CSV)
    weapons_df = pd.read_csv(WEAPONS_CSV)
    bundle = None
    try:
        with open(MODEL_BUNDLE_PATH, "rb") as f:
            loaded = pickle.load(f)
        if loaded.get("sklearn_version") == sklearn.__version__:
            bundle = loaded
    except Exception:
        bundle = None

    if bundle is None:
        bundle = _train_fallback_bundle()
    return bundle, patrol_df, weapons_df


bundle, patrol_df, weapons_df = load_models_and_data()

# Sidebar Command Controls
with st.sidebar:
    st.markdown("### IND-TAC-C2 // YODAVI")
    st.caption("RESTRICTED // HIMALAYAN SURVEILLANCE GRID")
    operator_id = st.text_input("Operator Callsign", value="CDR-NORTH-01")
    clearance_level = st.selectbox("Clearance Tier", ["TIER-1 COMMAND", "SECTOR RECON", "ARMORY LOGISTICS"])
    active_sector = st.selectbox("Active Himalayan Sector", list(HIMALAYAN_SECTORS.keys()))
    sensor_mode = st.selectbox("Default Optics Mode", ["Daylight Optical", "Night Vision IR", "Thermal FLIR"])
    use_yolo = st.checkbox("Enable YOLOv11 Live Weights", value=True)
    st.divider()
    unack_df = get_alerts(include_ack=False)
    st.metric("Unacknowledged Alerts", len(unack_df))
    if st.button("Acknowledge All Alerts", use_container_width=True):
        acknowledge_all_alerts()
        st.toast("All active tactical alerts acknowledged.")
        st.rerun()

# Top Classified Header Banner
st.markdown(
    f"""
    <div class="classified-banner">
        <div>
            <span class="classified-title">RESTRICTED // YODAVI HIMALAYAN COMMAND &amp; SURVEILLANCE</span><br>
            <span class="classified-meta">OPERATION HIMRAKSHAK | SECTOR: {active_sector.upper()} | OPERATOR: {operator_id} ({clearance_level})</span>
        </div>
        <div class="classified-meta">
            SYS TIME: {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')} | LINK: ENCRYPTED-C2
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Top Theatre KPIs
sector_weapons = weapons_df[weapons_df["sector"] == active_sector]
critical_assets = int((sector_weapons["service_status"] == "Critical Maintenance").sum())
sector_info = HIMALAYAN_SECTORS[active_sector]
alert_sensors = sum(1 for s in sector_info["sensors"] if s["status"] == "ALERT")

k1, k2, k3, k4, k5 = st.columns(5)
with k1:
    st.markdown(
        f'<div class="tactical-kpi"><div class="kpi-label">Base Elevation</div><div class="kpi-val">{sector_info["base_elev_m"]} m</div></div>',
        unsafe_allow_html=True,
    )
with k2:
    st.markdown(
        f'<div class="tactical-kpi"><div class="kpi-label">Active FOBs</div><div class="kpi-val">{len(sector_info["fobs"])}</div></div>',
        unsafe_allow_html=True,
    )
with k3:
    st.markdown(
        f'<div class="tactical-kpi"><div class="kpi-label">Sensor Alerts</div><div class="kpi-val">{alert_sensors} / {len(sector_info["sensors"])}</div></div>',
        unsafe_allow_html=True,
    )
with k4:
    st.markdown(
        f'<div class="tactical-kpi"><div class="kpi-label">Critical Armory Items</div><div class="kpi-val">{critical_assets}</div></div>',
        unsafe_allow_html=True,
    )
with k5:
    st.markdown(
        f'<div class="tactical-kpi"><div class="kpi-label">Open Alerts</div><div class="kpi-val">{len(unack_df)}</div></div>',
        unsafe_allow_html=True,
    )

st.write("")

tab_c2, tab_cctv, tab_gis, tab_patrol, tab_armory = st.tabs(
    [
        "Command & Alerts",
        "CCTV & Facial Recognition",
        "Himalayan GIS & Satellite",
        "Patrol Path Prediction",
        "Weapons & Inventory C2",
    ]
)

# -------------------------------------------------------------------------
# TAB 1: COMMAND & ALERTS
# -------------------------------------------------------------------------
with tab_c2:
    left_col, right_col = st.columns([1.35, 1.0])

    with left_col:
        with st.container(border=True):
            st.subheader("Tactical Alert Notification Feed")
            show_all = st.checkbox("Include Acknowledged Alerts", value=False)
            alerts_df = get_alerts(include_ack=show_all)

            if alerts_df.empty:
                st.info("No active alerts matching the current filter.")
            else:
                for _, row in alerts_df.head(12).iterrows():
                    sev = row["severity"]
                    sev_cls = {
                        "CRITICAL": "sev-critical",
                        "HIGH": "sev-high",
                        "ELEVATED": "sev-elevated",
                    }.get(sev, "sev-nominal")
                    a1, a2 = st.columns([4, 1])
                    with a1:
                        st.markdown(
                            f'<span class="{sev_cls}">[{sev}]</span> <b>{row["title"]}</b> '
                            f'({row["sector"]} | {row["timestamp"]})<br>'
                            f'<span style="color:#94A3B8;font-size:0.86rem;">{row["detail"]}</span>',
                            unsafe_allow_html=True,
                        )
                    with a2:
                        if row["acknowledged"] == 0:
                            if st.button("Acknowledge", key=f"ack_{row['id']}", use_container_width=True):
                                acknowledge_alert(int(row["id"]))
                                st.toast(f"Alert #{row['id']} acknowledged.")
                                st.rerun()
                        else:
                            st.caption("CLEARED")
                    st.divider()

    with right_col:
        with st.container(border=True):
            st.subheader("Manual Tactical Alert Dispatch")
            with st.form("dispatch_alert_form"):
                a_sev = st.selectbox("Severity", ["CRITICAL", "HIGH", "ELEVATED"])
                a_cat = st.selectbox("Category", ["PERIMETER_INTRUSION", "WATCHLIST_MATCH", "WEATHER_AVALANCHE", "ARMORY_MAINTENANCE"])
                a_title = st.text_input("Alert Headline", value="Unidentified Aerial Signature Near Ridge")
                a_detail = st.text_area("Operational Detail", value="Radar contact at 5,120 m altitude moving SW at 42 knots.")
                if st.form_submit_button("Broadcast Alert", use_container_width=True):
                    create_alert(a_sev, a_cat, active_sector, a_title, a_detail)
                    st.toast(f"[{a_sev}] Alert dispatched to {active_sector}")
                    st.rerun()

        with st.container(border=True):
            st.subheader("Recent Vision Detections Log")
            det_df = get_recent_detections(limit=15)
            if det_df.empty:
                st.caption("Run CCTV or Image Analysis to populate live detection telemetry.")
            else:
                st.dataframe(det_df, use_container_width=True, hide_index=True)

# -------------------------------------------------------------------------
# TAB 2: SIMULATED CCTV, OBJECT DETECTION & FACIAL RECOGNITION
# -------------------------------------------------------------------------
with tab_cctv:
    st.subheader("Multi-Spectrum CCTV Surveillance & Biometric Watchlist")

    ctrl_c1, ctrl_c2 = st.columns([1.1, 1.5])
    with ctrl_c1:
        with st.container(border=True):
            source_type = st.radio(
                "Feed Source",
                ["Simulated Sector CCTV (Image)", "Simulated Sector CCTV (Video)", "Upload Surveillance Image"],
            )
            cam_id = st.selectbox("Camera Node", [s["id"] for s in sector_info["sensors"]])
            feed_mode = st.selectbox("Optics Spectrum", ["Daylight Optical", "Night Vision IR", "Thermal FLIR"], index=["Daylight Optical", "Night Vision IR", "Thermal FLIR"].index(sensor_mode))
            conf_thresh = st.slider("Object Detection Confidence", 0.25, 0.90, 0.45, 0.05)
            face_thresh = st.slider("Facial Watchlist Sensitivity", 0.50, 0.95, 0.62, 0.05)
            enable_face = st.checkbox("Enable Facial Recognition & Watchlist", value=True)

            selected_img: Image.Image | None = None
            selected_video: Path | None = None

            if source_type == "Simulated Sector CCTV (Image)":
                samples = list_sample_images(feed_mode)
                if samples:
                    chosen = st.selectbox("Select Sector Frame", samples, format_func=lambda p: p.name)
                    selected_img = Image.open(chosen)
            elif source_type == "Simulated Sector CCTV (Video)":
                vids = list_sample_videos(feed_mode)
                if vids:
                    selected_video = st.selectbox("Select Sector Video Stream", vids, format_func=lambda p: p.name)
            else:
                up_file = st.file_uploader("Upload Reconnaissance Image", type=["jpg", "jpeg", "png"])
                if up_file is not None:
                    selected_img = Image.open(up_file)

            run_vision_btn = st.button("Execute Tactical Vision Scan", type="primary", use_container_width=True)

    with ctrl_c2:
        with st.container(border=True):
            if source_type == "Simulated Sector CCTV (Video)" and selected_video is not None:
                st.markdown(f"**Live Simulated Feed:** `{cam_id}` | `{feed_mode}`")
                st.video(str(selected_video), autoplay=True, loop=True, muted=True)
                st.caption("Continuous loop simulation active. Switch to Image mode or upload a frame for frame-by-frame biometric HUD annotation.")
            elif selected_img is not None:
                filtered_img = apply_sensor_filter(selected_img, feed_mode)
                if run_vision_btn:
                    dets, engine_name = run_object_detection(filtered_img, mode=feed_mode, conf_threshold=conf_thresh, use_yolo=use_yolo)
                    faces = run_facial_recognition(filtered_img, dets, watchlist_sensitivity=face_thresh) if enable_face else []
                    hud_img = render_tactical_hud(filtered_img, dets, faces, active_sector, cam_id, feed_mode)
                    st.image(hud_img, caption=f"Engine: {engine_name} | {cam_id} ({feed_mode})", use_container_width=True)

                    # Log detections and trigger alerts on watchlist/weapons
                    for d in dets:
                        log_detection(active_sector, cam_id, feed_mode, d["class"], d["confidence"], d["bbox"])
                    for fm in faces:
                        log_detection(active_sector, cam_id, feed_mode, "face_subject", fm["confidence"], fm["bbox"], fm["clearance"])
                        if fm["clearance"] == "WATCHLIST MATCH":
                            create_alert(
                                "CRITICAL",
                                "WATCHLIST_MATCH",
                                active_sector,
                                f"Biometric Watchlist Match: {fm['identity_id']}",
                                f"{fm['name']} detected on {cam_id} ({feed_mode}) with {int(fm['confidence']*100)}% confidence.",
                            )
                            st.toast(f"CRITICAL ALERT: Watchlist match {fm['identity_id']} on {cam_id}")

                    m1, m2 = st.columns(2)
                    with m1:
                        st.markdown("**Detected Objects**")
                        st.dataframe(pd.DataFrame(dets) if dets else pd.DataFrame(columns=["class", "confidence", "bbox"]), use_container_width=True, hide_index=True)
                    with m2:
                        st.markdown("**Facial Recognition & Watchlist**")
                        st.dataframe(
                            pd.DataFrame(faces)[["identity_id", "name", "clearance", "confidence"]] if faces else pd.DataFrame(columns=["identity_id", "name", "clearance", "confidence"]),
                            use_container_width=True,
                            hide_index=True,
                        )
                else:
                    st.image(filtered_img, caption=f"Standby Feed: {cam_id} ({feed_mode}) — Press Execute Tactical Vision Scan", use_container_width=True)
            else:
                st.info("Select a simulated CCTV frame or upload an image to begin.")

# -------------------------------------------------------------------------
# TAB 3: HIMALAYAN GIS & SATELLITE MAP VIEWING
# -------------------------------------------------------------------------
with tab_gis:
    st.subheader("Himalayan Theatre Geospatial & Satellite Reconnaissance")
    g1, g2, g3 = st.columns([1.2, 1.2, 1.0])
    with g1:
        basemap_choice = st.selectbox(
            "Open-Source Map / Satellite Layer",
            [
                "Satellite (Esri World Imagery)",
                "OpenStreetMap",
                "OpenTopoMap (Himalayan Contours)",
                "Tactical Night (CartoDB Dark)",
            ],
        )
    with g2:
        show_radar = st.checkbox("Display Sensor & Radar Coverage Rings (3.2 km)", value=True)
    with g3:
        view_3d = st.checkbox("Show 3D Elevation & Sensor Column Deck", value=True)

    with st.container(border=True):
        gis_map = build_himalayan_map(
            sector=active_sector,
            basemap=basemap_choice,
            patrol_waypoints=st.session_state.get("last_patrol_waypoints"),
            show_radar=show_radar,
        )
        components.html(gis_map._repr_html_(), height=540)

    if view_3d:
        with st.container(border=True):
            st.markdown("**3D Himalayan FOB & Sensor Elevation View**")
            fob_df = pd.DataFrame(sector_info["fobs"])
            layer = pdk.Layer(
                "ColumnLayer",
                data=fob_df,
                get_position="[lon, lat]",
                get_elevation="elev",
                elevation_scale=2.5,
                radius=1200,
                get_fill_color=[212, 175, 55, 200],
                pickable=True,
                auto_highlight=True,
            )
            view_state = pdk.ViewState(
                latitude=sector_info["center"][0],
                longitude=sector_info["center"][1],
                zoom=9.5,
                pitch=48,
            )
            st.pydeck_chart(
                pdk.Deck(
                    layers=[layer],
                    initial_view_state=view_state,
                    tooltip={"text": "{id}: {name}\nElevation: {elev} m"},
                ),
                use_container_width=True,
            )

# -------------------------------------------------------------------------
# TAB 4: PATROL PATH PREDICTION (WEATHER + TERRAIN + ML)
# -------------------------------------------------------------------------
with tab_patrol:
    st.subheader("Himalayan Patrol Path & Feasibility Predictor")
    p_left, p_right = st.columns([1.0, 1.5])

    fob_names = [f"{f['id']} - {f['name']}" for f in sector_info["fobs"]]
    with p_left:
        with st.container(border=True):
            origin_idx = st.selectbox("Origin Post", range(len(fob_names)), format_func=lambda i: fob_names[i], index=0)
            dest_idx = st.selectbox("Destination Post", range(len(fob_names)), format_func=lambda i: fob_names[i], index=min(1, len(fob_names) - 1))
            terrain_type = st.selectbox("Dominant Terrain", ["Alpine Ridge", "Glacier", "Mountain Pass", "Scree Slope", "River Valley"])
            temp_c = st.slider("Ambient Temperature (C)", -38.0, 15.0, -14.0, 0.5)
            wind_kmh = st.slider("Ridge Wind Speed (km/h)", 5.0, 100.0, 32.0, 1.0)
            snowfall_cm = st.slider("24h Snowfall Accumulation (cm)", 0.0, 60.0, 12.0, 1.0)
            visibility_km = st.slider("Visibility (km)", 0.2, 20.0, 6.5, 0.5)
            avalanche_idx = st.slider("Avalanche Risk Index", 0.05, 1.0, 0.34, 0.02)

            predict_patrol_btn = st.button("Compute Optimal Patrol Corridor", type="primary", use_container_width=True)

    with p_right:
        with st.container(border=True):
            if origin_idx == dest_idx:
                st.warning("Select two distinct Forward Operating Bases to compute a patrol corridor.")
            elif predict_patrol_btn or "last_patrol_result" in st.session_state:
                origin_fob = sector_info["fobs"][origin_idx]
                dest_fob = sector_info["fobs"][dest_idx]
                if predict_patrol_btn:
                    corridor = predict_patrol_corridor(
                        active_sector,
                        origin_fob,
                        dest_fob,
                        wind_kmh,
                        snowfall_cm,
                        temp_c,
                        avalanche_idx,
                    )
                    st.session_state["last_patrol_result"] = corridor
                    st.session_state["last_patrol_waypoints"] = corridor["waypoints"]
                else:
                    corridor = st.session_state["last_patrol_result"]

                slope_est = round(min(58.0, max(6.0, corridor["elev_gain_m"] / max(1.0, corridor["total_km"] * 12.0))), 1)
                ml_row = pd.DataFrame(
                    [
                        {
                            "elevation_m": corridor["avg_elev_m"],
                            "slope_deg": slope_est,
                            "temp_c": temp_c,
                            "wind_kmh": wind_kmh,
                            "snowfall_cm": snowfall_cm,
                            "visibility_km": visibility_km,
                            "avalanche_index": avalanche_idx,
                            "distance_km": corridor["total_km"],
                            "sector": active_sector,
                            "terrain_type": terrain_type,
                        }
                    ]
                )
                pred_idx = int(bundle["patrol_model"].predict(ml_row)[0])
                pred_label = bundle["patrol_classes"][pred_idx]
                probs = bundle["patrol_model"].predict_proba(ml_row)[0]
                prob_map = {cls: round(float(p) * 100, 1) for cls, p in zip(bundle["patrol_classes"], probs)}

                if predict_patrol_btn and pred_label == "High Risk":
                    create_alert(
                        "HIGH",
                        "WEATHER_AVALANCHE",
                        active_sector,
                        f"High-Risk Patrol Corridor: {origin_fob['id']} to {dest_fob['id']}",
                        f"ML Feasibility classified as HIGH RISK ({prob_map.get('High Risk', 0)}% confidence) at {corridor['max_elev_m']} m peak.",
                    )
                    st.toast("HIGH RISK patrol corridor flagged in Tactical Alerts.")

                r1, r2, r3, r4 = st.columns(4)
                r1.metric("ML Feasibility", pred_label)
                r2.metric("Corridor Distance", f"{corridor['total_km']} km")
                r3.metric("Estimated Duration", f"{corridor['eta_hours']} hrs")
                r4.metric("Peak Elevation", f"{corridor['max_elev_m']} m")

                st.caption(f"Class Probabilities ({bundle['patrol_model_name']}): {prob_map}")

                wp_df = pd.DataFrame(corridor["waypoints"])
                fig_elev = px.area(
                    wp_df,
                    x="cum_km",
                    y="elev_m",
                    title="Predicted Patrol Elevation Profile (m)",
                    labels={"cum_km": "Distance (km)", "elev_m": "Elevation (m)"},
                    template="plotly_dark",
                )
                fig_elev.update_traces(line_color="#D4AF37", fillcolor="rgba(212, 175, 55, 0.2)")
                fig_elev.update_layout(height=280, margin=dict(l=10, r=10, t=40, b=10))
                st.plotly_chart(fig_elev, use_container_width=True)

                patrol_map = build_himalayan_map(
                    sector=active_sector,
                    basemap="OpenTopoMap (Himalayan Contours)",
                    patrol_waypoints=corridor["waypoints"],
                    show_radar=False,
                )
                components.html(patrol_map._repr_html_(), height=340)
            else:
                st.info("Configure Himalayan weather parameters and click Compute Optimal Patrol Corridor.")

# -------------------------------------------------------------------------
# TAB 5: WEAPONS & INVENTORY MANAGEMENT WITH SERVICE PREDICTIONS
# -------------------------------------------------------------------------
with tab_armory:
    st.subheader("Weapons, Optics & High-Altitude Inventory C2")

    inv_c1, inv_c2 = st.columns([1.35, 1.0])
    with inv_c1:
        with st.container(border=True):
            status_filter = st.multiselect(
                "Filter by Service Status",
                ["Operational", "Service Due", "Critical Maintenance"],
                default=["Operational", "Service Due", "Critical Maintenance"],
            )
            filtered_inv = sector_weapons[sector_weapons["service_status"].isin(status_filter)]
            st.dataframe(filtered_inv.head(40), use_container_width=True, hide_index=True)

            fig_inv = px.histogram(
                sector_weapons,
                x="category",
                color="service_status",
                barmode="group",
                title=f"Armory Readiness Breakdown — {active_sector}",
                template="plotly_dark",
                color_discrete_map={
                    "Operational": "#10B981",
                    "Service Due": "#F59E0B",
                    "Critical Maintenance": "#EF4444",
                },
            )
            fig_inv.update_layout(height=300, margin=dict(l=10, r=10, t=40, b=10))
            st.plotly_chart(fig_inv, use_container_width=True)

    with inv_c2:
        with st.container(border=True):
            st.markdown("**Predictive Maintenance & Service Risk Estimator**")
            w_sys = st.selectbox("Weapon / Equipment System", sorted(weapons_df["weapon_system"].unique()))
            w_cat = weapons_df[weapons_df["weapon_system"] == w_sys]["category"].iloc[0]
            w_alt = st.slider("Deployment Altitude (m)", 2800, 6200, int(sector_info["base_elev_m"]), 50)
            w_temp = st.slider("Operating Temp (C)", -36.0, 16.0, -15.0, 0.5)
            w_rounds = st.number_input("Cumulative Rounds / Cycles", min_value=0, max_value=15000, value=2400, step=100)
            w_days = st.slider("Days Since Last Overhaul", 1, 240, 85)
            w_wear = st.slider("Barrel / Component Wear (%)", 1.0, 99.0, 42.0, 1.0)
            w_batt = st.slider("Cold-Weather Battery Health (%)", 15.0, 100.0, 68.0, 1.0)
            w_moist = st.slider("Moisture / Snow Exposure (hrs)", 0.0, 320.0, 75.0, 5.0)

            if st.button("Predict Service Readiness", type="primary", use_container_width=True):
                w_row = pd.DataFrame(
                    [
                        {
                            "altitude_m": w_alt,
                            "ambient_temp_c": w_temp,
                            "rounds_fired": w_rounds,
                            "days_since_service": w_days,
                            "barrel_wear_pct": w_wear,
                            "cold_battery_health_pct": w_batt,
                            "moisture_exposure_hrs": w_moist,
                            "sector": active_sector,
                            "weapon_system": w_sys,
                            "category": w_cat,
                        }
                    ]
                )
                w_pred_idx = int(bundle["weapons_model"].predict(w_row)[0])
                w_pred_label = bundle["weapons_classes"][w_pred_idx]
                w_probs = bundle["weapons_model"].predict_proba(w_row)[0]
                w_prob_map = {c: round(float(p) * 100, 1) for c, p in zip(bundle["weapons_classes"], w_probs)}

                if w_pred_label == "Critical Maintenance":
                    st.error(f"Predicted Status: {w_pred_label} ({w_prob_map.get(w_pred_label, 0)}%)")
                    create_alert(
                        "HIGH",
                        "ARMORY_MAINTENANCE",
                        active_sector,
                        f"Critical Service Predicted: {w_sys}",
                        f"Wear {w_wear}%, Battery {w_batt}%, {w_days} days since overhaul at {w_alt} m.",
                    )
                    st.toast(f"Maintenance Alert logged for {w_sys}")
                elif w_pred_label == "Service Due":
                    st.warning(f"Predicted Status: {w_pred_label} ({w_prob_map.get(w_pred_label, 0)}%)")
                else:
                    st.success(f"Predicted Status: {w_pred_label} ({w_prob_map.get(w_pred_label, 0)}%)")

        with st.container(border=True):
            st.markdown("**Log Armory Service Record**")
            with st.form("service_log_form"):
                s_asset = st.selectbox("Asset ID", filtered_inv["asset_id"].head(25).tolist() if not filtered_inv.empty else ["IND-ARM-1000"])
                s_action = st.selectbox("Maintenance Action", ["Barrel Inspection & Bore-Sight", "Cold-Weather Battery Swap", "Thermal Calibration", "Full Field Overhaul"])
                s_tech = st.text_input("Armorer / Technician", value="Hav. K. Singh (EME)")
                s_notes = st.text_input("Service Notes", value="Zeroing verified at 4,300 m; seals greased.")
                if st.form_submit_button("Record Service Entry", use_container_width=True):
                    log_service_record(s_asset, active_sector, s_action, s_tech, s_notes)
                    st.toast(f"Service record logged for {s_asset}")
                    st.rerun()

    with st.container(border=True):
        st.markdown("**Recent Armory Service & Maintenance History**")
        s_logs = get_service_logs(limit=20)
        if s_logs.empty:
            st.caption("No new service entries recorded in this session yet.")
        else:
            st.dataframe(s_logs, use_container_width=True, hide_index=True)
