import streamlit as st
import pandas as pd
import numpy as np
import re
from collections import Counter

st.set_page_config(page_title="Airfase Missing-Data Tracker", layout="wide")
st.title("Airfase Missing Data Tracker - Mail Jaisa")
st.caption("Flown vs Airfase | Sahi result: 20-29 Nov = 44 / 306 (14%) | 8-19 Nov = 66 / 375 (18%)")

if 'flown_all' not in st.session_state: st.session_state.flown_all = None
if 'air_all' not in st.session_state: st.session_state.air_all = None
if 'periods' not in st.session_state: st.session_state.periods = []

def parse_airfase_date(v):
    if pd.isna(v): return pd.NaT
    if isinstance(v, (pd.Timestamp, np.datetime64)): return pd.to_datetime(v)
    if isinstance(v, (int,float)): return pd.to_datetime(v, errors='coerce')
    s = str(v).strip()
    m = re.search(r'(\w{3}\s+\w{3}\s+\d{1,2}\s+\d{4}\s+\d{2}:\d{2}:\d{2})', s)
    if m: return pd.to_datetime(m.group(1), format='%a %b %d %Y %H:%M:%S', errors='coerce')
    return pd.to_datetime(re.sub(r'GMT.*$', '', s).strip(), errors='coerce')

st.info("💡 Sirf NAYI file dalo, purani jud jayegi. Duplicate khud nikal jayega.")
c1,c2 = st.columns(2)
flown_file = c1.file_uploader("1. Flown file", type=["xlsx"], key="f_new")
airfase_file = c2.file_uploader("2. Airfase file", type=["xlsx"], key="a_new")
if st.button("🗑️ Saara Data Clear Karo"):
    st.session_state.flown_all=None; st.session_state.air_all=None; st.session_state.periods=[]; st.rerun()

if flown_file is not None:
    nf = pd.read_excel(flown_file); nf.columns=[str(c).strip() for c in nf.columns]
    if st.session_state.flown_all is None: st.session_state.flown_all=nf
    else:
        cb=pd.concat([st.session_state.flown_all,nf],ignore_index=True); cb['Date']=pd.to_datetime(cb['Date'],errors='coerce')
        st.session_state.flown_all=cb.drop_duplicates(subset=['Date','Flt #','Dep','Arr','A/C'],keep='first')
if airfase_file is not None:
    na=pd.read_excel(airfase_file); na.columns=[str(c).strip() for c in na.columns]
    if st.session_state.air_all is None: st.session_state.air_all=na
    else:
        cb=pd.concat([st.session_state.air_all,na],ignore_index=True)
        st.session_state.air_all=cb.drop_duplicates(subset=['Aircraft','Flight Num.','Dep. Date'],keep='first')

if st.session_state.flown_all is not None: st.success(f"✅ Saved Flown: {len(st.session_state.flown_all)} flights")
if st.session_state.air_all is not None: st.success(f"✅ Saved Airfase: {len(st.session_state.air_all)} rows")

if st.session_state.flown_all is not None and st.session_state.air_all is not None:
    flown=st.session_state.flown_all.copy(); air=st.session_state.air_all.copy()
    flown.columns=[str(c).strip() for c in flown.columns]; air.columns=[str(c).strip() for c in air.columns]

    # --- FIXED 1: Flown Date = Waisi hi, +1 NAHI jorna ---
    flown['Flt No.']=flown['Flt #'].astype(str).str.extract(r'(\d+)')[0].astype(int)
    flown['Date']=pd.to_datetime(flown['Date']).dt.normalize()
    flown['Match key']=flown['Flt No.'].astype(str)+"|"+flown['A/C'].astype(str).str.strip()+"|"+flown['Date'].dt.strftime('%Y%m%d')

    # --- FIXED 2: Airfase me PEHLE Departure Date (Pakistan wali) parho, GMT wali baad me ---
    # Airfase file me agar 'Departure Date' hai to wahi Pakistan date hai
    if 'Departure Date' in air.columns:
        air['Pak date']=pd.to_datetime(air['Departure Date'], errors='coerce', dayfirst=True)
    else:
        air['Pak date']=pd.NaT
    # Jahan Departure Date khaali ho, wahan GMT wali Dep. Date + 5 ghante se banao
    need = air['Pak date'].isna()
    if need.any():
        gmt = air.loc[need, 'Dep. Date'].apply(parse_airfase_date) if 'Dep. Date' in air.columns else pd.Series(pd.NaT, index=air.index)
        air.loc[need, 'Pak date'] = pd.to_datetime((pd.to_datetime(gmt, errors='coerce') + pd.Timedelta(hours=5)).dt.normalize())
    air['Pak date']=pd.to_datetime(air['Pak date']).dt.normalize()
    air['Flt No.']=air['Flight Num.'].astype(str).str.extract(r'(\d+)')[0].astype(int)
    air['Match key']=air['Flt No.'].astype(str)+"|"+air['Aircraft'].astype(str).str.strip()+"|"+air['Pak date'].dt.strftime('%Y%m%d')
    air=air.dropna(subset=['Pak date','Flt No.']).copy()
    # Correction - Sirf tab jab Airfase me galat number hai (PDF wala)
    corr={('AP-BMO',270):870, ('AP-BMM',170):171, ('AP-BNU',217):216, ('AP-EDA',811):810}
    for (ac,old),new in corr.items():
        m=(air['Aircraft']==ac)&(air['Flt No.']==old)
        air.loc[m,'Flt No.']=new; air.loc[m,'Match key']=str(new)+"|"+ac+"|"+air.loc[m,'Pak date'].dt.strftime('%Y%m%d')

    # --- Matching: Sirf Flight + Tail + Date, NO time, NO +1 ---
    air_count=Counter(air['Match key']); flown['Rank']=flown.groupby('Match key').cumcount()+1
    flown['Status (final)']=flown.apply(lambda r: "Uploaded" if air_count.get(r['Match key'],0)>=r['Rank'] else "MISSING", axis=1)

    # --- DI Station: Us din us tail ki aakhri Pakistani base ---
    # Flown ki Date ke hisaab se, aakhri flight ka Arr agar base me hai to wahi, warna Dep
    flown['Day key']=flown['Date'].dt.strftime('%Y%m%d')+"|"+flown['A/C']
    # Aakhri flight = Date + Est/Act time se (sirf DI ke liye, matching ke liye nahi)
    def to_td(v):
        try: return pd.to_timedelta(str(v))
        except: return pd.Timedelta(0)
    flown['sort_time']=flown['Date']+flown['Est/Act'].apply(to_td)
    idx=flown.groupby('Day key')['sort_time'].idxmax(); last=flown.loc[idx,['Day key','Dep','Arr']].copy()
    base={'ISB','LHE','KHI','MUX'}
    last['DI']=last.apply(lambda r: r['Arr'] if r['Arr'] in base else (r['Dep'] if r['Dep'] in base else 'Other'),axis=1)
    flown['DI Station']=flown['Day key'].map(dict(zip(last['Day key'],last['DI'])))
    flown['DI Station']=flown['DI Station'].map({'ISB':'Islamabad','LHE':'Lahore','KHI':'Karachi','MUX':'Multan'}).fillna(flown['DI Station'])

    # --- DASHBOARD ---
    st.markdown("---"); st.header("📊 Dashboard")
    y1,y2,y3=st.columns(3)
    from_d=y1.date_input("From", value=pd.to_datetime('2026-11-20').date())
    to_d=y2.date_input("To", value=pd.to_datetime('2026-11-29').date())
    target=y3.number_input("Target %", value=10.0)
    sel=flown[(flown['Date']>=pd.to_datetime(from_d))&(flown['Date']<=pd.to_datetime(to_d))]
    plen=(pd.to_datetime(to_d)-pd.to_datetime(from_d)).days+1
    prev=flown[(flown['Date']>=pd.to_datetime(from_d)-pd.Timedelta(days=plen))&(flown['Date']<pd.to_datetime(from_d))]
    total=len(sel); miss=(sel['Status (final)']=='MISSING').sum(); up=total-miss
    rate=(miss/total*100) if total else 0; p_total=len(prev); p_miss=(prev['Status (final)']=='MISSING').sum(); p_rate=(p_miss/p_total*100) if p_total else 0

    # --- EMAIL CHECK - Aapke mail se milao ---
    st.markdown("### ✅ Mail se Check")
    chk1=flown[(flown['Date']>='2026-11-20')&(flown['Date']<='2026-11-29')]
    chk2=flown[(flown['Date']>='2026-11-08')&(flown['Date']<='2026-11-19')]
    c_chk1, c_chk2 = st.columns(2)
    m1=(chk1['Status (final)']=='MISSING').sum(); m2=(chk2['Status (final)']=='MISSING').sum()
    c_chk1.success(f"20-29 Nov: Flown {len(chk1)} (Mail: 306), Missing {m1} (Mail: 44) {'✅ MATCH' if len(chk1)==306 and m1==44 else '⚠️ Farq hai'}")
    c_chk2.success(f"8-19 Nov: Flown {len(chk2)} (Mail: 375), Missing {m2} (Mail: 66) {'✅ MATCH' if len(chk2)==375 and m2==66 else '⚠️ Farq hai'}")

    k1,k2,k3,k4=st.columns(4)
    k1.metric("Flights flown", total, f"{total-p_total:+} vs previous")
    k2.metric("Uploaded to Airfase", up)
    k3.metric("MISSING", miss, f"{miss-p_miss:+} vs previous")
    k4.metric("Missing rate %", f"{rate:.1f}%", f"{rate-p_rate:+.1f} pp | Target {target}%")
    if miss>0:
        di_c=sel[sel['Status (final)']=='MISSING']['DI Station'].value_counts()
        ac_c=sel[sel['Status (final)']=='MISSING']['A/C'].value_counts()
        st.info(f"▶ Most affected DI station: {di_c.index[0]} – {di_c.iloc[0]} missing ({di_c.iloc[0]/miss*100:.0f}%)")
        st.info(f"▶ Most affected aircraft: {ac_c.index[0]} – {ac_c.iloc[0]} missing | next: {', '.join([f'{k} ({v})' for k,v in ac_c.iloc[1:3].items()])}")

    # --- MAIL JAISE TABLES - Aapke mail wala format ---
    st.markdown("---"); st.header("📧 Mail Jaisa Report - Copy Karke Bhejo")
    miss_df=sel[sel['Status (final)']=='MISSING'].copy()
    if len(miss_df)>0:
        # 1. STATION-WISE
        st.subheader("STATION-WISE MISSING DATA")
        st_rows=[]
        for i,(stn,grp) in enumerate(miss_df.groupby('DI Station'),1):
            ac_str=", ".join([f"{a} ({len(g)})" for a,g in grp.groupby('A/C')])
            st_rows.append({'Sr. No.':i,'DI Station':stn,'Missing flights':len(grp),'Percentage':f"{len(grp)/miss*100:.0f}%",'Aircraft involved':ac_str})
        st_station=pd.DataFrame(st_rows); st.dataframe(st_station, use_container_width=True)
        # 2. DETAIL SUMMARY - Date + Aircraft + DI se Group (aapke mail jaisa)
        st.subheader("BELOW DETAIL SUMMARY")
        det=[]
        for (d,ac,di),grp in miss_df.groupby(['Date','A/C','DI Station']):
            fls=", ".join(sorted([str(int(x)) for x in grp['Flt No.']], key=lambda x: int(x)))
            det.append({'DATE':pd.to_datetime(d).strftime('%d. %b. %y'),'FLIGHT NO.':fls,'NUMBER OF FLIGHTS':len(grp),'AIRCRAFT':ac,'DI STATION':di})
        st_detail=pd.DataFrame(det).sort_values('DATE'); st.dataframe(st_detail, use_container_width=True)
        # 3. AIRCRAFT-WISE
        st.subheader("AIRCRAFT-WISE MISSING FLIGHTS")
        ac_rows=[]
        for i,(ac,grp) in enumerate(miss_df.groupby('A/C'),1):
            dates=", ".join(sorted([str(pd.to_datetime(d).day) for d in grp['Date'].unique()], key=lambda x: int(x)))
            stations=", ".join(sorted(grp['DI Station'].unique()))
            ac_rows.append({'Sr. No.':i,'Aircraft registration':ac,'Missing flights':len(grp),'Dates affected':dates,'DI Station':stations})
        st.dataframe(pd.DataFrame(ac_rows), use_container_width=True)
        # 4. MAIL TEXT - Copy karne ke liye
        mail_text=f"""Dear MCC,

السلام علیکم
Missing flights data from {pd.to_datetime(from_d).strftime('%dth %B %Y')} to {pd.to_datetime(to_d).strftime('%dth %B %Y')} are {miss} (out of {total} flights operated, i.e. {rate:.0f}%).
Please arrange missing data and advise E&M shifts to share the PCMCIA data after every DI.

STATION-WISE:
{st_station.to_string(index=False)}

DETAIL SUMMARY:
{st_detail.to_string(index=False)}

AIRCRAFT-WISE:
{pd.DataFrame(ac_rows).to_string(index=False)}
"""
        st.text_area("📋 Mail ka Text - Copy Karo", mail_text, height=300)
        st.download_button("Missing Excel Download", miss_df.to_csv(index=False), "missing.csv")
        st.download_button("Full Report Download", sel.to_csv(index=False), "full_report.csv")
        st.download_button("Mail Text Download", mail_text, "mail_text.txt")
    else:
        st.success("Is period me koi Missing nahi hai!")

    # Graphs
    st.markdown("---"); st.subheader("Weekly Trend")
    flown['Week']=flown['Date']-pd.to_timedelta(flown['Date'].dt.weekday,unit='d')
    weekly=flown.groupby('Week').agg(Flights=('Flt No.','count'),Missing=('Status (final)',lambda x:(x=='MISSING').sum()))
    weekly['Missing %']=weekly['Missing']/weekly['Flights']*100
    st.bar_chart(weekly[['Flights','Missing']]); st.line_chart(weekly['Missing %']); st.dataframe(weekly)
else:
    st.info("Upar dono files upload karo.")
