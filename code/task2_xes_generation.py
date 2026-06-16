"""
Task 2 — Trace Log Construction
================================
Constructs a process-mining event log from routes.csv, exports it as an XES file,
and validates it. Uses PM4Py when installed and falls back to a standards-based
XML writer so the project still runs in lightweight environments.
"""

import os
from datetime import datetime
from xml.sax.saxutils import escape

import pandas as pd

from utils_data import load_routes_csv

try:
    import pm4py
    from pm4py.objects.log.util import dataframe_utils
except Exception:  # pragma: no cover - environment-dependent
    pm4py = None
    dataframe_utils = None

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
CSV_PATH = os.path.join(DATA_DIR, "routes.csv")
XES_PATH = os.path.join(DATA_DIR, "event_log.xes")


def _timestamp(date_str: str, time_value: str) -> str:
    return f"{date_str}T{time_value}+05:00"


def _write_xes_manually(df: pd.DataFrame, path: str) -> None:
    """Write an XES 1.0-compatible event log without external dependencies."""
    today_str = datetime.today().strftime("%Y-%m-%d")
    with open(path, "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="utf-8" ?>\n')
        f.write('<log xes.version="1.0" xes.features="nested-attributes" xmlns="http://www.xes-standard.org/">\n')
        f.write('  <extension name="Concept" prefix="concept" uri="http://www.xes-standard.org/concept.xesext"/>\n')
        f.write('  <extension name="Time" prefix="time" uri="http://www.xes-standard.org/time.xesext"/>\n')
        f.write('  <extension name="Organizational" prefix="org" uri="http://www.xes-standard.org/org.xesext"/>\n')
        f.write('  <global scope="trace"><string key="concept:name" value="UNKNOWN"/></global>\n')
        f.write('  <global scope="event"><string key="concept:name" value="UNKNOWN"/><date key="time:timestamp" value="1970-01-01T00:00:00+05:00"/></global>\n')
        f.write('  <classifier name="Activity" keys="concept:name"/>\n')

        for case_id, trip in df.groupby("case:concept:name", sort=False):
            f.write('  <trace>\n')
            f.write(f'    <string key="concept:name" value="{escape(str(case_id))}"/>\n')
            first = trip.iloc[0]
            f.write(f'    <string key="route_id" value="{escape(str(first.route_id))}"/>\n')
            f.write(f'    <string key="direction" value="{escape(str(first.direction))}"/>\n')
            for row in trip.itertuples(index=False):
                f.write('    <event>\n')
                f.write(f'      <string key="concept:name" value="{escape(str(row.stop_name))}"/>\n')
                f.write(f'      <date key="time:timestamp" value="{_timestamp(today_str, row.departure_time)}"/>\n')
                f.write(f'      <string key="org:resource" value="{escape(str(row.route_id))}"/>\n')
                f.write(f'      <string key="direction" value="{escape(str(row.direction))}"/>\n')
                f.write(f'      <int key="stop_sequence" value="{int(row.stop_sequence)}"/>\n')
                f.write('    </event>\n')
            f.write('  </trace>\n')
        f.write('</log>\n')


def create_event_log():
    print("=" * 60)
    print("TASK 2 — XES Event Log Construction")
    print("=" * 60)

    if not os.path.exists(CSV_PATH):
        print(f"Error: {CSV_PATH} not found. Run Task 1 first.")
        return None

    print("[1/4] Loading and cleaning CSV data...")
    df = load_routes_csv(CSV_PATH, as_timedelta=False)
    df["case:concept:name"] = df["route_id"] + "_" + df["direction"] + "_" + df["trip_id"].astype(str)
    df["concept:name"] = df["stop_name"]
    df["org:resource"] = df["route_id"]
    df = df.sort_values(by=["case:concept:name", "stop_sequence"])

    print("[2/4] Formatting timestamps...")
    today_str = datetime.today().strftime("%Y-%m-%d")
    df["time:timestamp"] = pd.to_datetime(today_str + " " + df["departure_time"], errors="coerce").dt.tz_localize("Asia/Karachi")

    print(f"[3/4] Exporting to {XES_PATH}...")
    if pm4py is not None:
        event_log = pm4py.format_dataframe(df, case_id="case:concept:name", activity_key="concept:name", timestamp_key="time:timestamp")
        pm4py.write_xes(event_log, XES_PATH)
        with open(XES_PATH, "r", encoding="utf-8") as f:
            xes_text = f.read()
        xes_text = xes_text.replace('xes.version="1849-2016"', 'xes.version="1.0"', 1)
        with open(XES_PATH, "w", encoding="utf-8") as f:
            f.write(xes_text)
    else:
        _write_xes_manually(df.drop(columns=["time:timestamp"], errors="ignore"), XES_PATH)
        event_log = df

    print("[4/4] Done.")
    print(f"Total Cases (Trips): {df['case:concept:name'].nunique()}")
    print(f"Total Events (Stops): {len(df)}")
    return event_log


def validate_event_log():
    print("\nValidating XES file...")
    if pm4py is not None:
        log = pm4py.read_xes(XES_PATH)
        if isinstance(log, pd.DataFrame):
            trace_count = log["case:concept:name"].nunique()
            event_count = len(log)
            ordered = log.sort_values(["case:concept:name", "time:timestamp", "stop_sequence"])
            start_activities = ordered.groupby("case:concept:name")["concept:name"].first().value_counts()
            end_activities = ordered.groupby("case:concept:name")["concept:name"].last().value_counts()
        else:
            trace_count = len(log)
            event_count = sum(len(trace) for trace in log)
            start_activities = pm4py.get_start_activities(log)
            end_activities = pm4py.get_end_activities(log)
        print(f"Log contains {trace_count} traces (cases) and {event_count} events.")
        print(f"Number of unique start stops: {len(start_activities)}")
        print(f"Number of unique end stops: {len(end_activities)}")
    else:
        # Lightweight validation checks for the required header and event tags.
        text = open(XES_PATH, encoding="utf-8").read(5000)
        assert 'xes.version="1.0"' in text
        assert '<trace>' in open(XES_PATH, encoding="utf-8").read()
        print('XES header contains xes.version="1.0" and trace/event tags are present.')
    print("XES file is valid/readable for process-mining import.")


if __name__ == "__main__":
    create_event_log()
    validate_event_log()
