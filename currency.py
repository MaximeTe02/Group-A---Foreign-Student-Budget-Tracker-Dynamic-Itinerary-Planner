import requests
import streamlit as st
SUPPORTED_CURRENCIES = ["NTD", "USD", "EUR", "JPY", "KRW", "GBP", "CNY", "HKD", "SGD", "AUD"]
# Fallback rates (1 Foreign Currency -> TWD) in case of network outage
FALLBACK_TO_TWD = {
    "NTD": 1.0,
    "TWD": 1.0,
    "USD": 32.5,
    "EUR": 35.0,
    "JPY": 0.21,
    "KRW": 0.023,
    "GBP": 41.0,
    "CNY": 4.5,
    "HKD": 4.15,
    "SGD": 24.0,
    "AUD": 21.0,
}
@st.cache_data(ttl=3600)
def get_twd_rates() -> tuple[dict[str, float], str]:
    """
    Fetches live exchange rates with TWD as the base currency.
    Returns (rates_dict, last_updated_utc).
    Note: rates_dict[code] represents how many units of `code` equal 1 TWD.
    """
    url = "https://open.er-api.com/v6/latest/TWD" #EXCHANGE RATE API
#Using the free ExchangeRate-API endpoint.
#No API key required for this endpoint.
#If switching to a key-based provider, store the key
#privately in .streamlit/secrets.toml.
    try:
        response = requests.get(url, timeout=8)
        response.raise_for_status()
        data = response.json()
        if data.get("result") == "success":
            rates = data["rates"]
            rates["NTD"] = 1.0  # Alias NTD to TWD so your teammate's UI label works seamlessly
            return rates, data.get("time_last_update_utc", "Live")
    except Exception:
        pass
    # Convert fallback table into (1 TWD -> Foreign) format
    fallback_rates = {code: 1.0 / val for code, val in FALLBACK_TO_TWD.items()}
    return fallback_rates, "Offline Fallback"
def convert_to_twd(amount: float, currency: str) -> float:
    """Converts an amount into Taiwan dollars (TWD)."""
    code = currency.strip().upper()
    amount = float(amount)
    if code in ("NTD", "TWD"):
        return round(amount, 2)
    rates, _ = get_twd_rates()
    rate = rates.get(code)
    if rate is not None and rate > 0:
        return round(amount / rate, 2)
    # Use fallback rate if currency is missing from API response
    fallback_rate = FALLBACK_TO_TWD.get(code)
    if fallback_rate is not None:
        return round(amount * fallback_rate, 2)
    raise ValueError(f"Unsupported currency: {code}")
