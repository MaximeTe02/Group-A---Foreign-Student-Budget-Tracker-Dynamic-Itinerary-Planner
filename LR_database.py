"""
LR_database.py - Taipei Location & Rating database

The places are curated by hand in taipei_places.csv, which anyone in the group
can edit in Excel or Google Sheets. This module checks that file for mistakes
and copies it into the `taipei_places` table of the app's SQLite database
(the same database file as the users and expenses tables), so the rating
filter, the re-balancer and a future itineraries table can query it with SQL.

The table is refreshed automatically whenever the CSV file changes, so after
editing the CSV you only need to reload the Streamlit page.
"""

import csv
import os
import sqlite3
from pathlib import Path
from urllib.parse import quote_plus

import pandas as pd

from database import DB_NAME

CSV_PATH = Path(__file__).with_name("taipei_places.csv")

# Allowed categories (kept the same as the categories used by re_balancer.py)
CATEGORIES = ("Food", "Night Market", "Leisure")

# Price tiers by average cost per person: 1 = $ (up to NT$200),
# 2 = $$ (up to NT$500), 3 = $$$ (more than NT$500). Free places are tier 1.
PRICE_TIER_LIMITS = (200, 500)

REQUIRED_COLUMNS = (
    "place_id", "name", "district", "category", "avg_cost_ntd", "star_rating",
)

# Remembers which CSV version was last copied into which database file,
# so the CSV is only re-read when it has changed.
_last_synced = None


def get_connection(db_path=None):
    return sqlite3.connect(db_path or DB_NAME, check_same_thread=False)


def price_tier(avg_cost_ntd: float) -> int:
    """Returns 1 ($), 2 ($$) or 3 ($$$) for an average cost in NT$."""
    if avg_cost_ntd <= PRICE_TIER_LIMITS[0]:
        return 1
    if avg_cost_ntd <= PRICE_TIER_LIMITS[1]:
        return 2
    return 3


def google_maps_url(name: str, address: str = "") -> str:
    """Builds a Google Maps search link for a place (no API key needed)."""
    query = f"{name}, {address}" if address else f"{name}, Taipei"
    return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(query)


def init_places_table(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS taipei_places (
            place_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            district TEXT NOT NULL,
            area TEXT,
            category TEXT NOT NULL,
            price_tier INTEGER NOT NULL CHECK (price_tier BETWEEN 1 AND 3),
            avg_cost_ntd REAL NOT NULL CHECK (avg_cost_ntd >= 0),
            star_rating REAL NOT NULL CHECK (star_rating BETWEEN 0.0 AND 5.0),
            address TEXT,
            google_maps_url TEXT,
            description TEXT
        )
    """)


def read_places_csv(csv_path=CSV_PATH) -> list[dict]:
    """
    Reads and checks the curated CSV file.

    Raises ValueError listing every problem (with its line number in the CSV),
    so a typo in the data is easy to find and fix.
    """
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{csv_path} is missing the column(s): {', '.join(missing)}")
        raw_rows = list(reader)

    categories_by_key = {c.lower(): c for c in CATEGORIES}
    places, problems, seen_ids = [], [], set()

    for line_no, raw in enumerate(raw_rows, start=2):  # line 1 is the header
        row = {k: (v or "").strip() for k, v in raw.items() if k}
        if not any(row.values()):
            continue  # skip empty lines
        errors = []

        try:
            place_id = int(row["place_id"])
            if place_id in seen_ids:
                errors.append(f"place_id {place_id} is used twice")
            seen_ids.add(place_id)
        except ValueError:
            errors.append(f"place_id '{row['place_id']}' is not a whole number")
            place_id = None

        for field in ("name", "district"):
            if not row[field]:
                errors.append(f"{field} is empty")

        category = categories_by_key.get(row["category"].lower())
        if category is None:
            errors.append(f"category '{row['category']}' must be one of {', '.join(CATEGORIES)}")

        try:
            cost = float(row["avg_cost_ntd"])
            if cost < 0:
                errors.append("avg_cost_ntd cannot be negative")
        except ValueError:
            errors.append(f"avg_cost_ntd '{row['avg_cost_ntd']}' is not a number")
            cost = None

        try:
            rating = float(row["star_rating"])
            if not 0.0 <= rating <= 5.0:
                errors.append(f"star_rating {rating} must be between 0.0 and 5.0")
        except ValueError:
            errors.append(f"star_rating '{row['star_rating']}' is not a number")
            rating = None

        if errors:
            problems.append(f"line {line_no} ({row.get('name') or 'no name'}): " + "; ".join(errors))
            continue

        address = row.get("address", "")
        places.append({
            "place_id": place_id,
            "name": row["name"],
            "district": row["district"],
            "area": row.get("area", ""),
            "category": category,
            "price_tier": price_tier(cost),
            "avg_cost_ntd": cost,
            "star_rating": round(rating, 1),
            "address": address,
            "google_maps_url": row.get("google_maps_url") or google_maps_url(row["name"], address),
            "description": row.get("description", ""),
        })

    if problems:
        raise ValueError("Problems in taipei_places.csv:\n" + "\n".join(problems))
    return places


def sync_places_from_csv(db_path=None, csv_path=CSV_PATH) -> int:
    """Replaces the taipei_places table with the CSV contents. Returns the number of places."""
    places = read_places_csv(csv_path)
    conn = get_connection(db_path)
    try:
        with conn:  # one transaction: the table is never left half-filled
            init_places_table(conn)
            conn.execute("DELETE FROM taipei_places")
            conn.executemany(
                """
                INSERT INTO taipei_places (place_id, name, district, area, category, price_tier,
                    avg_cost_ntd, star_rating, address, google_maps_url, description)
                VALUES (:place_id, :name, :district, :area, :category, :price_tier,
                    :avg_cost_ntd, :star_rating, :address, :google_maps_url, :description)
                """,
                places,
            )
    finally:
        conn.close()
    return len(places)


def ensure_places_loaded(db_path=None, csv_path=CSV_PATH):
    """Copies the CSV into the database if it changed since the last copy (cheap to call often)."""
    global _last_synced
    csv_path = Path(csv_path)
    if not csv_path.exists():
        # No CSV (e.g. deleted by accident): keep whatever is already in the database.
        conn = get_connection(db_path)
        with conn:
            init_places_table(conn)
        conn.close()
        return
    version = (str(db_path or DB_NAME), str(csv_path), os.path.getmtime(csv_path))
    if _last_synced != version:
        sync_places_from_csv(db_path, csv_path)
        _last_synced = version


def get_all_places(db_path=None) -> pd.DataFrame:
    """Returns every place in the database as a DataFrame (one row per place)."""
    ensure_places_loaded(db_path)
    conn = get_connection(db_path)
    try:
        return pd.read_sql_query("SELECT * FROM taipei_places ORDER BY place_id", conn)
    finally:
        conn.close()


if __name__ == "__main__":
    # Run `python LR_database.py` to check the CSV and load it into the database.
    count = sync_places_from_csv()
    print(f"Loaded {count} places from {CSV_PATH.name} into {DB_NAME}.")
