import io
import pandas as pd

from rating_filter import get_spots_for_rebalancer

# Mock data, only used if the Taipei places database is empty
CSV_MOCK_DATA = """name,category,cost,rating
National Palace Museum,Leisure,350,4.6
Taipei 101 Observatory,Leisure,600,4.5
Elephant Mountain Trail,Leisure,0,4.2
Huashan 1914 Creative Park,Leisure,0,4.4
Shilin Night Market,Night Market,300,4.4
Din Tai Fung,Food,650,4.8
Local Beef Noodle Soup,Food,180,4.3
Boutique Cafe Afternoon Tea,Food,250,4.5
"""


def load_spots_data(filepath=None):
    """
    Loads spots from an external CSV file if given, otherwise from the Taipei
    places database after the rating filter (>= 4.0 stars, no overpriced places).
    Falls back to the mock data if the database is empty.
    """
    if filepath:
        return pd.read_csv(filepath)
    spots = get_spots_for_rebalancer()
    if spots.empty:
        return pd.read_csv(io.StringIO(CSV_MOCK_DATA))
    return spots


def get_rebalanced_recommendations(
    total_budget, actual_spent, expenses_history, prioritize="rating",
    max_per_category=None,
):
    """
    Re-calculates and recommends remaining trip spots based on updated budget.

    Args:
        total_budget (float): Initial weekly budget set by the user.
        actual_spent (float): Cumulative actual spending in NT$.
        expenses_history (list): List of expense dicts returned by get_expenses(user).
        prioritize (str): 'rating' (highest rating first) or 'cheap' (lowest cost first).
        max_per_category (int | None): Recommend at most this many spots per category
            (e.g. 3 -> up to 3 Food, 3 Night Market, 3 Leisure). None = no limit.

    Returns:
        tuple: (status_type, recommended_items_list, simulated_cost)
               status_type can be 'no_budget', 'over_budget', 'empty', or 'success'.
    """
    if total_budget <= 0:
        return "no_budget", [], 0

    remaining_budget = total_budget - actual_spent
    df_spots = load_spots_data()

    # Extract notes/locations from expense history to avoid recommending visited places
    visited_notes = [
        str(item.get("Note", "")).lower()
        for item in expenses_history
        if item.get("Note")
    ]

    def is_visited(spot_name):
        return any(spot_name.lower() in note for note in visited_notes)

    df_unvisited = df_spots[~df_spots["name"].apply(is_visited)].copy()

    picked_per_category = {}

    def category_full(category):
        return (
            max_per_category is not None
            and picked_per_category.get(category, 0) >= max_per_category
        )

    def count_pick(category):
        picked_per_category[category] = picked_per_category.get(category, 0) + 1

    # Case 1: Over budget or zero balance -> Recommend free spots only
    if remaining_budget <= 0:
        free_spots = []
        for spot in df_unvisited[df_unvisited["cost"] == 0].to_dict(orient="records"):
            if not category_full(spot["category"]):
                free_spots.append(spot)
                count_pick(spot["category"])
        return "over_budget", free_spots, 0

    # Case 2: Filter spots within remaining budget
    available_spots = df_unvisited[
        df_unvisited["cost"] <= remaining_budget
    ].copy()

    if available_spots.empty:
        return "empty", [], 0

    # Sort based on selected strategy
    if prioritize == "rating":
        available_spots = available_spots.sort_values(
            by=["rating", "cost"], ascending=[False, True]
        )
    elif prioritize == "cheap":
        available_spots = available_spots.sort_values(
            by=["cost", "rating"], ascending=[True, False]
        )

    # Greedy selection within remaining budget
    recommendations = []
    simulated_cost = 0

    for _, row in available_spots.iterrows():
        if category_full(row["category"]):
            continue
        if simulated_cost + row["cost"] <= remaining_budget:
            recommendations.append(row.to_dict())
            simulated_cost += row["cost"]
            count_pick(row["category"])

    return "success", recommendations, simulated_cost
