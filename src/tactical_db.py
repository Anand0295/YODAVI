"""
SQLite persistence layer for YODAVI Himalayan C2:
- Detection logs
- Weapons & inventory service records
- Tactical alert notifications
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "yodavi_c2.db"
CLEANED_WEAPONS_CSV = BASE_DIR / "cleaned_weapons_inventory.csv"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS detections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            sector TEXT NOT NULL,
            camera_id TEXT NOT NULL,
            mode TEXT NOT NULL,
            class_name TEXT NOT NULL,
            confidence REAL NOT NULL,
            bbox TEXT NOT NULL,
            identity_status TEXT DEFAULT 'N/A'
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            severity TEXT NOT NULL,
            category TEXT NOT NULL,
            sector TEXT NOT NULL,
            title TEXT NOT NULL,
            detail TEXT NOT NULL,
            acknowledged INTEGER DEFAULT 0
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS service_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            asset_id TEXT NOT NULL,
            sector TEXT NOT NULL,
            action_taken TEXT NOT NULL,
            technician TEXT NOT NULL,
            notes TEXT NOT NULL
        )
        """
    )

    cur.execute("SELECT COUNT(*) FROM alerts")
    if cur.fetchone()[0] == 0:
        seed_alerts = [
            (
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "CRITICAL",
                "PERIMETER_INTRUSION",
                "Galwan - DBO",
                "Thermal Silhouette & Watchlist Proximity",
                "Unidentified 2-person movement detected 420m north of Forward Post Bravo-4 under low-visibility snowfall.",
                0,
            ),
            (
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "HIGH",
                "WEATHER_AVALANCHE",
                "Siachen - Nubra",
                "Avalanche Corridor Threshold Exceeded",
                "Fresh snow accumulation 44 cm with 68 km/h ridge winds; Patrol Corridor S-02 downgraded to HIGH RISK.",
                0,
            ),
            (
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "ELEVATED",
                "ARMORY_MAINTENANCE",
                "Ladakh - Pangong Tso",
                "Cold-Weather Battery Degradation",
                "14 optical/UAV battery packs dropped below 38% capacity at -26 C ambient temperature.",
                0,
            ),
        ]
        cur.executemany(
            """
            INSERT INTO alerts (timestamp, severity, category, sector, title, detail, acknowledged)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            seed_alerts,
        )

    conn.commit()
    conn.close()


def log_detection(
    sector: str,
    camera_id: str,
    mode: str,
    class_name: str,
    confidence: float,
    bbox: list[float],
    identity_status: str = "N/A",
) -> None:
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO detections (timestamp, sector, camera_id, mode, class_name, confidence, bbox, identity_status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            sector,
            camera_id,
            mode,
            class_name,
            float(confidence),
            json.dumps(bbox),
            identity_status,
        ),
    )
    conn.commit()
    conn.close()


def get_recent_detections(limit: int = 50) -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query(
        f"SELECT id, timestamp, sector, camera_id, mode, class_name, confidence, identity_status FROM detections ORDER BY id DESC LIMIT {int(limit)}",
        conn,
    )
    conn.close()
    return df


def create_alert(severity: str, category: str, sector: str, title: str, detail: str) -> None:
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO alerts (timestamp, severity, category, sector, title, detail, acknowledged)
        VALUES (?, ?, ?, ?, ?, ?, 0)
        """,
        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), severity, category, sector, title, detail),
    )
    conn.commit()
    conn.close()


def get_alerts(include_ack: bool = True) -> pd.DataFrame:
    conn = get_connection()
    where = "" if include_ack else "WHERE acknowledged = 0"
    df = pd.read_sql_query(
        f"SELECT id, timestamp, severity, category, sector, title, detail, acknowledged FROM alerts {where} ORDER BY id DESC",
        conn,
    )
    conn.close()
    return df


def acknowledge_alert(alert_id: int) -> None:
    conn = get_connection()
    conn.execute("UPDATE alerts SET acknowledged = 1 WHERE id = ?", (int(alert_id),))
    conn.commit()
    conn.close()


def acknowledge_all_alerts() -> None:
    conn = get_connection()
    conn.execute("UPDATE alerts SET acknowledged = 1 WHERE acknowledged = 0")
    conn.commit()
    conn.close()


def log_service_record(asset_id: str, sector: str, action_taken: str, technician: str, notes: str) -> None:
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO service_logs (timestamp, asset_id, sector, action_taken, technician, notes)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), asset_id, sector, action_taken, technician, notes),
    )
    conn.commit()
    conn.close()


def get_service_logs(limit: int = 30) -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query(
        f"SELECT id, timestamp, asset_id, sector, action_taken, technician, notes FROM service_logs ORDER BY id DESC LIMIT {int(limit)}",
        conn,
    )
    conn.close()
    return df
