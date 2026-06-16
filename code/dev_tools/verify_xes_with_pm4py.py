"""Verify data/event_log.xes using PM4Py and write a proof file.

Writes summary statistics to `code/xes_validation_output.txt`.
"""
import os
from datetime import datetime

OUT = os.path.join(os.path.dirname(__file__), "xes_validation_output.txt")
XES = os.path.join(os.path.dirname(__file__), "..", "data", "event_log.xes")

def write(msg: str):
    with open(OUT, "a", encoding="utf-8") as f:
        f.write(msg + "\n")

def main():
    # Clear previous output
    if os.path.exists(OUT):
        os.remove(OUT)
    write(f"XES validation run: {datetime.utcnow().isoformat()}Z")
    write(f"XES path: {os.path.abspath(XES)}")

    try:
        import pm4py
        write("pm4py: available")
    except Exception as e:
        write(f"pm4py import failed: {e}")
        print("pm4py not installed")
        return

    try:
        log = pm4py.read_xes(XES)
    except Exception as e:
        write(f"Error reading XES: {e}")
        print(f"Error reading XES: {e}")
        return

    # Compute basic stats
    try:
        # Handle both EventLog and Dataframe formats
        if hasattr(log, "__len__"):
            event_count = len(log)
        else:
            event_count = "unknown"

        # Count unique cases (traces)
        trace_count = "unknown"
        try:
            if hasattr(log, "columns") and "case:concept:name" in log.columns:
                # Dataframe format
                trace_count = log["case:concept:name"].nunique()
            else:
                # EventLog format
                trace_count = len(log)
        except Exception:
            pass

        write(f"Traces (cases): {trace_count}")
        write(f"Events (stops): {event_count}")

        # Start/end activities (best-effort)
        try:
            start_acts = pm4py.get_start_activities(log)
            end_acts = pm4py.get_end_activities(log)
            write(f"Start activities (sample): {list(start_acts)[:10]}")
            write(f"End activities (sample): {list(end_acts)[:10]}")
        except Exception:
            write("Start/end activity extraction not available for this log type")

        # Snapshot: first few events for evidence
        try:
            if hasattr(log, "iloc"):
                # Pandas DataFrame
                sample_rows = log.iloc[:5]
                for i, (idx, row) in enumerate(sample_rows.iterrows()):
                    case_id = row.get("case:concept:name", "?")
                    activity = row.get("concept:name", "?")
                    timestamp = row.get("time:timestamp", "?")
                    write(f"Event {i+1}: Case={case_id}, Activity={activity}, Timestamp={str(timestamp)[:19]}")
            else:
                write("Sample event extraction not available for this log type")
        except Exception as e:
            write(f"Could not extract sample events (detail: {type(e).__name__}: {str(e)[:60]})")

        print(f"Validation written to {OUT}")
    except Exception as e:
        write(f"Validation error: {e}")
        print(f"Validation error: {e}")

if __name__ == '__main__':
    main()
