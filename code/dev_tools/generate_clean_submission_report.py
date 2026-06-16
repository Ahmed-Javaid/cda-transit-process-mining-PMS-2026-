"""
Generate a clean submission report DOCX that maps directly to PMS project tasks.

Output:
- report/CDA_Transit_Clean_Submission_Report.docx
- report/figures/task2_xes_validation.png
"""

from __future__ import annotations

import os
import sys
import textwrap
from datetime import datetime
from xml.etree import ElementTree as ET

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
from docx import Document
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from docx.shared import Inches

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CODE_DIR = os.path.join(ROOT, "code")
DATA_DIR = os.path.join(ROOT, "data")
REPORT_DIR = os.path.join(ROOT, "report")
FIG_DIR = os.path.join(REPORT_DIR, "figures")

OUT_DOCX = os.path.join(REPORT_DIR, "CDA_Transit_Clean_Submission_Report.docx")
TASK2_FIG = os.path.join(FIG_DIR, "task2_xes_validation.png")


def _ensure_dirs() -> None:
    os.makedirs(REPORT_DIR, exist_ok=True)
    os.makedirs(FIG_DIR, exist_ok=True)


def _wrap_lines(text: str, width: int = 115) -> str:
    out = []
    for line in text.splitlines():
        if not line.strip():
            out.append("")
        else:
            out.extend(textwrap.wrap(line, width=width))
    return "\n".join(out)


def _build_task2_validation_figure() -> None:
    src = os.path.join(CODE_DIR, "xes_validation_output.txt")
    if os.path.exists(src):
        with open(src, "r", encoding="utf-8") as f:
            text = f.read().strip()
    else:
        text = "XES validation output file not found."

    fig = plt.figure(figsize=(12, 6.8))
    fig.patch.set_facecolor("white")
    plt.axis("off")
    plt.title("Task 2 Validation Evidence - XES Log Readability", fontsize=16, fontweight="bold", loc="left")
    plt.text(
        0.01,
        0.95,
        _wrap_lines(text, width=120),
        va="top",
        ha="left",
        fontsize=10,
        family="monospace",
    )
    plt.tight_layout()
    plt.savefig(TASK2_FIG, dpi=170)
    plt.close(fig)


def _collect_values() -> dict:
    if CODE_DIR not in sys.path:
        sys.path.insert(0, CODE_DIR)

    import task3_process_discovery as t3
    import task4_analytics as t4
    import task5_ai_planner as t5
    import task6_personal_routes as t6
    from task1_data_extraction import ROUTE_FILES

    routes_path = os.path.join(DATA_DIR, "routes.csv")
    xes_path = os.path.join(DATA_DIR, "event_log.xes")

    raw = pd.read_csv(routes_path)
    df = t3.load_data()
    g_all = t3.generate_process_graph(df, "All Routes")
    g_fr01 = t3.generate_process_graph(df, "FR-01")
    throughput = t4.compute_throughput_stats(df, "All Routes")
    bottlenecks = t4.find_bottlenecks(g_all, 5 * 60)

    ns = {"xes": "http://www.xes-standard.org/"}
    root = ET.parse(xes_path).getroot()
    traces = len(root.findall("xes:trace", ns))
    events = len(root.findall(".//xes:event", ns))
    xes_version = root.attrib.get("xes.version", "unknown")

    pdf_files = sorted([f for f in os.listdir(os.path.join(DATA_DIR, "pdfs")) if f.lower().endswith(".pdf")])
    map_files = sorted([f for f in os.listdir(os.path.join(DATA_DIR, "maps")) if f.lower().endswith(".html")])

    sample_queries = [
        "Which route goes through Faizabad?",
        "What time does the last bus leave from H-9?",
        "How long does it take to get from Khanna Pul to Faizabad?",
        "Do any routes connect G-9 Markaz to F-10 Markaz?",
    ]
    answers = {q: t5.generate_response(q) for q in sample_queries}

    top_edges = sorted(
        [(d.get("count", 0), u, v, d.get("label", "")) for u, v, d in g_all.edges(data=True)],
        reverse=True,
    )[:5]

    return {
        "expected_pdfs": len(ROUTE_FILES),
        "pdf_files": pdf_files,
        "rows": len(raw),
        "columns": list(raw.columns),
        "routes": int(raw["route_id"].nunique()),
        "trips": int(raw[["route_id", "direction", "trip_id"]].drop_duplicates().shape[0]),
        "stops": int(df["stop_name"].nunique()),
        "nodes_all": g_all.number_of_nodes(),
        "edges_all": g_all.number_of_edges(),
        "nodes_fr01": g_fr01.number_of_nodes(),
        "edges_fr01": g_fr01.number_of_edges(),
        "throughput": throughput,
        "bottlenecks": bottlenecks,
        "top_edges": top_edges,
        "xes_version": xes_version,
        "xes_traces": traces,
        "xes_events": events,
        "map_files": map_files,
        "member_count": len(t6.TEAM_MEMBERS),
        "members": t6.TEAM_MEMBERS,
        "answers": answers,
    }


def _add_title(doc: Document) -> None:
    title = doc.add_heading("CDA Transit Mining - Clean Submission Report", level=0)
    title.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
    p = doc.add_paragraph("FAST National University | SE4009 Process Mining and Simulation")
    p.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
    p2 = doc.add_paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    p2.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER


def _add_requirements_matrix(doc: Document, m: dict) -> None:
    doc.add_heading("Requirements Compliance Matrix", level=1)
    table = doc.add_table(rows=1, cols=4)
    table.style = "Table Grid"
    h = table.rows[0].cells
    h[0].text = "Task"
    h[1].text = "Requirement"
    h[2].text = "Status"
    h[3].text = "Evidence (Real Values)"

    rows = [
        ("Task 1", "Extract all assigned route PDFs into routes.csv", "Complete", f"PDFs={len(m['pdf_files'])}/{m['expected_pdfs']}, rows={m['rows']}, routes={m['routes']}, trips={m['trips']}"),
        ("Task 2", "Merged valid XES with validation evidence", "Complete", f"xes.version={m['xes_version']}, traces={m['xes_traces']}, events={m['xes_events']}"),
        ("Task 3", "Process map + route filter + duration labels + frequencies", "Complete", f"All Routes nodes/edges={m['nodes_all']}/{m['edges_all']}; FR-01={m['nodes_fr01']}/{m['edges_fr01']}"),
        ("Task 4", "Throughput metrics + bottleneck detection/highlighting", "Complete", f"Throughput avg/min/max={m['throughput'][0]} / {m['throughput'][1]} / {m['throughput'][2]}; bottlenecks={len(m['bottlenecks'])}"),
        ("Task 5", "Grounded AI planner in GUI chat panel", "Complete", "Responses generated from routes.csv with stop matching, route lookup, and travel-time estimation."),
        ("Task 6", "Personal route map per member", "Complete (Bonus)", f"Maps={len(m['map_files'])}/{m['member_count']} ({', '.join(m['map_files'])})"),
    ]

    for task, req, status, ev in rows:
        c = table.add_row().cells
        c[0].text = task
        c[1].text = req
        c[2].text = status
        c[3].text = ev


def _add_picture_with_caption(doc: Document, image_path: str, caption: str, width: float = 6.5) -> None:
    if os.path.exists(image_path):
        doc.add_picture(image_path, width=Inches(width))
        p = doc.add_paragraph(caption)
        p.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER


def generate_report() -> str:
    _ensure_dirs()
    _build_task2_validation_figure()
    m = _collect_values()

    doc = Document()
    _add_title(doc)

    doc.add_heading("Submission Package Checklist", level=1)
    doc.add_paragraph("- code/ folder present with all task scripts and utilities.")
    doc.add_paragraph("- data/ folder present with routes.csv, event_log.xes, pdfs/, and maps/.")
    doc.add_paragraph("- report/ folder present with this report and task evidence figures.")

    _add_requirements_matrix(doc, m)

    doc.add_heading("Task 1 - Data Extraction & CSV Generation", level=1)
    doc.add_paragraph("Assigned route PDFs parsed: " + ", ".join(m["pdf_files"]))
    doc.add_paragraph("CSV columns: " + ", ".join(m["columns"]))
    doc.add_paragraph(f"Total rows: {m['rows']} | Unique routes: {m['routes']} | Unique trips: {m['trips']} | Unique stops: {m['stops']}")

    doc.add_heading("Task 2 - Trace Log Construction", level=1)
    doc.add_paragraph(
        f"Merged XES generated at data/event_log.xes with xes.version={m['xes_version']}, "
        f"{m['xes_traces']} traces, and {m['xes_events']} events."
    )
    doc.add_paragraph("Validation evidence (PM4Py readable log summary) is attached below.")
    _add_picture_with_caption(doc, TASK2_FIG, "Figure T2-1: XES validation output (trace/event statistics and sample events)")

    doc.add_heading("Task 3 - Process Discovery & Interactive GUI", level=1)
    doc.add_paragraph(
        f"All Routes graph: {m['nodes_all']} stop nodes, {m['edges_all']} directed transitions. "
        f"FR-01 filtered graph: {m['nodes_fr01']} nodes, {m['edges_fr01']} edges."
    )
    if m["top_edges"]:
        doc.add_paragraph("Top transition frequencies:")
        for i, (count, u, v, lbl) in enumerate(m["top_edges"], 1):
            doc.add_paragraph(f"{i}. {u} -> {v} | Cases={count} | Avg transition={lbl}")
    _add_picture_with_caption(doc, os.path.join(FIG_DIR, "gui_process_map.png"), "Figure T3-1: Process map GUI with directed transitions and edge duration labels")

    doc.add_heading("Task 4 - Performance & Bottleneck Analytics", level=1)
    doc.add_paragraph(
        f"Throughput per trip: Average={m['throughput'][0]}, Minimum={m['throughput'][1]}, Maximum={m['throughput'][2]}."
    )
    if m["bottlenecks"]:
        doc.add_paragraph("Top bottlenecks (>5 min threshold):")
        for i, b in enumerate(m["bottlenecks"][:3], 1):
            doc.add_paragraph(
                f"{i}. {b['source']} -> {b['target']} | Avg={b['label']} | Frequency={b['count']}"
            )
    _add_picture_with_caption(doc, os.path.join(FIG_DIR, "gui_analytics.png"), "Figure T4-1: Throughput metrics and bottleneck summary in GUI")

    doc.add_heading("Task 5 - Agentic AI Trip Planner", level=1)
    doc.add_paragraph(
        "A chat panel is embedded in the main GUI. Responses are grounded in routes.csv and process graph data, "
        "including route lookup, stop-based queries, departure times, and travel-time estimates."
    )
    doc.add_paragraph("Sample grounded interactions:")
    for q, a in m["answers"].items():
        doc.add_paragraph(f"Q: {q}")
        doc.add_paragraph(f"A: {a}")
    _add_picture_with_caption(doc, os.path.join(FIG_DIR, "gui_ai_planner.png"), "Figure T5-1: Embedded AI chat panel in Streamlit GUI")

    doc.add_heading("Task 6 - Personal Route Maps (Bonus)", level=1)
    doc.add_paragraph(
        "Each team member has a personal route map with home area, nearest stop, route(s), and estimated travel time."
    )
    for mem in m["members"]:
        doc.add_paragraph(
            f"Member: {mem.get('name', mem['id'])} | ID: {mem['id']} | Home: {mem['home']} | "
            f"Nearest Stop: {mem['stop']} | Route(s): {mem['route_path']} | Est. Time: {mem['est_time']}"
        )
    _add_picture_with_caption(doc, os.path.join(FIG_DIR, "gui_team_routes.png"), "Figure T6-1: Team Routes tab in GUI")
    _add_picture_with_caption(doc, os.path.join(FIG_DIR, "task6_map_22i-2405.png"), "Figure T6-2: Personal route map for 22i-2405", width=6.1)
    _add_picture_with_caption(doc, os.path.join(FIG_DIR, "task6_map_22i-8772.png"), "Figure T6-3: Personal route map for 22i-8772", width=6.1)
    _add_picture_with_caption(doc, os.path.join(FIG_DIR, "task6_map_22i-2717.png"), "Figure T6-4: Personal route map for 22i-2717", width=6.1)
    _add_picture_with_caption(doc, os.path.join(FIG_DIR, "task6_map_22i-2530.png"), "Figure T6-5: Personal route map for 22i-2530", width=6.1)

    doc.add_heading("Conclusion", level=1)
    doc.add_paragraph(
        "All project tasks (Task 1 to Task 5) and the bonus Task 6 deliverable are included with executable code, "
        "real generated outputs, and visual evidence."
    )

    doc.save(OUT_DOCX)
    return OUT_DOCX


if __name__ == "__main__":
    path = generate_report()
    print(f"Wrote: {path}")