"""
Task 3 — Process Discovery Helper
=================================
Provides functions to load the event log and generate process maps
using PM4Py and NetworkX, suitable for visualization in Streamlit.
"""

import os
import pandas as pd
try:
    import pm4py
except Exception:
    pm4py = None
import networkx as nx
from datetime import timedelta
from utils_data import load_routes_csv

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
CSV_PATH = os.path.join(DATA_DIR, "routes.csv")
XES_PATH = os.path.join(DATA_DIR, "event_log.xes")

def load_data():
    """Load cleaned route data with corrected stop names and monotonic times."""
    return load_routes_csv(CSV_PATH, as_timedelta=True)

def get_routes(df):
    """Get list of unique routes."""
    return sorted(df['route_id'].unique().tolist())

def generate_process_graph(df, route_id=None):
    """
    Generate a NetworkX directed graph representing the process map.
    Nodes = Stops
    Edges = Transitions
    """
    G = nx.DiGraph()
    
    if route_id and route_id != "All Routes":
        # Filter for specific route
        df_filtered = df[df['route_id'] == route_id].copy()
    else:
        df_filtered = df.copy()
        
    if df_filtered.empty:
        return G
        
    # Process trip by trip to find transitions
    grouped = df_filtered.groupby(['route_id', 'direction', 'trip_id'])
    
    edge_data = {} # (source, target): {'count': 0, 'total_time': timedelta, 'route_ids': set()}
    node_data = {} # stop_name: {'count': 0, 'route_ids': set()}
    
    for _, trip_df in grouped:
        trip_df = trip_df.sort_values('stop_sequence')
        
        # Stops in order
        stops = trip_df['stop_name'].tolist()
        arr_times = trip_df['arrival_time'].tolist()
        dep_times = trip_df['departure_time'].tolist()
        r_id = trip_df['route_id'].iloc[0]
        
        # Record node occurrences
        for stop in stops:
            if stop not in node_data:
                node_data[stop] = {'count': 0, 'route_ids': set()}
            node_data[stop]['count'] += 1
            node_data[stop]['route_ids'].add(r_id)
            
        # Record transitions (edges)
        for i in range(len(stops) - 1):
            source = stops[i]
            target = stops[i+1]
            
            # Transition time = next arrival - current departure
            # Note: Handle day crossing if necessary (though rare in bus schedules)
            t_diff = arr_times[i+1] - dep_times[i]
            if t_diff.total_seconds() < 0:
                t_diff += timedelta(days=1)
                
            edge = (source, target)
            if edge not in edge_data:
                edge_data[edge] = {'count': 0, 'total_time': timedelta(), 'route_ids': set()}
                
            edge_data[edge]['count'] += 1
            edge_data[edge]['total_time'] += t_diff
            edge_data[edge]['route_ids'].add(r_id)
            
    # Build NetworkX graph
    for stop, data in node_data.items():
        G.add_node(stop, 
                  label=stop, 
                  count=data['count'], 
                  routes=", ".join(sorted(data['route_ids'])),
                  title=f"{stop}\nFrequency: {data['count']}\nRoutes: {', '.join(sorted(data['route_ids']))}")
                  
    for (u, v), data in edge_data.items():
        avg_time = data['total_time'] / data['count']
        
        # Format average time like "1 min 45 sec"
        total_sec = int(avg_time.total_seconds())
        mins = total_sec // 60
        secs = total_sec % 60
        time_str = ""
        if mins > 0:
            time_str += f"{mins} min "
        time_str += f"{secs} sec"
        if time_str.strip() == "0 sec":
            time_str = "< 1 sec"
            
        label = time_str.strip()
        
        # For the assignment requirement: "PAEC -> IMC = 1 min 45 sec"
        # We'll just put the time on the edge, the UI will handle the rest
        
        G.add_edge(u, v, 
                  label=label, 
                  count=data['count'],
                  avg_time_sec=total_sec,
                  routes=", ".join(sorted(data['route_ids'])),
                  title=f"Transition: {u} → {v}\nAvg Time: {label}\nFrequency: {data['count']} cases\nRoutes: {', '.join(sorted(data['route_ids']))}")
                  
    return G

def generate_pm4py_dfg(df, route_id=None):
    """
    Alternative using pm4py (if strictly needed).
    Returns DFG dictionary and start/end activities.
    """
    if pm4py is None or not os.path.exists(XES_PATH):
        return None, None, None
        
    log = pm4py.read_xes(XES_PATH)
    
    if route_id and route_id != "All Routes":
        log = pm4py.filter_log(lambda t: any(e['org:resource'] == route_id for e in t), log)
        
    dfg, start_activities, end_activities = pm4py.discover_dfg(log)
    return dfg, start_activities, end_activities
