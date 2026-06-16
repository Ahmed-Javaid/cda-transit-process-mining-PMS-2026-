"""
Task 4 — Performance & Bottleneck Analytics
===========================================
Functions for throughput time calculations and bottleneck detection.
"""

import pandas as pd
from datetime import timedelta

def compute_throughput_stats(df, route_id=None):
    """
    Compute average, min, and max throughput time per trip.
    Ttotal = t_last_departure - t_first_arrival
    """
    if df.empty:
        return None, None, None
        
    if route_id and route_id != "All Routes":
        df_filtered = df[df['route_id'] == route_id].copy()
    else:
        df_filtered = df.copy()
        
    if df_filtered.empty:
        return None, None, None
        
    trip_durations = []
    
    grouped = df_filtered.groupby(['route_id', 'direction', 'trip_id'])
    for _, trip_df in grouped:
        trip_df = trip_df.sort_values('stop_sequence')
        
        first_arrival = trip_df['arrival_time'].iloc[0]
        last_departure = trip_df['departure_time'].iloc[-1]
        
        duration = last_departure - first_arrival
        if duration.total_seconds() < 0:
            duration += timedelta(days=1)
            
        trip_durations.append(duration.total_seconds())
        
    if not trip_durations:
        return None, None, None
        
    avg_sec = sum(trip_durations) / len(trip_durations)
    min_sec = min(trip_durations)
    max_sec = max(trip_durations)
    
    def format_sec(s):
        m = int(s) // 60
        sec = int(s) % 60
        return f"{m} min {sec} sec"
        
    return format_sec(avg_sec), format_sec(min_sec), format_sec(max_sec)

def find_bottlenecks(G, threshold_sec):
    """
    Identify bottleneck edges where avg_time > threshold.
    Returns list of top bottlenecks sorted by duration.
    """
    bottlenecks = []
    
    for u, v, data in G.edges(data=True):
        avg_time = data.get('avg_time_sec', 0)
        
        if avg_time > threshold_sec:
            bottlenecks.append({
                'source': u,
                'target': v,
                'avg_time_sec': avg_time,
                'label': data.get('label', ''),
                'count': data.get('count', 0)
            })
            
    # Sort by longest duration first
    bottlenecks.sort(key=lambda x: x['avg_time_sec'], reverse=True)
    return bottlenecks
