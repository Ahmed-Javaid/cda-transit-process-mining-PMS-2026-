"""
Task 6 — Personal Route Maps
============================
Generates interactive HTML maps for each team member using Folium.
"""

import os
import folium
import pandas as pd
import requests

from utils_data import load_routes_csv

# Provided by the user
TEAM_MEMBERS = [
    {
        "id": "22i-2405",
        "name": "Member 22i-2405",
        "home": "Satellite Town, Rawalpindi",
        "stop": "Faizabad",
        "stop_type": "Regular Station",
        "route_path": "Faizabad -> FR-01 -> FAST University",
        "route_ids": [("FR-01", "Forward")],
        "est_time": "37 min",
        # Approx coordinates for map centering
        "home_lat": 33.6425, "home_lon": 73.0766,
        "stop_lat": 33.6616, "stop_lon": 73.0805
    },
    {
        "id": "22i-8772",
        "name": "Member 22i-8772",
        "home": "G-10 Markaz, Islamabad",
        "stop": "G-10 Markaz",
        "stop_type": "Regular Station",
        "route_path": "G-10 Markaz -> FR-07 -> NUST Metro Station -> FR-01 -> FAST University",
        "route_ids": [("FR-07", "Forward"), ("FR-01", "Forward")],
        "transfer_stops": [{"name": "NUST Metro Station", "lat": 33.6478, "lon": 72.9909}],
        "est_time": "28 min",
        "home_lat": 33.6766, "home_lon": 73.0033,
        "stop_lat": 33.6766, "stop_lon": 73.0033
    },
    {
        "id": "22i-2717",
        "name": "Member 22i-2717",
        "home": "Bahria Town Phase 7, Rawalpindi",
        "stop": "T- Chowk",
        "stop_type": "Regular Station",
        "route_path": "T-Chowk -> FR-15 -> Khanna Pul -> FR-01 -> FAST University",
        "route_ids": [("FR-15", "Forward"), ("FR-01", "Forward")],
        "transfer_stops": [{"name": "Khanna Pul", "lat": 33.6214, "lon": 73.1105}],
        "est_time": "86 min",
        "home_lat": 33.5230, "home_lon": 73.0820,
        "stop_lat": 33.5246, "stop_lon": 73.1622
    },
    {
        "id": "22i-2530",
        "name": "Member 22i-2530",
        "home": "PWD Housing Society, Islamabad",
        "stop": "PWD Housing Society",
        "stop_type": "Regular Station",
        "route_path": "PWD Housing Society -> FR-15 -> Khanna Pul -> FR-01 -> FAST University",
        "route_ids": [("FR-15", "Forward"), ("FR-01", "Forward")],
        "transfer_stops": [{"name": "Khanna Pul", "lat": 33.6214, "lon": 73.1105}],
        "est_time": "65 min",
        "home_lat": 33.5760, "home_lon": 73.1360,
        "stop_lat": 33.5760, "stop_lon": 73.1360
    }
]

# FAST University coordinates
FAST_LAT = 33.6552
FAST_LON = 73.0152

MAPS_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "maps")
CSV_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "routes.csv")
OSRM_BASE = "https://router.project-osrm.org"


def _route_geometry(points, profile="driving"):
    """Return road-following coordinates for a list of [lat, lon] points.

    Falls back to the original points if the public routing service is unavailable.
    """
    if not points or len(points) < 2:
        return points

    coords = ";".join(f"{lon},{lat}" for lat, lon in points)
    url = f"{OSRM_BASE}/route/v1/{profile}/{coords}"
    params = {"overview": "full", "geometries": "geojson", "steps": "false"}

    try:
        resp = requests.get(url, params=params, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        routes = data.get("routes", [])
        if not routes:
            return points
        geometry = routes[0].get("geometry", {})
        coords = geometry.get("coordinates", [])
        # GeoJSON returns [lon, lat]; Folium expects [lat, lon].
        return [[lat, lon] for lon, lat in coords]
    except Exception:
        return points


def _dedupe_consecutive(points):
    """Remove repeated adjacent coordinates so polylines render cleanly."""
    cleaned = []
    for pt in points:
        if not cleaned or cleaned[-1] != pt:
            cleaned.append(pt)
    return cleaned


def _load_route_stops():
    """Return a dict {(route_id, direction): [stop1, stop2, ...]} from the cleaned routes.csv."""
    df = load_routes_csv(CSV_PATH, as_timedelta=False)
    if df.empty:
        return {}
    cache = {}
    for (r_id, direction), group in df.groupby(['route_id', 'direction']):
        sample_trip = group['trip_id'].iloc[0]
        trip_df = group[group['trip_id'] == sample_trip].sort_values('stop_sequence')
        cache[(r_id, direction)] = trip_df['stop_name'].tolist()
    return cache


def _feeder_routes_for_stop(stop_name):
    """Return sorted unique route_ids that serve the given stop (case/space tolerant)."""
    df = load_routes_csv(CSV_PATH, as_timedelta=False)
    if df.empty or not stop_name:
        return []
    target = stop_name.strip().lower()
    matches = df[df['stop_name'].str.strip().str.lower() == target]
    if matches.empty:
        # Fallback: substring match for minor naming variations.
        matches = df[df['stop_name'].str.lower().str.contains(target, na=False)]
    return sorted(matches['route_id'].dropna().unique().tolist())


def generate_maps():
    """Generate Folium map for each member."""
    os.makedirs(MAPS_DIR, exist_ok=True)
    generated_files = {}

    route_stops = _load_route_stops()

    for member in TEAM_MEMBERS:
        # Center map on the nearest stop with a tight zoom for stop-level detail.
        m = folium.Map(
            location=[member["stop_lat"], member["stop_lon"]],
            zoom_start=13,
        )

        # Feeder routes serving the stop (matches rubric example "Feeder Routes (n): ...").
        feeders = _feeder_routes_for_stop(member["stop"])
        feeder_html = (
            f"<b>Feeder Routes ({len(feeders)}):</b> {', '.join(feeders)}"
            if feeders else "<b>Feeder Routes:</b> none found in dataset"
        )

        # Build full ordered stop list for each route used (route tracing per rubric).
        stop_list_html = ""
        for r_id, direction in member.get("route_ids", []):
            stops = route_stops.get((r_id, direction), [])
            if stops:
                stop_list_html += (
                    f"<b>Route {r_id} ({direction}):</b><br>"
                    + " &rarr; ".join(stops)
                    + "<br><br>"
                )

        # FAST University marker
        folium.Marker(
            [FAST_LAT, FAST_LON],
            popup=folium.Popup("<b>FAST University</b><br>Origin", max_width=220),
            tooltip="FAST University",
            icon=folium.Icon(color="green", icon="university", prefix="fa")
        ).add_to(m)

        # Nearest CDA stop marker — popup mirrors the rubric example.
        stop_popup_html = (
            f"<div style='font-size:13px;'>"
            f"<b>{member['stop']} Stop</b><br>"
            f"<i>{member.get('stop_type', 'Regular Station')}</i><br><br>"
            f"{feeder_html}<br><br>"
            f"<b>Member:</b> {member['name']}<br>"
            f"<b>Home:</b> {member['home']}<br>"
            f"<b>Route:</b> {member['route_path']}<br>"
            f"<b>Est. Time:</b> {member['est_time']}"
            f"</div>"
        )
        folium.Marker(
            [member["stop_lat"], member["stop_lon"]],
            popup=folium.Popup(stop_popup_html, max_width=320),
            tooltip=f"{member['stop']} Stop",
            icon=folium.Icon(color="blue", icon="bus", prefix="fa")
        ).add_to(m)

        # Home marker
        folium.Marker(
            [member["home_lat"], member["home_lon"]],
            popup=folium.Popup(
                f"<b>{member['name']}</b><br><b>Home:</b> {member['home']}",
                max_width=240
            ),
            tooltip=f"Home: {member['home']}",
            icon=folium.Icon(color="red", icon="home", prefix="fa")
        ).add_to(m)

        # Transfer markers make the personal route trace explicit on the map.
        transfer_points = []
        for transfer in member.get("transfer_stops", []):
            transfer_points.append([transfer["lat"], transfer["lon"]])
            folium.Marker(
                [transfer["lat"], transfer["lon"]],
                popup=folium.Popup(f"<b>Transfer:</b> {transfer['name']}", max_width=220),
                tooltip=f"Transfer: {transfer['name']}",
                icon=folium.Icon(color="orange", icon="exchange", prefix="fa")
            ).add_to(m)

        # Walk/access line from home to the nearest stop (dashed = walking leg).
        access_points = _route_geometry(
            [[member["home_lat"], member["home_lon"]], [member["stop_lat"], member["stop_lon"]]],
            profile="driving",
        )
        folium.PolyLine(
            _dedupe_consecutive(access_points),
            color="red", weight=3, opacity=0.7, dash_array="6,8",
            tooltip=f"Walk/access to {member['stop']}"
        ).add_to(m)

        # Bus leg from nearest stop to FAST with transfer waypoints where applicable.
        bus_points = [[member["stop_lat"], member["stop_lon"]]] + transfer_points + [[FAST_LAT, FAST_LON]]
        bus_route_points = _route_geometry(bus_points, profile="driving")
        folium.PolyLine(
            _dedupe_consecutive(bus_route_points),
            color="blue", weight=4, opacity=0.85,
            popup=folium.Popup(
                f"<b>Member:</b> {member['name']}<br>"
                f"<b>Route:</b> {member['route_path']}<br>"
                f"<b>Est. Time:</b> {member['est_time']}<br><br>"
                f"{stop_list_html}",
                max_width=480
            ),
            tooltip=member['route_path']
        ).add_to(m)

        # Auto-fit bounds so home, stop, and FAST are all visible.
        all_points = [[FAST_LAT, FAST_LON], [member["stop_lat"], member["stop_lon"]], [member["home_lat"], member["home_lon"]]] + transfer_points
        m.fit_bounds([
            [min(point[0] for point in all_points) - 0.005, min(point[1] for point in all_points) - 0.005],
            [max(point[0] for point in all_points) + 0.005, max(point[1] for point in all_points) + 0.005],
        ])

        map_path = os.path.join(MAPS_DIR, f"map_{member['id']}.html")
        m.save(map_path)
        generated_files[member['id']] = map_path

    return generated_files


def get_member_data():
    return TEAM_MEMBERS


if __name__ == "__main__":
    generate_maps()
