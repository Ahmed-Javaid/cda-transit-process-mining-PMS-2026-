"""Quick script to download and explore the structure of a CDA route PDF."""
import requests
import pdfplumber
import os

# Download FR-01 Forward as a sample
url = "https://cda.gov.pk/Assets/metro_transit_route/FR-01_Forward.pdf"
pdf_path = os.path.join(os.path.dirname(__file__), "..", "data", "pdfs", "FR-01_Forward.pdf")
os.makedirs(os.path.dirname(pdf_path), exist_ok=True)

print(f"Downloading {url}...")
resp = requests.get(url, verify=False)
with open(pdf_path, "wb") as f:
    f.write(resp.content)
print(f"Downloaded {len(resp.content)} bytes")

# Now parse it
with pdfplumber.open(pdf_path) as pdf:
    for i, page in enumerate(pdf.pages):
        print(f"\n=== PAGE {i+1} ===")
        print(f"Page size: {page.width} x {page.height}")
        
        # Extract text
        text = page.extract_text()
        if text:
            print("--- TEXT ---")
            print(text[:3000])
        
        # Extract tables
        tables = page.extract_tables()
        if tables:
            for j, table in enumerate(tables):
                print(f"\n--- TABLE {j+1} ({len(table)} rows) ---")
                for row in table[:30]:  # Show first 30 rows
                    print(row)
        else:
            print("No tables found")

# Also try FR-05 for comparison
url2 = "https://cda.gov.pk/Assets/metro_transit_route/FR-05_Forward.pdf"
pdf_path2 = os.path.join(os.path.dirname(__file__), "..", "data", "pdfs", "FR-05_Forward.pdf")
print(f"\n\n{'='*60}")
print(f"Downloading {url2}...")
resp2 = requests.get(url2, verify=False)
with open(pdf_path2, "wb") as f:
    f.write(resp2.content)

with pdfplumber.open(pdf_path2) as pdf:
    for i, page in enumerate(pdf.pages):
        print(f"\n=== PAGE {i+1} ===")
        text = page.extract_text()
        if text:
            print("--- TEXT ---")
            print(text[:3000])
        tables = page.extract_tables()
        if tables:
            for j, table in enumerate(tables):
                print(f"\n--- TABLE {j+1} ({len(table)} rows) ---")
                for row in table[:30]:
                    print(row)
