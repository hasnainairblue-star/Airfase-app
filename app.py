# app.py - NO matplotlib, NO .style - sirf streamlit + pandas
import streamlit as st
import pandas as pd
import numpy as np
import re
from datetime import date

st.set_page_config(page_title="AIRFASE Tracker", layout="wide")
st.title("✈️ AIRFASE - Missing Flight Tracker")

# ---------- SESSION ----------
for k, v in {
    "flown_all": pd.DataFrame(),
    "air_all": pd.DataFrame(),
    "periods": [],
    "di_override": {},
    "status_override": {},
}.items():
    if k not in st.session_state:
        st.session_state[k] = v

# ---------- HELPERS ----------
def clean_col(c):
    return re.sub(r'[^a-z0-9]', '', str(c).lower())

def find_col(df, keys):
    m = {clean_col(c): c for c in df.columns}
    for k in keys:
        if k in m:
            return m[k]
    for c in df.columns:
        cc = clean_col(c)
        for k in keys:
            if k in cc:
                return c
    return None

def norm_date(s):
    return pd.to_datetime(s, errors='coerce', dayfirst=True).dt.normalize()

def norm_tail(s):
    return s.astype(str).str.upper().str.strip().str.replace(r'[^A-Z0-9]', '', regex=True)

def norm_flight(s):
    return s.astype(str).str.upper().str.strip().str.replace(r'[^A-Z0-9]', '', regex=True)

STATIONS = ["Karachi", "Lahore", "Islamabad", "Multan", "Quetta"]
def station_of(text):
    t = str(text).upper()
    if "KARACHI" in t or "KHI" in t: return "Karachi"
    if "LAHORE" in t or "LHE" in t: return "Lahore"
    if "ISLAMABAD" in t or "ISB" in t: return "Islamabad"
    if "MULTAN" in t or "MUX" in t: return "Multan"
    if "QUETTA" in t or "UET" in t: return "Quetta"
    return "Other"

def calc_di(row):
    # Auto DI: Flown file ke Remarks / Status / Delay Reason se station nikalta hai
    txt = f"{row.get('Remarks','')} {row.get('Status','')} {row.get('DelayReason','')} {row.get('Delay_Code','')}"
    return station_of(txt)

def get_flown():
    df = st.session_state.flown_all.copy()
    if df.empty: return df
    # DI Override apply
    def apply_di(r):
        key = f"{r.get('Date','')}|{r.get('Flight','')}|{r.get('Tail','')}"
        if key in st.session_state.di_override and st.session_state.di_override[key]:
            return st.session_state.di_override[key]
        return r.get("DI_Auto", "")
    df["DI"] = df.apply(apply_di, axis=1)
    def apply_st(r):
        key = f"{r.get('Date','')}|{r.get('Flight','')}|{r.get('Tail','')}"
        if key in st.session_state.status_override and st.session_state.status_override[key]:
            return st.session_state.status_override[key]
        return r.get("Status_Raw", "")
    df["Status_Final"] = df.apply(apply_st, axis=1)
    return df

def di_breakdown(df):
    # df = flown filtered, return dict Karachi..Other + Total + %
    out = {}
    total_flown = len(df)
    miss = df[df["Status_Final"].astype(str).str.upper().str.contains("MISS|CANCEL|NO FLY|NOT FLOWN|DID NOT", na=False)]
    for s in STATIONS + ["Other"]:
        c = len(miss[miss["DI"] == s])
        out[f"DI_{s}"] = c
        out[f"DI_{s}_%"] = round(c / len(miss) * 100, 1) if len(miss) else 0.0
    out["Flown"] = total_flown
    out["Missing"] = len(miss)
    out["Missing_%"] = round(len(miss) / total_flown * 100, 1) if total_flown else 0.0
    return out, miss

# ---------- SIDEBAR UPLOAD ----------
st.sidebar.header("📤 Upload")
f1 = st.sidebar.file_uploader("Flown File (Excel/CSV)", type=["xlsx", "xls", "csv"])
f2 = st.sidebar.file_uploader("AIRFASE File (Excel/CSV)", type=["xlsx", "xls", "csv"])
if st.sidebar.button("🔄 Process / Merge"):
    if f1 is None or f2 is None:
        st.sidebar.error("Dono files chahiye")
    else:
        def read(f):
            return pd.read_csv(f) if f.name.lower().endswith(".csv") else pd.read_excel(f)
        try:
            flown_raw, air_raw = read(f1), read(f2)
            # Flown parse
            dcol = find_col(flown_raw, ["date", "flightdate", "day"])
            fcol = find_col(flown_raw, ["flight", "flightno", "flt"])
            tcol = find_col(flown_raw, ["tail", "aircraft", "reg", "ac"])
            scol = find_col(flown_raw, ["status", "remarks", "result", "flown"])
            rcol = find_col(flown_raw, ["remarks", "remark", "comment", "delayreason", "delaycode"])
            flown = pd.DataFrame({
                "Date": norm_date(flown_raw[dcol]) if dcol else pd.NaT,
                "Flight": norm_flight(flown_raw[fcol]) if fcol else "",
                "Tail": norm_tail(flown_raw[tcol]) if tcol else "",
                "Status_Raw": flown_raw[scol].astype(str) if scol else "",
                "Remarks": flown_raw[rcol].astype(str) if rcol else "",
            })
            flown["DI_Auto"] = flown.apply(calc_di, axis=1)
            flown = flown.dropna(subset=["Date"])
            # AIRFASE parse
            ad = find_col(air_raw, ["date", "flightdate"])
            af = find_col(air_raw, ["flight", "flightno"])
            at = find_col(air_raw, ["tail", "aircraft", "reg"])
            air = pd.DataFrame({
                "Date": norm_date(air_raw[ad]) if ad else pd.NaT,
                "Flight": norm_flight(air_raw[af]) if af else "",
                "Tail": norm_tail(air_raw[at]) if at else "",
            }).dropna(subset=["Date"])
            # Merge - keep old + new, drop duplicates
            old_f = st.session_state.flown_all
            old_a = st.session_state.air_all
            flown_all = pd.concat([old_f, flown], ignore_index=True).drop_duplicates(subset=["Date", "Flight", "Tail"], keep="last") if not old_f.empty else flown
            air_all = pd.concat([old_a, air], ignore_index=True).drop_duplicates(subset=["Date", "Flight", "Tail"], keep="last") if not old_a.empty else air
            st.session_state.flown_all = flown_all
            st.session_state.air_all = air_all
            st.sidebar.success(f"Done! Flown: {len(flown_all)} | AIRFASE: {len(air_all)}")
        except Exception as e:
            st.sidebar.error(f"Error: {e}")

if st.sidebar.button("🗑️ Sab Data Clear"):
    st.session_state.flown_all = pd.DataFrame()
    st.session_state.air_all = pd.DataFrame()
    st.session_state.di_override = {}
    st.session_state.status_override = {}
    st.session_state.periods = []
    st.rerun()

flown = get_flown()
air = st.session_state.air_all

# ---------- MISSING CALC ----------
if not flown.empty and not air.empty:
    flown["Key"] = flown["Date"].astype(str) + "|" + flown["Flight"] + "|" + flown["Tail"]
    air["Key"] = air["Date"].astype(str) + "|" + air["Flight"] + "|" + air["Tail"]
    air_keys = set(air["Key"])
    flown["In_AIRFASE"] = flown["Key"].isin(air_keys)
    flown["Missing"] = ~flown["In_AIRFASE"]
else:
    if not flown.empty:
        flown["In_AIRFASE"] = False
        flown["Missing"] = True

if flown.empty:
    st.info("👆 Sidebar se Flown + AIRFASE files upload karke Process dabao.")
    st.stop()

# Global date range
min_d, max_d = flown["Date"].min().date(), flown["Date"].max().date()
st.sidebar.markdown("---")
st.sidebar.write(f"Data: {min_d} se {max_d} | Total Flown: {len(flown)}")

# ---------- TABS ----------
tabs = st.tabs(["📊 Dashboard", "📅 Report Periods", "❌ Missing List (DI Override)", "✈️ Missing by Aircraft", "📍 DI Station", "📆 Missing by Date", "🔢 Missing by Tail"])

# ===== 1 DASHBOARD =====
with tabs[0]:
    st.subheader("Summary - Date Range Select Karo")
    c1, c2 = st.columns(2)
    sd = c1.date_input("From", min_d, min_value=min_d, max_value=max_d, key="dash_from")
    ed = c2.date_input("To", max_d, min_value=min_d, max_value=max_d, key="dash_to")
    f = flown[(flown["Date"].dt.date >= sd) & (flown["Date"].dt.date <= ed)]
    br, miss_df = di_breakdown(f)
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Flown", br["Flown"])
    k2.metric("Missing", br["Missing"])
    k3.metric("Missing %", f"{br['Missing_%']}%")
    k4.metric("In AIRFASE", int(f["In_AIRFASE"].sum()) if "In_AIRFASE" in f else 0)
    st.write("**DI Station Breakdown (Missing Only)**")
    st.dataframe(pd.DataFrame([{
        "Station": s, "Missing": br[f"DI_{s}"], "% of Missing": br[f"DI_{s}_%"]
    } for s in STATIONS + ["Other"]]), use_container_width=True)
    # 8 Graphs - Streamlit native, NO matplotlib
    st.write("### 📈 Graphs")
    daily = f.groupby(f["Date"].dt.date).agg(Flown=("Flight", "count"), Missing=("Missing", "sum")).reset_index().rename(columns={"Date": "Day"})
    st.write("1. Daily Flown vs Missing")
    st.bar_chart(daily.set_index("Day"))
    st.write("2. Missing % Trend (Daily)")
    daily["Missing_%"] = (daily["Missing"] / daily["Flown"] * 100).round(1)
    st.line_chart(daily.set_index("Day")[["Missing_%"]])
    st.write("3. Missing by DI Station")
    di_c = miss_df.groupby("DI").size() if not miss_df.empty else pd.Series(dtype=int)
    st.bar_chart(di_c)
    st.write("4. Missing by Aircraft (Top 15)")
    ac = miss_df.groupby("Tail").size().sort_values(ascending=False).head(15) if not miss_df.empty else pd.Series(dtype=int)
    st.bar_chart(ac)
    st.write("5. Missing by Flight No (Top 15)")
    fl = miss_df.groupby("Flight").size().sort_values(ascending=False).head(15) if not miss_df.empty else pd.Series(dtype=int)
    st.bar_chart(fl)
    st.write("6. Missing by Weekday")
    wd = miss_df.groupby(miss_df["Date"].dt.day_name()).size() if not miss_df.empty else pd.Series(dtype=int)
    st.bar_chart(wd)
    st.write("7. Flown vs Missing - Stacked Daily")
    st.area_chart(daily.set_index("Day")[["Flown", "Missing"]])
    st.write("8. DI Station % Share")
    st.bar_chart(pd.DataFrame({"%": [br[f"DI_{s}_%"] for s in STATIONS + ["Other"]]}, index=STATIONS + ["Other"]))

# ===== 2 REPORT PERIODS =====
with tabs[1]:
    st.subheader("📅 Report Periods - DI Station Auto + Check Auto")
    st.write("Naya period add karo. DI auto flown data se aayega. Check = Reported Missing vs Auto Missing ka farq.")
    with st.form("add_period"):
        p1, p2, p3, p4 = st.columns(4)
        pname = p1.text_input("Period Name", value=f"Period {len(st.session_state.periods)+1}")
        pfrom = p2.date_input("From", min_d)
        pto = p3.date_input("To", max_d)
        rep_miss = p4.number_input("Reported Missing (manual)", min_value=0, value=0)
        rep_flown = st.number_input("Reported Flown (manual, optional)", min_value=0, value=0)
        if st.form_submit_button("➕ Add Period"):
            st.session_state.periods.append({"Name": pname, "From": str(pfrom), "To": str(pto), "Reported_Missing": int(rep_miss), "Reported_Flown": int(rep_flown)})
            st.rerun()
    if st.session_state.periods:
        rows = []
        for i, p in enumerate(st.session_state.periods):
            pf = flown[(flown["Date"].dt.date >= pd.to_datetime(p["From"]).date()) & (flown["Date"].dt.date <= pd.to_datetime(p["To"]).date())]
            br, _ = di_breakdown(pf)
            auto_miss = br["Missing"]
            auto_flown = br["Flown"]
            check_miss = int(p["Reported_Missing"]) - auto_miss if p["Reported_Missing"] else 0
            check_flown = int(p["Reported_Flown"]) - auto_flown if p["Reported_Flown"] else 0
            r = {"#": i+1, "Period": p["Name"], "From": p["From"], "To": p["To"],
                 "Auto Flown": auto_flown, "Reported Flown": p["Reported_Flown"], "Check Flown (Rep-Auto)": check_flown,
                 "Auto Missing": auto_miss, "Reported Missing": p["Reported_Missing"], "Check Missing (Rep-Auto)": check_miss,
                 "Auto Missing %": br["Missing_%"]}
            for s in STATIONS + ["Other"]:
                r[f"DI {s}"] = br[f"DI_{s}"]
                r[f"DI {s} %"] = br[f"DI_{s}_%"]
            rows.append(r)
        st.dataframe(pd.DataFrame(rows), use_container_width=True)
        if st.button("🗑️ Last Period Delete"):
            st.session_state.periods.pop()
            st.rerun()
    else:
        st.info("Abhi koi period nahi. Upar se add karo.")

# ===== 3 MISSING LIST + DI OVERRIDE =====
with tabs[2]:
    st.subheader("❌ Missing List - DI Override Editable")
    st.write("DI column ko yahin edit karo. Auto DI galat ho to yahan se Karachi / Lahore / Islamabad / Multan / Quetta / Other select karo. Save dabate hi sab sheets me update ho jayega.")
    miss_only = flown[flown["Missing"] == True].copy() if "Missing" in flown else flown.copy()
    # Filters
    fc1, fc2, fc3 = st.columns(3)
    f_from = fc1.date_input("From", min_d, key="miss_from")
    f_to = fc2.date_input("To", max_d, key="miss_to")
    f_di = fc3.multiselect("DI Filter", STATIONS + ["Other"], default=STATIONS + ["Other"])
    mf = miss_only[(miss_only["Date"].dt.date >= f_from) & (miss_only["Date"].dt.date <= f_to) & (miss_only["DI"].isin(f_di))]
    mf_show = mf[["Date", "Flight", "Tail", "Status_Raw", "Remarks", "DI"]].copy()
    mf_show["Date"] = mf_show["Date"].dt.date
    mf_show = mf_show.rename(columns={"Status_Raw": "Status"})
    edited = st.data_editor(mf_show, use_container_width=True, num_rows="dynamic",
        column_config={"DI": st.column_config.SelectboxColumn("DI (Editable)", options=STATIONS + ["Other"], required=True)},
        key="di_editor")
    if st.button("💾 Save DI Overrides"):
        for _, r in edited.iterrows():
            key = f"{r['Date']}|{r['Flight']}|{r['Tail']}"
            # Date object ko string me convert - get_flown me Date Timestamp hota hai, is liye dono format try
            st.session_state.di_override[key] = r["DI"]
            # Timestamp format bhi save karo taake match ho jaye
            try:
                ts = pd.to_datetime(r["Date"]).strftime("%Y-%m-%d %H:%M:%S")
                st.session_state.di_override[f"{ts}|{r['Flight']}|{r['Tail']}"] = r["DI"]
            except Exception:
                pass
        st.success("DI Overrides Saved! Dashboard / Periods / Station sab update ho gaya.")
        st.rerun()
    st.write(f"Total Missing (filter me): **{len(mf)}**")
    st.download_button("⬇️ Missing CSV Download", mf_show.to_csv(index=False), "missing.csv")

# ===== 4 MISSING BY AIRCRAFT =====
with tabs[3]:
    st.subheader("✈️ Missing Flight by Aircraft - Date Selection + Side Total")
    a1, a2 = st.columns(2)
    a_from = a1.date_input("From", min_d, key="ac_from")
    a_to = a2.date_input("To", max_d, key="ac_to")
    af = flown[(flown["Date"].dt.date >= a_from) & (flown["Date"].dt.date <= a_to)]
    miss_a = af[af["Missing"] == True] if "Missing" in af else pd.DataFrame()
    tbl = af.groupby("Tail").agg(Flown=("Flight", "count"), Missing=("Missing", "sum")).reset_index() if not af.empty else pd.DataFrame(columns=["Tail", "Flown", "Missing"])
    if not tbl.empty:
        tbl["Missing_%"] = (tbl["Missing"] / tbl["Flown"] * 100).round(1)
        tbl = tbl.sort_values("Missing", ascending=False)
        # Side Total
        col_t, col_side = st.columns([3, 1])
        col_t.dataframe(tbl, use_container_width=True)
        with col_side:
            st.write("**Side Total**")
            st.metric("Total Flown", int(tbl["Flown"].sum()))
            st.metric("Total Missing", int(tbl["Missing"].sum()))
            st.metric("Overall Missing %", f"{round(tbl['Missing'].sum()/tbl['Flown'].sum()*100,1) if tbl['Flown'].sum() else 0}%")
            st.write("**DI Wise (is range me)**")
            st.dataframe(miss_a.groupby("DI").size().reset_index(name="Missing") if not miss_a.empty else pd.DataFrame(), use_container_width=True)
        st.bar_chart(tbl.set_index("Tail")["Missing"])

# ===== 5 DI STATION =====
with tabs[4]:
    st.subheader("📍 DI Station - Range Selection + Auto %")
    s1, s2 = st.columns(2)
    s_from = s1.date_input("From", min_d, key="st_from")
    s_to = s2.date_input("To", max_d, key="st_to")
    sf = flown[(flown["Date"].dt.date >= s_from) & (flown["Date"].dt.date <= s_to)]
    br, miss_s = di_breakdown(sf)
    st.write(f"Range: {s_from} to {s_to} | Flown: {br['Flown']} | Missing: {br['Missing']} | Missing %: {br['Missing_%']}%")
    di_df = pd.DataFrame([{"Station": s, "Missing": br[f"DI_{s}"], "% of Missing": br[f"DI_{s}_%"], "% of Flown": round(br[f"DI_{s}"]/br["Flown"]*100, 1) if br["Flown"] else 0} for s in STATIONS + ["Other"]])
    st.dataframe(di_df, use_container_width=True)
    st.bar_chart(di_df.set_index("Station")["Missing"])
    st.write("**Daily DI Trend**")
    if not miss_s.empty:
        daily_di = miss_s.groupby([miss_s["Date"].dt.date, "DI"]).size().unstack(fill_value=0)
        st.bar_chart(daily_di)
    st.write("**Is Range ki Missing Detail**")
    st.dataframe(miss_s[["Date", "Flight", "Tail", "DI", "Status_Raw"]], use_container_width=True)

# ===== 6 MISSING BY DATE =====
with tabs[5]:
    st.subheader("📆 Missing Flight by Date - Date Range Select")
    d1, d2 = st.columns(2)
    d_from = d1.date_input("From", min_d, key="dt_from")
    d_to = d2.date_input("To", max_d, key="dt_to")
    df2 = flown[(flown["Date"].dt.date >= d_from) & (flown["Date"].dt.date <= d_to)]
    bydate = df2.groupby(df2["Date"].dt.date).agg(Flown=("Flight", "count"), Missing=("Missing", "sum")).reset_index().rename(columns={"Date": "Date"})
    bydate["Missing_%"] = (bydate["Missing"] / bydate["Flown"] * 100).round(1)
    st.dataframe(bydate, use_container_width=True)
    st.bar_chart(bydate.set_index("Date")[["Flown", "Missing"]])
    st.metric("Total Missing (is range)", int(bydate["Missing"].sum()))

# ===== 7 MISSING BY TAIL - NO DATE RANGE =====
with tabs[6]:
    st.subheader("🔢 Missing Flight by Tail - No Date Range (Poora Data)")
    st.write("Is sheet me date filter NAHI hai. Poore data ka tail-wise total hai.")
    miss_all = flown[flown["Missing"] == True] if "Missing" in flown else pd.DataFrame()
    bytail = flown.groupby("Tail").agg(Flown=("Flight", "count"), Missing=("Missing", "sum")).reset_index().sort_values("Missing", ascending=False)
    bytail["Missing_%"] = (bytail["Missing"] / bytail["Flown"] * 100).round(1)
    # DI breakdown per tail
    if not miss_all.empty:
        di_pivot = miss_all.groupby(["Tail", "DI"]).size().unstack(fill_value=0)
        for s in STATIONS + ["Other"]:
            if s not in di_pivot.columns:
                di_pivot[s] = 0
        bytail = bytail.merge(di_pivot[STATIONS + ["Other"]].reset_index(), on="Tail", how="left").fillna(0)
    st.dataframe(bytail, use_container_width=True)
    st.bar_chart(bytail.set_index("Tail")["Missing"])
    st.metric("Total Missing (All Data)", int(bytail["Missing"].sum()))
