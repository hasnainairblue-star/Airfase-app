import streamlit as st
import pandas as pd
import numpy as np
import re
from collections import Counter
import matplotlib.pyplot as plt

st.set_page_config(page_title="Airfase Missing Data Tracker", layout="wide")
st.title("Airfase Missing Data Tracker")

if 'flown_all' not in st.session_state: st.session_state.flown_all = None
if 'air_all' not in st.session_state: st.session_state.air_all = None
if 'di_override' not in st.session_state: st.session_state.di_override = {}
if 'status_override' not in st.session_state: st.session_state.status_override = {}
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

c1, c2 = st.columns(2)
flown_file = c1.file_uploader("1. Flown file", type=["xlsx"], key="f_new")
airfase_file = c2.file_uploader("2. Airfase file", type=["xlsx"], key="a_new")
if st.button("🗑️ Saara Data Clear Karo"):
    st.session_state.flown_all = None; st.session_state.air_all = None; st.session_state.di_override = {}; st.session_state.status_override = {}; st.rerun()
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
if st.session_state.flown_all is not None: st.success(f"✅ Saved Flown: {len(st.session_state.flown_all)}")
if st.session_state.air_all is not None: st.success(f"✅ Saved Airfase: {len(st.session_state.air_all)}")

if st.session_state.flown_all is not None and st.session_state.air_all is not None:
    flown = st.session_state.flown_all.copy(); air = st.session_state.air_all.copy()
    flown.columns = [str(c).strip() for c in flown.columns]; air.columns = [str(c).strip() for c in air.columns]
    flown['Flt No.'] = flown['Flt #'].astype(str).str.extract(r'(\d+)')[0].astype(int)
    flown['A/C'] = flown['A/C'].astype(str).str.strip().str.upper()
    flown['Date'] = pd.to_datetime(flown['Date']).dt.normalize()
    flown['plus1_dep'] = flown['Status'].astype(str).str.contains(r'\+1').astype(int)
    flown['Date_actual'] = flown['Date'] + pd.to_timedelta(flown['plus1_dep'], unit='D')
    flown['Match key'] = flown['Flt No.'].astype(str) + "|" + flown['A/C'] + "|" + flown['Date_actual'].dt.strftime('%Y%m%d')
    flown['RowKey'] = flown['Date'].dt.strftime('%Y%m%d') + "|" + flown['Flt No.'].astype(str) + "|" + flown['A/C']
    air['Flt No.'] = air['Flight Num.'].astype(str).str.extract(r'(\d+)')[0].astype(int)
    air['Aircraft'] = air['Aircraft'].astype(str).str.strip().str.upper()
    air['Pak1'] = pd.to_datetime(air['Departure Date'], errors='coerce', dayfirst=True).dt.normalize() if 'Departure Date' in air.columns else pd.NaT
    gmt = air['Dep. Date'].apply(parse_airfase_date) if 'Dep. Date' in air.columns else pd.NaT
    air['Pak2'] = pd.to_datetime(gmt, errors='coerce').dt.normalize()
    air['Pak'] = air['Pak1'].fillna(air['Pak2'])
    air['Key'] = air['Flt No.'].astype(str) + "|" + air['Aircraft'] + "|" + air['Pak'].dt.strftime('%Y%m%d')
    air = air.dropna(subset=['Flt No.', 'Pak']).copy()
    air_count = Counter(air['Key'].dropna().tolist())
    flown = flown.sort_values(['Date', 'Flt No.']).reset_index(drop=True)
    flown['Status (final)'] = "MISSING"
    for i, r in flown.iterrows():
        if r['RowKey'] in st.session_state.status_override:
            flown.loc[i, 'Status (final)'] = st.session_state.status_override[r['RowKey']]
            continue
        k_actual = r['Match key']
        k_sched = str(int(r['Flt No.'])) + "|" + str(r['A/C']) + "|" + pd.to_datetime(r['Date']).strftime('%Y%m%d')
        if air_count.get(k_actual, 0) > 0:
            flown.loc[i, 'Status (final)'] = "Uploaded"; air_count[k_actual] -= 1
        elif air_count.get(k_sched, 0) > 0:
            flown.loc[i, 'Status (final)'] = "Uploaded"; air_count[k_sched] -= 1
    flown['Day key'] = flown['Date'].dt.strftime('%Y%m%d') + "|" + flown['A/C']
    def to_td(v):
        try: return pd.to_timedelta(str(v))
        except: return pd.Timedelta(0)
    flown['sort_time'] = flown['Date'] + flown['Est/Act'].apply(to_td)
    idx = flown.groupby('Day key')['sort_time'].idxmax(); last = flown.loc[idx, ['Day key', 'Dep', 'Arr']].copy()
    base = {'ISB', 'LHE', 'KHI', 'MUX', 'UET'}
    last['DI'] = last.apply(lambda r: r['Arr'] if r['Arr'] in base else (r['Dep'] if r['Dep'] in base else 'Other'), axis=1)
    flown['DI Auto'] = flown['Day key'].map(dict(zip(last['Day key'], last['DI'])))
    flown['DI Auto'] = flown['DI Auto'].map({'ISB': 'Islamabad', 'LHE': 'Lahore', 'KHI': 'Karachi', 'MUX': 'Multan', 'UET': 'Quetta'}).fillna(flown['DI Auto'])
    flown['DI Station'] = flown['RowKey'].map(st.session_state.di_override).fillna(flown['DI Auto'])
    flown['Week'] = flown['Date'] - pd.to_timedelta(flown['Date'].dt.weekday, unit='d')
    flown['Month'] = flown['Date'].dt.to_period('M').dt.to_timestamp()
    flown['Quarter'] = flown['Date'].dt.quarter
    DI_LIST = ['Islamabad', 'Lahore', 'Karachi', 'Multan', 'Quetta', 'Other']

    def di_breakdown(df):
        m = df[df['Status (final)'] == 'MISSING']
        out = {}
        for d in DI_LIST:
            out[d] = (m['DI Station'] == d).sum()
            out[d + ' %'] = round((out[d] / len(m) * 100) if len(m) else 0, 1)
        out['Total Missing'] = len(m)
        return out

    tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs(["📊 Dashboard (8 Graphs)", "📋 Report_Periods (DI + Check Auto)", "📝 Missing_List (DI / Status Edit)", "✈️ Missing by Aircraft", "📍 DI Station Sheet", "📅 Missing by Date + by Tail", "🗂️ Old Data Delete / Edit"])

    with tab1:
        y1, y2, y3 = st.columns(3)
        from_d = y1.date_input("From", value=pd.to_datetime('2026-11-20').date(), key="dash_from")
        to_d = y2.date_input("To", value=pd.to_datetime('2026-11-29').date(), key="dash_to")
        target = y3.number_input("Target %", value=10.0, key="dash_target")
        sel = flown[(flown['Date'] >= pd.to_datetime(from_d)) & (flown['Date'] <= pd.to_datetime(to_d))]
        plen = (pd.to_datetime(to_d) - pd.to_datetime(from_d)).days + 1
        prev = flown[(flown['Date'] >= pd.to_datetime(from_d) - pd.Timedelta(days=plen)) & (flown['Date'] < pd.to_datetime(from_d))]
        total = len(sel); miss = (sel['Status (final)'] == 'MISSING').sum(); up = total - miss
        rate = (miss / total * 100) if total else 0
        p_total = len(prev); p_miss = (prev['Status (final)'] == 'MISSING').sum(); p_rate = (p_miss / p_total * 100) if p_total else 0
        chk1 = flown[(flown['Date'] >= '2026-11-20') & (flown['Date'] <= '2026-11-29')]
        chk2 = flown[(flown['Date'] >= '2026-11-08') & (flown['Date'] <= '2026-11-19')]
        m1 = (chk1['Status (final)'] == 'MISSING').sum(); m2 = (chk2['Status (final)'] == 'MISSING').sum()
        cc1, cc2 = st.columns(2)
        cc1.success(f"20-29 Nov: Flown {len(chk1)} (Mail: 306), Missing {m1} (Mail: 44) {'✅ MATCH' if len(chk1)==306 and m1==44 else '⚠️ Farq hai'}")
        cc2.success(f"8-19 Nov: Flown {len(chk2)} (Mail: 375), Missing {m2} (Mail: 66) {'✅ MATCH' if len(chk2)==375 and m2==66 else '⚠️ Farq hai'}")
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Flights flown", total, f"{total-p_total:+} vs previous")
        k2.metric("Uploaded", up)
        k3.metric("MISSING", miss, f"{miss-p_miss:+} vs previous")
        k4.metric("Missing rate %", f"{rate:.1f}%", f"{rate-p_rate:+.1f} pp | Target {target}%")
        if miss > 0:
            di_c = sel[sel['Status (final)'] == 'MISSING']['DI Station'].value_counts()
            ac_c = sel[sel['Status (final)'] == 'MISSING']['A/C'].value_counts()
            st.info(f"▶ Most affected DI: {di_c.index[0]} – {di_c.iloc[0]} ({di_c.iloc[0]/miss*100:.0f}%) | ▶ Aircraft: {ac_c.index[0]} – {ac_c.iloc[0]}")
        weekly = flown.groupby('Week').agg(Flights=('Flt No.', 'count'), Missing=('Status (final)', lambda x: (x == 'MISSING').sum())).reset_index()
        weekly['Rate'] = weekly['Missing'] / weekly['Flights'] * 100
        weekly['Label'] = pd.to_datetime(weekly['Week']).dt.strftime('%d-%b')
        monthly = flown.groupby('Month').agg(Flights=('Flt No.', 'count'), Missing=('Status (final)', lambda x: (x == 'MISSING').sum())).reset_index()
        monthly['Rate'] = monthly['Missing'] / monthly['Flights'] * 100
        monthly['Label'] = pd.to_datetime(monthly['Month']).dt.strftime('%b-%y')
        quarterly = flown.groupby('Quarter').agg(Flights=('Flt No.', 'count'), Missing=('Status (final)', lambda x: (x == 'MISSING').sum())).reset_index()
        quarterly['Rate'] = quarterly['Missing'] / quarterly['Flights'] * 100
        quarterly['Label'] = 'Q' + quarterly['Quarter'].astype(str)
        mean_rate = weekly['Rate'].mean(); sd_rate = weekly['Rate'].std(ddof=1) if len(weekly) > 1 else 0
        rp_rows = []
        for p in st.session_state.periods:
            d = flown[(flown['Date'] >= p['From']) & (flown['Date'] <= p['To'])]
            mm = (d['Status (final)'] == 'MISSING').sum()
            rp_rows.append({'Period': p['Name'], 'Missing': mm, 'Rate': (mm/len(d)*100 if len(d) else 0)})
        rp = pd.DataFrame(rp_rows)
        g1, g2 = st.columns(2)
        with g1:
            st.subheader("1. Weekly Trend - Missing Flights & Rate")
            fig, ax1 = plt.subplots(figsize=(6, 3.5))
            ax1.bar(weekly['Label'], weekly['Missing'], color='#e8a798'); ax1.set_ylabel('Missing'); ax1.tick_params(axis='x', rotation=30)
            ax2 = ax1.twinx(); ax2.plot(weekly['Label'], weekly['Rate'], color='red', marker='o'); ax2.axhline(target, color='green', linestyle='--'); ax2.set_ylabel('Missing %')
            st.pyplot(fig); plt.close()
        with g2:
            st.subheader("2. Weekly Missing by DI Station")
            piv = flown[flown['Status (final)'] == 'MISSING'].groupby(['Week', 'DI Station']).size().unstack(fill_value=0)
            piv.index = pd.to_datetime(piv.index).strftime('%d-%b')
            fig, ax = plt.subplots(figsize=(6, 3.5)); piv.plot(kind='bar', stacked=True, ax=ax); ax.set_ylabel('Missing'); ax.tick_params(axis='x', rotation=30); ax.legend(fontsize=7)
            st.pyplot(fig); plt.close()
        g3, g4 = st.columns(2)
        with g3:
            st.subheader("3. Monthly Missing Rate vs Target")
            fig, ax = plt.subplots(figsize=(6, 3.5)); ax.bar(monthly['Label'], monthly['Rate'], color='#8aa8d8'); ax.axhline(target, color='green', linestyle='--'); ax.axhline(mean_rate + sd_rate, color='red', linestyle=':'); ax.set_ylabel('Missing %'); st.pyplot(fig); plt.close()
        with g4:
            st.subheader("4. Quarterly Comparison")
            fig, ax = plt.subplots(figsize=(6, 3.5)); ax.bar(quarterly['Label'], quarterly['Rate'], color='#a8d5a2'); ax.set_ylabel('Missing %')
            for i, v in enumerate(quarterly['Rate']): ax.text(i, v + 0.5, f"{v:.1f}%", ha='center', fontsize=8)
            st.pyplot(fig); plt.close()
        g5, g6 = st.columns(2)
        with g5:
            st.subheader("5. Missing by DI Station (selected period)")
            di_sel = sel[sel['Status (final)'] == 'MISSING']['DI Station'].value_counts()
            fig, ax = plt.subplots(figsize=(6, 3.5)); ax.bar(di_sel.index, di_sel.values, color=['#f4b183', '#8aa8d8', '#ffd966', '#a8d5a2', '#d9d9d9', '#ff9999'])
            for i, v in enumerate(di_sel.values): ax.text(i, v + 0.3, str(v), ha='center', fontweight='bold')
            st.pyplot(fig); plt.close()
        with g6:
            st.subheader("6. Top Aircraft (selected period)")
            ac_sel = sel[sel['Status (final)'] == 'MISSING']['A/C'].value_counts().head(10).sort_values()
            fig, ax = plt.subplots(figsize=(6, 3.5)); ax.barh(ac_sel.index, ac_sel.values, color='#f4d35e')
            for i, v in enumerate(ac_sel.values): ax.text(v + 0.2, i, str(v), va='center', fontsize=8)
            st.pyplot(fig); plt.close()
        g7, g8 = st.columns(2)
        with g7:
            st.subheader("7. Report Period Comparison")
            fig, ax1 = plt.subplots(figsize=(6, 3.5)); ax1.bar(rp['Period'], rp['Missing'], color='#8aa8d8'); ax1.set_ylabel('Missing'); ax1.tick_params(axis='x', rotation=25)
            ax2 = ax1.twinx(); ax2.plot(rp['Period'], rp['Rate'], color='red', marker='o'); ax2.set_ylabel('Missing %')
            st.pyplot(fig); plt.close(); st.dataframe(rp, use_container_width=True)
        with g8:
            st.subheader("8. Weekly Rate with Alert Levels")
            fig, ax = plt.subplots(figsize=(6, 3.5)); ax.plot(weekly['Label'], weekly['Rate'], color='red', marker='o')
            ax.axhline(mean_rate, color='black', linestyle='--', label=f'Avg {mean_rate:.1f}%')
            ax.axhline(mean_rate + sd_rate, color='orange', linestyle='--', label=f'+1 SD {mean_rate+sd_rate:.1f}%')
            ax.axhline(mean_rate + 2*sd_rate, color='red', linestyle=':', label=f'+2 SD {mean_rate+2*sd_rate:.1f}%')
            ax.set_ylabel('Missing %'); ax.tick_params(axis='x', rotation=30); ax.legend(fontsize=7)
            st.pyplot(fig); plt.close()
            st.caption(f"Above +1 SD = WATCH, Above +2 SD = ALERT | Mean {mean_rate:.1f}% | SD {sd_rate:.1f}%")

    with tab2:
        st.header("Report_Periods - DI Station Auto + Check Auto")
        st.caption("Sirf Name / From / To / Reported likho - Baaki sab (Flights, Missing, %, DI Station, Check) AUTO aayega. DI galat ho to Missing_List tab me edit karo.")
        n1, n2, n3, n4 = st.columns(4)
        nm = n1.text_input("New Period Name", placeholder="30 Nov - 6 Dec 2026")
        nf_ = n2.date_input("New From", value=pd.to_datetime('2026-11-30').date())
        nt_ = n3.date_input("New To", value=pd.to_datetime('2026-12-06').date())
        rep = n4.number_input("Reported in Mail", value=0, step=1)
        if st.button("➕ Period Add Karo"):
            st.session_state.periods.append({'Name': nm or f"{nf_} to {nt_}", 'From': str(nf_), 'To': str(nt_), 'Reported': int(rep)}); st.rerun()
        rows = []
        for p in st.session_state.periods:
            d = flown[(flown['Date'] >= p['From']) & (flown['Date'] <= p['To'])]
            mm = (d['Status (final)'] == 'MISSING').sum()
            br = di_breakdown(d)
            rows.append({'Period': p['Name'], 'From': p['From'], 'To': p['To'], 'Flights': len(d), 'Uploaded': len(d)-mm, 'Missing (Tool)': mm, 'Missing %': round(mm/len(d)*100, 1) if len(d) else 0, 'Karachi': br['Karachi'], 'Karachi %': br['Karachi %'], 'Lahore': br['Lahore'], 'Lahore %': br['Lahore %'], 'Islamabad': br['Islamabad'], 'Islamabad %': br['Islamabad %'], 'Multan': br['Multan'], 'Multan %': br['Multan %'], 'Quetta': br['Quetta'], 'Quetta %': br['Quetta %'], 'Other': br['Other'], 'Other %': br['Other %'], 'Reported in Mail': p.get('Reported', ''), 'Check': '✅ OK' if mm == p.get('Reported', -1) else '⚠️ Diff'})
        st.dataframe(pd.DataFrame(rows), use_container_width=True)
        if st.button("🗑️ Last Period Delete Karo"):
            if st.session_state.periods: st.session_state.periods.pop(); st.rerun()

    with tab3:
        st.header("Missing_List - DI Station + Status Edit Karo")
        st.caption("DI Station ya Status galat ho to isi table me badlo - Report_Periods / Dashboard / Graphs sab khud update ho jayenge.")
        f1, f2, f3 = st.columns(3)
        mf = f1.date_input("From", value=flown['Date'].min().date(), key="miss_from")
        mt = f2.date_input("To", value=flown['Date'].max().date(), key="miss_to")
        tail_f = f3.selectbox("Tail Filter (Sab ke liye All)", ['All'] + sorted(flown['A/C'].unique().tolist()))
        mdf = flown[(flown['Date'] >= pd.to_datetime(mf)) & (flown['Date'] <= pd.to_datetime(mt))].copy()
        if tail_f != 'All': mdf = mdf[mdf['A/C'] == tail_f]
        mdf = mdf[mdf['Status (final)'] == 'MISSING'].copy()
        st.write(f"Total Missing is range me: **{len(mdf)}**")
        edit = mdf[['Date', 'Flt No.', 'Dep', 'Arr', 'A/C', 'DI Station', 'Status (final)', 'RowKey']].copy()
        edit['Date'] = edit['Date'].dt.date
        edited = st.data_editor(edit, use_container_width=True, hide_index=True, column_config={"DI Station": st.column_config.SelectboxColumn("DI Station", options=DI_LIST), "Status (final)": st.column_config.SelectboxColumn("Status", options=["MISSING", "Uploaded"]), "RowKey": st.column_config.TextColumn("RowKey", disabled=True)}, key="miss_editor")
        if st.button("💾 DI / Status Changes Save Karo"):
            for _, r in edited.iterrows():
                st.session_state.di_override[r['RowKey']] = r['DI Station']
                st.session_state.status_override[r['RowKey']] = r['Status (final)']
            st.success("Save ho gaya - sab sheets update ho gayengi."); st.rerun()
        st.download_button("Missing Excel Download", mdf.to_csv(index=False), "missing.csv")

    with tab4:
        st.header("Missing Flight by Aircraft - Date Range + Side Total")
        a1, a2 = st.columns([3, 1])
        with a1:
            af = st.date_input("From", value=flown['Date'].min().date(), key="ac_from")
            at = st.date_input("To", value=flown['Date'].max().date(), key="ac_to")
            adf = flown[(flown['Date'] >= pd.to_datetime(af)) & (flown['Date'] <= pd.to_datetime(at)) & (flown['Status (final)'] == 'MISSING')]
            ac_table = adf.groupby('A/C').agg(Missing=('Flt No.', 'count'), Dates=('Date', lambda x: ", ".join(sorted([str(pd.to_datetime(d).day) for d in x.unique()], key=lambda z: int(z)))), DI_Station=('DI Station', lambda x: ", ".join(sorted(x.unique())))).reset_index().sort_values('Missing', ascending=False)
            ac_table['% of Total Missing'] = (ac_table['Missing'] / len(adf) * 100).round(1) if len(adf) else 0
            st.dataframe(ac_table, use_container_width=True)
            fig, ax = plt.subplots(figsize=(7, 4)); ax.barh(ac_table.sort_values('Missing')['A/C'], ac_table.sort_values('Missing')['Missing'], color='#f4d35e'); ax.set_xlabel('Missing'); st.pyplot(fig); plt.close()
        with a2:
            st.subheader("📌 Side Summary - Is Range Ka Total")
            st.metric("Total Missing", len(adf))
            st.metric("Total Flights Is Range Me", len(flown[(flown['Date'] >= pd.to_datetime(af)) & (flown['Date'] <= pd.to_datetime(at))]))
            st.metric("Missing %", f"{len(adf)/len(flown[(flown['Date'] >= pd.to_datetime(af)) & (flown['Date'] <= pd.to_datetime(at))])*100:.1f}%" if len(flown[(flown['Date'] >= pd.to_datetime(af)) & (flown['Date'] <= pd.to_datetime(at))]) else "0%")
            if len(adf): st.metric("Sab se Zyada Missing Tail", adf['A/C'].value_counts().index[0])
            st.write("**Har Tail ka Total:**"); st.dataframe(ac_table[['A/C', 'Missing']], use_container_width=True, hide_index=True)

    with tab5:
        st.header("DI Station Sheet - Date Range + Auto % (Karachi / Lahore / Islamabad / Multan / Quetta)")
        s1, s2 = st.columns(2)
        sf = s1.date_input("From", value=flown['Date'].min().date(), key="st_from")
        stt = s2.date_input("To", value=flown['Date'].max().date(), key="st_to")
        sdf = flown[(flown['Date'] >= pd.to_datetime(sf)) & (flown['Date'] <= pd.to_datetime(stt))]
        sm = sdf[sdf['Status (final)'] == 'MISSING']
        rows = []
        for d in DI_LIST:
            c = (sm['DI Station'] == d).sum()
            rows.append({'DI Station': d, 'Missing Flights': c, '% of Missing': round(c/len(sm)*100, 1) if len(sm) else 0, '% of All Flights': round(c/len(sdf)*100, 1) if len(sdf) else 0})
        rows.append({'DI Station': 'TOTAL', 'Missing Flights': len(sm), '% of Missing': 100.0 if len(sm) else 0, '% of All Flights': round(len(sm)/len(sdf)*100, 1) if len(sdf) else 0})
        st.dataframe(pd.DataFrame(rows), use_container_width=True)
        st.subheader("Heat-map - Last 8 Weeks (Is Range ke andar)")
        piv = sm.groupby(['Week', 'DI Station']).size().unstack(fill_value=0)
        piv.index = pd.to_datetime(piv.index).strftime('%d-%b')
        st.dataframe(piv.style.background_gradient(cmap='Reds'), use_container_width=True)

    with tab6:
        st.header("Missing Flight by Date + Missing Flight by Tail No.")
        d1, d2 = st.columns(2)
        df_ = d1.date_input("From", value=flown['Date'].min().date(), key="bd_from")
        dt_ = d2.date_input("To", value=flown['Date'].max().date(), key="bd_to")
        bdf = flown[(flown['Date'] >= pd.to_datetime(df_)) & (flown['Date'] <= pd.to_datetime(dt_)) & (flown['Status (final)'] == 'MISSING')]
        st.subheader("Missing Flight by Date (Is Range me)")
        by_date = bdf.groupby('Date').agg(Missing=('Flt No.', 'count'), Flights_No=('Flt No.', lambda x: ", ".join([str(int(v)) for v in sorted(x)])), Tails=('A/C', lambda x: ", ".join(sorted(x.unique()))), DI_Station=('DI Station', lambda x: ", ".join(sorted(x.unique())))).reset_index()
        by_date['Date'] = pd.to_datetime(by_date['Date']).dt.strftime('%d %b %Y')
        by_date['% of Total'] = (by_date['Missing'] / len(bdf) * 100).round(1) if len(bdf) else 0
        st.dataframe(by_date, use_container_width=True)
        st.write(f"**Total Missing is range me: {len(bdf)}**")
        st.subheader("Missing Flight by Tail No. (Is Range me - Data ko Read karke Count)")
        by_tail = bdf.groupby('A/C').agg(Missing=('Flt No.', 'count'), Dates=('Date', lambda x: ", ".join(sorted([pd.to_datetime(d).strftime('%d %b') for d in x.unique()]))), Flight_Nos=('Flt No.', lambda x: ", ".join([str(int(v)) for v in sorted(x.unique())]))).reset_index().sort_values('Missing', ascending=False)
        by_tail['% of Total'] = (by_tail['Missing'] / len(bdf) * 100).round(1) if len(bdf) else 0
        st.dataframe(by_tail, use_container_width=True)
        fig, ax = plt.subplots(figsize=(7, 3.5)); ax.bar(by_tail['A/C'], by_tail['Missing'], color='#8aa8d8'); ax.set_ylabel('Missing'); ax.tick_params(axis='x', rotation=30); st.pyplot(fig); plt.close()

    with tab7:
        st.header("Old Data - Select karke Delete / Edit Karo")
        st.caption("Jo data upload kar diya hai, usko yahan se date range select karke delete ya edit kar sakte ho. Delete ke baad Dashboard / Report sab khud update ho jayenge.")
        o1, o2 = st.columns(2)
        od_from = o1.date_input("Delete From", value=flown['Date'].min().date(), key="old_from")
        od_to = o2.date_input("Delete To", value=flown['Date'].max().date(), key="old_to")
        od_flown = flown[(flown['Date'] >= pd.to_datetime(od_from)) & (flown['Date'] <= pd.to_datetime(od_to))]
        st.write(f"Is range me Flown: **{len(od_flown)}** flights | Airfase (Pak date is range me): **{len(air[(air['Pak'] >= pd.to_datetime(od_from)) & (air['Pak'] <= pd.to_datetime(od_to))])}** rows")
        cc1, cc2 = st.columns(2)
        if cc1.button("🗑️ Is Range ka FLOWN Delete Karo"):
            mask = ~((pd.to_datetime(st.session_state.flown_all['Date']).dt.normalize() >= pd.to_datetime(od_from)) & (pd.to_datetime(st.session_state.flown_all['Date']).dt.normalize() <= pd.to_datetime(od_to)))
            st.session_state.flown_all = st.session_state.flown_all[mask].reset_index(drop=True); st.success("Flown delete ho gaya."); st.rerun()
        if cc2.button("🗑️ Is Range ka AIRFASE Delete Karo"):
            a = st.session_state.air_all.copy()
            a['_pak'] = a.apply(lambda r: parse_airfase_date(r.get('Dep. Date')) if 'Dep. Date' in a.columns else pd.NaT, axis=1)
            a['_pak'] = pd.to_datetime(a['_pak']).dt.normalize()
            mask2 = ~((a['_pak'] >= pd.to_datetime(od_from)) & (a['_pak'] <= pd.to_datetime(od_to)))
            st.session_state.air_all = a[mask2].drop(columns=['_pak']).reset_index(drop=True); st.success("Airfase delete ho gaya."); st.rerun()
        st.subheader("Flown Data Edit Karo (Is Range ka)")
        edit_flown = st.session_state.flown_all.copy()
        edit_flown['Date'] = pd.to_datetime(edit_flown['Date']).dt.date
        show = edit_flown[(pd.to_datetime(edit_flown['Date']) >= pd.to_datetime(od_from)) & (pd.to_datetime(edit_flown['Date']) <= pd.to_datetime(od_to))]
        edited_flown = st.data_editor(show, use_container_width=True, hide_index=True, num_rows="dynamic", key="old_editor")
        if st.button("💾 Edited Flown Save Karo"):
            rest = edit_flown[~((pd.to_datetime(edit_flown['Date']) >= pd.to_datetime(od_from)) & (pd.to_datetime(edit_flown['Date']) <= pd.to_datetime(od_to)))]
            st.session_state.flown_all = pd.concat([rest, edited_flown], ignore_index=True).sort_values('Date').reset_index(drop=True); st.success("Save ho gaya."); st.rerun()
else:
    st.info("Upar dono files upload karo.")
