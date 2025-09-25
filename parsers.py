from __future__ import annotations
import io
import re
from typing import Optional, Tuple

import pandas as pd

try:
    import pdfplumber  # type: ignore
except Exception:  # pragma: no cover
    pdfplumber = None


def load_csv(file_bytes: bytes) -> pd.DataFrame:
    return pd.read_csv(io.BytesIO(file_bytes))


def parse_pdf_bill(file_bytes: bytes) -> Optional[pd.DataFrame]:
    """
    Best-effort PDF text extraction using pdfplumber with simple regex heuristics.
    Returns a DataFrame with columns: month, kwh, cost when possible; else None.
    """
    if pdfplumber is None:
        return None

    try:
        text_chunks: list[str] = []
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                txt = page.extract_text() or ""
                if txt:
                    text_chunks.append(txt)
        text = "\n".join(text_chunks)
        if not text:
            return None

        # Heuristics: pick lines with dates (YYYY-MM), kWh numbers, and costs
        # Month: look for patterns like 2024-01 or Jan 2024
        month_matches = re.findall(r"(\b\d{4}[-/](?:0?[1-9]|1[0-2])\b|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4}\b)", text, re.IGNORECASE)
        # kWh: number followed by kWh
        kwh_matches = re.findall(r"(\d{2,5})\s*kWh\b", text, re.IGNORECASE)
        # Cost: currency symbol with amount
        cost_matches = re.findall(r"([€$£]?\s?\d{1,4}(?:[.,]\d{2})?)\s*(?:total|amount|due|bill|cost)?", text, re.IGNORECASE)

        # Build a single-row DataFrame if we can identify at least one of each
        if not month_matches or not kwh_matches or not cost_matches:
            # Not enough info
            return None

        # Parse first plausible entries
        month_raw = month_matches[0]
        # Normalize month
        try:
            month = pd.to_datetime(month_raw, errors="coerce").to_period("M").to_timestamp()
        except Exception:
            month = pd.NaT

        try:
            kwh = float(kwh_matches[0].replace(",", ""))
        except Exception:
            kwh = None

        # Pick the largest monetary value as total cost
        def parse_money(s: str) -> float:
            s = s.replace("€", "").replace("$", "").replace("£", "").strip()
            s = s.replace(",", "")
            try:
                return float(s)
            except Exception:
                return 0.0

        cost_vals = [parse_money(c) for c in cost_matches]
        cost = max(cost_vals) if cost_vals else None

        if pd.isna(month) or kwh is None or cost is None:
            return None

        df = pd.DataFrame([{ "month": month, "kwh": kwh, "cost": cost }])
        return df
    except Exception:
        return None
