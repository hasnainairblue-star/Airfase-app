import streamlit as st
import pandas as pd

st.set_page_config(page_title="Airfase Missing Flights", layout="wide")

USERS = {"hasnain": {"pw": "hasnain123", "role": "admin", "name": "Hasnain (Main Admin)"}}
for i in range(1, 12):
    USERS[f"member{i}"] = {"pw": "member123", "role": "member", "name": f"Member {i}"}

if "user" not in st.session_state:
    st.session_state.user = None

if not st.session_state.user:
    st.title("Airfase Missing Flights - Team Login")
    u = st.text_input("Username")
    p = st.text_input("Password", type="password")
    if st.button("Login"):
        if u in USERS and USERS[u]["pw"] == p:
            st.session_state.user = u
            st.rerun()
        else:
            st.error("Wrong username / password")
    st.stop()

user = st.session_state.user
role = USERS[user]["role"]
name = USERS[user]["name"]

st.sidebar.write(f"{name} - {role}")
if st.sidebar.button("Logout"):
    st.session_state.user = None
    st.rerun()

st.title("Airfase Missing Flights")
st.write("Welcome! Admin Hasnain yahan se file upload karega.")

if role == "admin":
    f1 = st.file_uploader("1. Flown Excel", type=["xlsx","csv"])
    f2 = st.file_uploader("2. Airfase Excel", type=["xlsx","csv"])
    if f1 and f2:
        flown = pd.read_excel(f1) if f1.name.endswith("xlsx") else pd.read_csv(f1)
        air = pd.read_excel(f2) if f2.name.endswith("xlsx") else pd.read_csv(f2)
        st.write("Flown Rows:", len(flown))
        st.write("Airfase Rows:", len(air))
        st.dataframe(flown.head())
else:
    st.info("Members sirf dekh sakte hain. Upload sirf Hasnain karega.")
