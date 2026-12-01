import streamlit as st
import pandas as pd
import numpy as np

st.set_page_config(page_title="Airfase Missing-Data Tracker", layout="wide")
st.title("Airfase Data Upload – Missing Flights Dashboard")
st.caption("Flights actually flown vs flights uploaded to Airfase  |  PCMCIA / FDM data completeness")

flown_file = st.file_uploader("1. Flown wali file dalo (Date, Flt #, Dep, Arr, A/C)", type=["xlsx"])
airfase_file = st.file_uploader("2. Airfase wali file dalo (Aircraft, Flight Num., Dep. Date)", type=["xlsx"])

if flown_file and airfase_file:
    flown = pd.read_excel(flown_file)
    air = pd.read_excel(airfase_file)

    # --- Columns saaf karo ---
    flown.columns = [str(c).strip() for c in flown.columns]
    air.columns = [str(c).strip() for c in air.columns]

    # Flown: Date, Flt #, A/C
    flown['Flt No.'] = flown['Flt #'].astype(str).str.extract(r'(\d+)')[0].astype(int)
    flown['Date'] = pd.to_datetime(flown['Date'])
    # UTC offset: Pakistan 5, JED/MED/RUH/DMM/BAH/DOH/KWI 3, DXB/SHJ/AUH/MCT/GYD 4, SOF 2, baaki 5
    off_map = {'JED':3,'MED':3,'RUH':3,'DMM':3,'BAH':3,'DOH':3,'KWI':3,'DXB':4,'SHJ':4,'AUH':4,'MCT':4,'GYD':4,'SOF':2}
    flown['off'] = flown['Dep'].map(off_map).fillna(5)
    def to_td(v):
        try: return pd.to_timedelta(str(v))
        except: return pd.Timedelta(0)
    flown['Dep UTC'] = flown['Date'] + flown['Est/Act'].apply(to_td) + np.where(flown['Status'].astype(str).str.contains(r'\+1'), pd.Timedelta(days=1), pd.Timedelta(0)) - pd.to_timedelta(flown['off'], unit='h')
    flown['Date key'] = flown['Date'] + np.where(flown['Status'].astype(str).str.contains(r'\+1'), pd.Timedelta(days=1), pd.Timedelta(0))
    flown['Match key'] = flown['Flt No.'].astype(str) + "|" + flown['A/C'].astype(str).str.strip() + "|" + flown['Date key'].dt.strftime('%Y%m%d')

    # Airfase: Dep. Date UTC text -> Pakistan date +5h
    air['Dep UTC'] = pd.to_datetime(air['Dep. Date'], errors='coerce', utc=True).dt.tz_convert(None)
    air['Pak date'] = (air['Dep UTC'] + pd.Timedelta(hours=5)).dt.normalize()
    air['Match key'] = air['Flight Num.'].astype(str).str.extract(r'(\d+)')[0] + "|" + air['Aircraft'].astype(str).str.strip() + "|" + air['Pak date'].dt.strftime('%Y%m%d')
    air['Flt No.'] = air['Flight Num.'].astype(str).str.extract(r'(\d+)')[0].astype(int)

    # --- Data Corrections - jo Excel me hain ---
    # AP-BMO 270 -> 870, AP-BMM 170 -> 171, AP-BNU 217 -> 216, AP-EDA 811 -> 810
    # Ye Airfase me hi theek karte hain
    corr = {('AP-BMO',270):870, ('AP-BMM',170):171, ('AP-BNU',217):216, ('AP-EDA',811):810}
    def fix_air(row):
        k = (row['Aircraft'], row['Flt No.'])
        if k in corr:
            row['Flt No.'] = corr[k]
            row['Match key'] = str(corr[k]) + "|" + row['Aircraft'] + "|" + row['Pak date'].strftime('%Y%m%d')
        return row
    air = air.apply(fix_air, axis=1)

    # --- Matching: Exact key + +/- 6 hours ---
    air_keys = set(air['Match key'])
    def is_uploaded(r):
        if r['Match key'] in air_keys:
            return "Uploaded"
        # +/- 6 hours check
        cand = air[(air['Flt No.']==r['Flt No.']) & (air['Aircraft']==r['A/C'])]
        if len(cand)>0:
            diff = (cand['Dep UTC'] - r['Dep UTC']).abs()
            if (diff <= pd.Timedelta(hours=6)).any():
                return "Uploaded"
        return "MISSING"
    flown['Status (final)'] = flown.apply(is_uploaded, axis=1)

    # --- DI Station - FIXED wala rule ---
    flown['Day key'] = flown['Date'].dt.strftime('%Y%m%d') + "|" + flown['A/C']
    idx = flown.groupby('Day key')['Dep UTC'].idxmax()
    last = flown.loc[idx, ['Day key','Dep','Arr']].copy()
    base = {'ISB','LHE','KHI','MUX'}
    def di_row(r):
        if r['Arr'] in base: return r['Arr']
        if r['Dep'] in base: return r['Dep']
        return 'Other'
    last['DI'] = last.apply(di_row, axis=1)
    mp = dict(zip(last['Day key'], last['DI']))
    flown['DI Station'] = flown['Day key'].map(mp)
    name_map = {'ISB':'Islamabad','LHE':'Lahore','KHI':'Karachi','MUX':'Multan'}
    flown['DI Station'] = flown['DI Station'].map(name_map).fillna(flown['DI Station'])

    # --- Period select - Excel jaisa ---
    st.markdown("---")
    c1, c2 = st.columns(2)
    from_d = c1.date_input("Period From", value=flown['Date'].min().date())
    to_d = c2.date_input("Period To", value=flown['Date'].max().date())
    sel = flown[(flown['Date'] >= pd.to_datetime(from_d)) & (flown['Date'] <= pd.to_datetime(to_d))]
    prev_len = (pd.to_datetime(to_d) - pd.to_datetime(from_d)).days + 1
    prev = flown[(flown['Date'] >= pd.to_datetime(from_d) - pd.Timedelta(days=prev_len)) & (flown['Date'] < pd.to_datetime(from_d))]

    # --- KPI Cards - Excel Dashboard jaisi ---
    total = len(sel); miss = (sel['Status (final)']=='MISSING').sum(); up = total - miss
    rate = (miss/total*100) if total else 0
    p_total = len(prev); p_miss = (prev['Status (final)']=='MISSING').sum(); p_rate = (p_miss/p_total*100) if p_total else 0
    k1,k2,k3,k4 = st.columns(4)
    k1.metric("Flights flown", total, f"{total-p_total:+} vs previous")
    k2.metric("Uploaded to Airfase", up)
    k3.metric("MISSING (not uploaded)", miss, f"{miss-p_miss:+} vs previous")
    k4.metric("Missing rate %", f"{rate:.1f}%", f"{rate-p_rate:+.1f} pp vs previous")

    # Most affected
    if miss>0:
        di_c = sel[sel['Status (final)']=='MISSING']['DI Station'].value_counts()
        ac_c = sel[sel['Status (final)']=='MISSING']['A/C'].value_counts()
        st.info(f"▶ Most affected DI station: {di_c.index[0]} – {di_c.iloc[0]} missing flights ({di_c.iloc[0]/miss*100:.0f}% of total)")
        st.info(f"▶ Most affected aircraft: {ac_c.index[0]} – {ac_c.iloc[0]} missing flights  |  next: {', '.join([f'{k} ({v})' for k,v in ac_c.iloc[1:3].items()])}")

    # --- Graphs ---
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

    # --- Missing List ---
    st.markdown("---")
    st.subheader(f"Missing List – {miss} flights")
    miss_df = sel[sel['Status (final)']=='MISSING'][['Date','Flt #','Dep','Arr','A/C','DI Station']]
    st.dataframe(miss_df, use_container_width=True)
    st.download_button("Missing Excel Download", miss_df.to_csv(index=False), "missing.csv")
    st.download_button("Full Report Download", sel.to_csv(index=False), "full_report.csv")
else:
    st.info("Upar dono files upload karo, Dashboard khud ban jayega.")
