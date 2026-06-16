"""
Task 1 — Data Extraction & CSV Generation
==========================================
Downloads CDA bus route PDFs and parses them into a structured routes.csv file.

DATASET ALLOCATION (Assignment Requirement):
- Team size: 4 members
- Routes per team: 8 (per allocation table: 4 members = 8 routes)
- Direction: Forward only (per assignment guidelines)

Selected Routes (8 Forward):
  1. FR-01 - Core route connecting Rawalpindi to FAST/NUST
  2. FR-03A - Rawalpindi network extension
  3. FR-04 - Islamabad CBD coverage
  4. FR-05 - Inter-city transport
  5. FR-06 - City center routes
  6. FR-07 - Islamabad northern corridor
  7. FR-09 - Network diversity
  8. FR-15 - Southern Rawalpindi, used by members

Route Selection Rationale:
- Covers all 4 team members' home areas (Task 6 requirement)
- Provides diverse process-mining data
- Represents main transport corridors
- Includes inter-stops with meaningful transfer patterns

Output columns: route_id, direction, trip_id, start_time, stop_sequence, 
                stop_name, arrival_time, departure_time
"""

import os
import re
import csv
import requests
import pdfplumber
import urllib3

# Suppress SSL warnings for CDA website
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ─── Configuration ────────────────────────────────────────────────────────────

BASE_URL = "https://cda.gov.pk/Assets/metro_transit_route"

# Dataset allocation: 4 members = 8 routes (Forward direction only)
# Selected routes provide coverage for member home areas and process-mining diversity.
# Routes: FR-01 (multi-member), FR-03A, FR-04, FR-05, FR-06, FR-07 (member), FR-09, FR-15 (members)
ROUTE_FILES = [
    "FR-01_Forward.pdf",
    "FR-03A_Forward.pdf",
    "FR-04_Forward.pdf",
    "FR-05_Forward.pdf",
    "FR-06_Forward.pdf",
    "FR-07_Forward.pdf",
    "FR-09_Forward.pdf",
    "FR-15_Forward.pdf",
]

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
PDF_DIR = os.path.join(DATA_DIR, "pdfs")
OUTPUT_CSV = os.path.join(DATA_DIR, "routes.csv")


# ─── PDF Download ─────────────────────────────────────────────────────────────

def download_pdfs():
    """Download all route PDFs from CDA website."""
    os.makedirs(PDF_DIR, exist_ok=True)
    downloaded = 0
    failed = []

    for filename in ROUTE_FILES:
        filepath = os.path.join(PDF_DIR, filename)
        if os.path.exists(filepath):
            print(f"  [SKIP] {filename} (already exists)")
            downloaded += 1
            continue

        url = f"{BASE_URL}/{filename}"
        try:
            resp = requests.get(url, verify=False, timeout=30)
            if resp.status_code == 200 and len(resp.content) > 1000:
                with open(filepath, "wb") as f:
                    f.write(resp.content)
                print(f"  [OK]   {filename} ({len(resp.content)} bytes)")
                downloaded += 1
            else:
                print(f"  [FAIL] {filename} (HTTP {resp.status_code})")
                failed.append(filename)
        except Exception as e:
            print(f"  [ERR]  {filename}: {e}")
            failed.append(filename)

    print(f"\nDownloaded: {downloaded}/{len(ROUTE_FILES)}")
    if failed:
        print(f"Failed: {failed}")
    return failed


# ─── PDF Parsing ──────────────────────────────────────────────────────────────

# Pattern for time: HH:MM:SS (handles edge cases where times merge with stop names)
TIME_PATTERN = re.compile(r'(\d{1,2}:\d{2}:\d{2})')

# Pattern for Trip ID line
TRIP_ID_PATTERN = re.compile(r'^(\d+[\-]\d+)\s+(\d{1,2}:\d{2}:\d{2})')

# Pattern for header lines to skip
HEADER_PATTERN = re.compile(r'^(stop_name|arrival_time|departure_time|Trip ID|Start Time)', re.IGNORECASE)


def fix_merged_time(line):
    """
    Fix cases where stop name and time merge, e.g.:
    'E-11/2 / FECHS / Islamabad International Hospita1l7:08:20 17:08:40'
    Should become:
    'E-11/2 / FECHS / Islamabad International Hospital 17:08:20 17:08:40'
    """
    # Find pattern where a digit is stuck before a time
    # e.g., "Hospita1l7:08:20" -> need to split before the time
    match = re.search(r'(\d{1,2}:\d{2}:\d{2})\s+(\d{1,2}:\d{2}:\d{2})$', line)
    if match:
        # Get the two times at the end
        time1 = match.group(1)
        time2 = match.group(2)
        # Get the stop name part (everything before the first time match position)
        stop_part = line[:match.start()].strip()
        
        # Fix the stop name - remove any trailing digits that are part of the merged time
        # E.g., "Hospita1l" -> "Hospital" (the "1l" is from "17:" being split)
        # This is a known artifact of the CDA PDFs
        stop_part = re.sub(r'\d+l$', 'l', stop_part)  # Fix "Hospita1l" -> "Hospital" 
        stop_part = re.sub(r'(\w)\d+$', r'\1', stop_part)  # Fix other trailing digits
        
        return stop_part, time1, time2
    return None


def parse_pdf_text(pdf_path, route_id, direction):
    """Parse a single route PDF and extract all trip/stop data."""
    records = []
    
    try:
        with pdfplumber.open(pdf_path) as pdf:
            full_text = ""
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    full_text += text + "\n"
    except Exception as e:
        print(f"  [ERR] Could not parse {pdf_path}: {e}")
        return records

    lines = full_text.split('\n')
    current_trip_id = None
    current_start_time = None
    stop_sequence = 0

    i = 0
    while i < len(lines):
        line = lines[i].strip()
        i += 1

        if not line:
            continue

        # Skip header lines
        if HEADER_PATTERN.match(line):
            continue

        # Check for Trip ID line: "157200-0 06:00:00"
        trip_match = TRIP_ID_PATTERN.match(line)
        if trip_match:
            current_trip_id = trip_match.group(1)
            current_start_time = trip_match.group(2)
            stop_sequence = 0
            continue

        # Skip if we don't have a trip yet
        if current_trip_id is None:
            continue

        # Try to parse as a stop line: "Stop Name HH:MM:SS HH:MM:SS"
        times = TIME_PATTERN.findall(line)
        
        if len(times) >= 2:
            # We have at least arrival and departure times
            arrival_time = times[-2]  # Second-to-last time
            departure_time = times[-1]  # Last time

            # Extract stop name: everything before the first time occurrence
            first_time_pos = line.find(arrival_time)
            # But we need to be careful about merged times
            # Find where the stop name ends
            # Look for the pattern where stop text ends and times begin
            stop_name = line[:first_time_pos].strip()
            
            # Handle merged cases like "Hospita1l7:08:20"
            if not stop_name or len(stop_name) < 2:
                # The time might be merged with the stop name
                fixed = fix_merged_time(line)
                if fixed:
                    stop_name, arrival_time, departure_time = fixed
                else:
                    continue
            
            # Clean up stop name - remove trailing digits from merge artifacts
            stop_name = re.sub(r'(\D)\d+$', r'\1', stop_name)
            stop_name = stop_name.strip()
            
            if not stop_name:
                continue

            stop_sequence += 1
            records.append({
                'route_id': route_id,
                'direction': direction,
                'trip_id': current_trip_id,
                'start_time': current_start_time,
                'stop_sequence': stop_sequence,
                'stop_name': stop_name,
                'arrival_time': arrival_time,
                'departure_time': departure_time,
            })

    return records


def parse_all_pdfs():
    """Parse all downloaded PDFs and return combined records."""
    all_records = []

    for filename in ROUTE_FILES:
        filepath = os.path.join(PDF_DIR, filename)
        if not os.path.exists(filepath):
            print(f"  [SKIP] {filename} (not found)")
            continue

        # Extract route_id and direction from filename
        # e.g., "FR-01_Forward.pdf" -> route_id="FR-01", direction="Forward"
        name = filename.replace('.pdf', '')
        parts = name.rsplit('_', 1)
        route_id = parts[0]
        direction = parts[1] if len(parts) > 1 else "Unknown"

        print(f"  Parsing {filename}...", end=" ")
        records = parse_pdf_text(filepath, route_id, direction)
        print(f"{len(records)} stop records from {len(set(r['trip_id'] for r in records))} trips")
        all_records.extend(records)

    return all_records


# ─── CSV Output ───────────────────────────────────────────────────────────────

def write_csv(records):
    """Write all records to routes.csv."""
    os.makedirs(os.path.dirname(OUTPUT_CSV), exist_ok=True)
    
    fieldnames = [
        'route_id', 'direction', 'trip_id', 'start_time',
        'stop_sequence', 'stop_name', 'arrival_time', 'departure_time'
    ]

    with open(OUTPUT_CSV, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)

    print(f"\nWritten {len(records)} records to {OUTPUT_CSV}")
    
    # Print summary statistics
    routes = set(r['route_id'] for r in records)
    trips = set((r['route_id'], r['direction'], r['trip_id']) for r in records)
    stops = set(r['stop_name'] for r in records)
    
    print(f"\n{'='*50}")
    print(f"SUMMARY")
    print(f"{'='*50}")
    print(f"  Routes:     {len(routes)}")
    print(f"  Trips:      {len(trips)}")
    print(f"  Unique stops: {len(stops)}")
    print(f"  Total records: {len(records)}")
    print(f"  Routes: {sorted(routes)}")


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("TASK 1 — CDA Bus Route Data Extraction")
    print("=" * 60)

    print("\n[1/3] Downloading route PDFs...")
    failed = download_pdfs()

    print("\n[2/3] Parsing PDFs...")
    records = parse_all_pdfs()

    print("\n[3/3] Writing routes.csv...")
    write_csv(records)

    print("\n[DONE] Task 1 complete!")
    return records


if __name__ == "__main__":
    main()
