import streamlit as st
import pandas as pd
import numpy as np
import re
from collections import Counter

st.set_page_config(page_title="Airfase Missing Data Tracker", layout="wide")

# --- PDF Page 6 jaisa style: Peela = Type karo, Neela = Info ---
st.markdown("""
<style>
.yellow-box {background:#FFF2CC; padding:10px; border-radius:8px; border:2px solid #FFC000;}
.blue-line {background:#DDEBF7; padding:10px; border-radius:8px; font-weight:bold; margin:5px 0;}
.card {background:#F2F2F2; padding:15px; border-radius:10px; text-align:center; border-top:5px solid #C00000;}
</style>
""", unsafe_allow_html=True)

st.title("Airfase Missing Data Tracker")
st.caption("PDF Guide jaisa - Page 6: Dashboard | Flights flown vs Airfase | DI Station Responsible")

# --- DATA SAVE ---
if 'flown_all' not in st.session_state: st.session_state.flown_all = None
if 'air_all' not in st.session_state: st.session_state.air_all = None
if 'periods' not in st.session_state: st.session_state.periods = []
if 'overrides' not in st.session_state: st.session_state.overrides = {}  # PDF Page 7: Col N Status override

def parse_airfase_date(v):
    if pd.isna(v): return pd.NaT
    if isinstance(v, (pd.Timestamp, np.datetime64)): return pd.to_datetime(v)
    if isinstance(v, (int,float)): return pd.to_datetime(v, errors='coerce')
    s = str(v).strip()
    m = re.search(r'(\w{3}\s+\w{3}\s+\d{1,2}\s+\d{4}\s+\d{2}:\d{2}:\d{2})', s)
    if m: return pd.to_datetime(m.group(1), format='%a %b %d %Y %H:%M:%S', errors='coerce')
    return pd.to_datetime(re.sub(r'GMT.*$', '', s).strip(), errors='coerce')

# --- PDF Page 4 Step 2-3: Paste ---
st.markdown("### Step 2-3: Data Paste Karo (PDF Page 4)")
c1,c2 = st.columns(2)
flown_file = c1.file_uploader("Flown_Data - A:K (11 Columns)", type=["xlsx"], key="f_new")
airfase_file = c2.file_uploader("Airfase_Data - A:H (8 Columns)", type=["xlsx"], key="a_new")
if st.button("🗑️ Saara Purana Data Clear Karo"):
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

if st.session_state.flown_all is not None:
    st.success(f"✅ Saved Flown: {len(st.session_state.flown_all)} flights | {pd.to_datetime(st.session_state.flown_all['Date']).min().date()} se {pd.to_datetime(st.session_state.flown_all['Date']).max().date()} tak")
if st.session_state.air_all is not None:
    st.success(f"✅ Saved Airfase: {len(st.session_state.air_all)} rows")

if st.session_state.flown_all is not None and st.session_state.air_all is not None:
    flown=st.session_state.flown_all.copy(); air=st.session_state.air_all.copy()
    flown.columns=[str(c).strip() for c in flown.columns]; air.columns=[str(c).strip() for c in air.columns]

    # --- Checking - PDF Page 7 Sec 9: 3 Sawal + 6 Ghante ---
    flown['Flt No.']=flown['Flt #'].astype(str).str.extract(r'(\d+)')[0].astype(int)
    flown['Date']=pd.to_datetime(flown['Date'])
    off_map={'JED':3,'MED':3,'RUH':3,'DMM':3,'BAH':3,'DOH':3,'KWI':3,'DXB':4,'SHJ':4,'AUH':4,'MCT':4,'GYD':4,'SOF':2}
    flown['off']=flown['Dep'].map(off_map).fillna(5)
    def to_td(v):
        try: return pd.to_timedelta(str(v))
        except: return pd.Timedelta(0)
    flown['plus1']=flown['Status'].astype(str).str.contains(r'\+1').astype(int)
    flown['plus1_td']=pd.to_timedelta(flown['plus1'],unit='D')
    flown['Dep UTC']=pd.to_datetime(flown['Date']+flown['Est/Act'].apply(to_td)+flown['plus1_td']-pd.to_timedelta(flown['off'],unit='h'))
    flown['Date key']=pd.to_datetime(flown['Date']+flown['plus1_td'])
    flown['Match key']=flown['Flt No.'].astype(str)+"|"+flown['A/C'].astype(str).str.strip()+"|"+flown['Date key'].dt.strftime('%Y%m%d')

    air['Dep UTC']=pd.to_datetime(air['Dep. Date'].apply(parse_airfase_date),errors='coerce')
    air['Pak date']=pd.to_datetime((air['Dep UTC']+pd.Timedelta(hours=5)).dt.normalize())
    air['Flt No.']=air['Flight Num.'].astype(str).str.extract(r'(\d+)')[0].astype(int)
    air['Match key']=air['Flt No.'].astype(str)+"|"+air['Aircraft'].astype(str).str.strip()+"|"+air['Pak date'].dt.strftime('%Y%m%d')
    air=air.dropna(subset=['Dep UTC','Pak date','Flt No.']).copy()
    # PDF Page 7: Wrong flight number in Airfase
    corr={('AP-BMO',270):870,('AP-BMM',170):171,('AP-BNU',217):216,('AP-EDA',811):810}
    for (ac,old),new in corr.items():
        m=(air['Aircraft']==ac)&(air['Flt No.']==old)
        air.loc[m,'Flt No.']=new; air.loc[m,'Match key']=str(new)+"|"+ac+"|"+air.loc[m,'Pak date'].dt.strftime('%Y%m%d')

    air_count=Counter(air['Match key']); flown['Rank']=flown.groupby('Match key').cumcount()+1
    def is_uploaded(r):
        if air_count.get(r['Match key'],0)>=r['Rank']: return "Uploaded"
        cand=air[(air['Flt No.']==r['Flt No.'])&(air['Aircraft']==r['A/C'])]
        if len(cand)>0 and ((cand['Dep UTC']-r['Dep UTC']).abs()<=pd.Timedelta(hours=6)).any(): return "Uploaded"
        return "MISSING"
    flown['Status (final)']=flown.apply(is_uploaded,axis=1)
    # PDF Page 7: Col N Override - AP-EDH jaisa case
    for idx, val in st.session_state.overrides.items():
        if idx in flown.index: flown.loc[idx,'Status (final)']=val

    # DI Station - PDF Page 7: Us din us tail ki aakhri Pakistani base
    flown['Day key']=flown['Date'].dt.strftime('%Y%m%d')+"|"+flown['A/C']
    idx=flown.groupby('Day key')['Dep UTC'].idxmax(); last=flown.loc[idx,['Day key','Dep','Arr']].copy()
    base={'ISB','LHE','KHI','MUX'}
    last['DI']=last.apply(lambda r: r['Arr'] if r['Arr'] in base else (r['Dep'] if r['Dep'] in base else 'Other'),axis=1)
    flown['DI Station']=flown['Day key'].map(dict(zip(last['Day key'],last['DI'])))
    flown['DI Station']=flown['DI Station'].map({'ISB':'Islamabad','LHE':'Lahore','KHI':'Karachi','MUX':'Multan'}).fillna(flown['DI Station'])

    # --- DASHBOARD - PDF Page 6: Sirf 3 Peele Khane ---
    st.markdown("---")
    st.header("📊 Dashboard")
    st.markdown('<div class="yellow-box">🟡 <b>Peela = Aap Type Karo (PDF Page 6)</b> - Sirf ye 3 khane badlo, baaki sab khud ban jayega</div>', unsafe_allow_html=True)
    y1,y2,y3=st.columns(3)
    from_d=y1.date_input("From (Peela)", value=pd.to_datetime('2026-11-08').date())
    to_d=y2.date_input("To (Peela)", value=pd.to_datetime('2026-11-19').date())
    target=y3.number_input("Target % (Peela)", value=10.0)
    if st.button("➕ Is Period ko Report_Periods me Save Karo (Mail ke liye)"):
        sel_tmp=flown[(flown['Date']>=pd.to_datetime(from_d))&(flown['Date']<=pd.to_datetime(to_d))]
        st.session_state.periods.append({'Period':f"{from_d} to {to_d}",'From':str(from_d),'To':str(to_d),'Flown':len(sel_tmp),'Missing':(sel_tmp['Status (final)']=='MISSING').sum(),'Rate %':round((sel_tmp['Status (final)']=='MISSING').mean()*100,1) if len(sel_tmp) else 0})
        st.success("Period save ho gaya!")

    sel=flown[(flown['Date']>=pd.to_datetime(from_d))&(flown['Date']<=pd.to_datetime(to_d))]
    plen=(pd.to_datetime(to_d)-pd.to_datetime(from_d)).days+1
    prev=flown[(flown['Date']>=pd.to_datetime(from_d)-pd.Timedelta(days=plen))&(flown['Date']<pd.to_datetime(from_d))]
    total=len(sel); miss=(sel['Status (final)']=='MISSING').sum(); up=total-miss
    rate=(miss/total*100) if total else 0; p_total=len(prev); p_miss=(prev['Status (final)']=='MISSING').sum(); p_rate=(p_miss/p_total*100) if p_total else 0
    def arrow(cur,prv,ulta=False):
        d=cur-prv
        if ulta: return "▼ Better" if d<0 else "▲ Worse" if d>0 else "— Same"
        return "▲ More" if d>0 else "▼ Less" if d<0 else "— Same"

    # PDF Page 6: 4 Cards
    k1,k2,k3,k4=st.columns(4)
    k1.metric("Flights Flown", total, f"{total-p_total:+} vs previous {arrow(total,p_total)}")
    k2.metric("Uploaded to Airfase", up, f"{up-(p_total-p_miss):+} vs previous")
    k3.metric("MISSING", miss, f"{miss-p_miss:+} vs previous {arrow(miss,p_miss,True)}")
    k4.metric("Missing Rate %", f"{rate:.1f}%", f"{rate-p_rate:+.1f} pp vs previous | Target {target}%")

    # PDF Page 8 Test
    test=flown[(flown['Date']>='2026-11-08')&(flown['Date']<='2026-11-19')]
    if len(test)==375 and (test['Status (final)']=='MISSING').sum()==66:
        st.success("✅ Test OK - PDF Page 8: 8-19 Nov = 375 flown, 309 uploaded, 66 MISSING (17.6%)")
    elif len(test)>0:
        st.warning(f"⚠️ Test 8-19 Nov: Flown {len(test)} (PDF: 375), Missing {(test['Status (final)']=='MISSING').sum()} (PDF: 66)")

    # PDF Page 6: 2 Neeli Lines
    if miss>0:
        di_c=sel[sel['Status (final)']=='MISSING']['DI Station'].value_counts()
        ac_c=sel[sel['Status (final)']=='MISSING']['A/C'].value_counts()
        st.markdown(f'<div class="blue-line">▶ Most affected DI station: {di_c.index[0]} – {di_c.iloc[0]} missing flights ({di_c.iloc[0]/miss*100:.0f}% of total)</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="blue-line">▶ Most affected aircraft: {ac_c.index[0]} – {ac_c.iloc[0]} missing flights | next: {", ".join([f"{k} ({v})" for k,v in ac_c.iloc[1:3].items()])}</div>', unsafe_allow_html=True)

    # --- PDF Page 6-7: 8 Graphs ---
    st.markdown("### 📈 8 Graphs - PDF Page 6-7")
    flown['Week']=flown['Date']-pd.to_timedelta(flown['Date'].dt.weekday,unit='d')
    weekly=flown.groupby('Week').agg(Flights=('Flt No.','count'),Missing=('Status (final)',lambda x:(x=='MISSING').sum()))
    weekly['Missing %']=weekly['Missing']/weekly['Flights']*100
    weekly['Target']=target
    flown['Month']=flown['Date'].dt.to_period('M').astype(str)
    monthly=flown.groupby('Month').agg(Flights=('Flt No.','count'),Missing=('Status (final)',lambda x:(x=='MISSING').sum()))
    monthly['Missing %']=monthly['Missing']/monthly['Flights']*100
    flown['Quarter']=flown['Date'].dt.quarter.astype(str)+" Q"+flown['Date'].dt.year.astype(str)
    quarterly=flown.groupby('Quarter').agg(Flights=('Flt No.','count'),Missing=('Status (final)',lambda x:(x=='MISSING').sum()))
    quarterly['Missing %']=quarterly['Missing']/quarterly['Flights']*100
    # Alert Levels - PDF Page 7 Graph 8
    avg=weekly['Missing %'].mean(); sd=weekly['Missing %'].std()
    weekly['Avg']=avg; weekly['Avg+1SD']=avg+sd; weekly['Avg+2SD']=avg+2*sd
    weekly['Alert']=weekly['Missing %'].apply(lambda x: '🔴 ALERT' if x>avg+2*sd else '🟡 WATCH' if x>avg+sd else '🟢 OK')

    tab1,tab2,tab3,tab4,tab5,tab6,tab7=st.tabs(["Dashboard Graphs","Weekly_Trend","Monthly_Trend","Aircraft_Trend","Station_Trend","Report_Periods","Missing_List"])
    with tab1:
        st.subheader("1. Weekly Trend – Missing Flights & Rate")
        st.bar_chart(weekly[['Flights','Missing']]); st.line_chart(weekly[['Missing %','Target']]); st.dataframe(weekly)
        st.subheader("2. Weekly Missing Flights by DI Station")
        st.bar_chart(pd.crosstab(flown[flown['Status (final)']=='MISSING']['Week'], flown[flown['Status (final)']=='MISSING']['DI Station']))
        st.subheader("3. Monthly Missing Rate vs Target")
        st.line_chart(monthly[['Missing %']]); st.dataframe(monthly)
        st.subheader("4. Quarterly Comparison")
        st.bar_chart(quarterly[['Flights','Missing']]); st.dataframe(quarterly)
        st.subheader("5. Missing Flights by DI Station (Selected Period)")
        st.bar_chart(sel[sel['Status (final)']=='MISSING']['DI Station'].value_counts()); st.dataframe(sel[sel['Status (final)']=='MISSING']['DI Station'].value_counts())
        st.subheader("6. Top Aircraft (Selected Period)")
        st.bar_chart(sel[sel['Status (final)']=='MISSING']['A/C'].value_counts()); st.dataframe(sel[sel['Status (final)']=='MISSING']['A/C'].value_counts())
        st.subheader("7. Report Period Comparison")
        if st.session_state.periods:
            pdf_df=pd.DataFrame(st.session_state.periods); st.bar_chart(pdf_df.set_index('Period')[['Flown','Missing']]); st.dataframe(pdf_df)
        else: st.info("Abhi koi period save nahi. Upar 'Save Karo' dabao.")
        st.subheader("8. Weekly Rate with Alert Levels")
        st.line_chart(weekly[['Missing %','Avg','Avg+1SD','Avg+2SD']]); st.dataframe(weekly[['Missing %','Avg','Avg+1SD','Avg+2SD','Alert']])
    with tab2:
        st.subheader("Weekly_Trend - PDF Page 5"); st.dataframe(weekly)
    with tab3:
        st.subheader("Monthly_Trend"); st.dataframe(monthly); st.subheader("Quarterly"); st.dataframe(quarterly)
    with tab4:
        st.subheader("Aircraft_Trend - 8-Week Heat-map jaisa")
        st.dataframe(pd.crosstab(flown[flown['Status (final)']=='MISSING']['A/C'], flown[flown['Status (final)']=='MISSING']['Week']))
        st.dataframe(sel[sel['Status (final)']=='MISSING']['A/C'].value_counts())
    with tab5:
        st.subheader("Station_Trend")
        st.dataframe(pd.crosstab(flown[flown['Status (final)']=='MISSING']['DI Station'], flown[flown['Status (final)']=='MISSING']['Week']))
        st.dataframe(sel[sel['Status (final)']=='MISSING']['DI Station'].value_counts())
    with tab6:
        st.subheader("Report_Periods - Har Mail ke liye 1 Row (PDF Page 4 Step 5)")
        st.info("Upar Dashboard me From/To laga kar 'Save Karo' dabao. Har mail ka period yahan jud jayega.")
        if st.session_state.periods: st.dataframe(pd.DataFrame(st.session_state.periods))
        else: st.info("Abhi koi period nahi.")
    with tab7:
        st.subheader(f"Missing_List - {miss} flights (PDF Page 4 Step 7)")
        st.caption("Filter: Date se apna period dekho, phir copy karke mail me bhejo.")
        miss_df=sel[sel['Status (final)']=='MISSING'][['Date','Flt #','Dep','Arr','A/C','DI Station','Status (final)']]
        st.dataframe(miss_df, use_container_width=True)
        st.download_button("Missing Excel Download", miss_df.to_csv(index=False), "missing.csv")
        st.download_button("Full Report Download", sel.to_csv(index=False), "full_report.csv")
        # PDF Page 7: Override - AP-EDH jaisa case
        st.markdown("---"); st.subheader("🟠 Fix Special Case - PDF Page 7 (Col N Override)")
        st.caption("Data hai par MISSING dikh raha hai (jaise AP-EDH)? Us flight ko yahan se Uploaded karo.")
        miss_idx=st.selectbox("Flight chuno", options=miss_df.index.tolist(), format_func=lambda i: f"{flown.loc[i,'Date'].date()} | {flown.loc[i,'Flt #']} | {flown.loc[i,'A/C']} | {flown.loc[i,'Dep']}-{flown.loc[i,'Arr']}" if i in flown.index else str(i))
        if st.button("Is Flight ko Uploaded Karo (Override)"):
            st.session_state.overrides[miss_idx]="Uploaded"; st.rerun()
else:
    st.info("Upar dono files upload karo, PDF jaisa Dashboard khud ban jayega.")
