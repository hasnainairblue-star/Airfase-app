import streamlit as st
import pandas as pd
import numpy as np
import re

st.set_page_config(page_title="Airfase Missing-Data Tracker", layout="wide")
st.title("Airfase Data Upload – Missing Flights Dashboard")
st.caption("Flights actually flown vs flights uploaded to Airfase  |  PCMCIA / FDM data completeness")

# --- DATA SAVE - Session me purana data rakho ---
if 'flown_all' not in st.session_state:
    st.session_state.flown_all = None
if 'air_all' not in st.session_state:
    st.session_state.air_all = None

# --- Excel jaisa Airfase date parse - MID wala tareeka ---
def parse_airfase_date(v):
    if pd.isna(v):
        return pd.NaT
    if isinstance(v, (pd.Timestamp, np.datetime64)):
        return pd.to_datetime(v)
    if isinstance(v, (int, float)):
        return pd.to_datetime(v, errors='coerce')
    s = str(v).strip()
    m = re.search(r'(\w{3}\s+\w{3}\s+\d{1,2}\s+\d{4}\s+\d{2}:\d{2}:\d{2})', s)
    if m:
        return pd.to_datetime(m.group(1), format='%a %b %d %Y %H:%M:%S', errors='coerce')
    s2 = re.sub(r'GMT.*$', '', s).strip()
    return pd.to_datetime(s2, errors='coerce')

# --- Upload - SIRF NAYI FILE DALO, purani khud jud jayegi ---
st.info("💡 Sirf NAYI file upload karo. Purana data save rahega, naya us me jud jayega. Dobara wahi file daloge to double nahi hogi.")
c_up1, c_up2 = st.columns(2)
flown_file = c_up1.file_uploader("1. NAYI Flown file dalo", type=["xlsx"], key="flown_new")
airfase_file = c_up2.file_uploader("2. NAYI Airfase file dalo", type=["xlsx"], key="air_new")

# --- Clear button ---
if st.button("🗑️ Saara purana data Clear karo (naya saal / nayi shuruaat)"):
    st.session_state.flown_all = None
    st.session_state.air_all = None
    st.rerun()

# --- Nayi file ko purani me JORO ---
if flown_file is not None:
    new_flown = pd.read_excel(flown_file)
    new_flown.columns = [str(c).strip() for c in new_flown.columns]
    if st.session_state.flown_all is None:
        st.session_state.flown_all = new_flown
    else:
        combined = pd.concat([st.session_state.flown_all, new_flown], ignore_index=True)
        # Duplicate nikalo: Date + Flt # + Dep + Arr + A/C same ho to ek rakho
        combined['Date'] = pd.to_datetime(combined['Date'], errors='coerce')
        combined = combined.drop_duplicates(subset=['Date','Flt #','Dep','Arr','A/C'], keep='first')
        st.session_state.flown_all = combined

if airfase_file is not None:
    new_air = pd.read_excel(airfase_file)
    new_air.columns = [str(c).strip() for c in new_air.columns]
    if st.session_state.air_all is None:
        st.session_state.air_all = new_air
    else:
        combined = pd.concat([st.session_state.air_all, new_air], ignore_index=True)
        combined = combined.drop_duplicates(subset=['Aircraft','Flight Num.','Dep. Date'], keep='first')
        st.session_state.air_all = combined

# --- Saved data dikhao ---
if st.session_state.flown_all is not None:
    st.success(f"✅ Saved Flown data: {len(st.session_state.flown_all)} flights | {pd.to_datetime(st.session_state.flown_all['Date']).min().date()} se {pd.to_datetime(st.session_state.flown_all['Date']).max().date()} tak")
if st.session_state.air_all is not None:
    st.success(f"✅ Saved Airfase data: {len(st.session_state.air_all)} rows")

if st.session_state.flown_all is not None and st.session_state.air_all is not None:
    flown = st.session_state.flown_all.copy()
    air = st.session_state.air_all.copy()
    flown.columns = [str(c).strip() for c in flown.columns]
    air.columns = [str(c).strip() for c in air.columns]

    # --- Flown tayyari - Excel Flown_Data jaisa ---
    flown['Flt No.'] = flown['Flt #'].astype(str).str.extract(r'(\d+)')[0].astype(int)
    flown['Date'] = pd.to_datetime(flown['Date'])
    off_map = {'JED':3,'MED':3,'RUH':3,'DMM':3,'BAH':3,'DOH':3,'KWI':3,'DXB':4,'SHJ':4,'AUH':4,'MCT':4,'GYD':4,'SOF':2}
    flown['off'] = flown['Dep'].map(off_map).fillna(5)
    def to_td(v):
        try:
            return pd.to_timedelta(str(v))
        except:
            return pd.Timedelta(0)
    flown['plus1'] = flown['Status'].astype(str).str.contains(r'\+1').astype(int)
    flown['plus1_td'] = pd.to_timedelta(flown['plus1'], unit='D')
    flown['Dep UTC'] = pd.to_datetime(flown['Date'] + flown['Est/Act'].apply(to_td) + flown['plus1_td'] - pd.to_timedelta(flown['off'], unit='h'))
    flown['Date key'] = pd.to_datetime(flown['Date'] + flown['plus1_td'])
    flown['Match key'] = flown['Flt No.'].astype(str) + "|" + flown['A/C'].astype(str).str.strip() + "|" + flown['Date key'].dt.strftime('%Y%m%d')

    # --- Airfase tayyari ---
    air['Dep UTC'] = air['Dep. Date'].apply(parse_airfase_date)
    air['Dep UTC'] = pd.to_datetime(air['Dep UTC'], errors='coerce')
    air['Pak date'] = pd.to_datetime((air['Dep UTC'] + pd.Timedelta(hours=5)).dt.normalize())
    air['Flt No.'] = air['Flight Num.'].astype(str).str.extract(r'(\d+)')[0].astype(int)
    air['Match key'] = air['Flt No.'].astype(str) + "|" + air['Aircraft'].astype(str).str.strip() + "|" + air['Pak date'].dt.strftime('%Y%m%d')
    air = air.dropna(subset=['Dep UTC', 'Pak date', 'Flt No.']).copy()

    # --- Data Corrections ---
    corr = {('AP-BMO',270):870, ('AP-BMM',170):171, ('AP-BNU',217):216, ('AP-EDA',811):810}
    for (ac, old), new in corr.items():
        m = (air['Aircraft'] == ac) & (air['Flt No.'] == old)
        air.loc[m, 'Flt No.'] = new
        air.loc[m, 'Match key'] = str(new) + "|" + ac + "|" + air.loc[m, 'Pak date'].dt.strftime('%Y%m%d')

    # --- Matching: Exact key + +/- 6 ghante ---
    air_keys = set(air['Match key'])
    from collections import Counter
    air_count = Counter(air['Match key'])
    flown['Rank'] = flown.groupby('Match key').cumcount() + 1
    def is_uploaded(r):
        if air_count.get(r['Match key'], 0) >= r['Rank']:
            return "Uploaded"
        cand = air[(air['Flt No.']==r['Flt No.']) & (air['Aircraft']==r['A/C'])]
        if len(cand) > 0:
            diff = (cand['Dep UTC'] - r['Dep UTC']).abs()
            if (diff <= pd.Timedelta(hours=6)).any():
                return "Uploaded"
        return "MISSING"
    flown['Status (final)'] = flown.apply(is_uploaded, axis=1)

    # --- DI Station ---
    flown['Day key'] = flown['Date'].dt.strftime('%Y%m%d') + "|" + flown['A/C']
    idx = flown.groupby('Day key')['Dep UTC'].idxmax()
    last = flown.loc[idx, ['Day key','Dep','Arr']].copy()
    base = {'ISB','LHE','KHI','MUX'}
    def di_row(r):
        if r['Arr'] in base:
            return r['Arr']
        if r['Dep'] in base:
            return r['Dep']
        return 'Other'
    last['DI'] = last.apply(di_row, axis=1)
    mp = dict(zip(last['Day key'], last['DI']))
    flown['DI Station'] = flown['Day key'].map(mp)
    name_map = {'ISB':'Islamabad','LHE':'Lahore','KHI':'Karachi','MUX':'Multan'}
    flown['DI Station'] = flown['DI Station'].map(name_map).fillna(flown['DI Station'])

    # --- Test check 8-19 Nov ---
    test = flown[(flown['Date'] >= '2026-11-08') & (flown['Date'] <= '2026-11-19')]
    t_miss = (test['Status (final)']=='MISSING').sum()
    if len(test) > 0:
        if len(test)==375 and t_miss==66:
            st.success("✅ Test OK - Guide jaisa: 8-19 Nov = 375 flown, 309 uploaded, 66 MISSING (17.6%)")
        else:
            st.warning(f"⚠️ Test check 8-19 Nov: Flown {len(test)} (Guide: 375), Missing {t_miss} (Guide: 66)")

    # --- Period select ---
    st.markdown("---")
    c1, c2 = st.columns(2)
    from_d = c1.date_input("Period From", value=pd.to_datetime('2026-11-08').date())
    to_d = c2.date_input("Period To", value=pd.to_datetime('2026-11-19').date())
    sel = flown[(flown['Date'] >= pd.to_datetime(from_d)) & (flown['Date'] <= pd.to_datetime(to_d))]
    prev_len = (pd.to_datetime(to_d) - pd.to_datetime(from_d)).days + 1
    prev = flown[(flown['Date'] >= pd.to_datetime(from_d) - pd.Timedelta(days=prev_len)) & (flown['Date'] < pd.to_datetime(from_d))]

    total = len(sel)
    miss = (sel['Status (final)']=='MISSING').sum()
    up = total - miss
    rate = (miss/total*100) if total else 0
    p_total = len(prev)
    p_miss = (prev['Status (final)']=='MISSING').sum()
    p_rate = (p_miss/p_total*100) if p_total else 0

    k1,k2,k3,k4 = st.columns(4)
    k1.metric("Flights flown", total, f"{total-p_total:+} vs previous")
    k2.metric("Uploaded to Airfase", up)
    k3.metric("MISSING (not uploaded)", miss, f"{miss-p_miss:+} vs previous")
    k4.metric("Missing rate %", f"{rate:.1f}%", f"{rate-p_rate:+.1f} pp vs previous")

    if miss > 0:
        di_c = sel[sel['Status (final)']=='MISSING']['DI Station'].value_counts()
        ac_c = sel[sel['Status (final)']=='MISSING']['A/C'].value_counts()
        st.info(f"▶ Most affected DI station: {di_c.index[0]} – {di_c.iloc[0]} missing flights ({di_c.iloc[0]/miss*100:.0f}% of total)")
        nxt = ', '.join([f"{k} ({v})" for k,v in ac_c.iloc[1:3].items()])
        st.info(f"▶ Most affected aircraft: {ac_c.index[0]} – {ac_c.iloc[0]} missing flights  |  next: {nxt}")

    st.markdown("---")
    st.subheader("Weekly Trend – Missing Flights")
    flown['Week'] = flown['Date'] - pd.to_timedelta(flown['Date'].dt.weekday, unit='d')
    weekly = flown.groupby('Week').agg(Flights=('Flt No.','count'), Missing=('Status (final)', lambda x: (x=='MISSING').sum()))
    weekly['Missing %'] = weekly['Missing']/weekly['Flights']*100
    st.bar_chart(weekly[['Flights','Missing']])
    st.line_chart(weekly['Missing %'])
    st.dataframe(weekly)

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("DI Station – Missing")
        st.bar_chart(sel[sel['Status (final)']=='MISSING']['DI Station'].value_counts())
        st.dataframe(sel[sel['Status (final)']=='MISSING']['DI Station'].value_counts())
    with col2:
        st.subheader("Aircraft – Missing")
        st.bar_chart(sel[sel['Status (final)']=='MISSING']['A/C'].value_counts())
        st.dataframe(sel[sel['Status (final)']=='MISSING']['A/C'].value_counts())

    st.markdown("---")
    st.subheader(f"Missing List – {miss} flights")
    miss_df = sel[sel['Status (final)']=='MISSING'][['Date','Flt #','Dep','Arr','A/C','DI Station']]
    st.dataframe(miss_df, use_container_width=True)
    st.download_button("Missing Excel Download", miss_df.to_csv(index=False), "missing.csv")
    st.download_button("Full Report Download", sel.to_csv(index=False), "full_report.csv")
else:
    st.info("Upar dono files upload karo, Dashboard khud ban jayega.")
