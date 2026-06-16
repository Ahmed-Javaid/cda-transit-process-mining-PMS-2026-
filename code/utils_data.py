"""
Shared data-cleaning helpers for the CDA Transit Mining project.

The CDA route PDFs occasionally OCR a leading `1` in 10:xx-19:xx times into
nearby stop text (for example Hospital + 17:08:20 becomes Hospita1l 7:08:20).
These helpers clean known stop-name artifacts and normalise trip times so that
per-trip timestamps are monotonic. This prevents false 800+ minute bottlenecks.
"""

import os
import re
from datetime import timedelta
from typing import Optional

import pandas as pd

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
CSV_PATH = os.path.join(DATA_DIR, "routes.csv")

MAX_REASONABLE_GAP = 45 * 60  # seconds between consecutive stop timestamps


def clean_stop_name(name: object) -> str:
    """Normalise obvious PDF/OCR artifacts in stop names."""
    if pd.isna(name):
        return ""
    s = str(name).strip()
    s = re.sub(r"\s+", " ", s)
    # Common CDA PDF artifact: 'Hospita1l' or 'Hospita1' from merged 17:xx time.
    s = re.sub(r"Hospita\d+l", "Hospital", s)
    s = re.sub(r"Hospita\d+", "Hospital", s)
    s = s.replace("International Hospitall", "International Hospital")
    # If a single digit is glued to the end of an alphabetic stop name, remove it.
    s = re.sub(r"(?<=[A-Za-z])\d$", "", s)
    return s.strip()


def _td_to_seconds(td: pd.Timedelta) -> int:
    return int(td.total_seconds())


def _format_seconds(seconds: int) -> str:
    seconds = seconds % (24 * 3600)
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


def _parse_time(value: object) -> Optional[int]:
    """Return seconds since midnight, or None for invalid values."""
    try:
        td = pd.to_timedelta(str(value))
        if pd.isna(td):
            return None
        return _td_to_seconds(td) % (24 * 3600)
    except Exception:
        return None


def _choose_monotonic_time(raw_seconds: int, previous_seconds: Optional[int]) -> int:
    """
    Choose the most plausible absolute time for a stop event.

    We consider the raw time plus 0h, +10h, +12h, and +24h. +10h is important
    for OCR cases where 17:xx is parsed as 7:xx. The selected value is the first
    plausible timestamp after the previous event with a reasonable gap.
    """
    if previous_seconds is None:
        return raw_seconds

    candidates = []
    for hours in range(0, 49):
        cand = raw_seconds + hours * 3600
        gap = cand - previous_seconds
        if gap >= 0:
            candidates.append((gap, cand))

    plausible = [(gap, cand) for gap, cand in candidates if gap <= MAX_REASONABLE_GAP]
    if plausible:
        return min(plausible, key=lambda x: x[0])[1]

    # Fallback: keep monotonic ordering even if the gap is unusually large.
    if candidates:
        return min(candidates, key=lambda x: x[0])[1]
    return raw_seconds


def clean_routes_dataframe(df: pd.DataFrame, preserve_time_strings: bool = False) -> pd.DataFrame:
    """Clean stop names and normalise arrival/departure time columns per trip."""
    if df.empty:
        return df.copy()

    cleaned = df.copy()
    cleaned["stop_name"] = cleaned["stop_name"].map(clean_stop_name)

    sort_cols = ["route_id", "direction", "trip_id", "stop_sequence"]
    cleaned = cleaned.sort_values(sort_cols).reset_index(drop=True)

    fixed_arrivals = []
    fixed_departures = []

    for _, trip in cleaned.groupby(["route_id", "direction", "trip_id"], sort=False):
        previous = None
        for _, row in trip.iterrows():
            arr_raw = _parse_time(row["arrival_time"])
            dep_raw = _parse_time(row["departure_time"])
            if arr_raw is None:
                arr_abs = previous if previous is not None else 0
            else:
                arr_abs = _choose_monotonic_time(arr_raw, previous)
            # Departure should be at or after arrival; dwell times are generally small.
            if dep_raw is None:
                dep_abs = arr_abs
            else:
                dep_abs = _choose_monotonic_time(dep_raw, arr_abs)
            fixed_arrivals.append(arr_abs)
            fixed_departures.append(dep_abs)
            previous = dep_abs

    cleaned["arrival_time"] = [_format_seconds(x) for x in fixed_arrivals]
    cleaned["departure_time"] = [_format_seconds(x) for x in fixed_departures]

    if not preserve_time_strings:
        cleaned["arrival_time"] = pd.to_timedelta(cleaned["arrival_time"])
        cleaned["departure_time"] = pd.to_timedelta(cleaned["departure_time"])

    return cleaned


def load_routes_csv(path: str = CSV_PATH, as_timedelta: bool = True) -> pd.DataFrame:
    """Load routes.csv with cleaning applied."""
    if not os.path.exists(path):
        return pd.DataFrame()
    df = pd.read_csv(path)
    return clean_routes_dataframe(df, preserve_time_strings=not as_timedelta)
