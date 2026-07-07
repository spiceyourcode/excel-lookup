import re
from dataclasses import dataclass
from typing import Optional

import pandas as pd
import streamlit as st


@dataclass(frozen=True)
class ParsedLookup:
    original: str  # preserved for output (keeps leading zeros)
    digits: str  # digits extracted from original (for debugging/display)
    base: str  # normalized key used for matching


MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def normalize_lookup_digits(digits: str) -> str:
    """
    Convert a digits-only string into a normalized matching key.

    Preference:
    - First 9-digit block starting with 7
    - Else if 10 digits starting with 0, drop leading 0 and retry
    - Else fallback to digits with leading zeros stripped
    """
    if not digits:
        return ""

    m = re.search(r"(7\d{8})", digits)
    if m:
        return m.group(1)

    if len(digits) == 10 and digits.startswith("0"):
        d9 = digits[1:]
        m2 = re.search(r"(7\d{8})", d9)
        if m2:
            return m2.group(1)
        return d9

    return digits.lstrip("0")


def parse_lookup_text(text: str) -> list[ParsedLookup]:
    parsed: list[ParsedLookup] = []
    for raw_line in text.splitlines():
        # Keep leading zeros exactly as typed; trim only whitespace around the line.
        original = raw_line.strip()
        if not original:
            continue

        digits = re.sub(r"\D", "", original)
        base = normalize_lookup_digits(digits)
        parsed.append(ParsedLookup(original=original, digits=digits, base=base))
    return parsed


def process_dataframe(df: pd.DataFrame, *, month: Optional[int], min_rechargeamount: float) -> dict[str, int]:
    """
    Build base_number counts from Excel rows.
    - month: 1..12 filter on Activation_Time, or None for no month filter
    - min_rechargeamount: if >0, filter rechargeamount >= min_rechargeamount
    """
    df = df.copy()

    if "rechargeamount" in df.columns and min_rechargeamount > 0:
        df["rechargeamount"] = pd.to_numeric(df["rechargeamount"], errors="coerce")
        df = df[df["rechargeamount"].ge(min_rechargeamount)]

    if month is not None and "Activation_Time" in df.columns:
        activation_dt = pd.to_datetime(df["Activation_Time"], errors="coerce")
        df = df[activation_dt.dt.month.eq(month)]

    if "retailer_msisdn" not in df.columns:
        raise KeyError("Excel is missing required column: retailer_msisdn")

    df["retailer_msisdn"] = df["retailer_msisdn"].astype(str)
    cand1 = df["retailer_msisdn"].str.extract(r"(7\d{8})")[0]
    digits_only = df["retailer_msisdn"].str.replace(r"\D", "", regex=True)
    cand2 = digits_only.str.extract(r"(7\d{8})")[0]
    fallback = df["retailer_msisdn"].str.extract(r"(\d+)")[0]
    df["base_number"] = cand1.fillna(cand2).fillna(fallback).fillna("").str.lstrip("0")

    return df["base_number"].value_counts().to_dict()


def build_download_text(rows: list[dict], total: int) -> str:
    lines = [f"{r['original']}-{r['count']}" for r in rows]
    lines.append("")
    lines.append(f"TOTAL-{total}")
    return "\n".join(lines) + "\n"


st.set_page_config(page_title="Excel Lookup Counter", layout="wide")
st.title("Excel Lookup Counter")
st.caption("Upload an Excel file, paste lookup entries (names/numbers), select filters, then download results.")

uploaded = st.file_uploader("Upload Excel (.xlsx / .xls)", type=["xlsx", "xls"])

col1, col2 = st.columns([2, 1], vertical_alignment="top")
with col1:
    lookup_text = st.text_area(
        "Lookup input (one entry per line; leading zeros preserved in output)",
        height=260,
        placeholder="Suleiman\n0781137945\n785877296\n...",
    )
with col2:
    month_mode = st.selectbox("Activation month", ["All"] + MONTHS, index=0)
    min_recharge = st.number_input("Minimum rechargeamount", min_value=0.0, value=0.0, step=1.0)
    show_non_numeric = st.checkbox("Show non-numeric rows", value=False)

run = st.button("Run lookup", type="primary", use_container_width=True)

if run:
    if uploaded is None:
        st.error("Please upload an Excel file.")
        st.stop()

    if not lookup_text.strip():
        st.error("Please paste lookup entries.")
        st.stop()

    try:
        df = pd.read_excel(uploaded)
    except Exception as e:
        st.error(f"Failed to read Excel: {e}")
        st.stop()

    month: Optional[int]
    if month_mode == "All":
        month = None
    else:
        month = MONTHS.index(month_mode) + 1

    try:
        counts = process_dataframe(df, month=month, min_rechargeamount=min_recharge)
    except KeyError as e:
        st.error(str(e))
        st.stop()

    parsed = parse_lookup_text(lookup_text)

    rows: list[dict] = []
    total = 0

    for item in parsed:
        if not item.digits:
            if show_non_numeric:
                rows.append(
                    {
                        "original": item.original,
                        "digits_extracted": "",
                        "normalized_base": "",
                        "count": 0,
                        "note": "no digits found",
                    }
                )
            continue

        if not item.base:
            if show_non_numeric:
                rows.append(
                    {
                        "original": item.original,
                        "digits_extracted": item.digits,
                        "normalized_base": "",
                        "count": 0,
                        "note": "could not normalize",
                    }
                )
            continue

        c = int(counts.get(item.base, 0))
        total += c
        rows.append(
            {
                "original": item.original,
                "digits_extracted": item.digits,
                "normalized_base": item.base,
                "count": c,
                "note": "",
            }
        )

    out_df = pd.DataFrame(rows, columns=["original", "digits_extracted", "normalized_base", "count", "note"])

    st.subheader("Results")
    st.dataframe(out_df, use_container_width=True, hide_index=True)
    st.metric("TOTAL", total)

    st.download_button(
        "Download lookup_counts.txt",
        data=build_download_text(rows=[r for r in rows if r.get("normalized_base")], total=total),
        file_name="lookup_counts.txt",
        mime="text/plain",
        use_container_width=True,
    )

