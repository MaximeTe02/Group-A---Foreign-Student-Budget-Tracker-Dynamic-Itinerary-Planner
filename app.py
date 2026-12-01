#SET UP
import streamlit as st
from database import (
    register_user,
    verify_user,
    set_weekly_budget,
    get_weekly_budget,
    add_expense,
    get_expenses,
)
from currency import SUPPORTED_CURRENCIES, convert_to_twd, get_twd_rates

st.title("Taipei Student Budget Tracker")
if "user" not in st.session_state:
    st.session_state.user = None

#SIGN UP / LOG IN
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

#DASHBOARD
else:
    user = st.session_state.user
    st.sidebar.write(f"Logged in as **{user}**")
    if st.sidebar.button("Log Out"):
        st.session_state.user = None
        st.rerun()

#BUDGET INPUT
    st.subheader("1. Weekly Budget")
    saved_budget = get_weekly_budget(user)
    col_input, col_btn = st.columns([3, 1])
    with col_input:
        new_budget = st.number_input(
            "Planned Weekly Budget (NT$)",
            min_value=0.0,
            value=saved_budget,
            step=100.0,
        )
    with col_btn:
        st.write("")  # Vertical spacing alignment
        st.write("")
        if st.button("Save Budget"):
            set_weekly_budget(user, new_budget)
            st.rerun()

#CALCULATES REMAINING BALANCE
    expenses = get_expenses(user)
    total_spent = sum(item["Amount (NT$)"] for item in expenses)
    remaining_budget = saved_budget - total_spent
    m1, m2, m3 = st.columns(3)
    m1.metric("Weekly Budget", f"NT$ {saved_budget:,.0f}")
    m2.metric("Total Spent", f"NT$ {total_spent:,.0f}")
    m3.metric("Remaining", f"NT$ {remaining_budget:,.0f}")
    st.divider()

# RECOMMENDATIONS (PLACEHOLDER)
    st.subheader("2. Recommended Places in Taipei")
    if saved_budget <= 0:
        st.info("Set your planned weekly budget above to see tailored recommendations.")
    elif remaining_budget <= 0:
        st.warning("You have exceeded your weekly budget! Showing free activities only (NT$ 0).")
    else:
        st.info(
            f"Recommendation engine placeholder — filtering ≥ 4.0★ places "
            f"adjusted to your remaining **NT$ {remaining_budget:,.0f}** budget."
        )
    st.divider()

#EXPENSE LOG
    st.subheader("3. Log an Expense")
    
    with st.expander("💱 Live Exchange Rates to NT$ (TWD)"):
        rates, updated_at = get_twd_rates()
        foreign_codes = [c for c in SUPPORTED_CURRENCIES if c != "NTD"]
        rate_cols = st.columns(3)
        for idx, code in enumerate(foreign_codes):
            twd_per_unit = 1.0 / rates[code]
            rate_cols[idx % 3].caption(f"**1 {code}** = {twd_per_unit:,.2f} NT$")
        st.caption(f"Source: ExchangeRate-API • Updated: {updated_at}")
        
    with st.form("expense_form", clear_on_submit=True):
        date = st.date_input("Date")
        amount = st.number_input("Expense Amount", min_value=0.0, step=10.0)
        currency = st.selectbox("Currency", SUPPORTED_CURRENCIES)
        category = st.selectbox("Category", ["Food", "MRT", "Night Market", "Leisure", "Academic"])
        note = st.text_input("Note (optional)", placeholder="e.g., Beef noodles at Yongkang")
        if st.form_submit_button("Log Expense") and amount > 0:
            amount_twd = convert_to_twd(amount, currency)
            add_expense(user, str(date), amount, currency, amount_twd, category, note)
            st.rerun()

#EXPENSE HISTORY
    if expenses:
        st.subheader("Expense History")
        st.dataframe(expenses, use_container_width=True)

#NEW RECOMMENDATIONS

