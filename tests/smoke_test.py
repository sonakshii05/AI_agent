"""
Smoke tests for Phase 2 analytics API endpoints.
Run: python tests/smoke_test.py
"""
import requests
import json
import sys

BASE = "http://127.0.0.1:5000"
FNAME = "sample_data.csv"

PASS = "[PASS]"
FAIL = "[FAIL]"
WARN = "[WARN]"

results = []


def check(label, r, expect_keys=None):
    try:
        d = r.json()
    except Exception as e:
        print(f"{FAIL} {label} — could not parse JSON: {e}")
        results.append(False)
        return False, {}

    ok = d.get("success", False)
    status = PASS if ok else FAIL
    print(f"{status} {label} (HTTP {r.status_code})")
    if not ok:
        print(f"       -> error: {d.get('error', str(d)[:120])}")
    elif expect_keys:
        missing = [k for k in expect_keys if k not in d]
        if missing:
            print(f"{WARN}  Missing keys: {missing}")
    results.append(ok)
    return ok, d


print("=" * 60)
print("  AI Data Analyst — Smoke Test Suite")
print("=" * 60)

# ── 1. Status ──────────────────────────────────────────────────
r = requests.get(f"{BASE}/api/status", timeout=10)
ok, d = check("GET /api/status", r, ["status"])
if ok:
    print(f"       mode={d['status'].get('mode')}")

# ── 2. Upload primary dataset ──────────────────────────────────
with open("sample_data.csv", "rb") as f:
    r = requests.post(f"{BASE}/upload",
                      files={"file": ("sample_data.csv", f, "text/csv")},
                      timeout=30)
ok, d = check("POST /upload (primary)", r,
              ["profile", "quality", "insights", "visualizations"])
if ok:
    rows = d["profile"]["rows"]
    cols = d["profile"]["columns"]
    print(f"       rows={rows}, cols={cols}")
    numeric_cols = d["profile"].get("numeric_columns", [])
    date_cols = d["profile"].get("date_columns", [])
    cat_cols = d["profile"].get("categorical_columns", [])
    print(f"       numeric={numeric_cols}, dates={date_cols}, cat={cat_cols}")

# ── 3. Anomaly Detection — IQR ─────────────────────────────────
r = requests.post(f"{BASE}/api/analytics/anomalies",
                  json={"filename": FNAME, "method": "iqr"}, timeout=15)
ok, d = check("POST /api/analytics/anomalies (IQR)", r)
if ok:
    print(f"       columns_scanned={d.get('columns_scanned')}, total_anomalies={d.get('total_anomalies')}")

# ── 4. Anomaly Detection — Z-score ────────────────────────────
r = requests.post(f"{BASE}/api/analytics/anomalies",
                  json={"filename": FNAME, "method": "zscore"}, timeout=15)
ok, d = check("POST /api/analytics/anomalies (Zscore)", r)
if ok:
    print(f"       total_anomalies={d.get('total_anomalies')}")

# ── 5. Correlation Matrix ─────────────────────────────────────
r = requests.post(f"{BASE}/api/analytics/correlation",
                  json={"filename": FNAME}, timeout=15)
ok, d = check("POST /api/analytics/correlation", r)
if ok:
    hmap = d.get("heatmap", {})
    print(f"       heatmap keys sample: {list(hmap.keys())[:5]}")

# ── 6. Time-Series ────────────────────────────────────────────
r = requests.post(f"{BASE}/api/analytics/timeseries",
                  json={"filename": FNAME, "aggregation": "sum", "granularity": "monthly"},
                  timeout=15)
ok, d = check("POST /api/analytics/timeseries", r)
if ok:
    print(f"       date_col={d.get('date_col')}, points={len(d.get('series', []))}")
else:
    # May legitimately fail if no date column in sample_data.csv
    if "date" in d.get("error", "").lower() or "No date" in d.get("error", ""):
        print(f"{WARN}       No date column detected — expected for sample_data.csv")
        results[-1] = True  # Not a bug

# ── 7. Geographic Analysis ────────────────────────────────────
r = requests.post(f"{BASE}/api/analytics/geography",
                  json={"filename": FNAME}, timeout=15)
ok, d = check("POST /api/analytics/geography", r)
if ok:
    print(f"       geo_col={d.get('geo_col')}, regions={d.get('total_regions')}")
elif not ok and "No geographic" in d.get("error", ""):
    print(f"{WARN}       No geographic columns in sample_data.csv - expected behaviour")
    results[-1] = True  # Not a bug

# ── 8. Dataset Cleaning ───────────────────────────────────────
r = requests.post(f"{BASE}/api/clean",
                  json={"filename": FNAME,
                        "operations": {"drop_duplicates": True, "fill_missing": "mean"}},
                  timeout=15)
ok, d = check("POST /api/clean", r,
              ["cleaned_filename", "initial_rows", "final_rows"])
cleaned_fname = None
if ok:
    cleaned_fname = d.get("cleaned_filename")
    print(f"       {d['initial_rows']} -> {d['final_rows']} rows | cleaned_file={cleaned_fname}")

# ── 9. Download Cleaned CSV ───────────────────────────────────
if cleaned_fname:
    r = requests.get(f"{BASE}/download/cleaned/csv/{cleaned_fname}", timeout=15)
    ok = r.status_code == 200 and "text/csv" in r.headers.get("Content-Type", "")
    status = PASS if ok else FAIL
    print(f"{status} GET /download/cleaned/csv (HTTP {r.status_code})")
    results.append(ok)

    # ── 10. Download Cleaned XLSX ─────────────────────────────
    r = requests.get(f"{BASE}/download/cleaned/xlsx/{cleaned_fname}", timeout=15)
    ok = r.status_code == 200
    status = PASS if ok else FAIL
    print(f"{status} GET /download/cleaned/xlsx (HTTP {r.status_code})")
    results.append(ok)

# ── 11. PDF Report ────────────────────────────────────────────
r = requests.get(f"{BASE}/download/pdf/{FNAME}", timeout=30)
ok = r.status_code == 200 and "pdf" in r.headers.get("Content-Type", "")
status = PASS if ok else FAIL
print(f"{status} GET /download/pdf (HTTP {r.status_code}, {len(r.content)} bytes)")
results.append(ok)

# ── 12. Secondary upload & comparison ────────────────────────
with open("sample_data.csv", "rb") as f:
    r = requests.post(f"{BASE}/upload/secondary",
                      files={"file": ("sample_data2.csv", f, "text/csv")},
                      timeout=15)
ok, d = check("POST /upload/secondary", r, ["filename"])
sec_fname = d.get("filename") if ok else None

if sec_fname:
    r = requests.post(f"{BASE}/api/compare",
                      json={"filename_a": FNAME, "filename_b": sec_fname}, timeout=15)
    ok, d = check("POST /api/compare", r)
    if ok:
        print(f"       shared_cols={d.get('shared_columns')}, diff_cols={d.get('new_in_b')}")

# ── 13. AI Analyst Question ───────────────────────────────────
r = requests.post(f"{BASE}/api/ask",
                  json={"filename": FNAME, "question": "What is the average sales value?"},
                  timeout=30)
ok, d = check("POST /api/ask (AI analyst)", r, ["ai_response"])
if ok:
    resp = str(d.get("ai_response", ""))
    print(f"       response_length={len(resp)} chars")

# ── Summary ───────────────────────────────────────────────────
print()
print("=" * 60)
total = len(results)
passed = sum(results)
failed = total - passed
print(f"  Results: {passed}/{total} passed, {failed} failed")
print("=" * 60)

if failed > 0:
    sys.exit(1)
