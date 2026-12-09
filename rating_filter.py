"""
rating_filter.py - Taipei Place Recommendation Engine (rating filter)

Takes the places from the location & rating database (LR_database.py) and
automatically removes places that are:
  1. rated below the minimum star rating (default 4.0 stars),
  2. more expensive than the user's price cap, or
  3. pricey for their rating: more than OVERPRICED_FACTOR times the typical price
     of their category (the median price of the paid places in that category),
     without an excellent rating (PREMIUM_MIN_RATING) to justify the price.
     This is our simple "tourist trap" check from the interview feedback.

It can also narrow the list down to districts / neighbourhoods and categories.
"""

import re

import pandas as pd

from LR_database import CATEGORIES, get_all_places

MIN_RATING = 4.0          # default star-rating cutoff from our requirements
OVERPRICED_FACTOR = 2.0   # "pricey" = more than 2x the typical price of the category...
PREMIUM_MIN_RATING = 4.5  # ...unless the place is rated at least 4.5 stars


def _location_key(text) -> str:
    """'Da'an District', 'Daan', 'da-an' -> 'daan', so user input matches the data."""
    text = re.sub(r"\bdist(rict)?\b", "", str(text).lower())
    return re.sub(r"[^a-z0-9]", "", text)


def add_value_columns(places: pd.DataFrame) -> pd.DataFrame:
    """
    Adds two columns used by the overpriced check:
      typical_cost - median price of the paid places in the same category
      overpriced   - True if the place costs more than OVERPRICED_FACTOR x typical_cost
                     and is rated below PREMIUM_MIN_RATING
    Call this on the full list of places, so the typical price does not change
    when the user picks a district.
    """
    df = places.copy()
    paid = df[df["avg_cost_ntd"] > 0]
    typical = paid.groupby("category")["avg_cost_ntd"].median()
    df["typical_cost"] = df["category"].map(typical).fillna(0.0)
    df["overpriced"] = (
        (df["typical_cost"] > 0)
        & (df["avg_cost_ntd"] > OVERPRICED_FACTOR * df["typical_cost"])
        & (df["star_rating"].round(1) < PREMIUM_MIN_RATING)
    )
    return df


def apply_rating_filter(
    places: pd.DataFrame,
    min_rating: float = MIN_RATING,
    max_cost: float | None = None,
    exclude_overpriced: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Splits places into (kept, removed). `removed` has a 'reason' column that
    explains in plain words why each place was filtered out.
    """
    df = places if "overpriced" in places.columns else add_value_columns(places)
    # Round to one decimal: Streamlit sliders can return values like 4.1000000000000005
    min_rating = round(float(min_rating), 1)

    def reasons(row) -> str:
        why = []
        if round(row["star_rating"], 1) < min_rating:
            why.append(f"rated {row['star_rating']:.1f} stars (minimum {min_rating:.1f})")
        if max_cost is not None and row["avg_cost_ntd"] > max_cost:
            why.append(f"NT$ {row['avg_cost_ntd']:,.0f} is over the cap of NT$ {max_cost:,.0f}")
        if exclude_overpriced and row["overpriced"]:
            why.append(
                f"pricey for its rating (more than {OVERPRICED_FACTOR:g}x the typical "
                f"{row['category']} price of NT$ {row['typical_cost']:,.0f})"
            )
        return "; ".join(why)

    reason = df.apply(reasons, axis=1) if not df.empty else pd.Series(dtype=str)
    kept = df[reason == ""].copy()
    removed = df[reason != ""].copy()
    removed["reason"] = reason[reason != ""]
    return kept, removed


def sort_places(places: pd.DataFrame, sort_by: str = "rating") -> pd.DataFrame:
    """'rating': best rated first (cheaper first on ties); 'cheap': cheapest first."""
    if sort_by == "cheap":
        return places.sort_values(["avg_cost_ntd", "star_rating", "name"], ascending=[True, False, True])
    return places.sort_values(["star_rating", "avg_cost_ntd", "name"], ascending=[False, True, True])


def find_places(
    location=None,
    categories=None,
    max_cost: float | None = None,
    min_rating: float = MIN_RATING,
    exclude_overpriced: bool = True,
    sort_by: str = "rating",
    places: pd.DataFrame | None = None,
    return_removed: bool = False,
):
    """
    Main entry point: query the Taipei places database with the rating filter.

    Args:
        location: a district or neighbourhood name, or a list of them
                  (e.g. "Da'an", ["Wanhua", "Gongguan"]). None = all of Taipei.
        categories: a category or list of categories ("Food", "Night Market", "Leisure").
        max_cost: highest average cost per person in NT$ (None = no cap).
        min_rating: lowest star rating to keep (default 4.0).
        exclude_overpriced: also remove places that are pricey for their rating.
        sort_by: "rating" or "cheap".
        places: optional DataFrame to use instead of the database (used by the tests).
        return_removed: also return the filtered-out places with the reason.

    Returns:
        DataFrame of matching places, or (kept, removed) if return_removed is True.

    Example (test case 5 in our report):
        find_places(location="Da'an", max_cost=200)
        -> only places in Da'an rated >= 4.0 that cost <= NT$ 200
    """
    all_places = add_value_columns(get_all_places() if places is None else places)
    df = all_places

    if location:
        wanted = {_location_key(loc) for loc in ([location] if isinstance(location, str) else location)}
        in_district = df["district"].map(_location_key).isin(wanted)
        in_area = df["area"].fillna("").map(_location_key).isin(wanted)
        df = df[in_district | in_area]

    if categories:
        wanted = {c.lower() for c in ([categories] if isinstance(categories, str) else categories)}
        df = df[df["category"].str.lower().isin(wanted)]

    kept, removed = apply_rating_filter(df, min_rating, max_cost, exclude_overpriced)
    kept = sort_places(kept, sort_by)
    return (kept, removed) if return_removed else kept


def get_spots_for_rebalancer(
    min_rating: float = MIN_RATING, exclude_overpriced: bool = True
) -> pd.DataFrame:
    """
    Filtered places in the format re_balancer.py expects:
    name, category, cost, rating (plus district, area and google_maps_url).
    The budget cap is left to the re-balancer, which knows the remaining budget.
    """
    spots = find_places(min_rating=min_rating, exclude_overpriced=exclude_overpriced)
    spots = spots.rename(columns={"avg_cost_ntd": "cost", "star_rating": "rating"})
    spots["cost"] = spots["cost"].round().astype(int)
    columns = ["name", "category", "cost", "rating", "district", "area", "google_maps_url"]
    return spots[columns].reset_index(drop=True)


__all__ = [
    "CATEGORIES", "MIN_RATING", "OVERPRICED_FACTOR", "PREMIUM_MIN_RATING",
    "add_value_columns", "apply_rating_filter", "find_places",
    "get_spots_for_rebalancer", "sort_places",
]
