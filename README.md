# Excel Lookup Counter (Web App)

Small Streamlit app that:

- Uploads an Excel file (`.xlsx/.xls`)
- Lets you paste lookup entries (names + numbers, one per line)
- Normalizes numbers for matching (prefers `7xxxxxxxx`)
- Optionally filters by `Activation_Time` month and `rechargeamount`
- Shows results and downloads `lookup_counts.txt`

## Setup

```bash
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```bash
streamlit run app.py
```

## Notes

- Output preserves the **original line** you typed (so leading zeros like `0781137945` are kept).
- Matching uses a normalized “base” key extracted from the line’s digits.
- Required Excel column: `retailer_msisdn`.

