import streamlit as st
import pandas as pd
import numpy as np
import re
from datetime import date

st.set_page_config(page_title="AIRFASE - Missing Report", layout="wide")
st.title("✈️ AIRFASE - Missing Flights Report")
st.caption("Flown vs AIRFASE matching | No matplotlib | No style error")

# ---------- HELPERS ----------

def clean_col(c):
    return str(c).strip().lower().replace(".", "").replace("#", "").replace("/", " ").strip()

def norm_flight(v):
    if pd.isna(v):
        return ""
    s = str(v).upper().strip()
    s = s.replace("PA", "").replace("PK", "").replace("-", "").replace(" ", "")
    digits = re.sub(r"\D", "", s)
    return digits

def norm_tail(v):
    if pd.isna(v):
        return ""
    s = str(v).upper().strip().replace("-", "").replace(" ", "")
    return s

def norm_station(v):
    if pd.isna(v):
        return ""
    return str(v).upper().strip()[:3]

def parse_date(v):
    if pd.isna(v):
        return pd.NaT
    try:
        return pd.to_datetime(v, dayfirst=True, errors="coerce").normalize()
    except:
        return pd.NaT

def find_col(df, keywords):
    # keywords = list of words, any match wins
    cols = {clean_col(c): c for c in df.columns}
    for kc, orig in cols.items():
        for k in keywords:
            if k in kc:
                return orig
    return None

def load_file(uploaded, file_type):
    """Robust loader - header row 0 hi hai dono files me, but still safe"""
    if uploaded is None:
        return None, None
    try:
        # try reading with header=0
        df = pd.read_excel(uploaded, engine="openpyxl")
    except Exception as e:
        st.error(f"{file_type} read error: {e}")
        return None, None

    # Drop fully empty rows/cols
    df = df.dropna(how="all").dropna(axis=1, how="all")
    return df, df.columns.tolist()

def standardize_flown(df):
    # Flown.xlsx actual: Date, Flt #, Dep, Arr, A/C
    c_date = find_col(df, ["date"])
    c_flt = find_col(df, ["flt", "flight", "flt #", "flight num"])
    c_dep = find_col(df, ["dep"])
    c_arr = find_col(df, ["arr"])
    c_ac = find_col(df, ["a/c", "ac", "aircraft", "tail", "reg"])

    # Dep/Arr confusion: Flown has Dep, Arr - find_col for Dep will match first Dep col
    # Force by exact names if present
    for c in df.columns:
        if str(c).strip().lower() == "dep":
            c_dep = c
        if str(c).strip().lower() == "arr":
            c_arr = c
        if str(c).strip().lower() in ["a/c", "a/c ", "ac"]:
            c_ac = c

    out = pd.DataFrame()
    out["Date"] = df[c_date].apply(parse_date) if c_date else pd.NaT
    out["Flight"] = df[c_flt].apply(norm_flight) if c_flt else ""
    out["Flight_Display"] = df[c_flt].astype(str).str.strip() if c_flt else ""
    out["Origin"] = df[c_dep].apply(norm_station) if c_dep else ""
    out["Dest"] = df[c_arr].apply(norm_station) if c_arr else ""
    out["Tail"] = df[c_ac].apply(norm_tail) if c_ac else ""
    out["Tail_Display"] = df[c_ac].astype(str).str.strip() if c_ac else ""
    out = out.dropna(subset=["Date"])
    out = out[out["Flight"] != ""]
    return out, {"date": c_date, "flight": c_flt, "dep": c_dep, "arr": c_arr, "ac": c_ac}

def standardize_airfase(df):
    # AIRFASE file: Aircraft, Flight Num., Departure Date, Origin / Dest., etc.
    # We search flexibly
    c_date = None
    c_flt = None
    c_tail = None
    c_station = None

    for c in df.columns:
        lc = clean_col(c)
        if "departure date" in lc or lc == "departure date":
            c_date = c
        elif "flight num" in lc or "flight" in lc:
            c_flt = c
        elif "aircraft" in lc or lc == "a/c" or "tail" in lc or "reg" in lc:
            c_tail = c
        elif "origin" in lc or "dest" in lc or "station" in lc:
            c_station = c

    # Fallback generic
    if c_date is None:
        c_date = find_col(df, ["date"])
    if c_flt is None:
        c_flt = find_col(df, ["flight", "flt"])
    if c_tail is None:
        c_tail = find_col(df, ["aircraft", "tail", "a/c"])

    out = pd.DataFrame()
    out["Date"] = df[c_date].apply(parse_date) if c_date else pd.NaT
    out["Flight"] = df[c_flt].apply(norm_flight) if c_flt else ""
    out["Flight_Display"] = df[c_flt].astype(str).str.strip() if c_flt else ""
    out["Tail"] = df[c_tail].apply(norm_tail) if c_tail else ""
    out["Tail_Display"] = df[c_tail].astype(str).str.strip() if c_tail else ""
    # Station: Origin / Dest. may be like "KHI-LHE" or "KHI"
    if c_station:
        out["Station_Raw"] = df[c_station].astype(str).str.strip()
        # Take first 3 letters as origin if contains -
        out["Origin"] = df[c_station].astype(str).str.upper().str.extract(r"([A-Z]{3})")[0].fillna("")
    else:
        out["Station_Raw"] = ""
        out["Origin"] = ""
    out = out.dropna(subset=["Date"])
    out = out[out["Flight"] != ""]
    return out, {"date": c_date, "flight": c_flt, "tail": c_tail, "station": c_station}

# ---------- SIDEBAR - UPLOAD ----------

st.sidebar.header("📂 Files Upload Karo")
flown_file = st.sidebar.file_uploader("1. Flown File (Flown.xlsx)", type=["xlsx", "xls", "csv"])
airfase_file = st.sidebar.file_uploader("2. AIRFASE File", type=["xlsx", "xls", "csv"])

if not flown_file or not airfase_file:
    st.info("👆 Dono files upload karo - Flown + AIRFASE")
    st.stop()

flown_raw, flown_cols = load_file(flown_file, "Flown")
airfase_raw, airfase_cols = load_file(airfase_file, "AIRFASE")

# ---------- DEBUG - YEHI MASLA PAKREGA ----------

with st.expander("🔍 Debug - File Kya Parhi? (Agar 0 aaye to yahan dekho)", expanded=True):
    col1, col2 = st.columns(2)
    with col1:
        st.write("**Flown File Columns:**", flown_cols)
        st.write("**Flown Rows (raw):**", len(flown_raw) if flown_raw is not None else 0)
        if flown_raw is not None:
            st.dataframe(flown_raw.head(3), use_container_width=True)
    with col2:
        st.write("**AIRFASE File Columns:**", airfase_cols)
        st.write("**AIRFASE Rows (raw):**", len(airfase_raw) if airfase_raw is not None else 0)
        if airfase_raw is not None:
            st.dataframe(airfase_raw.head(3), use_container_width=True)

flown, flown_map = standardize_flown(flown_raw)
airfase, airfase_map = standardize_airfase(airfase_raw)

st.write("**Mapped Columns - Flown:**", flown_map)
st.write("**Mapped Columns - AIRFASE:**", airfase_map)

if len(airfase) == 0:
    st.error("⚠️ AIRFASE abhi bhi 0 hai! Upar Debug me dekho uske column ke naam kia hain, screenshot bhej do.")
    st.stop()
if len(flown) == 0:
    st.error("⚠️ Flown 0 hai! Flown file check karo.")
    st.stop()

# ---------- DATE FILTER ----------

st.sidebar.header("📅 Report Period")
min_d = min(flown["Date"].min(), airfase["Date"].min())
max_d = max(flown["Date"].max(), airfase["Date"].max())
start_date = st.sidebar.date_input("Start Date", value=min_d.date() if pd.notna(min_d) else date.today())
end_date = st.sidebar.date_input("End Date", value=max_d.date() if pd.notna(max_d) else date.today())

# Filter
flown_f = flown[(flown["Date"] >= pd.to_datetime(start_date)) & (flown["Date"] <= pd.to_datetime(end_date))].copy()
airfase_f = airfase[(airfase["Date"] >= pd.to_datetime(start_date)) & (airfase["Date"] <= pd.to_datetime(end_date))].copy()

# ---------- MATCHING ----------
# Key = Date + Flight (digits only). Tail is for display, not for strict matching - kyunki tail change ho sakta hai

flown_f["Key"] = flown_f["Date"].astype(str) + "_" + flown_f["Flight"]
airfase_f["Key"] = airfase_f["Date"].astype(str) + "_" + airfase_f["Flight"]
airfase_keys = set(airfase_f["Key"].tolist())

flown_f["In_AIRFASE"] = flown_f["Key"].isin(airfase_keys)
flown_f["Status"] = np.where(flown_f["In_AIRFASE"], "✅ In AIRFASE", "❌ Missing")

total_flown = len(flown_f)
total_airfase = len(airfase_f)
total_missing = int((~flown_f["In_AIRFASE"]).sum())
total_in = total_flown - total_missing
missing_pct = (total_missing / total_flown * 100) if total_flown else 0
in_pct = 100 - missing_pct

# ---------- SUMMARY ----------

st.subheader(f"📊 Summary: {start_date} to {end_date}")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Flown", total_flown)
c2.metric("In AIRFASE", total_in, f"{in_pct:.1f}%")
c3.metric("Missing", total_missing, f"{missing_pct:.1f}%")
c4.metric("AIRFASE Rows", total_airfase)

st.bar_chart(pd.DataFrame({"Flights": [total_in, total_missing]}, index=["In AIRFASE", "Missing"]))

# ---------- MISSING BY DATE ----------

st.subheader("📅 Missing by Date")
by_date = flown_f.groupby(flown_f["Date"].dt.date).agg(
    Flown=("Key", "count"),
    Missing=("In_AIRFASE", lambda x: int((~x).sum())),
).reset_index().rename(columns={"Date": "Date"})
by_date["Missing %"] = (by_date["Missing"] / by_date["Flown"] * 100).round(1)
by_date["In AIRFASE"] = by_date["Flown"] - by_date["Missing"]
st.dataframe(by_date, use_container_width=True)
st.bar_chart(by_date.set_index("Date")[["Flown", "Missing"]])

# ---------- MISSING BY TAIL (NO DATE RANGE - FULL) ----------

st.subheader("✈️ Missing by Tail / Aircraft (Full Period - No Date Filter)")
# For tail view, use full flown (not date filtered) for side total logic
flown_all = flown.copy()
airfase_all = airfase.copy()
flown_all["Key"] = flown_all["Date"].astype(str) + "_" + flown_all["Flight"]
airfase_all["Key"] = airfase_all["Date"].astype(str) + "_" + airfase_all["Flight"]
airfase_keys_all = set(airfase_all["Key"].tolist())
flown_all["In_AIRFASE"] = flown_all["Key"].isin(airfase_keys_all)

by_tail = flown_all.groupby(["Tail_Display"]).agg(
    Flown=("Key", "count"),
    Missing=("In_AIRFASE", lambda x: int((~x).sum())),
).reset_index().rename(columns={"Tail_Display": "Aircraft / Tail"})
by_tail["In AIRFASE"] = by_tail["Flown"] - by_tail["Missing"]
by_tail["Missing %"] = (by_tail["Missing"] / by_tail["Flown"] * 100).round(1)
by_tail = by_tail.sort_values("Missing", ascending=False)
st.dataframe(by_tail, use_container_width=True)

# Aircraft with date selection + side total
st.subheader("✈️ Aircraft Detail - Date Select Karo")
all_tails = sorted(flown_all["Tail_Display"].dropna().unique().tolist())
sel_tail = st.selectbox("Aircraft / Tail Select Karo", all_tails)
tail_df = flown_all[flown_all["Tail_Display"] == sel_tail].copy()
tail_df["Date_Str"] = tail_df["Date"].dt.date
tail_df["Status"] = np.where(tail_df["In_AIRFASE"], "✅ In AIRFASE", "❌ Missing")
st.write(f"**{sel_tail} - Total Flown:** {len(tail_df)} | **Missing:** {int((~tail_df['In_AIRFASE']).sum())} | **In AIRFASE:** {int(tail_df['In_AIRFASE'].sum())}")
st.dataframe(tail_df[["Date_Str", "Flight_Display", "Origin", "Dest", "Tail_Display", "Status"]].sort_values("Date_Str"), use_container_width=True)

# ---------- MISSING FLIGHTS LIST ----------

st.subheader("❌ Missing Flights List (DI - Detail)")
missing_df = flown_f[~flown_f["In_AIRFASE"]].copy()
missing_df["Date_Str"] = missing_df["Date"].dt.date
missing_display = missing_df[["Date_Str", "Flight_Display", "Origin", "Dest", "Tail_Display"]].rename(columns={
    "Date_Str": "Date", "Flight_Display": "Flight No", "Origin": "Origin", "Dest": "Dest", "Tail_Display": "Aircraft / Tail"
}).sort_values(["Date", "Flight No"])
st.dataframe(missing_display, use_container_width=True)
st.download_button("⬇️ Download Missing CSV", missing_display.to_csv(index=False), "missing_flights.csv", "text/csv")

# ---------- DI STATION SHEET - RANGE SELECTION + % ----------

st.subheader("🏢 DI Station Report - Sheet Range Select Karo")
st.caption("Report Period + Check auto hai. DI Override neeche edit kar sakte ho. DI % = DI / Flown * 100")

# DI logic: Missing flights are DI candidates. Station = Origin
# Auto DI per station = Missing count per Origin

# DI Override - Editable table
di_stations = ["KHI", "LHE", "ISB", "UET", "PEW", "MUX", "LYP", "SKT", "HDD", "BWP", "RYK", "GWD", "TUK", "JIW", "PJG", "SDT", "KDU", "GIL", "ATD", "MJD", "BHV", "BNP", "KDD", "KUH", "KHA", "NOK", "PSH", "RWP", "SUI", "TFT", "UET", "ZAH"]
# Build from actual data: all origins in flown
actual_stations = sorted(flown_f["Origin"].dropna().unique().tolist())
# Use actual + common
all_stations = sorted(list(set(actual_stations + ["KHI", "LHE", "ISB", "UET"])))

# Auto DI = Missing per Origin
auto_di = missing_df.groupby("Origin").size().to_dict() if len(missing_df) > 0 else {}

# Flown per Origin
flown_per_station = flown_f.groupby("Origin").size().to_dict()

# Date range for DI sheet - allow user to pick range for DI report (separate)
st.write("**DI Station - Date Range for this Sheet:**")
d1, d2 = st.columns(2)
di_start = d1.date_input("DI Sheet Start", value=start_date, key="di_start")
di_end = d2.date_input("DI Sheet End", value=end_date, key="di_end")

# Filter for DI sheet period
flown_di = flown[(flown["Date"] >= pd.to_datetime(di_start)) & (flown["Date"] <= pd.to_datetime(di_end))].copy()
flown_di["Key"] = flown_di["Date"].astype(str) + "_" + flown_di["Flight"]
flown_di["In_AIRFASE"] = flown_di["Key"].isin(airfase_keys_all)
missing_di = flown_di[~flown_di["In_AIRFASE"]]

flown_di_per = flown_di.groupby("Origin").size().to_dict()
missing_di_per = missing_di.groupby("Origin").size().to_dict()

# Build editable DI table
rows = []
for stn in all_stations:
    flown_c = flown_di_per.get(stn, 0)
    auto_val = missing_di_per.get(stn, 0)
    rows.append({"Station": stn, "Flown": flown_c, "DI (Auto = Missing)": auto_val, "DI Override (Edit Karo)": auto_val, "Check": "✅" if flown_c >= auto_val else "⚠️ DI > Flown!"})

di_df = pd.DataFrame(rows)
di_df = di_df[di_df["Flown"] > 0]  # Only stations with flights in range

st.write("Neeche **DI Override** column edit karo - agar DI alag hai to wo likho. Baaki auto calculate hoga:")
edited = st.data_editor(di_df, use_container_width=True, num_rows="fixed", key="di_editor")

# Final DI % calculation using Override
edited["Final DI"] = edited["DI Override (Edit Karo)"]
edited["DI %"] = np.where(edited["Flown"] > 0, (edited["Final DI"] / edited["Flown"] * 100).round(1), 0)
edited["In AIRFASE %"] = (100 - edited["DI %"]).round(1)
edited = edited.sort_values("DI %", ascending=False)

st.subheader("📋 DI Station Final - With %")
st.dataframe(edited[["Station", "Flown", "Final DI", "DI %", "In AIRFASE %", "Check"]], use_container_width=True)
st.bar_chart(edited.set_index("Station")["DI %"])

# Karachi / Lahore / Islamabad / Quetta special highlight
st.write("**Main Stations - KHI / LHE / ISB / UET (Quetta):**")
main = edited[edited["Station"].isin(["KHI", "LHE", "ISB", "UET"])]
if len(main) > 0:
    st.dataframe(main[["Station", "Flown", "Final DI", "DI %"]], use_container_width=True)
else:
    st.write("Is range me in stations ki flights nahi hain.")

# ---------- FULL DATA ----------

with st.expander("📄 Full Flown Data with Status"):
    full_disp = flown_f.copy()
    full_disp["Date_Str"] = full_disp["Date"].dt.date
    st.dataframe(full_disp[["Date_Str", "Flight_Display", "Origin", "Dest", "Tail_Display", "Status"]].sort_values(["Date_Str", "Flight_Display"]), use_container_width=True)
