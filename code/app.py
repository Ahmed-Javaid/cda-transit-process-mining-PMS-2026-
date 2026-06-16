"""
Main Streamlit Application for CDA Transit Process Mining
========================================================
Integrates Tasks 3, 4, 5, and 6 into a cohesive interactive GUI.
"""

import os
import streamlit as st
import streamlit.components.v1 as components
from streamlit_agraph import agraph, Node, Edge, Config
import pandas as pd

# Import our task modules
import task3_process_discovery as t3
import task4_analytics as t4
import task5_ai_planner as t5
import task6_personal_routes as t6

# Set page config
st.set_page_config(
    page_title="CDA Transit Process Mining",
    page_icon="🚌",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ─── Data Loading ─────────────────────────────────────────────────────────────

@st.cache_data
def load_all_data():
    df = t3.load_data()
    routes = t3.get_routes(df)
    return df, routes

# Initialize data
df, all_routes = load_all_data()

# Check if data exists
if df.empty:
    st.error("⚠️ Data not found! Please ensure you have run Task 1 (Data Extraction) first.")
    st.stop()

# Build summary context for AI (cached)
@st.cache_data
def get_ai_context():
    return t5.get_context_summary()

ai_context = get_ai_context()

# ─── Sidebar Config ───────────────────────────────────────────────────────────

st.sidebar.title("🚌 CDA Transit Mining")
st.sidebar.markdown("Analyze Islamabad's public transport network.")

st.sidebar.header("Filter & Controls")
# Task 3b: Route Filter
route_options = ["All Routes"] + all_routes
selected_route = st.sidebar.selectbox("Select Route (Task 3b)", route_options)

st.sidebar.header("Bottleneck Threshold")
# Task 4b: Threshold Slider
threshold_min = st.sidebar.slider("Threshold (minutes)", 0, 30, 5)
threshold_sec = threshold_min * 60

# ─── Main Application Logic ───────────────────────────────────────────────────

# 1. Generate Process Graph based on filter
G = t3.generate_process_graph(df, selected_route)

# 2. Compute Throughput Stats (Task 4a)
avg_t, min_t, max_t = t4.compute_throughput_stats(df, selected_route)

# 3. Detect Bottlenecks (Task 4b)
bottlenecks = t4.find_bottlenecks(G, threshold_sec)

# ─── UI Layout ────────────────────────────────────────────────────────────────

tab_map, tab_analytics, tab_ai, tab_team = st.tabs([
    "📍 Process Map (Task 3)", 
    "📊 Analytics (Task 4)", 
    "🤖 AI Planner (Task 5)",
    "🗺️ Team Routes (Task 6)"
])

# ----- TAB 1: Process Map -----
with tab_map:
    st.header(f"Process Map: {selected_route}")
    
    col1, col2 = st.columns([3, 1])
    
    with col1:
        if G.number_of_nodes() == 0:
            st.warning("No data found for this selection.")
        else:
            # Convert NetworkX to AGraph format
            nodes = []
            edges = []
            
            for u, data in G.nodes(data=True):
                nodes.append(Node(
                    id=u, 
                    label=u, 
                    size=25,
                    title=data.get('title', u)
                ))
                
            for u, v, data in G.edges(data=True):
                # Task 4b: Highlight bottleneck edges in red
                is_bottleneck = data.get('avg_time_sec', 0) > threshold_sec
                color = "#FF0000" if is_bottleneck else "#2b7ce9"
                width = 3 if is_bottleneck else 1
                
                # Task 3c & 3d: Edge labels (duration and frequency)
                edges.append(Edge(
                    source=u, 
                    target=v, 
                    label=data.get('label', ''),
                    title=data.get('title', ''),
                    color=color,
                    width=width
                ))
                
            config = Config(
                width="100%",
                height=600,
                directed=True, 
                physics=True, 
                hierarchical=False,
                groups={}
            )
            
            # Render graph
            agraph(nodes=nodes, edges=edges, config=config)
            
    with col2:
        st.subheader("Map Legend")
        st.markdown("""
        - **Nodes (🔵):** Bus Stops
        - **Edges (➔):** Transitions between stops
        - **Edge Label:** Average transition time (Task 3c)
        - **Red Edges (🔴):** Bottlenecks (Task 4b)
        - *Hover over nodes/edges for full details*
        """)

        st.subheader("Stats Overview")
        st.metric("Total Stops", G.number_of_nodes())
        st.metric("Total Transitions", G.number_of_edges())

        st.subheader("Case Frequency — Top 10 Transitions (Task 3d)")
        if G.number_of_edges() > 0:
            edge_rows = [
                {"Transition": f"{u} → {v}", "Cases": d.get('count', 0), "Avg Time": d.get('label', '')}
                for u, v, d in G.edges(data=True)
            ]
            freq_df = pd.DataFrame(edge_rows).sort_values("Cases", ascending=False).head(10).reset_index(drop=True)
            st.dataframe(freq_df, width='stretch', hide_index=True)


# ----- TAB 2: Analytics -----
with tab_analytics:
    st.header("Performance & Bottleneck Analytics")
    
    st.subheader("Throughput Time per Trip (Task 4a)")
    if avg_t:
        col1, col2, col3 = st.columns(3)
        col1.metric("Average Trip Duration", avg_t)
        col2.metric("Minimum Trip Duration", min_t)
        col3.metric("Maximum Trip Duration", max_t)
    else:
        st.info("No completed trips found for this selection.")
        
    st.divider()
        
    st.subheader(f"Bottleneck Summary (Threshold: > {threshold_min} min)")
    if bottlenecks:
        st.warning(f"Found {len(bottlenecks)} bottleneck transitions!")
        
        # Display top 3 bottlenecks
        st.markdown("### Top 3 Slowest Transitions")
        for i, b in enumerate(bottlenecks[:3]):
            st.error(f"**#{i+1}: {b['source']} ➔ {b['target']}**  \n⏱️ Avg Time: {b['label']} (Occurred {b['count']} times)")
            
        # Display all in table
        with st.expander("View All Bottlenecks"):
            b_df = pd.DataFrame(bottlenecks)
            st.dataframe(b_df[['source', 'target', 'label', 'count']])
    else:
        st.success(f"No bottlenecks detected above {threshold_min} minutes.")


# ----- TAB 3: AI Planner -----
with tab_ai:
    st.header("Agentic AI Trip Planner")
    st.markdown("Ask questions in natural language about the CDA bus network.")
    
    # Initialize chat history
    if "messages" not in st.session_state:
        st.session_state.messages = []

    # Display chat messages from history on app rerun
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    # React to user input
    if prompt := st.chat_input("E.g., I have to travel from Khanna Pul to NUST..."):
        # Display user message
        st.chat_message("user").markdown(prompt)
        st.session_state.messages.append({"role": "user", "content": prompt})
        
        # Get AI response
        with st.spinner("Thinking..."):
            response = t5.generate_response(prompt, ai_context)
            
        # Display AI response
        with st.chat_message("assistant"):
            st.markdown(response)
        st.session_state.messages.append({"role": "assistant", "content": response})


# ----- TAB 4: Team Routes -----
with tab_team:
    st.header("Personal Route Maps (Bonus Task 6)")
    
    members = t6.get_member_data()
    selected_member = st.selectbox(
        "Select Team Member", 
        options=members, 
        format_func=lambda x: f"{x['id']} - {x['home']}"
    )
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown(f"**Member:** {selected_member.get('name', selected_member['id'])}")
        st.markdown(f"**Student ID:** {selected_member['id']}")
        st.markdown(f"**Home Area:** {selected_member['home']}")
        st.markdown(f"**Nearest CDA Stop:** {selected_member['stop']}")
        st.markdown(f"**Route Details:** {selected_member['route_path']}")
        st.markdown(f"**Est. Travel Time:** {selected_member['est_time']}")
        
    with col2:
        # Generate all maps
        maps = t6.generate_maps()
        map_path = maps[selected_member['id']]
        
        # Display the HTML map
        with open(map_path, 'r') as f:
            html_data = f.read()
        components.html(html_data, height=500)
