import streamlit as st
import pandas as pd
import numpy as np
import re
from collections import Counter

st.set_page_config(page_title="Airfase Missing Data Tracker", layout="wide")
st.title("Airfase Missing Data Tracker")
st.caption("PDF wala Dashboard - 4 Cards + 8 Graphs | 20-29 Nov = 44 / 306 | NO matplotlib - plt error fix")

if 'flown_all' not in st.session_state: st.session_state.flown_all = None
if 'air_all' not in st.session_state: st.session_state.air_all = None
if 'di_override' not in st.session_state: st.session_state.di_override = {}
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
st.info("Dono files dalo - Nayi file purani se jud jayegi, duplicate khud nikal jayega.")
c1, c2 = st.columns(2)
flown_file = c1.file_uploader("1. Flown file", type=["xlsx"], key="f_new")
airfase_file = c2.file_uploader("2. Airfase file", type=["xlsx"], key="a_new")
if st.button("Saara Data Clear Karo"):
    st.session_state.flown_all = None; st.session_state.air_all = None; st.session_state.di_override = {}; st.rerun()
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
if st.session_state.flown_all is not None: st.success(f"Saved Flown: {len(st.session_state.flown_all)} flights")
if st.session_state.air_all is not None: st.success(f"Saved Airfase: {len(st.session_state.air_all)} rows")

if st.session_state.flown_all is not None and st.session_state.air_all is not None:
    flown = st.session_state.flown_all.copy(); air = st.session_state.air_all.copy()
    flown.columns = [str(c).strip() for c in flown.columns]; air.columns = [str(c).strip() for c in air.columns]
    flown['Flt No.'] = flown['Flt #'].astype(str).str.extract(r'(\d+)')[0].astype(int)
    flown['A/C'] = flown['A/C'].astype(str).str.strip().str.upper()
    flown['Date'] = pd.to_datetime(flown['Date']).dt.normalize()
    flown['plus1_dep'] = flown['Status'].astype(str).str.contains(r'\+1').astype(int)
    flown['Date_actual'] = flown['Date'] + pd.to_timedelta(flown['plus1_dep'], unit='D')
    flown['Match key'] = flown['Flt No.'].astype(str) + "|" + flown['A/C'] + "|" + flown['Date_actual'].dt.strftime('%Y%m%d')
    flown['RowKey'] = flown['Date'].dt.strftime('%Y-%m-%d') + "|" + flown['Flt No.'].astype(str) + "|" + flown['A/C']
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
        k_actual = r['Match key']
        k_sched = str(int(r['Flt No.'])) + "|" + str(r['A/C']) + "|" + pd.to_datetime(r['Date']).strftime('%Y%m%d')
        if air_count.get(k_actual, 0) > 0:
            flown.loc[i, 'Status (final)'] = "Uploaded"; air_count[k_actual] -= 1
        elif air_count.get(k_sched, 0) > 0:
            flown.loc[i, 'Status (final)'] = "Uploaded"; air_count[k_sched] -= 1
    # DI STATION AUTO + OVERRIDE
    flown['Day key'] = flown['Date'].dt.strftime('%Y%m%d') + "|" + flown['A/C']
    def to_td(v):
        try: return pd.to_timedelta(str(v))
        except: return pd.Timedelta(0)
    flown['sort_time'] = flown['Date'] + flown['Est/Act'].apply(to_td)
    idx = flown.groupby('Day key')['sort_time'].idxmax(); last = flown.loc[idx, ['Day key', 'Dep', 'Arr']].copy()
    base = {'ISB', 'LHE', 'KHI', 'MUX', 'UET'}
    last['DI'] = last.apply(lambda r: r['Arr'] if r['Arr'] in base else (r['Dep'] if r['Dep'] in base else 'Other'), axis=1)
    flown['DI Station Auto'] = flown['Day key'].map(dict(zip(last['Day key'], last['DI'])))
    mp = {'ISB': 'Islamabad', 'LHE': 'Lahore', 'KHI': 'Karachi', 'MUX': 'Multan', 'UET': 'Quetta'}
    flown['DI Station Auto'] = flown['DI Station Auto'].map(mp).fillna(flown['DI Station Auto'])
    flown['DI Station'] = flown['RowKey'].map(st.session_state.di_override).fillna(flown['DI Station Auto'])
    flown['Week'] = flown['Date'] - pd.to_timedelta(flown['Date'].dt.weekday, unit='d')
    flown['Month'] = flown['Date'].dt.to_period('M').dt.to_timestamp()
    flown['Quarter'] = flown['Date'].dt.quarter

    tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs(["Dashboard (8 Graphs)", "Report_Periods (DI + Check Auto)", "Missing_List (DI Edit)", "Aircraft - Date Range + Total", "DI Station - Date Range + %", "Missing by Date / by Tail", "Old Data - Delete / Edit"])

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
        st.markdown("### Mail se Check")
        chk1 = flown[(flown['Date'] >= '2026-11-20') & (flown['Date'] <= '2026-11-29')]
        chk2 = flown[(flown['Date'] >= '2026-11-08') & (flown['Date'] <= '2026-11-19')]
        m1 = (chk1['Status (final)'] == 'MISSING').sum(); m2 = (chk2['Status (final)'] == 'MISSING').sum()
        cc1, cc2 = st.columns(2)
        cc1.success(f"20-29 Nov: Flown {len(chk1)} (Mail: 306), Missing {m1} (Mail: 44) {'MATCH' if len(chk1)==306 and m1==44 else 'Farq hai'}")
        cc2.success(f"8-19 Nov: Flown {len(chk2)} (Mail: 375), Missing {m2} (Mail: 66) {'MATCH' if len(chk2)==375 and m2==66 else 'Farq hai'}")
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Flights flown", total, f"{total-p_total:+} vs previous")
        k2.metric("Uploaded to Airfase", up)
        k3.metric("MISSING", miss, f"{miss-p_miss:+} vs previous")
        k4.metric("Missing rate %", f"{rate:.1f}%", f"{rate-p_rate:+.1f} pp | Target {target}%")
        if miss > 0:
            di_c = sel[sel['Status (final)'] == 'MISSING']['DI Station'].value_counts()
            ac_c = sel[sel['Status (final)'] == 'MISSING']['A/C'].value_counts()
            st.info(f"Most affected DI station: {di_c.index[0]} - {di_c.iloc[0]} missing ({di_c.iloc[0]/miss*100:.0f}%)")
            st.info(f"Most affected aircraft: {ac_c.index[0]} - {ac_c.iloc[0]} missing | next: {', '.join([f'{k} ({v})' for k, v in ac_c.iloc[1:3].items()])}")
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
        st.subheader("1. Weekly Trend - Missing Flights & Missing Rate")
        st.bar_chart(weekly.set_index('Label')['Missing']); st.line_chart(weekly.set_index('Label')['Rate'])
        st.caption(f"Target = {target}% | Mean weekly rate = {mean_rate:.1f}%")
        st.subheader("2. Weekly Missing Flights by DI Station")
        piv = flown[flown['Status (final)'] == 'MISSING'].groupby(['Week', 'DI Station']).size().unstack(fill_value=0)
        piv.index = pd.to_datetime(piv.index).strftime('%d-%b'); st.bar_chart(piv)
        st.subheader("3. Monthly Missing Rate vs Target")
        st.bar_chart(monthly.set_index('Label')['Rate']); st.caption(f"Target = {target}% | Avg + 1 SD = {mean_rate+sd_rate:.1f}%")
        st.subheader("4. Quarterly Comparison - Missing Rate %")
        st.bar_chart(quarterly.set_index('Label')['Rate'])
        st.subheader("5. Missing Flights by DI Station (selected period)")
        di_sel = sel[sel['Status (final)'] == 'MISSING']['DI Station'].value_counts(); st.bar_chart(di_sel)
        st.subheader("6. Top Aircraft - Missing Flights (selected period)")
        ac_sel = sel[sel['Status (final)'] == 'MISSING']['A/C'].value_counts().head(10); st.bar_chart(ac_sel)
        st.subheader("7. Report Period Comparison - Missing Flights & Rate")
        if len(rp) > 0:
            st.bar_chart(rp.set_index('Period')['Missing']); st.line_chart(rp.set_index('Period')['Rate']); st.dataframe(rp, use_container_width=True)
        st.subheader("8. Weekly Missing Rate with Alert Levels (Avg, +1 SD, +2 SD)")
        alert_df = pd.DataFrame({'Label': weekly['Label'], 'Missing %': weekly['Rate'], 'Avg': mean_rate, 'Avg +1 SD': mean_rate+sd_rate, 'Avg +2 SD': mean_rate+2*sd_rate}).set_index('Label')
        st.line_chart(alert_df); st.caption(f"Above +1 SD = WATCH, Above +2 SD = ALERT | Mean {mean_rate:.1f}% | SD {sd_rate:.1f}%")

    with tab2:
        st.header("Report_Periods - DI Station Auto + Check Auto")
        st.caption("Period add karo, baqi sab auto: Flights, Missing, %, har DI station, Check.")
        n1, n2, n3, n4 = st.columns(4)
        pname = n1.text_input("Period Name", "30 Nov - 6 Dec 2026")
        pfrom = n2.date_input("From", value=pd.to_datetime('2026-11-30').date(), key="rp_from")
        pto = n3.date_input("To", value=pd.to_datetime('2026-12-06').date(), key="rp_to")
        prep = n4.number_input("Reported in mail", value=0, key="rp_rep")
        if st.button("Add Period"):
            st.session_state.periods.append({'Name': pname, 'From': str(pfrom), 'To': str(pto), 'Reported': int(prep)}); st.rerun()
        rows = []
        for p in st.session_state.periods:
            d = flown[(flown['Date'] >= p['From']) & (flown['Date'] <= p['To'])]
            md = d[d['Status (final)'] == 'MISSING']
            mm = len(md); tt = len(d)
            cnt = md['DI Station'].value_counts()
            row = {'Period': p['Name'], 'From': p['From'], 'To': p['To'], 'Flights': tt, 'Missing': mm, 'Missing %': round(mm/tt*100, 1) if tt else 0, 'Karachi': int(cnt.get('Karachi', 0)), 'Lahore': int(cnt.get('Lahore', 0)), 'Islamabad': int(cnt.get('Islamabad', 0)), 'Multan': int(cnt.get('Multan', 0)), 'Quetta': int(cnt.get('Quetta', 0)), 'Other': int(cnt.get('Other', 0)), 'Reported in mail': p.get('Reported', ''), 'Check': 'OK' if mm == p.get('Reported', -1) else 'Diff'}
            rows.append(row)
        st.dataframe(pd.DataFrame(rows), use_container_width=True)

    with tab3:
        st.header("Missing_List - DI Station Yahan Se Edit Karo")
        st.caption("DI Station wali column me khud likh kar theek karo, wo Report_Periods aur saare graphs me auto update ho jayega.")
        miss_all = flown[flown['Status (final)'] == 'MISSING'].copy()
        f1, f2 = st.columns(2)
        mf = f1.date_input("From", value=pd.to_datetime('2026-11-20').date(), key="miss_from")
        mt = f2.date_input("To", value=pd.to_datetime('2026-11-29').date(), key="miss_to")
        miss_show = miss_all[(miss_all['Date'] >= pd.to_datetime(mf)) & (miss_all['Date'] <= pd.to_datetime(mt))].copy()
        edit_df = miss_show[['RowKey', 'Date', 'Flt No.', 'Dep', 'Arr', 'A/C', 'DI Station']].copy()
        edit_df['Date'] = edit_df['Date'].dt.strftime('%Y-%m-%d')
        edited = st.data_editor(edit_df, use_container_width=True, num_rows="dynamic", key="di_editor")
        if st.button("DI Changes Save Karo"):
            for _, r in edited.iterrows():
                st.session_state.di_override[str(r['RowKey'])] = str(r['DI Station'])
            st.success("DI save ho gaya!"); st.rerun()
        st.subheader("STATION-WISE / DETAIL / AIRCRAFT-WISE - Isi Range Ka")
        if len(miss_show) > 0:
            srows = []
            for i, (stn, grp) in enumerate(miss_show.groupby('DI Station'), 1):
                ac_str = ", ".join([f"{a} ({len(g)})" for a, g in grp.groupby('A/C')])
                srows.append({'Sr': i, 'DI Station': stn, 'Missing': len(grp), '%': f"{len(grp)/len(miss_show)*100:.0f}%", 'Aircraft': ac_str})
            st.dataframe(pd.DataFrame(srows), use_container_width=True)
            det = []
            for (d, ac, di), grp in miss_show.groupby(['Date', 'A/C', 'DI Station']):
                fls = ", ".join(sorted([str(int(x)) for x in grp['Flt No.']], key=lambda x: int(x)))
                det.append({'DATE': pd.to_datetime(d).strftime('%d. %b. %y'), 'FLIGHT NO.': fls, 'NUMBER': len(grp), 'AIRCRAFT': ac, 'DI STATION': di})
            st.dataframe(pd.DataFrame(det).sort_values('DATE'), use_container_width=True)
            st.download_button("Missing CSV", miss_show.to_csv(index=False), "missing.csv")

    with tab4:
        st.header("Missing Flight by Aircraft - Date Range Select Karo, Side Me Total Auto")
        a1, a2 = st.columns(2)
        af = a1.date_input("From", value=pd.to_datetime('2026-11-20').date(), key="ac_from")
        at = a2.date_input("To", value=pd.to_datetime('2026-11-29').date(), key="ac_to")
        ad = flown[(flown['Date'] >= pd.to_datetime(af)) & (flown['Date'] <= pd.to_datetime(at)) & (flown['Status (final)'] == 'MISSING')]
        ac_table = ad.groupby('A/C').agg(Missing=('Flt No.', 'count')).reset_index().sort_values('Missing', ascending=False)
        ac_table['% of Missing'] = (ac_table['Missing'] / len(ad) * 100).round(1) if len(ad) else 0
        ac_table['Dates'] = ad.groupby('A/C')['Date'].apply(lambda x: ", ".join(sorted([pd.to_datetime(d).strftime('%d-%b') for d in x.unique()]))).values if len(ad) else []
        left, right = st.columns([2, 1])
        with left: st.dataframe(ac_table, use_container_width=True); st.bar_chart(ac_table.set_index('A/C')['Missing'])
        with right:
            st.subheader("SIDE TOTAL - Is Range Ka")
            st.metric("Total Missing (range)", len(ad))
            st.metric("Total Flown (range)", len(flown[(flown['Date'] >= pd.to_datetime(af)) & (flown['Date'] <= pd.to_datetime(at))]))
            st.metric("Missing %", f"{len(ad)/len(flown[(flown['Date'] >= pd.to_datetime(af)) & (flown['Date'] <= pd.to_datetime(at))])*100:.1f}%" if len(flown[(flown['Date'] >= pd.to_datetime(af)) & (flown['Date'] <= pd.to_datetime(at))]) else "0%")
            st.write("Top Tail:"); st.write(ac_table.head(5).to_string(index=False) if len(ac_table) else "Koi missing nahi")

    with tab5:
        st.header("DI Station - Date Range Select Karo, % Auto")
        s1, s2 = st.columns(2)
        sf = s1.date_input("From", value=pd.to_datetime('2026-11-20').date(), key="st_from")
        stt = s2.date_input("To", value=pd.to_datetime('2026-11-29').date(), key="st_to")
        sd = flown[(flown['Date'] >= pd.to_datetime(sf)) & (flown['Date'] <= pd.to_datetime(stt)) & (flown['Status (final)'] == 'MISSING')]
        stations = ['Karachi', 'Lahore', 'Islamabad', 'Multan', 'Quetta', 'Other']
        srows = []
        for s in stations:
            c = (sd['DI Station'] == s).sum()
            srows.append({'DI Station': s, 'Missing Flights': int(c), '% of Missing': round(c/len(sd)*100, 1) if len(sd) else 0, 'Aircraft': ", ".join(sorted(sd[sd['DI Station'] == s]['A/C'].unique()))})
        srows.append({'DI Station': 'TOTAL', 'Missing Flights': int(len(sd)), '% of Missing': 100.0 if len(sd) else 0, 'Aircraft': ''})
        st.dataframe(pd.DataFrame(srows), use_container_width=True)
        st.bar_chart(sd['DI Station'].value_counts())
        st.subheader("Last 8 Weeks Heat-map (Darker = Zyada Missing)")
        hp = flown[flown['Status (final)'] == 'MISSING'].groupby(['Week', 'DI Station']).size().unstack(fill_value=0)
        hp.index = pd.to_datetime(hp.index).strftime('%d-%b')
        st.dataframe(hp.style.background_gradient(cmap='Reds'), use_container_width=True)

    with tab6:
        st.header("Missing Flight by Date + Missing Flight by Tail No.")
        d1, d2 = st.columns(2)
        df_ = d1.date_input("From", value=pd.to_datetime('2026-11-20').date(), key="bd_from")
        dt_ = d2.date_input("To", value=pd.to_datetime('2026-11-29').date(), key="bd_to")
        bd = flown[(flown['Date'] >= pd.to_datetime(df_)) & (flown['Date'] <= pd.to_datetime(dt_)) & (flown['Status (final)'] == 'MISSING')]
        st.subheader("Missing Flight by DATE")
        by_date = bd.groupby('Date').agg(Flown=('Flt No.', 'count')).reset_index()
        by_date['Date'] = pd.to_datetime(by_date['Date']).dt.strftime('%d. %b. %y')
        by_date = by_date.rename(columns={'Flown': 'Missing Flights'})
        total_missing = len(bd)
        by_date['%'] = (by_date['Missing Flights'] / total_missing * 100).round(1) if total_missing else 0
        st.dataframe(by_date, use_container_width=True); st.bar_chart(bd.groupby('Date').size())
        st.subheader("Missing Flight by TAIL NO. (Aircraft)")
        by_tail = bd.groupby('A/C').agg(Missing=('Flt No.', 'count')).reset_index().sort_values('Missing', ascending=False)
        by_tail['%'] = (by_tail['Missing'] / total_missing * 100).round(1) if total_missing else 0
        by_tail['Dates'] = bd.groupby('A/C')['Date'].apply(lambda x: ", ".join(sorted([pd.to_datetime(d).strftime('%d-%b') for d in x.unique()]))).values if len(bd) else []
        by_tail['DI Stations'] = bd.groupby('A/C')['DI Station'].apply(lambda x: ", ".join(sorted(x.unique()))).values if len(bd) else []
        st.dataframe(by_tail, use_container_width=True); st.bar_chart(by_tail.set_index('A/C')['Missing'])
        st.metric("Total Missing (Is Range Me)", total_missing)

    with tab7:
        st.header("Old Data - Select Karke Delete / Edit Karo")
        st.caption("Jo data upload kar diya, usko yahan se date range select karke delete ya edit kar sakte ho.")
        o1, o2 = st.columns(2)
        od_from = o1.date_input("Delete From", value=pd.to_datetime('2026-11-01').date(), key="old_from")
        od_to = o2.date_input("Delete To", value=pd.to_datetime('2026-11-30').date(), key="old_to")
        f_in = flown[(flown['Date'] >= pd.to_datetime(od_from)) & (flown['Date'] <= pd.to_datetime(od_to))]
        st.write(f"Is range me Flown: {len(f_in)} flights | Missing: {(f_in['Status (final)'] == 'MISSING').sum()}")
        st.dataframe(f_in[['Date', 'Flt No.', 'Dep', 'Arr', 'A/C', 'DI Station', 'Status (final)']], use_container_width=True)
        if st.button("Is Range Ka Flown Data DELETE Karo"):
            keep = st.session_state.flown_all[~((pd.to_datetime(st.session_state.flown_all['Date']) >= pd.to_datetime(od_from)) & (pd.to_datetime(st.session_state.flown_all['Date']) <= pd.to_datetime(od_to)))]
            st.session_state.flown_all = keep; st.success("Delete ho gaya!"); st.rerun()
        if st.button("SARA Flown + Airfase Data Clear Karo"):
            st.session_state.flown_all = None; st.session_state.air_all = None; st.session_state.di_override = {}; st.rerun()
else:
    st.info("Upar dono files upload karo.")
