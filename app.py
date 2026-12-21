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
from re_balancer import get_rebalanced_recommendations
from LR_database import get_all_places
from rating_filter import (
    CATEGORIES as PLACE_CATEGORIES,
    MIN_RATING,
    OVERPRICED_FACTOR,
    PREMIUM_MIN_RATING,
    find_places,
)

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


# RECOMMENDATIONS (INTEGRATED WITH REBALANCER)# ==================== [UPDATE 2: REPLACE PLACEHOLDER SECTION] ====================
    st.subheader("2. Recommended Places in Taipei")

    # Allow user to toggle recommendation strategy
    strategy_choice = st.radio(
        "Recommendation Strategy:",
        options=["rating", "cheap"],
        format_func=lambda x: (
            "⭐ Highest Rating First"
            if x == "rating"
            else "💰 Most Places (Budget-Friendly)"
        ),
        horizontal=True,
    )

    status, rec_items, est_cost = get_rebalanced_recommendations(
        total_budget=saved_budget,
        actual_spent=total_spent,
        expenses_history=expenses,
        prioritize=strategy_choice,
        max_per_category=3,
    )

    if status == "no_budget":
        st.info(
            "Set your planned weekly budget above to see tailored recommendations."
        )
    elif status == "over_budget":
        st.warning(
            "You have exceeded your weekly budget! Showing free activities only (NT$ 0):"
        )
        if rec_items:
            for item in rec_items:
                st.markdown(
                    f"- **{item['name']}** ({item['category']}) — **FREE** | {item['rating']}⭐"
                )
        else:
            st.caption("No unvisited free activities remaining in the database.")
    elif status == "empty":
        st.info(
            f"Your remaining budget (**NT$ {remaining_budget:,.0f}**) is too low for any unvisited spots."
        )
    elif status == "success":
        st.success(
            f"Based on your remaining **NT$ {remaining_budget:,.0f}**, here is an updated plan "
            f"(Est. Total: **NT$ {est_cost:,.0f}**):"
        )
        for item in rec_items:
            cost_label = "FREE" if item["cost"] == 0 else f"NT$ {item['cost']}"
            st.markdown(
                f"- **[{item['category']}] {item['name']}** — {cost_label} ({item['rating']}⭐)"
            )

    st.divider()


#EXPLORE TAIPEI PLACES (LOCATION & RATING DATABASE + RATING FILTER)
    st.subheader("3. Explore Taipei Places")
    st.caption(
        "Places rated below your minimum, over your price cap, or pricey for "
        "their rating are filtered out automatically."
    )
    all_places = get_all_places()
    f1, f2 = st.columns(2)
    with f1:
        chosen_districts = st.multiselect(
            "District", sorted(all_places["district"].unique()), placeholder="All districts"
        )
    with f2:
        chosen_categories = st.multiselect(
            "Category", list(PLACE_CATEGORIES), placeholder="All categories"
        )
    highest_cost = int(-(-all_places["avg_cost_ntd"].max() // 10) * 10)  # round up to 10
    if saved_budget <= 0:  # no budget set yet: show everything
        default_cap = highest_cost
    else:  # start at the remaining budget (only free places once over budget)
        default_cap = int(min(max(remaining_budget, 0), highest_cost) // 10 * 10)
    f3, f4 = st.columns(2)
    with f3:
        cost_cap = st.slider(
            "Max price per place (NT$)", 0, highest_cost, default_cap, step=10
        )
    with f4:
        min_rating = st.slider(
            "Minimum rating ⭐", 3.0, 5.0, MIN_RATING, step=0.1, format="%.1f"
        )
    hide_pricey = st.checkbox(
        "Hide places that are pricey for their rating",
        value=True,
        help=(
            f"Hides places that cost more than {OVERPRICED_FACTOR:g}x the typical price "
            f"of their category, unless they are rated {PREMIUM_MIN_RATING} stars or higher."
        ),
    )

    matching, filtered_out = find_places(
        location=chosen_districts or None,
        categories=chosen_categories or None,
        max_cost=cost_cap,
        min_rating=min_rating,
        exclude_overpriced=hide_pricey,
        return_removed=True,
    )
    place_columns = {
        "name": st.column_config.TextColumn("Place"),
        "category": st.column_config.TextColumn("Category"),
        "area": st.column_config.TextColumn("Area"),
        "district": st.column_config.TextColumn("District"),
        "avg_cost_ntd": st.column_config.NumberColumn("Avg. cost (NT$)", format="%d"),
        "star_rating": st.column_config.NumberColumn("Rating", format="%.1f ⭐"),
        "google_maps_url": st.column_config.LinkColumn("Map", display_text="Open map"),
        "description": st.column_config.TextColumn("Tip"),
    }
    if matching.empty:
        st.info(
            "No places match. Try a higher price cap, a lower minimum rating, or more districts."
        )
    else:
        st.write(f"**{len(matching)}** places match your filters:")
        st.dataframe(
            matching[list(place_columns)],
            column_config=place_columns,
            hide_index=True,
        )
    if not filtered_out.empty:
        with st.expander(f"Filtered out by the rating filter ({len(filtered_out)})"):
            st.dataframe(
                filtered_out[["name", "district", "avg_cost_ntd", "star_rating", "reason"]],
                column_config={**place_columns, "reason": st.column_config.TextColumn("Why", width="large")},
                hide_index=True,
            )

    st.divider()



# EXPENSE LOG
    st.subheader("4. Log an Expense")

    with st.expander("💱 Live Exchange Rates to NT$ (TWD)"):
        rates, updated_at = get_twd_rates()
        foreign_codes = [c for c in SUPPORTED_CURRENCIES if c != "NTD"]
        rate_cols = st.columns(3)
        for idx, code in enumerate(foreign_codes):
            rate = rates.get(code)
            if rate and rate > 0:
                twd_per_unit = 1.0 / rate
                rate_cols[idx % 3].caption(
                    f"**1 {code}** = {twd_per_unit:,.2f} NT$"
                )
            else:
                rate_cols[idx % 3].caption(
                    f"**{code}**: rate unavailable"
                )
        st.caption(f"Source: ExchangeRate-API • Updated: {updated_at}")
    with st.form("expense_form", clear_on_submit=True):
        date = st.date_input("Date")
        amount = st.number_input(
            "Expense Amount",
            min_value=0.0,
            step=10.0
        )
        currency = st.selectbox("Currency", SUPPORTED_CURRENCIES)
        category = st.selectbox(
            "Category",
            ["Food", "Transport", "Leisure", "Academic",
             "Utilities", "Rent", "Miscellaneous"]
        )
        note = st.text_input(
            "Note (optional)",
            placeholder="e.g., Beef noodles at Yongkang"
        )
        submitted = st.form_submit_button("Log Expense")
        if submitted:
            if amount <= 0:
                st.warning("Please enter an amount greater than zero.")
            else:
                try:
                    amount_twd = convert_to_twd(amount, currency)
                    add_expense(
                        user,
                        str(date),
                        amount,
                        currency,
                        amount_twd,
                        category,
                        note
                    )
                    st.success(
                        f"Expense saved: {amount:,.2f} {currency} "
                        f"= NT$ {amount_twd:,.2f}"
                    )
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))

# EXPENSE HISTORY
    if expenses:
        st.subheader("Expense History")
        st.dataframe(expenses, use_container_width=True)

#NEW RECOMMENDATIONS

