import io
import pandas as pd

# Mock external CSV data (Replace with pd.read_csv('spots.csv') when CSV is ready)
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
    """Loads spots data from an external CSV file or falls back to mock data."""
    if filepath:
        return pd.read_csv(filepath)
    return pd.read_csv(io.StringIO(CSV_MOCK_DATA))


def get_rebalanced_recommendations(
    total_budget, actual_spent, expenses_history, prioritize="rating"
):
    """
    Re-calculates and recommends remaining trip spots based on updated budget.

    Args:
        total_budget (float): Initial weekly budget set by the user.
        actual_spent (float): Cumulative actual spending in NT$.
        expenses_history (list): List of expense dicts returned by get_expenses(user).
        prioritize (str): 'rating' (highest rating first) or 'cheap' (lowest cost first).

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

    # Case 1: Over budget or zero balance -> Recommend free spots only
    if remaining_budget <= 0:
        free_spots = df_unvisited[df_unvisited["cost"] == 0].to_dict(
            orient="records"
        )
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
        if simulated_cost + row["cost"] <= remaining_budget:
            recommendations.append(row.to_dict())
            simulated_cost += row["cost"]

    return "success", recommendations, simulated_cost
