"""
PRISM Currency Normalization Subsystem
Converts transaction amounts to USD equivalents using verified September 2022 reference rates.
"""

from __future__ import annotations

import logging
from typing import Dict, Optional
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# Fixed September 2022 reference exchange rates (USD per 1 unit of foreign currency)
FX_USD: Dict[str, float] = {
    "USD": 1.0,
    "EUR": 1.00,
    "GBP": 1.14,
    "CHF": 1.03,
    "CAD": 0.75,
    "AUD": 0.67,
    "JPY": 0.0070,
    "CNY": 0.142,
    "INR": 0.0123,
    "ILS": 0.29,
    "RUB": 0.0165,
    "MXN": 0.050,
    "SAR": 0.266,
    "BRL": 0.19,
    "BTC": 19500.0,
}

FALLBACK_RATE = 1.0


def convert_to_usd(
    df: pd.DataFrame,
    amount_col: str = "amount",
    currency_col: str = "currency",
    output_col: str = "amount_usd",
) -> pd.DataFrame:
    """
    Generate amount_usd column using fixed reference exchange rates.
    Preserves original amount and currency columns completely untouched.
    Logs explicit warnings for any unsupported currencies.
    """
    if df.empty:
        df_out = df.copy()
        df_out[output_col] = pd.Series(dtype=float)
        return df_out

    df_out = df.copy()
    if amount_col not in df_out.columns:
        raise KeyError(f"Expected amount column '{amount_col}' not found in DataFrame.")

    if currency_col not in df_out.columns:
        logger.warning(
            f"Currency column '{currency_col}' not found. Defaulting all amounts to USD 1:1."
        )
        df_out[output_col] = df_out[amount_col].astype(float)
        return df_out

    # Normalize currency strings to uppercase
    curr_series = df_out[currency_col].fillna("USD").astype(str).str.strip().str.upper()

    # Identify unsupported currencies
    unsupported = set(curr_series.unique()) - set(FX_USD.keys())
    if unsupported:
        unsupported_counts = curr_series[curr_series.isin(unsupported)].value_counts().to_dict()
        logger.warning(
            f"Unsupported currencies detected: {unsupported_counts}. "
            f"Applying fallback exchange rate of {FALLBACK_RATE}."
        )

    # Vectorized exchange rate mapping
    rates = curr_series.map(lambda c: FX_USD.get(c, FALLBACK_RATE)).to_numpy(dtype=float)
    amounts = pd.to_numeric(df_out[amount_col], errors="coerce").fillna(0.0).to_numpy(dtype=float)

    df_out[output_col] = np.round(amounts * rates, 4)
    return df_out
