import streamlit as st
import pandas as pd

st.title("Flown vs Airfase - Missing Flights")

flown_file = st.file_uploader("1. Flown wali file dalo", type=["xlsx"])
airfase_file = st.file_uploader("2. Airfase wali file dalo", type=["xlsx"])

def clean(df):
    df.columns = [str(c).strip() for c in df.columns]
    return df

def find_col(df, words):
    for c in df.columns:
        cl = c.lower()
        for w in words:
            if w in cl:
                return c
    return None

if flown_file and airfase_file:
    flown_df = clean(pd.read_excel(flown_file))
    airfase_df = clean(pd.read_excel(airfase_file))

    st.write("Flown Columns:", list(flown_df.columns))
    st.write("Airfase Columns:", list(airfase_df.columns))
    st.write(f"Flown Rows: {len(flown_df)}")
    st.write(f"Airfase Rows: {len(airfase_df)}")

    f_date = find_col(flown_df, ["date"])
    f_flt = find_col(flown_df, ["flt", "flight", "flt #"])
    a_date = find_col(airfase_df, ["date"])
    a_flt = find_col(airfase_df, ["flt", "flight", "flt #"])

    st.write(f"Flown me mila: {f_date} , {f_flt}")
    st.write(f"Airfase me mila: {a_date} , {a_flt}")

    if f_date and f_flt and a_date and a_flt:
        flown_df['key'] = flown_df[f_date].astype(str).str[:10] + " | " + flown_df[f_flt].astype(str).str.strip()
        airfase_df['key'] = airfase_df[a_date].astype(str).str[:10] + " | " + airfase_df[a_flt].astype(str).str.strip()

        missing_df = flown_df[~flown_df['key'].isin(airfase_df['key'])]

        st.markdown("---")
        st.subheader(f"Total Missing: {len(missing_df)}")
        st.dataframe(missing_df)

        if len(missing_df) > 0:
            st.subheader("Graph - Roz kitni Missing hain")
            per_day = missing_df.groupby(missing_df[f_date].astype(str).str[:10]).size()
            st.bar_chart(per_day)

        st.download_button("Missing Excel Download", missing_df.to_csv(index=False), "missing.csv")
