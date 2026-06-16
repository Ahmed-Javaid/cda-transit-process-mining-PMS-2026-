# 🚌 CDA Transit Process Mining & AI Trip Planner

> **Course:** Process Mining & Simulation (PMS) — Semester 6  
> **University:** FAST-NUCES, Islamabad  
> **Team:** 22i-2405 · 22i-8772 · 22i-2717 · 22i-2530

---

A full-stack **process mining** system applied to the **CDA (Capital Development Authority)** public bus network of Islamabad/Rawalpindi. The project extracts real timetable data from official PDFs, constructs a standards-compliant XES event log, discovers the transit process map, detects performance bottlenecks, and powers a natural-language **AI trip planner** — all presented through an interactive **Streamlit** web dashboard.

---

## 📋 Table of Contents

1. [Project Overview](#-project-overview)
2. [Architecture & Pipeline](#-architecture--pipeline)
3. [Features](#-features)
4. [Screenshots](#-screenshots)
5. [Project Structure](#-project-structure)
6. [Dataset](#-dataset)
7. [Setup & Installation](#-setup--installation)
8. [How to Run](#-how-to-run)
9. [Task Breakdown](#-task-breakdown)
10. [Team Members](#-team-members)

---

## 🔍 Project Overview

This project applies end-to-end **process mining** techniques to a real-world public transport dataset. The CDA operates a metro bus network across Islamabad and Rawalpindi; we selected **8 forward-direction routes** (FR-01, FR-03A, FR-04, FR-05, FR-06, FR-07, FR-09, FR-15) that collectively cover all four team members' home areas and provide rich, diverse process-mining data.

### Key Facts (from the extracted dataset)
| Metric | Value |
|--------|-------|
| Routes processed | 8 (Forward direction) |
| Total trips (cases) | 616 |
| Total stop-events | 11,633 |
| Unique bus stops | ~200+ |
| Event log format | XES 1.0 (IEEE standard) |
| Average trip duration | ~40 minutes |
| Identified bottlenecks | 18 slow transitions (> 5 min threshold) |

---

## 🏗️ Architecture & Pipeline

```
CDA Website (PDFs)
        │
        ▼
┌─────────────────────┐
│  Task 1: Data       │  ← Downloads PDFs, parses timetables,
│  Extraction         │    produces routes.csv (stop-level records)
└─────────────────────┘
        │  routes.csv
        ▼
┌─────────────────────┐
│  Task 2: XES        │  ← Converts CSV → IEEE XES event log
│  Event Log          │    (case = trip, event = stop arrival)
└─────────────────────┘
        │  event_log.xes
        ▼
┌──────────────────────────────────────────────┐
│              Streamlit Dashboard             │
│  ┌──────────┐ ┌──────────┐ ┌─────────────┐  │
│  │ Task 3   │ │ Task 4   │ │   Task 5    │  │
│  │ Process  │ │Analytics │ │  AI Trip    │  │
│  │Discovery │ │& Bottle- │ │  Planner   │  │
│  │          │ │  necks   │ │             │  │
│  └──────────┘ └──────────┘ └─────────────┘  │
│  ┌──────────────────────────────────────┐    │
│  │ Task 6: Personal Route Maps (Bonus)  │    │
│  └──────────────────────────────────────┘    │
└──────────────────────────────────────────────┘
```

---

## ✨ Features

### 📍 Task 3 — Interactive Process Map
- Directly-Follows Graph (DFG) built from the XES event log using **PM4Py** and **NetworkX**
- Filter by individual route or view the full network
- **Edge labels** show average transition time between stops
- **Case frequency** shown as a sortable table of top 10 transitions
- Interactive physics-based graph rendered with `streamlit-agraph`

### 📊 Task 4 — Performance & Bottleneck Analytics
- **Throughput time** per trip: average, minimum, and maximum trip duration
- **Bottleneck detection** with a configurable threshold slider (0–30 minutes)
- Bottleneck edges highlighted in **red** on the process map
- Top 3 slowest transitions displayed as error cards; full list in expandable table

### 🤖 Task 5 — Agentic AI Trip Planner
- Fully **data-grounded**, no external API key required
- Natural language query parsing with fuzzy stop-name matching
- Finds **direct routes** and **one-transfer journeys** from the schedule data
- Falls back to **Dijkstra shortest-path** on a weighted stop graph for multi-transfer routes
- Reports next scheduled departure time (relative to current Pakistan time)
- Example queries:
  - *"I have to travel from Khanna Pul to NUST Metro Station"*
  - *"Which route goes through Faizabad?"*
  - *"Last bus from G-10 Markaz?"*

### 🗺️ Task 6 — Personal Route Maps (Bonus)
- **Folium interactive maps** for each of the 4 team members
- Shows home location, nearest CDA stop, transfer points, and FAST University
- Walking leg (dashed red line) + bus leg (solid blue line) rendered using **OSRM road routing**
- Clickable markers with feeder-route lists and estimated travel times

---

## 📸 Screenshots

### Process Map — All Routes
![Process Map Overview](report/figures/process_map_overview.png)

### GUI — Analytics & Bottleneck Detection
![Analytics Tab](report/figures/gui_analytics.png)

### GUI — AI Trip Planner
![AI Planner Tab](report/figures/gui_ai_planner.png)

### GUI — Personal Route Maps
![Team Routes Tab](report/figures/gui_team_routes.png)

### Task 2 — XES Log Validation (PM4Py)
![XES Validation](report/figures/task2_xes_validation.png)

---

## 📂 Project Structure

```
📦 22i-2405-B_22i-8772-A_22i-2717-B_22i-2530-A/
│
├── 📄 README.md
│
├── 📁 code/                          # All Python source code
│   ├── app.py                        # Main Streamlit dashboard (Tasks 3–6)
│   ├── task1_data_extraction.py      # PDF download & CSV generation
│   ├── task2_xes_generation.py       # XES event log construction & validation
│   ├── task3_process_discovery.py    # Process graph (DFG) generation
│   ├── task4_analytics.py            # Throughput & bottleneck analytics
│   ├── task5_ai_planner.py           # Agentic natural-language trip planner
│   ├── task6_personal_routes.py      # Personal Folium route maps
│   ├── utils_data.py                 # Shared data cleaning & loading helpers
│   ├── requirements.txt              # Python dependencies
│   └── dev_tools/                    # Report-generation & verification utilities
│       ├── explore_pdf.py
│       ├── generate_clean_submission_pdf.py
│       ├── generate_clean_submission_report.py
│       ├── generate_requirements_verification_docx.py
│       ├── generate_submission_report.py
│       └── verify_xes_with_pm4py.py
│
├── 📁 data/                          # Data files (pre-generated)
│   ├── routes.csv                    # Structured timetable data (~800 KB)
│   ├── event_log.xes                 # XES event log (~8 MB, 616 traces)
│   ├── pdfs/                         # Downloaded CDA route PDFs
│   └── maps/                         # Generated Folium HTML maps per member
│       ├── map_22i-2405.html
│       ├── map_22i-8772.html
│       ├── map_22i-2717.html
│       └── map_22i-2530.html
│
├── 📁 docs/                          # Reference documents
│   ├── PMS_Project.pdf               # Original assignment specification
│   └── Transit-Map-Islamabad-V-08.pdf  # Official CDA transit map
│
└── 📁 report/                        # Final submission report
    ├── CDA_Transit_Report.pdf
    ├── CDA_Transit_Report.docx
    └── figures/                      # Screenshots & diagrams used in report
        ├── process_map_overview.png
        ├── task2_xes_validation.png
        ├── gui_process_map.png
        ├── gui_analytics.png
        ├── gui_ai_planner.png
        ├── gui_team_routes.png
        ├── task6_map_22i-2405.png
        ├── task6_map_22i-8772.png
        ├── task6_map_22i-2717.png
        └── task6_map_22i-2530.png
```

---

## 📊 Dataset

### Routes Selected
| Route ID | Description | Coverage |
|----------|-------------|----------|
| FR-01 | Rawalpindi ↔ FAST/NUST corridor | Members 22i-2405, 22i-8772 |
| FR-03A | Rawalpindi network extension | General coverage |
| FR-04 | Islamabad CBD | City centre routes |
| FR-05 | Inter-city transport | Cross-city connections |
| FR-06 | City centre routes | Urban core |
| FR-07 | Islamabad northern corridor | Member 22i-8772 |
| FR-09 | Network diversity | Additional stops |
| FR-15 | Southern Rawalpindi | Members 22i-2717, 22i-2530 |

> **Data source:** Official CDA timetable PDFs from [cda.gov.pk](https://cda.gov.pk)  
> **Pre-generated data** is already committed — you do **not** need to re-run Task 1 or Task 2 unless you want to regenerate from source.

### `routes.csv` Schema
| Column | Description |
|--------|-------------|
| `route_id` | Route identifier (e.g., `FR-01`) |
| `direction` | `Forward` |
| `trip_id` | Unique trip identifier |
| `start_time` | Trip departure time from first stop |
| `stop_sequence` | Ordered stop index within the trip |
| `stop_name` | Name of the bus stop |
| `arrival_time` | Arrival time at stop (`HH:MM:SS`) |
| `departure_time` | Departure time from stop (`HH:MM:SS`) |

---

## ⚙️ Setup & Installation

### Prerequisites
- **Python 3.9+** (Python 3.11 recommended)
- `pip` package manager

### Installation

```bash
# 1. Clone the repository
git clone <your-repo-url>
cd 22i-2405-B_22i-8772-A_22i-2717-B_22i-2530-A

# 2. (Recommended) Create a virtual environment
python -m venv venv

# On Windows:
venv\Scripts\activate

# On macOS/Linux:
source venv/bin/activate

# 3. Install dependencies
pip install -r code/requirements.txt
```

### Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| `streamlit` | ≥1.30.0 | Interactive web dashboard |
| `pm4py` | ≥2.7.0 | Process mining & XES file handling |
| `pdfplumber` | ≥0.11.0 | PDF text extraction |
| `requests` | ≥2.31.0 | PDF download from CDA website |
| `networkx` | ≥3.2 | Graph construction & shortest-path routing |
| `pandas` | ≥2.1.0 | Data manipulation |
| `folium` | ≥0.15.0 | Interactive map generation |
| `pyvis` | ≥0.3.2 | Graph visualisation utilities |
| `streamlit-agraph` | ≥0.0.45 | Interactive graph rendering in Streamlit |
| `lxml` | ≥5.1.0 | XML processing for XES |

---

## 🚀 How to Run

### Option A — Launch the Dashboard (Recommended)

The pre-generated data files (`routes.csv` and `event_log.xes`) are already included. Simply launch the Streamlit app:

```bash
streamlit run code/app.py
```

Open your browser at **http://localhost:8501** to access the dashboard.

---

### Option B — Full Pipeline (Regenerate Data from Scratch)

> ⚠️ Requires an active internet connection to download CDA PDFs. SSL verification is disabled for the CDA government website.

**Step 1:** Download & parse CDA route PDFs → generate `routes.csv`
```bash
python code/task1_data_extraction.py
```

**Step 2:** Convert `routes.csv` → XES event log
```bash
python code/task2_xes_generation.py
```

**Step 3:** Launch the dashboard
```bash
streamlit run code/app.py
```

---

### Using the Dashboard

| Tab | Task | What to do |
|-----|------|------------|
| 📍 **Process Map** | Task 3 | Select a route from the sidebar dropdown. Hover over nodes/edges for details. Red edges = bottlenecks. |
| 📊 **Analytics** | Task 4 | Adjust the "Bottleneck Threshold" slider (0–30 min). View trip duration metrics and slowest transitions. |
| 🤖 **AI Planner** | Task 5 | Type a natural-language query like *"from Faizabad to FAST University"* and press Enter. |
| 🗺️ **Team Routes** | Task 6 | Select a team member from the dropdown to view their personalised route map. |

---

## 📝 Task Breakdown

### Task 1 — Data Extraction (`task1_data_extraction.py`)
- **What:** Downloads 8 CDA route PDFs from the official website using `requests`. Parses each PDF with `pdfplumber` to extract trip IDs, stop names, arrival times, and departure times.
- **Challenge:** CDA PDFs have OCR artifacts (e.g., `Hospita1l7:08:20` where a digit from a time code merges with a stop name). Custom regex logic (`fix_merged_time`) and the shared `utils_data.clean_stop_name()` resolve these.
- **Output:** `data/routes.csv` with 11,633 records across 616 trips.

### Task 2 — XES Event Log (`task2_xes_generation.py`)
- **What:** Transforms the CSV into an IEEE XES 1.0-compliant event log. Each **trace** = one bus trip; each **event** = one stop arrival.
- **Design:** Uses PM4Py if available; falls back to a pure-Python XML writer for lightweight environments. Timestamps are localised to `Asia/Karachi` (UTC+5).
- **Output:** `data/event_log.xes` (~8 MB), validated to contain 616 traces and 11,633 events.

### Task 3 — Process Discovery (`task3_process_discovery.py`)
- **What:** Builds a Directly-Follows Graph (DFG) using NetworkX. Nodes = bus stops; directed edges = transitions. Edge weight = average inter-stop travel time.
- **Filter:** Route-level filtering lets you isolate any single route's process map.
- **Integration:** The graph is rendered interactively in `app.py` via `streamlit-agraph`.

### Task 4 — Analytics & Bottlenecks (`task4_analytics.py`)
- **What:** Computes per-trip throughput time (last departure − first arrival). Identifies bottleneck edges where the average transition time exceeds the user-configurable threshold.
- **Key finding:** Top bottleneck — **Shakarparian Park → Rawal Town** at 13 min 10 sec average (9 occurrences).

### Task 5 — AI Trip Planner (`task5_ai_planner.py`)
- **What:** Deterministic, data-grounded query engine for natural-language route queries. No external LLM API required.
- **Pipeline:**
  1. Extract source/destination phrases via regex patterns
  2. Fuzzy-match stop names against the full stop list (aliases + substring + `difflib`)
  3. Search for direct routes first
  4. Fall back to one-transfer search across all route pairs
  5. Fall back to Dijkstra shortest-path on a weighted stop graph
- **Departure info:** Real-time "next departure" computed relative to current Pakistan time (`ZoneInfo("Asia/Karachi")`).

### Task 6 — Personal Route Maps (`task6_personal_routes.py`) *(Bonus)*
- **What:** Generates a personalised Folium HTML map for each team member showing their commute to FAST University via CDA buses.
- **Features:** Road-following polylines via OSRM API, home/stop/transfer/destination markers, feeder-route lists in popups, auto-fitted map bounds.

> **Privacy Notice:** The home locations used in Task 6 are **representative sample addresses** chosen from the general neighbourhoods served by the selected CDA routes. They are not the actual home addresses of any team member.

| Member | Sample Area | Nearest CDA Stop | Route | Est. Time |
|--------|-------------|-----------------|-------|-----------|
| 22i-2405 | Rawalpindi (north) | Faizabad | FR-01 (Direct) | 37 min |
| 22i-8772 | Islamabad (west) | G-10 Markaz | FR-07 → FR-01 | 28 min |
| 22i-2717 | Rawalpindi (south) | T-Chowk | FR-15 → FR-01 | 86 min |
| 22i-2530 | Islamabad (south-east) | PWD Housing Society | FR-15 → FR-01 | 65 min |

---

## 👥 Team Members

| Student ID | Section | Role |
|------------|---------|------|
| 22i-2405 | B | Data Pipeline, Task 1, Task 6 |
| 22i-8772 | A | XES Generation, Task 2, Task 6 |
| 22i-2717 | B | Process Mining, Tasks 3 & 4 |
| 22i-2530 | A | AI Planner, Task 5, Dashboard |

---

## 📄 Report

The full project report (`report/CDA_Transit_Report.pdf`) documents:
- Dataset selection rationale and route allocation
- OCR artifact handling methodology
- Process map interpretation and bottleneck analysis
- AI planner architecture and query examples
- Personal route map methodology and results

---

## 📌 Notes

- **SSL Warning:** The CDA website uses a self-signed certificate. `task1_data_extraction.py` suppresses SSL verification warnings — this is expected behaviour.
- **OSRM:** Road-following polylines in Task 6 use the public [OSRM](https://router.project-osrm.org) routing API. If unavailable, maps fall back to straight-line connections.
- **PM4Py optional:** The system functions fully without PM4Py installed; the XES writer and process graph use pure-Python/NetworkX fallbacks.
- **Data pre-generated:** `routes.csv` and `event_log.xes` are included in the repository so the dashboard can be launched without running Tasks 1–2.

---

*Built for the Process Mining & Simulation course, FAST-NUCES Islamabad, Spring 2026.*
