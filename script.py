import pandas as pd
import re

# ----------------------------
# 1. INPUT DATA
# ----------------------------

# Your lookup numbers
lookup_numbers = [
"107910609",
"107923901",
"789752756",
"734215529",
"731542022",
"784326774",
]

def normalize_lookup(num: str) -> str:
    m = re.search(r"(7\d{8})", num)
    if m:
        return m.group(1).lstrip("0")
    m2 = re.search(r"\d+", num)
    return m2.group(0).lstrip("0") if m2 else ""

lookup_base = [normalize_lookup(num) for num in lookup_numbers]

# ----------------------------
# 2. LOAD EXCEL FILES
# ----------------------------

file_path1 = r"1140749_SIM Insuance and Utilization Report as of_07-02-2026.xlsx"
file_path2 = r"" # Set to a file path if you have a second sheet, or leave as None

# Load first file
df1 = pd.read_excel(file_path1)

# Load second file if provided
df2 = None
if file_path2:
    try:
        df2 = pd.read_excel(file_path2)
    except Exception as e:
        print(f"Warning: Could not load second file: {e}")
        df2 = None

# ----------------------------
# 3. CLEAN retailer_msisdn COLUMN
# ----------------------------

def process_dataframe(df):
    """Process a dataframe to extract and normalize base numbers"""
    if df is None:
        return {}
    
    # Optional filters (only applied if the expected columns exist)
    # - rechargeamount >= 20
    # - Activation_Time is in July
    if "rechargeamount" in df.columns:
        df["rechargeamount"] = pd.to_numeric(df["rechargeamount"], errors="coerce")
        df = df[df["rechargeamount"].ge(20)]

    if "Activation_Time" in df.columns:
        activation_dt = pd.to_datetime(df["Activation_Time"], errors="coerce")
        df = df[activation_dt.dt.month.eq(6)]

    df["retailer_msisdn"] = df["retailer_msisdn"].astype(str)
    # Prefer a 9-digit MSISDN starting with 7; fallback to first digit block; also try after removing non-digits
    cand1 = df["retailer_msisdn"].str.extract(r"(7\d{8})")[0]
    digits_only = df["retailer_msisdn"].str.replace(r"\D", "", regex=True)
    cand2 = digits_only.str.extract(r"(7\d{8})")[0]
    fallback = df["retailer_msisdn"].str.extract(r"(\d+)")[0]
    df["base_number"] = cand1.fillna(cand2).fillna(fallback).fillna("").str.lstrip("0")
    
    return df["base_number"].value_counts().to_dict()

counts1 = process_dataframe(df1)
counts2 = process_dataframe(df2) if df2 is not None else {}

# ----------------------------
# 4. FILTER MATCHES AND GENERATE OUTPUT
# ----------------------------

output_lines = []
total_count1 = 0
total_count2 = 0

for original in lookup_numbers:
    base = normalize_lookup(original)
    count1 = int(counts1.get(base, 0))
    count2 = int(counts2.get(base, 0)) if counts2 else 0
    total_count1 += count1
    total_count2 += count2
    
    if counts2:
        # Both sheets available: format as number-count1-count2
        output_lines.append(f"{original[:-1]}-{count1}-{count2}")
    else:
        # Only one sheet: format as number-count1
        output_lines.append(f"{original[:-1]}-{count1}")

# Add totals
if counts2:
    output_lines.append(f"\nTOTAL-{total_count1}-{total_count2}")
else:
    output_lines.append(f"\nTOTAL-{total_count1}")

print("\nLookup counts:")
for line in output_lines:
    print(line)

with open("lookup_counts.txt", "w", encoding="utf-8") as f:
    for line in output_lines:
        f.write(line + "\n")
