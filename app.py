import streamlit as st
import pandas as pd

st.title("Flown vs Airfase - Missing Flights")

flown_file = st.file_uploader("1. Flown wali file dalo", type=["xlsx"])
airfase_file = st.file_uploader("2. Airfase wali file dalo", type=["xlsx"])

if flown_file and airfase_file:
    flown_df = pd.read_excel(flown_file)
    airfase_df = pd.read_excel(airfase_file)

    st.write(f"Flown Rows: {len(flown_df)}")
    st.write(f"Airfase Rows: {len(airfase_df)}")

    # Key - Date + Flight No
    flown_df['key'] = flown_df['Date'].astype(str).str[:10] + " | " + flown_df['Flt #'].astype(str)
    airfase_df['key'] = airfase_df['Date'].astype(str).str[:10] + " | " + airfase_df['Flt #'].astype(str)

    missing_df = flown_df[~flown_df['key'].isin(airfase_df['key'])]

    st.markdown("---")
    st.subheader(f"Total Missing: {len(missing_df)}")
    st.dataframe(missing_df)

    # Graph
    if len(missing_df) > 0:
        st.subheader("Graph - Roz kitni Missing hain")
        per_day = missing_df.groupby(missing_df['Date'].astype(str).str[:10]).size()
        st.bar_chart(per_day)

    st.download_button("Missing Excel Download", missing_df.to_csv(index=False), "missing.csv")
