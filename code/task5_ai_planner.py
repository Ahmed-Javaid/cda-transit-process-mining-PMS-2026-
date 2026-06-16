"""
Task 5 — Agentic AI Trip Planner
================================
Deterministic, data-grounded trip planner for natural-language queries.

The previous implementation depended entirely on a Gemini call, which made the
GUI fail when the model name changed or the API quota was exhausted. This module
keeps the chat interface but answers from routes.csv first: stop matching, direct
route lookup, one/multi-transfer path finding, travel-time estimation, and next
available departure. An optional LLM can be added later only for rephrasing.
"""

import os
import re
from datetime import datetime
from difflib import get_close_matches
from zoneinfo import ZoneInfo

import networkx as nx
import pandas as pd

from utils_data import load_routes_csv

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
CSV_PATH = os.path.join(DATA_DIR, "routes.csv")


def setup_agent():
    """Optional placeholder retained for compatibility; no API key is required."""
    return None


def _format_seconds(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    mins, sec = divmod(seconds, 60)
    hrs, mins = divmod(mins, 60)
    if hrs:
        return f"{hrs} hr {mins} min {sec} sec"
    return f"{mins} min {sec} sec"


def _td_seconds(value) -> int:
    return int(pd.to_timedelta(value).total_seconds())


def _time_of_day(value) -> str:
    seconds = _td_seconds(value) % (24 * 3600)
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


def load_planner_data() -> pd.DataFrame:
    return load_routes_csv(CSV_PATH, as_timedelta=True)


def get_context_summary():
    """Small route summary for display/debugging, not used as the source of truth."""
    df = load_planner_data()
    if df.empty:
        return "Route data is not available."
    lines = ["Available CDA Bus Routes and Stops:"]
    for (route_id, direction), group in df.groupby(["route_id", "direction"]):
        first_trip = group["trip_id"].iloc[0]
        trip = group[group["trip_id"] == first_trip].sort_values("stop_sequence")
        lines.append(f"- {route_id} ({direction}): " + " -> ".join(trip["stop_name"].tolist()))
    return "\n".join(lines)


def _all_stops(df: pd.DataFrame) -> list[str]:
    return sorted(df["stop_name"].dropna().unique().tolist())


def _match_stop(text: str, stops: list[str]) -> str | None:
    """Fuzzy-match a user-provided stop phrase to a stop in routes.csv."""
    if not text:
        return None
    norm = text.strip().lower()
    aliases = {
        "fast": "FAST University",
        "fast nuces": "FAST University",
        "fast university": "FAST University",
        "nust": "NUST Metro Station",
        "nust metro": "NUST Metro Station",
        "h 9": "G-9 Markaz",
        "h-9": "G-9 Markaz",
    }
    for key, value in aliases.items():
        if key in norm and value in stops:
            return value
    
    # Exact case-insensitive match: collect all matches and prefer case-sensitive match
    exact_matches = [stop for stop in stops if norm == stop.lower()]
    if exact_matches:
        # Prefer stops where user's input matches the casing
        case_match = [m for m in exact_matches if text.strip() == m]
        if case_match:
            return case_match[0]
        # Otherwise prefer the shortest or first alphabetically
        return min(exact_matches, key=len)
    
    # Substring match: require the user's phrase to be reasonably specific (>=3 chars)
    # so short/unrelated tokens like 'PEMRA' don't accidentally match unrelated stops.
    if len(norm) >= 3:
        matches = [stop for stop in stops if norm in stop.lower() or stop.lower() in norm]
        if matches:
            # Prefer shorter matches and prefer ones with matching case
            exact_case = [m for m in matches if text.strip() in m or m in text.strip()]
            if exact_case:
                return min(exact_case, key=len)
            return min(matches, key=len)
    
    # Stricter fuzzy fallback: high cutoff + require shared character prefix/token
    # to avoid false positives like 'PEMRA' -> 'NPA'.
    close = get_close_matches(text.lower(), [s.lower() for s in stops], n=5, cutoff=0.75)
    if close:
        # Map back to original casing. Prefer exact case match or shortest match.
        candidates = []
        for cand in close:
            for stop in stops:
                if stop.lower() == cand:
                    a = set(norm[i:i+3] for i in range(len(norm)-2))
                    b = set(stop.lower()[i:i+3] for i in range(len(stop)-2))
                    if a & b:
                        candidates.append(stop)
        
        if candidates:
            # Prefer stops where user's text appears as-is (case-sensitive substring)
            exact_match = [c for c in candidates if text.strip() in c]
            if exact_match:
                return exact_match[0]
            # Otherwise prefer shortest
            return min(candidates, key=len)
    
    return None


def _extract_stop_phrases(query: str) -> tuple[str | None, str | None, str | None]:
    """Return (source_phrase, destination_phrase, single_stop_phrase)."""
    q = query.strip()
    patterns = [
        r"from\s+(.+?)\s+to\s+(.+?)(?:[?.!]|$)",
        r"between\s+(.+?)\s+and\s+(.+?)(?:[?.!]|$)",
        r"connect\s+(.+?)\s+to\s+(.+?)(?:[?.!]|$)",
        # Fallback: bare "X to Y" without leading 'from'.
        r"^\s*([A-Za-z][\w\s\-\/\.]*?)\s+to\s+(.+?)(?:[?.!]|$)",
    ]
    for pat in patterns:
        m = re.search(pat, q, flags=re.I)
        if m:
            return m.group(1).strip(), m.group(2).strip(), None

    through = re.search(r"(?:through|goes through|leave from|from)\s+(.+?)(?:[?.!]|$)", q, flags=re.I)
    if through:
        return None, None, through.group(1).strip()
    return None, None, q


def _build_graph(df: pd.DataFrame) -> nx.DiGraph:
    G = nx.DiGraph()
    # First pass: add direct trip edges
    for (route_id, direction, trip_id), trip in df.groupby(["route_id", "direction", "trip_id"]):
        trip = trip.sort_values("stop_sequence")
        rows = list(trip.itertuples())
        for i in range(len(rows) - 1):
            u = rows[i].stop_name
            v = rows[i + 1].stop_name
            dur = _td_seconds(rows[i + 1].arrival_time - rows[i].departure_time)
            if dur < 0:
                dur += 24 * 3600
            if dur > 45 * 60:
                # Ignore any remaining extraction outliers rather than routing on bad data.
                continue
            key = (u, v)
            if G.has_edge(u, v):
                data = G[u][v]
                data["total"] += dur
                data["count"] += 1
                data["routes"].add(route_id)
                data["directions"].add(direction)
            else:
                G.add_edge(u, v, total=dur, count=1, routes={route_id}, directions={direction})
    
    # Second pass: add transfer edges at common interchange stops
    # Transfers assume ~5 minutes average waiting and interchange time
    transfer_time_sec = 5 * 60
    route_stops = {}  # (route_id, direction) -> list of stops in order
    for (route_id, direction), group in df.groupby(["route_id", "direction"]):
        first_trip = group["trip_id"].iloc[0]
        stops_list = group[group["trip_id"] == first_trip].sort_values("stop_sequence")["stop_name"].tolist()
        route_stops[(route_id, direction)] = stops_list
    
    # Find all common stops between different routes and add transfer edges
    routes_list = list(route_stops.keys())
    for i, (r1, d1) in enumerate(routes_list):
        for j, (r2, d2) in enumerate(routes_list):
            if i >= j:  # Only add edges in one direction to avoid duplicates
                continue
            stops1 = set(route_stops[(r1, d1)])
            stops2 = set(route_stops[(r2, d2)])
            common_stops = stops1 & stops2
            
            for stop in common_stops:
                # Add transfer edge: r1/r2 can connect at this stop
                # Add both directions so routes can transfer to each other
                if not G.has_edge(stop, stop):
                    G.add_edge(stop, stop, total=transfer_time_sec, count=1, routes={r1, r2}, directions={d1, d2})
    
    # Normalize edge weights
    for u, v, data in G.edges(data=True):
        data["weight"] = data["total"] / data["count"]
    return G


def _direct_options(df: pd.DataFrame, source: str, target: str) -> list[dict]:
    options = []
    for (route_id, direction, trip_id), trip in df.groupby(["route_id", "direction", "trip_id"]):
        trip = trip.sort_values("stop_sequence")
        stops = trip["stop_name"].tolist()
        if source in stops and target in stops and stops.index(source) < stops.index(target):
            srow = trip[trip["stop_name"] == source].iloc[0]
            trow = trip[trip["stop_name"] == target].iloc[0]
            dur = _td_seconds(trow["arrival_time"] - srow["departure_time"])
            if dur < 0:
                dur += 24 * 3600
            if dur <= 4 * 3600:
                options.append({
                    "route_id": route_id,
                    "direction": direction,
                    "departure": _time_of_day(srow["departure_time"]),
                    "duration": dur,
                    "trip_id": trip_id,
                })
    # Deduplicate by route/direction and keep earliest trip sample.
    best = {}
    for opt in options:
        key = (opt["route_id"], opt["direction"])
        if key not in best or opt["duration"] < best[key]["duration"]:
            best[key] = opt
    return sorted(best.values(), key=lambda x: x["duration"])


def _route_slice_duration(df: pd.DataFrame, route_id: str, direction: str, source: str, target: str) -> float | None:
    """Average travel time from source to target on one route/direction slice."""
    durations = []
    route_df = df[(df["route_id"] == route_id) & (df["direction"] == direction)]
    for _, trip in route_df.groupby("trip_id"):
        trip = trip.sort_values("stop_sequence")
        stops = trip["stop_name"].tolist()
        if source not in stops or target not in stops:
            continue
        source_idx = stops.index(source)
        target_idx = stops.index(target)
        if source_idx >= target_idx:
            continue
        srow = trip.iloc[source_idx]
        trow = trip.iloc[target_idx]
        dur = _td_seconds(trow["arrival_time"] - srow["departure_time"])
        if dur < 0:
            dur += 24 * 3600
        if dur <= 4 * 3600:
            durations.append(dur)
    if not durations:
        return None
    return sum(durations) / len(durations)


def _next_departure(df: pd.DataFrame, stop: str) -> str:
    stop_rows = df[df["stop_name"] == stop]
    if stop_rows.empty:
        return "not available"
    now = datetime.now(ZoneInfo("Asia/Karachi"))
    now_sec = now.hour * 3600 + now.minute * 60 + now.second
    times = sorted({_td_seconds(t) % (24 * 3600) for t in stop_rows["departure_time"]})
    future = [t for t in times if t >= now_sec]
    chosen = future[0] if future else times[0]
    suffix = "" if future else " (next service day)"
    return _time_of_day(pd.to_timedelta(chosen, unit="s")) + suffix


def _routes_through_stop(df: pd.DataFrame, stop: str) -> str:
    rows = df[df["stop_name"] == stop]
    if rows.empty:
        return f"I could not find '{stop}' in the route data."
    routes = rows[["route_id", "direction"]].drop_duplicates().sort_values(["route_id", "direction"])
    route_list = ", ".join(f"{r.route_id} ({r.direction})" for r in routes.itertuples())
    return f"**{stop}** is served by: {route_list}.\n\nNext available departure from this stop: **{_next_departure(df, stop)}**."



def _one_transfer_options(df: pd.DataFrame, source: str, target: str) -> list[dict]:
    """Find simple one-transfer journeys using ordered stops per route/direction."""
    patterns = []
    for (route_id, direction), group in df.groupby(["route_id", "direction"]):
        first_trip = group["trip_id"].iloc[0]
        trip = group[group["trip_id"] == first_trip].sort_values("stop_sequence")
        stops = trip["stop_name"].tolist()
        patterns.append((route_id, direction, stops))

    options = []
    for r1, d1, stops1 in patterns:
        if source not in stops1:
            continue
        source_idx = stops1.index(source)
        downstream1 = set(stops1[source_idx + 1:])
        for r2, d2, stops2 in patterns:
            if target not in stops2:
                continue
            target_idx = stops2.index(target)
            upstream2 = set(stops2[:target_idx])
            common = downstream1.intersection(upstream2)
            for transfer in common:
                # Estimate with graph edge weights along the two route slices.
                try:
                    i1, j1 = stops1.index(source), stops1.index(transfer)
                    i2, j2 = stops2.index(transfer), stops2.index(target)
                    if i1 < j1 and i2 < j2:
                        first_duration = _route_slice_duration(df, r1, d1, source, transfer)
                        second_duration = _route_slice_duration(df, r2, d2, transfer, target)
                        total_duration = None
                        if first_duration is not None and second_duration is not None:
                            total_duration = first_duration + second_duration
                        options.append({
                            "first_route": r1, "first_direction": d1,
                            "transfer": transfer,
                            "second_route": r2, "second_direction": d2,
                            "hops": (j1 - i1) + (j2 - i2),
                            "duration": total_duration,
                        })
                except ValueError:
                    pass
    # Prefer fewer stops and avoid returning many duplicates.
    dedup = {}
    for opt in options:
        key = (opt["first_route"], opt["transfer"], opt["second_route"])
        if key not in dedup or opt["hops"] < dedup[key]["hops"]:
            dedup[key] = opt
    return sorted(dedup.values(), key=lambda x: (x["duration"] is None, x["duration"] or float("inf"), x["hops"]))

def _plan_trip(df: pd.DataFrame, source: str, target: str) -> str:
    if source == target:
        return f"Your source and destination both match **{source}**. No bus transfer is needed."

    direct = _direct_options(df, source, target)
    next_dep = _next_departure(df, source)
    if direct:
        lines = [f"I found direct CDA route option(s) from **{source}** to **{target}**:"]
        for opt in direct[:3]:
            lines.append(
                f"- **{opt['route_id']} ({opt['direction']})**: approx. **{_format_seconds(opt['duration'])}**. "
                f"Sample departure from {source}: **{opt['departure']}**."
            )
        lines.append(f"\nNext available departure from **{source}**: **{next_dep}**.")
        return "\n".join(lines)

    one_transfer = _one_transfer_options(df, source, target)
    if one_transfer:
        opt = one_transfer[0]
        estimate = _format_seconds(opt["duration"]) if opt.get("duration") is not None else "not available from schedule data"
        return (
            f"I found a one-transfer CDA route from **{source}** to **{target}**.\n\n"
            f"1. Board **{opt['first_route']} ({opt['first_direction']})** at **{source}**.\n"
            f"2. Transfer at **{opt['transfer']}**.\n"
            f"3. Continue on **{opt['second_route']} ({opt['second_direction']})** to **{target}**.\n\n"
            f"**Estimated travel time:** **{estimate}**.\n"
            f"**Next available departure from {source}:** **{next_dep}**.\n"
            "This route is selected from ordered stops in routes.csv and the estimate is computed from the matching schedule segments."
        )

    G = _build_graph(df)
    if source not in G or target not in G:
        # Provide more helpful fallback suggestions
        source_routes = df[df['stop_name'] == source][['route_id', 'direction']].drop_duplicates().values
        target_routes = df[df['stop_name'] == target][['route_id', 'direction']].drop_duplicates().values
        
        source_route_list = ", ".join([f"{r} ({d})" for r, d in source_routes])
        target_route_list = ", ".join([f"{r} ({d})" for r, d in target_routes])
        
        msg = f"I found **{source}** and **{target}** in the CDA route data, but unfortunately they are not connected by the available bus routes.\n\n"
        msg += f"**{source}** is served by: {source_route_list}\n"
        msg += f"**{target}** is served by: {target_route_list}\n\n"
        msg += "These routes do not have interchange stops that would allow a transfer between them. "
        msg += "You may need to walk to a different stop or use additional transport."
        return msg
    
    try:
        path = nx.shortest_path(G, source=source, target=target, weight="weight")
    except nx.NetworkXNoPath:
        # More detailed fallback
        source_routes = df[df['stop_name'] == source][['route_id', 'direction']].drop_duplicates().values
        target_routes = df[df['stop_name'] == target][['route_id', 'direction']].drop_duplicates().values
        
        source_route_list = ", ".join([f"{r} ({d})" for r, d in source_routes])
        target_route_list = ", ".join([f"{r} ({d})" for r, d in target_routes])
        
        return (
            f"I could not find a connected route path from **{source}** to **{target}** in the extracted CDA data.\n\n"
            f"**{source}** is served by: {source_route_list}\n"
            f"**{target}** is served by: {target_route_list}\n\n"
            "These routes may not have interchange stops that create a viable journey between them. "
            "Please check the individual route maps or consider alternative destinations."
        )

    total = 0
    legs = []
    for u, v in zip(path[:-1], path[1:]):
        data = G[u][v]
        total += data["weight"]
        routes = ", ".join(sorted(data["routes"]))
        legs.append(f"{u} -> {v} ({routes}, {_format_seconds(data['weight'])})")

    # Compress route changes for transfer summary.
    route_sequence = []
    for u, v in zip(path[:-1], path[1:]):
        route_sequence.append(sorted(G[u][v]["routes"])[0])
    transfers = []
    for i in range(1, len(route_sequence)):
        if route_sequence[i] != route_sequence[i - 1]:
            transfers.append((path[i], route_sequence[i - 1], route_sequence[i]))

    transfer_text = "No route transfer detected on the shortest path."
    if transfers:
        transfer_text = "; ".join(f"transfer at **{stop}** from {a} to {b}" for stop, a, b in transfers)

    return (
        f"I found a connected path from **{source}** to **{target}**.\n\n"
        f"**Estimated travel time:** {_format_seconds(total)}\n"
        f"**Next available departure from {source}:** {next_dep}\n"
        f"**Transfer summary:** {transfer_text}\n\n"
        f"**Path:**\n" + "\n".join(f"- {leg}" for leg in legs[:12]) +
        ("\n- ..." if len(legs) > 12 else "")
    )


def generate_response(query, context=None):
    """Return a grounded response from routes.csv without requiring an external API."""
    df = load_planner_data()
    if df.empty:
        return "Route data is not available. Please run Task 1 first to generate routes.csv."

    stops = _all_stops(df)
    source_phrase, target_phrase, single_phrase = _extract_stop_phrases(query)

    if source_phrase and target_phrase:
        source = _match_stop(source_phrase, stops)
        target = _match_stop(target_phrase, stops)
        if not source or not target:
            return (
                "I could not confidently match one of those stops to the extracted CDA data.\n"
                f"Source matched: **{source or 'not found'}**\n"
                f"Destination matched: **{target or 'not found'}**"
            )
        return _plan_trip(df, source, target)

    stop = _match_stop(single_phrase or "", stops)
    if stop:
        if re.search(r"last bus|last departure|last leave", query, flags=re.I):
            rows = df[df["stop_name"] == stop]
            last = max(_td_seconds(t) % (24 * 3600) for t in rows["departure_time"])
            return f"The last scheduled departure I found from **{stop}** is **{_time_of_day(pd.to_timedelta(last, unit='s'))}**."
        return _routes_through_stop(df, stop)

    example_stops = ", ".join(stops[:8])
    return (
        "I can answer route-data questions such as 'from Khanna Pul to NUST Metro Station' or "
        "'which route goes through Faizabad'. I could not match a stop in your query. "
        f"Example stops in the dataset include: {example_stops}."
    )
