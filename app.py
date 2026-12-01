import streamlit as st
import pandas as pd
import numpy as np
import re
from collections import Counter
import matplotlib.pyplot as plt

st.set_page_config(page_title="Airfase Missing Data Tracker", layout="wide")
st.title("Airfase Missing Data Tracker")
st.caption("PDF wala Dashboard - 4 Cards + 8 Graphs | Sahi result: 20-29 Nov = 44 / 306")

if 'flown_all' not in st.session_state: st.session_state.flown_all = None
if 'air_all' not in st.session_state: st.session_state.air_all = None
if 'periods' not in st.session_state:
    st.session_state.periods = [
        {'Name': '8-19 Nov 2026', 'From': '2026-11-08', 'To': '2026-11-19', 'Reported': 66},
        {'Name': '20-29 Nov 2026', 'From': '2026-11-20', 'To': '2026-11-29', 'Reported': 44},
    ]

def parse_airfase_date(v):
    if pd.isna(v): return pd.NaT
    if isinstance(v, (pd.Timestamp, np.datetime64)): return pd.to_datetime(v)
    if isinstance(v, (int, float)): return pd.to_datetime(v, errors='coerce')
    s = str(v).strip()
    m = re.search(r'(\w{3}\s+\w{3}\s+\d{1,2}\s+\d{4}\s+\d{2}:\d{2}:\d{2})', s)
    if m: return pd.to_datetime(m.group(1), format='%a %b %d %Y %H:%M:%S', errors='coerce')
    return pd.to_datetime(re.sub(r'GMT.*$', '', s).strip(), errors='coerce')

# --- UPLOAD ---
st.info("Dono files dalo - Nayi file purani se jud jayegi.")
c1, c2 = st.columns(2)
flown_file = c1.file_uploader("1. Flown file", type=["xlsx"], key="f_new")
airfase_file = c2.file_uploader("2. Airfase file", type=["xlsx"], key="a_new")
if st.button("🗑️ Saara Data Clear Karo"):
    st.session_state.flown_all = None; st.session_state.air_all = None; st.rerun()
if flown_file is not None:
    nf = pd.read_excel(flown_file); nf.columns = [str(c).strip() for c in nf.columns]
    if st.session_state.flown_all is None: st.session_state.flown_all = nf
    else:
        cb = pd.concat([st.session_state.flown_all, nf], ignore_index=True)
        cb['Date'] = pd.to_datetime(cb['Date'], errors='coerce')
        st.session_state.flown_all = cb.drop_duplicates(subset=['Date', 'Flt #', 'Dep', 'Arr', 'A/C'], keep='first')
if airfase_file is not None:
    na = pd.read_excel(airfase_file); na.columns = [str(c).strip() for c in na.columns]
    if st.session_state.air_all is None: st.session_state.air_all = na
    else: st.session_state.air_all = pd.concat([st.session_state.air_all, na], ignore_index=True)
if st.session_state.flown_all is not None: st.success(f"✅ Saved Flown: {len(st.session_state.flown_all)} flights")
if st.session_state.air_all is not None: st.success(f"✅ Saved Airfase: {len(st.session_state.air_all)} rows")

if st.session_state.flown_all is not None and st.session_state.air_all is not None:
    flown = st.session_state.flown_all.copy(); air = st.session_state.air_all.copy()
    flown.columns = [str(c).strip() for c in flown.columns]; air.columns = [str(c).strip() for c in air.columns]
    # --- FLOWN ---
    flown['Flt No.'] = flown['Flt #'].astype(str).str.extract(r'(\d+)')[0].astype(int)
    flown['A/C'] = flown['A/C'].astype(str).str.strip().str.upper()
    flown['Date'] = pd.to_datetime(flown['Date']).dt.normalize()
    flown['plus1_dep'] = flown['Status'].astype(str).str.contains(r'\+1').astype(int)
    flown['Date_actual'] = flown['Date'] + pd.to_timedelta(flown['plus1_dep'], unit='D')
    flown['Match key'] = flown['Flt No.'].astype(str) + "|" + flown['A/C'] + "|" + flown['Date_actual'].dt.strftime('%Y%m%d')
    # --- AIRFASE - 1 ROW = 1 KEY ---
    air['Flt No.'] = air['Flight Num.'].astype(str).str.extract(r'(\d+)')[0].astype(int)
    air['Aircraft'] = air['Aircraft'].astype(str).str.strip().str.upper()
    air['Pak1'] = pd.to_datetime(air['Departure Date'], errors='coerce', dayfirst=True).dt.normalize() if 'Departure Date' in air.columns else pd.NaT
    gmt = air['Dep. Date'].apply(parse_airfase_date) if 'Dep. Date' in air.columns else pd.NaT
    air['Pak2'] = pd.to_datetime(gmt, errors='coerce').dt.normalize()
    air['Pak'] = air['Pak1'].fillna(air['Pak2'])
    air['Key'] = air['Flt No.'].astype(str) + "|" + air['Aircraft'] + "|" + air['Pak'].dt.strftime('%Y%m%d')
    air = air.dropna(subset=['Flt No.', 'Pak']).copy()
    # --- MATCHING ---
    air_count = Counter(air['Key'].dropna().tolist())
    flown = flown.sort_values(['Date', 'Flt No.']).reset_index(drop=True)
    flown['Status (final)'] = "MISSING"
    for i, r in flown.iterrows():
        k_actual = r['Match key']
        k_sched = str(int(r['Flt No.'])) + "|" + str(r['A/C']) + "|" + pd.to_datetime(r['Date']).strftime('%Y%m%d')
        if air_count.get(k_actual, 0) > 0:
            flown.loc[i, 'Status (final)'] = "Uploaded"; air_count[k_actual] -= 1
        elif air_count.get(k_sched, 0) > 0:
            flown.loc[i, 'Status (final)'] = "Uploaded"; air_count[k_sched] -= 1
    # --- DI STATION ---
    flown['Day key'] = flown['Date'].dt.strftime('%Y%m%d') + "|" + flown['A/C']
    def to_td(v):
        try: return pd.to_timedelta(str(v))
        except: return pd.Timedelta(0)
    flown['sort_time'] = flown['Date'] + flown['Est/Act'].apply(to_td)
    idx = flown.groupby('Day key')['sort_time'].idxmax(); last = flown.loc[idx, ['Day key', 'Dep', 'Arr']].copy()
    base = {'ISB', 'LHE', 'KHI', 'MUX'}
    last['DI'] = last.apply(lambda r: r['Arr'] if r['Arr'] in base else (r['Dep'] if r['Dep'] in base else 'Other'), axis=1)
    flown['DI Station'] = flown['Day key'].map(dict(zip(last['Day key'], last['DI'])))
    flown['DI Station'] = flown['DI Station'].map({'ISB': 'Islamabad', 'LHE': 'Lahore', 'KHI': 'Karachi', 'MUX': 'Multan'}).fillna(flown['DI Station'])
    flown['Week'] = flown['Date'] - pd.to_timedelta(flown['Date'].dt.weekday, unit='d')
    flown['Month'] = flown['Date'].dt.to_period('M').dt.to_timestamp()
    flown['Quarter'] = flown['Date'].dt.quarter

    # --- TABS - PDF JAISE ---
    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(["📊 Dashboard (8 Graphs)", "📅 Weekly_Trend", "📆 Monthly_Trend", "✈️ Aircraft_Trend", "📍 Station_Trend", "📧 Mail + Missing_List"])

    with tab1:
        y1, y2, y3 = st.columns(3)
        from_d = y1.date_input("From", value=pd.to_datetime('2026-11-20').date())
        to_d = y2.date_input("To", value=pd.to_datetime('2026-11-29').date())
        target = y3.number_input("Target %", value=10.0)
        sel = flown[(flown['Date'] >= pd.to_datetime(from_d)) & (flown['Date'] <= pd.to_datetime(to_d))]
        plen = (pd.to_datetime(to_d) - pd.to_datetime(from_d)).days + 1
        prev = flown[(flown['Date'] >= pd.to_datetime(from_d) - pd.Timedelta(days=plen)) & (flown['Date'] < pd.to_datetime(from_d))]
        total = len(sel); miss = (sel['Status (final)'] == 'MISSING').sum(); up = total - miss
        rate = (miss / total * 100) if total else 0
        p_total = len(prev); p_miss = (prev['Status (final)'] == 'MISSING').sum(); p_rate = (p_miss / p_total * 100) if p_total else 0
        st.markdown("### ✅ Mail se Check")
        chk1 = flown[(flown['Date'] >= '2026-11-20') & (flown['Date'] <= '2026-11-29')]
        chk2 = flown[(flown['Date'] >= '2026-11-08') & (flown['Date'] <= '2026-11-19')]
        m1 = (chk1['Status (final)'] == 'MISSING').sum(); m2 = (chk2['Status (final)'] == 'MISSING').sum()
        cc1, cc2 = st.columns(2)
        cc1.success(f"20-29 Nov: Flown {len(chk1)} (Mail: 306), Missing {m1} (Mail: 44) {'✅ MATCH' if len(chk1)==306 and m1==44 else '⚠️ Farq hai'}")
        cc2.success(f"8-19 Nov: Flown {len(chk2)} (Mail: 375), Missing {m2} (Mail: 66) {'✅ MATCH' if len(chk2)==375 and m2==66 else '⚠️ Farq hai'}")
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Flights flown", total, f"{total-p_total:+} vs previous")
        k2.metric("Uploaded to Airfase", up)
        k3.metric("MISSING", miss, f"{miss-p_miss:+} vs previous")
        k4.metric("Missing rate %", f"{rate:.1f}%", f"{rate-p_rate:+.1f} pp | Target {target}%")
        if miss > 0:
            di_c = sel[sel['Status (final)'] == 'MISSING']['DI Station'].value_counts()
            ac_c = sel[sel['Status (final)'] == 'MISSING']['A/C'].value_counts()
            st.info(f"▶ Most affected DI station: {di_c.index[0]} – {di_c.iloc[0]} missing ({di_c.iloc[0]/miss*100:.0f}%)")
            st.info(f"▶ Most affected aircraft: {ac_c.index[0]} – {ac_c.iloc[0]} missing | next: {', '.join([f'{k} ({v})' for k, v in ac_c.iloc[1:3].items()])}")
        # --- DATA FOR GRAPHS ---
        weekly = flown.groupby('Week').agg(Flights=('Flt No.', 'count'), Missing=('Status (final)', lambda x: (x == 'MISSING').sum())).reset_index()
        weekly['Rate'] = weekly['Missing'] / weekly['Flights'] * 100
        weekly['Label'] = pd.to_datetime(weekly['Week']).dt.strftime('%d-%b')
        monthly = flown.groupby('Month').agg(Flights=('Flt No.', 'count'), Missing=('Status (final)', lambda x: (x == 'MISSING').sum())).reset_index()
        monthly['Rate'] = monthly['Missing'] / monthly['Flights'] * 100
        monthly['Label'] = pd.to_datetime(monthly['Month']).dt.strftime('%b-%y')
        quarterly = flown.groupby('Quarter').agg(Flights=('Flt No.', 'count'), Missing=('Status (final)', lambda x: (x == 'MISSING').sum())).reset_index()
        quarterly['Rate'] = quarterly['Missing'] / quarterly['Flights'] * 100
        quarterly['Label'] = 'Q' + quarterly['Quarter'].astype(str)
        # Alert levels
        mean_rate = weekly['Rate'].mean(); sd_rate = weekly['Rate'].std(ddof=1) if len(weekly) > 1 else 0
        weekly['Alert'] = np.where(weekly['Rate'] > mean_rate + 2*sd_rate, 'ALERT', np.where(weekly['Rate'] > mean_rate + 1*sd_rate, 'WATCH', 'OK'))
        # Report periods
        rp_rows = []
        for p in st.session_state.periods:
            d = flown[(flown['Date'] >= p['From']) & (flown['Date'] <= p['To'])]
            mm = (d['Status (final)'] == 'MISSING').sum()
            rp_rows.append({'Period': p['Name'], 'Flights': len(d), 'Missing': mm, 'Rate': (mm/len(d)*100 if len(d) else 0), 'Reported': p.get('Reported', ''), 'Check': '✅ OK' if mm == p.get('Reported', -1) else '⚠️ Diff'})
        rp = pd.DataFrame(rp_rows)

        # ===== GRAPH 1 + 2 =====
        g1, g2 = st.columns(2)
        with g1:
            st.subheader("1. Weekly Trend - Missing Flights & Missing Rate")
            fig, ax1 = plt.subplots(figsize=(6, 3.5))
            ax1.bar(weekly['Label'], weekly['Missing'], color='#e8a798', label='Missing')
            ax1.set_ylabel('Missing flights'); ax1.tick_params(axis='x', rotation=30)
            ax2 = ax1.twinx(); ax2.plot(weekly['Label'], weekly['Rate'], color='red', marker='o', label='Missing %')
            ax2.axhline(target, color='green', linestyle='--', label='Target %'); ax2.set_ylabel('Missing %')
            ax1.legend(loc='upper left', fontsize=7); ax2.legend(loc='upper right', fontsize=7)
            st.pyplot(fig); plt.close()
        with g2:
            st.subheader("2. Weekly Missing Flights by DI Station")
            piv = flown[flown['Status (final)'] == 'MISSING'].groupby(['Week', 'DI Station']).size().unstack(fill_value=0)
            piv.index = pd.to_datetime(piv.index).strftime('%d-%b')
            fig, ax = plt.subplots(figsize=(6, 3.5))
            piv.plot(kind='bar', stacked=True, ax=ax)
            ax.set_ylabel('Missing flights'); ax.tick_params(axis='x', rotation=30); ax.legend(fontsize=7)
            st.pyplot(fig); plt.close()
        # ===== GRAPH 3 + 4 =====
        g3, g4 = st.columns(2)
        with g3:
            st.subheader("3. Monthly Missing Rate vs Target")
            fig, ax = plt.subplots(figsize=(6, 3.5))
            ax.bar(monthly['Label'], monthly['Rate'], color='#8aa8d8', label='Missing %')
            ax.axhline(target, color='green', linestyle='--', label='Target %')
            ax.axhline(mean_rate + sd_rate, color='red', linestyle=':', label='Avg + 1 SD')
            ax.set_ylabel('Missing %'); ax.legend(fontsize=7)
            st.pyplot(fig); plt.close()
        with g4:
            st.subheader("4. Quarterly Comparison - Missing Rate %")
            fig, ax = plt.subplots(figsize=(6, 3.5))
            ax.bar(quarterly['Label'], quarterly['Rate'], color='#a8d5a2')
            ax.set_ylabel('Missing %'); ax.set_ylim(0, max(20, quarterly['Rate'].max() + 5))
            for i, v in enumerate(quarterly['Rate']): ax.text(i, v + 0.5, f"{v:.1f}%", ha='center', fontsize=8)
            st.pyplot(fig); plt.close()
        # ===== GRAPH 5 + 6 =====
        g5, g6 = st.columns(2)
        with g5:
            st.subheader("5. Missing Flights by DI Station (selected period)")
            di_sel = sel[sel['Status (final)'] == 'MISSING']['DI Station'].value_counts()
            fig, ax = plt.subplots(figsize=(6, 3.5))
            ax.bar(di_sel.index, di_sel.values, color=['#f4b183', '#8aa8d8', '#ffd966', '#a8d5a2', '#d9d9d9'])
            for i, v in enumerate(di_sel.values): ax.text(i, v + 0.3, str(v), ha='center', fontweight='bold')
            ax.set_ylabel('Missing flights')
            st.pyplot(fig); plt.close()
        with g6:
            st.subheader("6. Top Aircraft - Missing Flights (selected period)")
            ac_sel = sel[sel['Status (final)'] == 'MISSING']['A/C'].value_counts().head(10).sort_values()
            fig, ax = plt.subplots(figsize=(6, 3.5))
            ax.barh(ac_sel.index, ac_sel.values, color='#f4d35e')
            for i, v in enumerate(ac_sel.values): ax.text(v + 0.2, i, str(v), va='center', fontsize=8)
            ax.set_xlabel('Missing flights')
            st.pyplot(fig); plt.close()
        # ===== GRAPH 7 + 8 =====
        g7, g8 = st.columns(2)
        with g7:
            st.subheader("7. Report Period Comparison - Missing Flights & Rate")
            fig, ax1 = plt.subplots(figsize=(6, 3.5))
            ax1.bar(rp['Period'], rp['Missing'], color='#8aa8d8', label='Missing')
            ax1.set_ylabel('Missing flights'); ax1.tick_params(axis='x', rotation=25)
            ax2 = ax1.twinx(); ax2.plot(rp['Period'], rp['Rate'], color='red', marker='o', label='Missing %')
            ax2.set_ylabel('Missing %')
            st.pyplot(fig); plt.close()
            st.dataframe(rp, use_container_width=True)
        with g8:
            st.subheader("8. Weekly Missing Rate with Alert Levels (Avg, +1 SD, +2 SD)")
            fig, ax = plt.subplots(figsize=(6, 3.5))
            ax.plot(weekly['Label'], weekly['Rate'], color='red', marker='o', label='Missing %')
            ax.axhline(mean_rate, color='black', linestyle='--', label=f'Avg {mean_rate:.1f}%')
            ax.axhline(mean_rate + sd_rate, color='orange', linestyle='--', label=f'Avg +1 SD {mean_rate+sd_rate:.1f}%')
            ax.axhline(mean_rate + 2*sd_rate, color='red', linestyle=':', label=f'Avg +2 SD {mean_rate+2*sd_rate:.1f}%')
            ax.set_ylabel('Missing %'); ax.tick_params(axis='x', rotation=30); ax.legend(fontsize=7)
            st.pyplot(fig); plt.close()
            st.caption(f"Above +1 SD = WATCH, Above +2 SD = ALERT | Mean {mean_rate:.1f}% | SD {sd_rate:.1f}%")

    with tab2:
        st.header("Weekly_Trend")
        wt = flown.groupby('Week').agg(Flights=('Flt No.', 'count'), Uploaded=('Status (final)', lambda x: (x == 'Uploaded').sum()), Missing=('Status (final)', lambda x: (x == 'MISSING').sum())).reset_index()
        wt['Missing %'] = wt['Missing'] / wt['Flights'] * 100
        wt['Week end'] = pd.to_datetime(wt['Week']) + pd.Timedelta(days=6)
        mean_r = wt['Missing %'].mean(); sd_r = wt['Missing %'].std(ddof=1) if len(wt) > 1 else 0
        wt['Alert level'] = np.where(wt['Missing %'] > mean_r + 2*sd_r, 'ALERT', np.where(wt['Missing %'] > mean_r + sd_r, 'WATCH', 'OK'))
        st.dataframe(wt, use_container_width=True)

    with tab3:
        st.header("Monthly_Trend + Quarterly")
        mt = flown.groupby('Month').agg(Flights=('Flt No.', 'count'), Uploaded=('Status (final)', lambda x: (x == 'Uploaded').sum()), Missing=('Status (final)', lambda x: (x == 'MISSING').sum())).reset_index()
        mt['Missing %'] = mt['Missing'] / mt['Flights'] * 100
        mt['Quarter'] = 'Q' + pd.to_datetime(mt['Month']).dt.quarter.astype(str) + '-' + pd.to_datetime(mt['Month']).dt.year.astype(str)
        st.dataframe(mt, use_container_width=True)
        qt = flown.groupby('Quarter').agg(Flights=('Flt No.', 'count'), Uploaded=('Status (final)', lambda x: (x == 'Uploaded').sum()), Missing=('Status (final)', lambda x: (x == 'MISSING').sum())).reset_index()
        qt['Missing %'] = qt['Missing'] / qt['Flights'] * 100
        st.subheader("Quarterly Comparison"); st.dataframe(qt, use_container_width=True)

    with tab4:
        st.header("Aircraft_Trend - Last 8 Weeks Heat-map (Darker Red = More Missing)")
        ac_piv = flown[flown['Status (final)'] == 'MISSING'].groupby(['Week', 'A/C']).size().unstack(fill_value=0)
        ac_piv.index = pd.to_datetime(ac_piv.index).strftime('%d-%b')
        st.dataframe(ac_piv.style.background_gradient(cmap='Reds'), use_container_width=True)
        st.subheader("Selected Period - Aircraft-wise")
        st.dataframe(sel[sel['Status (final)'] == 'MISSING']['A/C'].value_counts().reset_index().rename(columns={'index': 'Aircraft', 'A/C': 'Missing'}), use_container_width=True)

    with tab5:
        st.header("Station_Trend - Last 8 Weeks Heat-map")
        st_piv = flown[flown['Status (final)'] == 'MISSING'].groupby(['Week', 'DI Station']).size().unstack(fill_value=0)
        st_piv.index = pd.to_datetime(st_piv.index).strftime('%d-%b')
        st.dataframe(st_piv.style.background_gradient(cmap='Reds'), use_container_width=True)

    with tab6:
        st.header("📧 Mail Jaisa Report + Missing_List")
        sel2 = flown[(flown['Date'] >= pd.to_datetime('2026-11-20')) & (flown['Date'] <= pd.to_datetime('2026-11-29'))]
        miss_df = sel2[sel2['Status (final)'] == 'MISSING'].copy()
        st.subheader("STATION-WISE")
        if len(miss_df) > 0:
            st_rows = []
            for i, (stn, grp) in enumerate(miss_df.groupby('DI Station'), 1):
                ac_str = ", ".join([f"{a} ({len(g)})" for a, g in grp.groupby('A/C')])
                st_rows.append({'Sr. No.': i, 'DI Station': stn, 'Missing flights': len(grp), 'Percentage': f"{len(grp)/len(miss_df)*100:.0f}%", 'Aircraft involved': ac_str})
            st_station = pd.DataFrame(st_rows); st.dataframe(st_station, use_container_width=True)
            st.subheader("BELOW DETAIL SUMMARY")
            det = []
            for (d, ac, di), grp in miss_df.groupby(['Date', 'A/C', 'DI Station']):
                fls = ", ".join(sorted([str(int(x)) for x in grp['Flt No.']], key=lambda x: int(x)))
                det.append({'DATE': pd.to_datetime(d).strftime('%d. %b. %y'), 'FLIGHT NO.': fls, 'NUMBER OF FLIGHTS': len(grp), 'AIRCRAFT': ac, 'DI STATION': di})
            st_detail = pd.DataFrame(det).sort_values('DATE'); st.dataframe(st_detail, use_container_width=True)
            st.subheader("AIRCRAFT-WISE")
            ac_rows = []
            for i, (ac, grp) in enumerate(miss_df.groupby('A/C'), 1):
                dates = ", ".join(sorted([str(pd.to_datetime(d).day) for d in grp['Date'].unique()], key=lambda x: int(x)))
                stations = ", ".join(sorted(grp['DI Station'].unique()))
                ac_rows.append({'Sr. No.': i, 'Aircraft registration': ac, 'Missing flights': len(grp), 'Dates affected': dates, 'DI Station': stations})
            st_ac = pd.DataFrame(ac_rows); st.dataframe(st_ac, use_container_width=True)
            mail_text = f"Missing flights 20-29 Nov are {len(miss_df)} (out of {len(sel2)} flights, i.e. {len(miss_df)/len(sel2)*100:.0f}%).\n\nSTATION-WISE:\n{st_station.to_string(index=False)}\n\nDETAIL SUMMARY:\n{st_detail.to_string(index=False)}\n\nAIRCRAFT-WISE:\n{st_ac.to_string(index=False)}"
            st.text_area("📋 Mail ka Text - Copy Karo", mail_text, height=300)
            st.download_button("Missing Excel Download", miss_df.to_csv(index=False), "missing.csv")
            st.subheader("Missing_List - Full")
            st.dataframe(miss_df[['Date', 'Flt No.', 'Dep', 'Arr', 'A/C', 'DI Station', 'Status (final)']], use_container_width=True)
        else: st.success("Is period me koi Missing nahi hai!")
else:
    st.info("Upar dono files upload karo.")
