#SET-UP
import streamlit as st
from database import register_user, verify_user
st.title("Taipei Student Budget Tracker")

#SIGN-UP / LOGIN SCREEN
if "user" not in st.session_state:
    st.session_state.user = None
if st.session_state.user is None:
    tab_login, tab_signup = st.tabs(["Log In", "Sign Up"])
    with tab_login:
        username = st.text_input("Username", key="login_user")
        password = st.text_input("Password", type="password", key="login_pass")
        if st.button("Log In"):
            if verify_user(username, password):
                st.session_state.user = username.strip()
                st.rerun()
            else:
                st.error("Invalid username or password.")
    with tab_signup:
        new_user = st.text_input("Choose a Username", key="signup_user")
        new_pass = st.text_input("Choose a Password", type="password", key="signup_pass")
        if st.button("Create Account"):
            if new_user and new_pass:
                if register_user(new_user, new_pass):
                    st.success("Account created! Switch to the Log In tab.")
                else:
                    st.warning("That username is already taken.")
            else:
                st.warning("Please enter both a username and a password.")

#PLANNED WEEKLY BUDGET INPUT

#RECOMMENDATIONS

# EXPENSE LOG
else:
    st.sidebar.write(f"Logged in as **{st.session_state.user}**")
    if st.sidebar.button("Log Out"):
        st.session_state.user = None
        st.rerun()
    date = st.date_input("Date")
    expense = st.number_input("New Expense Amount", min_value=0.0)
    currency = st.selectbox("Currency", ["NT$", "USD", "EUR", "JPY"])
    category = st.selectbox("Category", ["Food", "MRT", "Night Market", "Leisure"])
    note = st.text_input("Note (optional)", placeholder="e.g., Beef noodles")
    if st.button("Log Expense"):
        note_text = f" ({note})" if note else ""
        st.success(f"Logged {expense} {currency} under {category}{note_text} on {date}!")