# Foreign Student Budget Tracker & Dynamic Itinerary Planner
## A Python web application built for international exchange students in Taiwan, which combines multi-currency expense tracking with a Taipei itinerary planner that filters places by user ratings and automatically adjusts recommendations when actual spending goes over budget.
## Installation:
streamlit
pandas
requests

## Python version:
Python 3.11 or newer

## Required data file:
Our current prototype requires taipei_places.csv to function.

## Currency converter:
Live exchange rates are fetched from https://open.er-api.com/v6/latest/TWD.

## Usage:
Visit https://taipei-budget-tracker.streamlit.app/ in your browser to use the application.

## Github:
https://github.com/MaximeTe02/Group-A---Foreign-Student-Budget-Tracker-Dynamic-Itinerary-Planner

## Code structure:
app.py: the frontend / UI (login & sign-up tabs, budget metrics, recommended spots, place explorer, expense log, and history table).
currency.py: pulls live NT$ exchange rates (1-hour cache) with built-in offline fallback rates.
database.py: manages users and expenses tables in users.db and password hashing; auto-creates/migrates tables on import.
LR_database.py: validates taipei_places.csv, generates Google Maps search links, and syncs rows into the taipei_places table inside users.db whenever the CSV changes.
rating_filter.py: keeps venues ≥ 4.0★, enforces district/category/price caps, flags places costing over 2× their category median unless rated ≥ 4.5★, and records plain-English removal reasons.
re_balancer.py: skips places mentioned in expense notes, switches to free-only spots when over budget, and picks stops within remaining_budget.
test_rating_filter.py: unittest suite running in a temporary directory so it leaves the real users.db untouched.
EB_tracker.py:
