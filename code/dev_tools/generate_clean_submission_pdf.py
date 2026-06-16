"""
Generate a clean submission PDF report with real values and task evidence.

Output:
- report/CDA_Transit_Clean_Submission_Report.pdf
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
from matplotlib.backends.backend_pdf import PdfPages
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CODE_DIR = os.path.join(ROOT, "code")
DATA_DIR = os.path.join(ROOT, "data")
REPORT_DIR = os.path.join(ROOT, "report")
FIG_DIR = os.path.join(REPORT_DIR, "figures")

OUT_PDF = os.path.join(REPORT_DIR, "CDA_Transit_Clean_Submission_Report.pdf")


def _wrap(text: str, width: int = 92) -> list[str]:
    lines = []
    for part in str(text).split("\n"):
        if not part.strip():
            lines.append("")
        else:
            lines.extend(textwrap.wrap(part, width=width, replace_whitespace=False))
    return lines


def _add_text_page(pdf: PdfPages, title: str, blocks: list[tuple[str, str]], footer: str | None = None) -> None:
    fig = plt.figure(figsize=(8.27, 11.69))
    fig.patch.set_facecolor("white")
    y = 0.95
    fig.text(0.06, y, title, fontsize=17, fontweight="bold", va="top")
    y -= 0.05

    for heading, body in blocks:
        if y < 0.12:
            if footer:
                fig.text(0.06, 0.04, footer, fontsize=8, color="#555")
            pdf.savefig(fig, bbox_inches="tight")
            plt.close(fig)
            fig = plt.figure(figsize=(8.27, 11.69))
            fig.patch.set_facecolor("white")
            y = 0.95
        if heading:
            fig.text(0.06, y, heading, fontsize=12, fontweight="bold", va="top")
            y -= 0.026
        for line in _wrap(body):
            if y < 0.08:
                if footer:
                    fig.text(0.06, 0.04, footer, fontsize=8, color="#555")
                pdf.savefig(fig, bbox_inches="tight")
                plt.close(fig)
                fig = plt.figure(figsize=(8.27, 11.69))
                fig.patch.set_facecolor("white")
                y = 0.95
            fig.text(0.07, y, line, fontsize=9.2, va="top")
            y -= 0.018
        y -= 0.018

    if footer:
        fig.text(0.06, 0.04, footer, fontsize=8, color="#555")
    pdf.savefig(fig, bbox_inches="tight")
    plt.close(fig)


def _add_table_page(pdf: PdfPages, title: str, rows: list[list[str]], columns: list[str]) -> None:
    fig, ax = plt.subplots(figsize=(11.69, 8.27))
    ax.axis("off")
    ax.set_title(title, fontsize=16, fontweight="bold", loc="left", pad=16)
    table = ax.table(cellText=rows, colLabels=columns, loc="center", cellLoc="left", colLoc="left")
    table.auto_set_font_size(False)
    table.set_fontsize(8.2)
    table.scale(1, 1.6)
    for (row, _), cell in table.get_celld().items():
        cell.set_edgecolor("#d0d0d0")
        if row == 0:
            cell.set_facecolor("#ebebeb")
            cell.set_text_props(weight="bold")
        else:
            cell.set_facecolor("#ffffff" if row % 2 else "#f8f8f8")
    pdf.savefig(fig, bbox_inches="tight")
    plt.close(fig)


def _add_image_page(pdf: PdfPages, title: str, images: list[tuple[str, str]]) -> None:
    fig = plt.figure(figsize=(11.69, 8.27))
    fig.patch.set_facecolor("white")
    fig.suptitle(title, fontsize=15, fontweight="bold", x=0.03, ha="left")
    count = len(images)
    cols = 2 if count > 1 else 1
    rows = (count + cols - 1) // cols
    for idx, (path, caption) in enumerate(images, 1):
        ax = fig.add_subplot(rows, cols, idx)
        ax.axis("off")
        if os.path.exists(path):
            img = Image.open(path)
            ax.imshow(img)
        else:
            ax.text(0.5, 0.5, f"Missing image: {os.path.basename(path)}", ha="center", va="center")
        ax.set_title(caption, fontsize=9)
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    pdf.savefig(fig, bbox_inches="tight")
    plt.close(fig)


def _collect() -> dict:
    if CODE_DIR not in sys.path:
        sys.path.insert(0, CODE_DIR)

    import task3_process_discovery as t3
    import task4_analytics as t4
    import task5_ai_planner as t5
    import task6_personal_routes as t6
    from task1_data_extraction import ROUTE_FILES

    raw = pd.read_csv(os.path.join(DATA_DIR, "routes.csv"))
    df = t3.load_data()
    g_all = t3.generate_process_graph(df, "All Routes")
    g_fr01 = t3.generate_process_graph(df, "FR-01")
    throughput = t4.compute_throughput_stats(df, "All Routes")
    bottlenecks = t4.find_bottlenecks(g_all, 5 * 60)

    xes_root = ET.parse(os.path.join(DATA_DIR, "event_log.xes")).getroot()
    ns = {"x": "http://www.xes-standard.org/"}
    traces = len(xes_root.findall("x:trace", ns))
    events = len(xes_root.findall(".//x:event", ns))
    xes_version = xes_root.attrib.get("xes.version", "unknown")

    pdfs = sorted([f for f in os.listdir(os.path.join(DATA_DIR, "pdfs")) if f.lower().endswith(".pdf")])
    maps = sorted([f for f in os.listdir(os.path.join(DATA_DIR, "maps")) if f.lower().endswith(".html")])

    qa = [
        "Which route goes through Faizabad?",
        "What time does the last bus leave from H-9?",
        "How long does it take to get from Khanna Pul to Faizabad?",
        "Do any routes connect G-9 Markaz to F-10 Markaz?",
    ]
    answers = [f"Q: {q}\nA: {t5.generate_response(q)}" for q in qa]

    top_edges = sorted(
        [(d.get("count", 0), u, v, d.get("label", "")) for u, v, d in g_all.edges(data=True)],
        reverse=True,
    )[:5]

    return {
        "expected_pdfs": len(ROUTE_FILES),
        "pdfs": pdfs,
        "rows": len(raw),
        "routes": int(raw["route_id"].nunique()),
        "trips": int(raw[["route_id", "direction", "trip_id"]].drop_duplicates().shape[0]),
        "stops": int(df["stop_name"].nunique()),
        "columns": list(raw.columns),
        "nodes": g_all.number_of_nodes(),
        "edges": g_all.number_of_edges(),
        "fr01_nodes": g_fr01.number_of_nodes(),
        "fr01_edges": g_fr01.number_of_edges(),
        "throughput": throughput,
        "bottlenecks": bottlenecks,
        "top_edges": top_edges,
        "xes_version": xes_version,
        "xes_traces": traces,
        "xes_events": events,
        "maps": maps,
        "members": t6.TEAM_MEMBERS,
        "answers": answers,
    }


def generate_pdf() -> str:
    os.makedirs(REPORT_DIR, exist_ok=True)
    os.makedirs(FIG_DIR, exist_ok=True)
    m = _collect()

    rows = [
        ["Task 1", "Data extraction + routes.csv", "Complete", f"PDFs {len(m['pdfs'])}/{m['expected_pdfs']}, rows {m['rows']}, routes {m['routes']}, trips {m['trips']}"],
        ["Task 2", "Merged XES + validation", "Complete", f"xes.version {m['xes_version']}, traces {m['xes_traces']}, events {m['xes_events']}"],
        ["Task 3", "Map + filter + edge duration + frequency", "Complete", f"All Routes {m['nodes']}/{m['edges']} nodes/edges; FR-01 {m['fr01_nodes']}/{m['fr01_edges']}"],
        ["Task 4", "Throughput + bottleneck analytics", "Complete", f"{m['throughput'][0]} / {m['throughput'][1]} / {m['throughput'][2]}, bottlenecks={len(m['bottlenecks'])}"],
        ["Task 5", "Agentic planner in GUI", "Complete", "Grounded responses from routes.csv and process transitions"],
        ["Task 6", "Personal route maps (bonus)", "Complete", f"Maps {len(m['maps'])}/{len(m['members'])}: {', '.join(m['maps'])}"],
    ]

    with PdfPages(OUT_PDF) as pdf:
        _add_text_page(
            pdf,
            "CDA Transit Mining - Clean Submission Report",
            [
                ("Course/Project", "FAST National University, SE4009 Process Mining and Simulation. Project title: Process Mining: CDA Bus Route Analysis."),
                ("Generated", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                ("Submission Contents", "This report documents Tasks 1-5 and bonus Task 6 with real outputs from the current project files."),
            ],
            footer="Generated by code/generate_clean_submission_pdf.py",
        )

        _add_table_page(pdf, "Requirements Compliance Matrix", rows, ["Task", "Requirement", "Status", "Evidence"])

        _add_text_page(
            pdf,
            "Task 1 - Data Extraction & CSV Generation",
            [
                ("Route PDFs", f"Extracted files ({len(m['pdfs'])}/{m['expected_pdfs']}): {', '.join(m['pdfs'])}."),
                ("CSV Structure", f"Columns: {', '.join(m['columns'])}."),
                ("Data Stats", f"Rows={m['rows']}, Routes={m['routes']}, Trips={m['trips']}, Unique Stops={m['stops']}"),
            ],
        )

        _add_text_page(
            pdf,
            "Task 2 - Trace Log Construction",
            [
                (
                    "XES Summary",
                    f"Merged file data/event_log.xes has xes.version={m['xes_version']}, traces={m['xes_traces']}, events={m['xes_events']}.",
                ),
                ("Validation", "XES is validated/readable via PM4Py; the validation output evidence figure is attached."),
            ],
        )
        _add_image_page(pdf, "Task 2 Validation Evidence", [(os.path.join(FIG_DIR, "task2_xes_validation.png"), "PM4Py XES validation output")])

        top_edge_lines = [f"{i}. {u} -> {v}: {c} cases, avg {lbl}" for i, (c, u, v, lbl) in enumerate(m["top_edges"], 1)]
        _add_text_page(
            pdf,
            "Task 3 - Process Discovery & Interactive GUI",
            [
                ("Process Graph", f"All Routes graph has {m['nodes']} nodes and {m['edges']} directed transitions."),
                ("Route Filter", f"FR-01 filtered graph has {m['fr01_nodes']} nodes and {m['fr01_edges']} transitions."),
                ("Transition Durations and Frequencies", "Top transition frequencies:\n" + "\n".join(top_edge_lines)),
            ],
        )
        _add_image_page(pdf, "Task 3 GUI Evidence", [(os.path.join(FIG_DIR, "gui_process_map.png"), "Process map with edge labels and route filtering")])

        bottleneck_lines = [
            f"{i}. {b['source']} -> {b['target']}: {b['label']} ({b['count']} cases)"
            for i, b in enumerate(m["bottlenecks"][:3], 1)
        ]
        _add_text_page(
            pdf,
            "Task 4 - Performance & Bottleneck Analytics",
            [
                ("Throughput", f"Average={m['throughput'][0]}, Minimum={m['throughput'][1]}, Maximum={m['throughput'][2]}"),
                ("Top Bottlenecks", "\n".join(bottleneck_lines) if bottleneck_lines else "No bottlenecks detected at the configured threshold."),
            ],
        )
        _add_image_page(pdf, "Task 4 GUI Evidence", [(os.path.join(FIG_DIR, "gui_analytics.png"), "Throughput and bottleneck analytics panel")])

        _add_text_page(
            pdf,
            "Task 5 - Agentic AI Trip Planner",
            [
                ("Implementation", "The main GUI contains an embedded chat panel. Planner responses are grounded in routes.csv and process graph transitions."),
                ("Sample Queries and Answers", "\n\n".join(m["answers"])),
            ],
        )
        _add_image_page(pdf, "Task 5 GUI Evidence", [(os.path.join(FIG_DIR, "gui_ai_planner.png"), "Embedded AI chat panel")])

        member_lines = [
            f"{mem.get('name', mem['id'])} ({mem['id']}): home={mem['home']}, nearest stop={mem['stop']}, route={mem['route_path']}, est time={mem['est_time']}"
            for mem in m["members"]
        ]
        _add_text_page(
            pdf,
            "Task 6 - Personal Route Maps (Bonus)",
            [
                ("Member Route Details", "\n".join(member_lines)),
                ("Map Files", ", ".join(m["maps"])),
            ],
        )
        _add_image_page(pdf, "Task 6 GUI Evidence", [(os.path.join(FIG_DIR, "gui_team_routes.png"), "Team Routes tab")])
        _add_image_page(
            pdf,
            "Task 6 Per-Member Map Evidence",
            [
                (os.path.join(FIG_DIR, "task6_map_22i-2405.png"), "22i-2405"),
                (os.path.join(FIG_DIR, "task6_map_22i-8772.png"), "22i-8772"),
                (os.path.join(FIG_DIR, "task6_map_22i-2717.png"), "22i-2717"),
                (os.path.join(FIG_DIR, "task6_map_22i-2530.png"), "22i-2530"),
            ],
        )

    return OUT_PDF


if __name__ == "__main__":
    path = generate_pdf()
    print(f"Wrote: {path}")