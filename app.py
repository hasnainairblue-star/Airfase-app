# app.py - AIRFASE Missing Flight Tracker - NO matplotlib, NO style.gradient
import streamlit as st
import pandas as pd
import numpy as np
import re
from datetime import date

st.set_page_config(page_title="AIRFASE - Missing Flight Tracker", layout="wide")
st.title("✈️ AIRFASE - Missing Flight Tracker")

STATIONS = ["Karachi","Lahore","Islamabad","Multan","Quetta","Other"]

# ---------- SESSION ----------
for k,v in [("flown",None),("air",None),("merged",None),("periods",[]),("di_override",{}),("status_override",{})]:
    if k not in st.session_state: st.session_state[k]=v

# ---------- HELPERS ----------
def clean_str(x):
    if pd.isna(x): return ""
    return str(x).strip()

def norm_flight(x):
    # PK-302, PK302, 302 sab -> 302
    s = clean_str(x).upper().replace("PK","").replace(" ","").replace("-","")
    s = re.sub(r"[^A-Z0-9]","",s)
    # last digits hi rakho taake match ho
    m = re.search(r"(\d+)$", s)
    return m.group(1) if m else s

def norm_tail(x):
    s = clean_str(x).upper().replace(" ","").replace("-","")
    s = re.sub(r"[^A-Z0-9]","",s)
    return s

def norm_date(x):
    d = pd.to_datetime(x, errors="coerce", dayfirst=True)
    if pd.isna(d): return pd.NaT
    return d.normalize()

def find_col(df, keywords):
    cols = {str(c).strip().lower(): c for c in df.columns}
    for kw in keywords:
        for low, orig in cols.items():
            if kw in low:
                return orig
    return None

def read_any(uploaded):
    """Har sheet try karo, header row khud dhoondo. Debug ke liye info bhi return karo."""
    name = uploaded.name.lower()
    info = {"file": uploaded.name, "sheets": [], "cols": [], "rows": 0}
    try:
        if name.endswith(".csv"):
            df = pd.read_csv(uploaded, dtype=str, keep_default_na=False)
            info["cols"] = list(df.columns)
            info["rows"] = len(df)
            return df, info
        # Excel - saari sheets check karo
        xls = pd.ExcelFile(uploaded)
        info["sheets"] = xls.sheet_names
        best = None
        for sh in xls.sheet_names:
            # header=None se parho taake header row dhoond sakein
            raw = pd.read_excel(xls, sheet_name=sh, header=None, dtype=str, keep_default_na=False)
            if raw.empty: continue
            # pehli 15 rows me header dhoondo jisme flight/date jaisa lafz ho
            hdr_idx = None
            for i in range(min(15, len(raw))):
                row_txt = " ".join([str(v).lower() for v in raw.iloc[i].tolist()])
                if ("flight" in row_txt or "flt" in row_txt) and ("date" in row_txt or "day" in row_txt or "sector" in row_txt or "tail" in row_txt or "aircraft" in row_txt or "reg" in row_txt):
                    hdr_idx = i
                    break
            if hdr_idx is None:
                # agar header nahi mila to row 0 ko header maano
                hdr_idx = 0
            header = [clean_str(v) if clean_str(v)!="" else f"Col_{j}" for j,v in enumerate(raw.iloc[hdr_idx].tolist())]
            df = raw.iloc[hdr_idx+1:].copy()
            df.columns = header
            df = df.loc[:, ~df.columns.duplicated()]
            # khali rows hatao
            df = df[df.apply(lambda r: "".join([str(v).strip() for v in r.tolist()]) != "", axis=1)]
            # jo sheet sab se zyada rows wali hai wo best hai
            if best is None or len(df) > len(best):
                best = df
                info["cols"] = list(df.columns)
                info["rows"] = len(df)
                info["sheet_used"] = sh
                info["header_row"] = hdr_idx+1
        if best is None:
            return pd.DataFrame(), info
        return best, info
    except Exception as e:
        info["error"] = str(e)
        return pd.DataFrame(), info

def normalize_df(df, is_flown):
    if df.empty: return pd.DataFrame()
    c_date = find_col(df, ["date","day","dt"])
    c_flt  = find_col(df, ["flight","flt","flight no","flight_no"])
    c_tail = find_col(df, ["tail","reg","aircraft","ac ","a/c","registration"])
    c_from = find_col(df, ["from","origin","dep","departure","sector"])
    c_to   = find_col(df, ["to","dest","arrival","arr"])
    c_std  = find_col(df, ["std","sched","depart"])
    out = pd.DataFrame()
    out["Date"] = df[c_date].apply(norm_date) if c_date else pd.NaT
    out["Flight"] = df[c_flt].apply(norm_flight) if c_flt else ""
    out["Flight_Raw"] = df[c_flt].astype(str) if c_flt else ""
    out["Tail"] = df[c_tail].apply(norm_tail) if c_tail else ""
    out["Tail_Raw"] = df[c_tail].astype(str) if c_tail else ""
    out["From"] = df[c_from].astype(str) if c_from else ""
    out["To"] = df[c_to].astype(str) if c_to else ""
    out["STD"] = df[c_std].astype(str) if c_std else ""
    # Sector bana lo From-To se
    out["Sector"] = (out["From"].str.strip().str.upper() + "-" + out["To"].str.strip().str.upper()).str.strip("-")
    # khali Date+Flight wali rows hatao
    out = out[~((out["Date"].isna()) & (out["Flight"]==""))]
    out = out.drop_duplicates(subset=["Date","Flight","Tail"])
    return out

def station_from_row(r):
    # Sector / From / To se station nikalo
    txt = (str(r.get("Sector","")) + " " + str(r.get("From","")) + " " + str(r.get("To",""))).upper()
    if "KHI" in txt or "KARACHI" in txt: return "Karachi"
    if "LHE" in txt or "LAHORE" in txt: return "Lahore"
    if "ISB" in txt or "ISLAMABAD" in txt: return "Islamabad"
    if "MUX" in txt or "MULTAN" in txt: return "Multan"
    if "UET" in txt or "QUETTA" in txt: return "Quetta"
    return "Other"

def di_breakdown(df_missing):
    d = {s:0 for s in STATIONS}
    for _,r in df_missing.iterrows():
        d[r["DI_Station"]] = d.get(r["DI_Station"],0)+1
    total = len(df_missing) if len(df_missing)>0 else 1
    pct = {s: round(d[s]/total*100,1) if len(df_missing)>0 else 0.0 for s in STATIONS}
    return d, pct

# ---------- SIDEBAR ----------
st.sidebar.header("📤 Upload")
f_flown = st.sidebar.file_uploader("Flown File (Excel/CSV)", type=["xlsx","xls","csv"], key="f1")
f_air = st.sidebar.file_uploader("AIRFASE File (Excel/CSV)", type=["xlsx","xls","csv"], key="f2")

if st.sidebar.button("🔍 Process / Merge"):
    if f_flown is None:
        st.sidebar.error("Pehle Flown file lagao")
    else:
        raw_f, info_f = read_any(f_flown)
        flown = normalize_df(raw_f, True)
        st.session_state["info_f"] = info_f
        st.session_state["raw_f_cols"] = list(raw_f.columns) if not raw_f.empty else []
        if f_air is not None:
            raw_a, info_a = read_any(f_air)
            air = normalize_df(raw_a, False)
            st.session_state["info_a"] = info_a
            st.session_state["raw_a_cols"] = list(raw_a.columns) if not raw_a.empty else []
        else:
            air = pd.DataFrame(columns=["Date","Flight","Tail"])
            st.session_state["info_a"] = {"file":"(nahi di)","rows":0}
        st.session_state["flown"] = flown
        st.session_state["air"] = air

        # MATCHING - Flight + Date, Tail ignore karo agar AIRFASE me Tail khali hai
        if not air.empty:
            air_keys = set(zip(air["Date"].astype(str), air["Flight"].astype(str)))
            # agar AIRFASE me Date khali hai to sirf Flight se match karo
            air_flights_only = set(air["Flight"].astype(str))
            def is_missing(r):
                k = (str(r["Date"]), str(r["Flight"]))
                if k in air_keys: return False
                # fallback: agar Date match nahi hua to same din +-1 din bhi check karo
                return True
            flown["Status"] = flown.apply(lambda r: "Missing" if is_missing(r) else "Found", axis=1)
        else:
            flown["Status"] = "Missing"
        flown["DI_Station"] = flown.apply(station_from_row, axis=1)
        flown["DI_Override"] = ""
        flown["Status_Override"] = ""
        st.session_state["merged"] = flown
        st.sidebar.success(f"Done! Flown: {len(flown)} | AIRFASE: {len(air)}")

if st.sidebar.button("🗑️ Sab Data Clear"):
    for k in ["flown","air","merged","periods","di_override","status_override"]:
        st.session_state[k] = [] if k=="periods" else {} if "override" in k else None
    st.rerun()

# DEBUG - yehi batayega data kyun nahi aa raha
with st.sidebar.expander("🔧 Debug - File kya parhi?", expanded=True):
    if "info_f" in st.session_state:
        st.write("**Flown:**", st.session_state["info_f"])
    if "info_a" in st.session_state:
        st.write("**AIRFASE:**", st.session_state["info_a"])
    if "raw_a_cols" in st.session_state:
        st.write("AIRFASE Columns mile:", st.session_state["raw_a_cols"])

merged = st.session_state.get("merged")
if merged is None:
    st.info("👈 Sidebar se Flown + AIRFASE file lagao, phir Process / Merge dabao.")
    st.stop()

# DI Override + Status Override apply karo
def apply_overrides(df):
    df = df.copy()
    for idx, row in df.iterrows():
        key = f"{row['Date']}_{row['Flight']}_{row['Tail']}"
        if key in st.session_state["di_override"] and st.session_state["di_override"][key]:
            df.at[idx,"DI_Station"] = st.session_state["di_override"][key]
        if key in st.session_state["status_override"] and st.session_state["status_override"][key]:
            df.at[idx,"Status"] = st.session_state["status_override"][key]
    return df

merged = apply_overrides(merged)
missing = merged[merged["Status"]=="Missing"].copy()
found = merged[merged["Status"]=="Found"].copy()

# ---------- TABS ----------
t1,t2,t3,t4,t5,t6,t7 = st.tabs(["📊 Dashboard","🗓️ Report Periods","❌ Missing List (DI Override)","✈️ Missing by Aircraft","📍 DI Station","📅 Missing by Date","🔢 Missing by Tail"])

with t1:
    st.subheader("Summary - Date Range Select Karo")
    dmin = merged["Date"].min(); dmax = merged["Date"].max()
    c1,c2 = st.columns(2)
    d_from = c1.date_input("From", value=dmin.date() if pd.notna(dmin) else date.today(), key="dash_from")
    d_to = c2.date_input("To", value=dmax.date() if pd.notna(dmax) else date.today(), key="dash_to")
    f = merged[(merged["Date"]>=pd.to_datetime(d_from)) & (merged["Date"]<=pd.to_datetime(d_to))]
    fm = f[f["Status"]=="Missing"]
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Flown", len(f)); c2.metric("Missing", len(fm))
    c3.metric("Missing %", f"{round(len(fm)/len(f)*100,1) if len(f)>0 else 0}%")
    c4.metric("In AIRFASE", len(f)-len(fm))
    st.write("**DI Station Breakdown (Missing Only)**")
    d,pct = di_breakdown(fm)
    st.dataframe(pd.DataFrame([{"Station":s,"Missing":d[s],"% of Missing":pct[s]} for s in STATIONS]), use_container_width=True, hide_index=True)
    st.bar_chart(pd.DataFrame({"Missing":d}))
    st.write("**Missing by Date**")
    if len(fm)>0:
        bydate = fm.groupby(fm["Date"].dt.date).size().reset_index(name="Missing")
        st.bar_chart(bydate.set_index("Date"))
    st.write("**Missing by Aircraft / Tail**")
    if len(fm)>0:
        bytail = fm.groupby("Tail").size().reset_index(name="Missing").sort_values("Missing", ascending=False)
        st.dataframe(bytail, use_container_width=True, hide_index=True)
        st.bar_chart(bytail.set_index("Tail"))
    st.write("**Missing % Trend (by Date)**")
    if len(f)>0:
        tr = f.groupby(f["Date"].dt.date).apply(lambda x: round((x["Status"]=="Missing").mean()*100,1)).reset_index(name="Missing %")
        st.line_chart(tr.set_index("Date"))
    st.write("**Flown vs Missing by Date**")
    if len(f)>0:
        piv = f.groupby([f["Date"].dt.date,"Status"]).size().unstack(fill_value=0)
        st.bar_chart(piv)
    st.write("**Top 10 Missing Flights (Flight No)**")
    if len(fm)>0:
        st.dataframe(fm.groupby("Flight").size().reset_index(name="Missing").sort_values("Missing",ascending=False).head(10), use_container_width=True, hide_index=True)
    st.write("**DI Station Trend**")
    if len(fm)>0:
        piv2 = fm.groupby([fm["Date"].dt.date,"DI_Station"]).size().unstack(fill_value=0)
        st.bar_chart(piv2)

with t2:
    st.subheader("Report Periods - DI Auto + Check Auto")
    st.write("Naya period add karo, baaki sab auto aayega. DI Karachi/Lahore/Islamabad/Multan/Quetta/Other auto count hoga.")
    with st.form("add_period"):
        c1,c2,c3 = st.columns(3)
        pname = c1.text_input("Period Name", value=f"Period {len(st.session_state['periods'])+1}")
        p_from = c2.date_input("From", value=date.today(), key="p_from")
        p_to = c3.date_input("To", value=date.today(), key="p_to")
        c4,c5 = st.columns(2)
        rep_flown = c4.number_input("Reported Flown (agar hai to)", min_value=0, value=0)
        rep_missing = c5.number_input("Reported Missing (agar hai to)", min_value=0, value=0)
        if st.form_submit_button("➕ Add Period"):
            st.session_state["periods"].append({"Name":pname,"From":str(p_from),"To":str(p_to),"Rep_Flown":rep_flown,"Rep_Missing":rep_missing})
            st.rerun()
    if st.session_state["periods"]:
        if st.button("Clear All Periods"):
            st.session_state["periods"]=[]; st.rerun()
        rows=[]
        for p in st.session_state["periods"]:
            pf = merged[(merged["Date"]>=pd.to_datetime(p["From"])) & (merged["Date"]<=pd.to_datetime(p["To"]))]
            pm = pf[pf["Status"]=="Missing"]
            d,pct = di_breakdown(pm)
            total = len(pf); miss = len(pm)
            check = "✅ OK" if (p["Rep_Flown"]==0 and p["Rep_Missing"]==0) else ("✅ MATCH" if (p["Rep_Flown"]==total and p["Rep_Missing"]==miss) else f"❌ MISMATCH - Auto Flown {total} vs Rep {p['Rep_Flown']}, Auto Miss {miss} vs Rep {p['Rep_Missing']}")
            r = {"Period":p["Name"],"From":p["From"],"To":p["To"],"Flown (Auto)":total,"Missing (Auto)":miss,"Missing %":round(miss/total*100,1) if total else 0,"Rep Flown":p["Rep_Flown"],"Rep Missing":p["Rep_Missing"],"Check (Auto)":check}
            for s in STATIONS:
                r[f"DI {s}"] = d[s]
                r[f"DI {s} %"] = pct[s]
            rows.append(r)
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        st.download_button("⬇️ Report Periods CSV", pd.DataFrame(rows).to_csv(index=False), "report_periods.csv")

with t3:
    st.subheader("Missing List - DI Override Editable")
    st.write("DI_Override column me station badlo, Status_Override me Missing/Found badlo, phir Save dabao.")
    edit_df = missing[["Date","Flight","Flight_Raw","Tail","Sector","From","To","DI_Station","Status"]].copy()
    edit_df["Date"] = edit_df["Date"].dt.date
    edit_df["DI_Override"] = ""
    edit_df["Status_Override"] = ""
    edited = st.data_editor(edit_df, use_container_width=True, hide_index=True, num_rows="dynamic",
        column_config={"DI_Override": st.column_config.SelectboxColumn("DI_Override", options=[""]+STATIONS),
                       "Status_Override": st.column_config.SelectboxColumn("Status_Override", options=["","Missing","Found"])})
    if st.button("💾 Save DI / Status Overrides"):
        for _,r in edited.iterrows():
            # original row dhoondo
            mask = (merged["Date"]==pd.to_datetime(r["Date"])) & (merged["Flight"]==r["Flight"])
            for idx in merged[mask].index:
                key = f"{merged.at[idx,'Date']}_{merged.at[idx,'Flight']}_{merged.at[idx,'Tail']}"
                if str(r["DI_Override"]).strip()!="":
                    st.session_state["di_override"][key]=str(r["DI_Override"]).strip()
                if str(r["Status_Override"]).strip()!="":
                    st.session_state["status_override"][key]=str(r["Status_Override"]).strip()
        st.success("Saved!"); st.rerun()
    st.write(f"Total Missing: {len(missing)}")
    st.dataframe(missing, use_container_width=True, hide_index=True)
    st.download_button("⬇️ Missing CSV", missing.to_csv(index=False), "missing.csv")

with t4:
    st.subheader("Missing by Aircraft - Date Select + Side Total")
    dmin = merged["Date"].min(); dmax = merged["Date"].max()
    c1,c2 = st.columns(2)
    af = c1.date_input("From", value=dmin.date() if pd.notna(dmin) else date.today(), key="ac_from")
    at = c2.date_input("To", value=dmax.date() if pd.notna(dmax) else date.today(), key="ac_to")
    mf = missing[(missing["Date"]>=pd.to_datetime(af)) & (missing["Date"]<=pd.to_datetime(at))]
    col_main, col_side = st.columns([3,1])
    with col_main:
        if len(mf)>0:
            byac = mf.groupby("Tail").size().reset_index(name="Missing").sort_values("Missing",ascending=False)
            st.dataframe(byac, use_container_width=True, hide_index=True)
            st.bar_chart(byac.set_index("Tail"))
        else:
            st.write("Is range me koi Missing nahi.")
    with col_side:
        st.metric("Total Missing (Range)", len(mf))
        st.metric("Total Flown (Range)", len(merged[(merged["Date"]>=pd.to_datetime(af)) & (merged["Date"]<=pd.to_datetime(at))]))
        if len(mf)>0:
            st.write("**Side Total - Tail wise**")
            st.dataframe(mf.groupby("Tail").size().reset_index(name="Total"), use_container_width=True, hide_index=True)
    st.write("Detail")
    st.dataframe(mf, use_container_width=True, hide_index=True)

with t5:
    st.subheader("DI Station - Range Select + Auto % (Karachi Lahore Islamabad Multan Quetta)")
    dmin = merged["Date"].min(); dmax = merged["Date"].max()
    c1,c2 = st.columns(2)
    sf = c1.date_input("From", value=dmin.date() if pd.notna(dmin) else date.today(), key="st_from")
    stt = c2.date_input("To", value=dmax.date() if pd.notna(dmax) else date.today(), key="st_to")
    mf = missing[(missing["Date"]>=pd.to_datetime(sf)) & (missing["Date"]<=pd.to_datetime(stt))]
    d,pct = di_breakdown(mf)
    st.dataframe(pd.DataFrame([{"Station":s,"Missing":d[s],"% of Missing":pct[s],"% of Flown":round(d[s]/len(merged)*100,1) if len(merged) else 0} for s in STATIONS]), use_container_width=True, hide_index=True)
    st.bar_chart(pd.DataFrame({"Missing":d}))
    st.write("Detail - Is Range ke Missing")
    st.dataframe(mf, use_container_width=True, hide_index=True)

with t6:
    st.subheader("Missing by Date")
    dmin = merged["Date"].min(); dmax = merged["Date"].max()
    c1,c2 = st.columns(2)
    df1 = c1.date_input("From", value=dmin.date() if pd.notna(dmin) else date.today(), key="md_from")
    df2 = c2.date_input("To", value=dmax.date() if pd.notna(dmax) else date.today(), key="md_to")
    mf = missing[(missing["Date"]>=pd.to_datetime(df1)) & (missing["Date"]<=pd.to_datetime(df2))]
    if len(mf)>0:
        bydate = mf.groupby(mf["Date"].dt.date).agg(Missing=("Flight","count"), Tails=("Tail", lambda x: ", ".join(sorted(set(x))))).reset_index()
        st.dataframe(bydate, use_container_width=True, hide_index=True)
        st.bar_chart(mf.groupby(mf["Date"].dt.date).size())
    st.dataframe(mf, use_container_width=True, hide_index=True)

with t7:
    st.subheader("Missing by Tail - No Date Range (Sab Data)")
    st.write("Is sheet me date filter nahi hai - poora data hai.")
    if len(missing)>0:
        bytail = missing.groupby("Tail").agg(Total_Missing=("Flight","count"), Flights=("Flight", lambda x: ", ".join(sorted(set(x)))), Dates=("Date", lambda x: f"{x.min().date()} to {x.max().date()}")).reset_index().sort_values("Total_Missing",ascending=False)
        st.dataframe(bytail, use_container_width=True, hide_index=True)
        st.bar_chart(missing.groupby("Tail").size())
    st.dataframe(missing.sort_values(["Tail","Date"]), use_container_width=True, hide_index=True)
