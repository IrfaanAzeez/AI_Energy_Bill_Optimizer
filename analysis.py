import pandas as pd
import numpy as np
from datetime import datetime

# ---------- Helpers ----------

def parse_month(col):
    try:
        return pd.to_datetime(col)
    except Exception:
        return pd.to_datetime(col, format="%Y-%m")

# ---------- Core Analytics ----------

def prepare_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    # Expect columns: month, kwh, cost, peak_kwh, offpeak_kwh, household_size, region, tariff
    colmap = {c.lower().strip(): c for c in df.columns}
    def get(name):
        return colmap.get(name, name)

    # Normalize columns
    rename_map = {}
    for c in df.columns:
        lc = c.lower().strip()
        if lc in {"month", "date"}:
            rename_map[c] = "month"
        elif lc in {"kwh", "consumption", "usage_kwh"}:
            rename_map[c] = "kwh"
        elif lc in {"cost", "amount", "bill", "price"}:
            rename_map[c] = "cost"
        elif lc in {"peak_kwh", "peak"}:
            rename_map[c] = "peak_kwh"
        elif lc in {"offpeak_kwh", "offpeak", "off_peak_kwh"}:
            rename_map[c] = "offpeak_kwh"
        elif lc in {"household_size", "occupants", "people"}:
            rename_map[c] = "household_size"
        elif lc in {"region", "state", "country"}:
            rename_map[c] = "region"
        elif lc in {"tariff", "plan"}:
            rename_map[c] = "tariff"
    df = df.rename(columns=rename_map)

    # Ensure required columns exist
    for col in ["month", "kwh", "cost"]:
        if col not in df.columns:
            raise ValueError(f"Missing required column: {col}")

    # Parse dates
    df["month"] = pd.to_datetime(df["month"])\
        .dt.to_period("M").dt.to_timestamp()

    # Sort
    df = df.sort_values("month")

    # Fill optional
    if "peak_kwh" not in df.columns:
        df["peak_kwh"] = np.nan
    if "offpeak_kwh" not in df.columns:
        df["offpeak_kwh"] = np.nan

    return df


def pattern_analysis(df: pd.DataFrame) -> dict:
    out = {}
    out["months"] = len(df)
    out["kwh_total"] = float(df["kwh"].sum())
    out["cost_total"] = float(df["cost"].sum())
    out["kwh_mean"] = float(df["kwh"].mean())
    out["cost_mean"] = float(df["cost"].mean())
    out["kwh_std"] = float(df["kwh"].std(ddof=0)) if len(df)>1 else 0.0
    out["cost_per_kwh_mean"] = float((df["cost"] / df["kwh"]).replace([np.inf, -np.inf], np.nan).dropna().mean())

    # Peak share where available
    if df["peak_kwh"].notna().any():
        peak_share = (df["peak_kwh"].fillna(0) / df["kwh"]).clip(0,1)
        out["peak_share_mean"] = float(peak_share.mean())
    else:
        out["peak_share_mean"] = None

    # Seasonality (simple): compare summer vs winter if months available
    df["month_num"] = df["month"].dt.month
    summer = df[df["month_num"].isin([6,7,8])]["kwh"].mean() if any(df["month_num"].isin([6,7,8])) else np.nan
    winter = df[df["month_num"].isin([12,1,2])]["kwh"].mean() if any(df["month_num"].isin([12,1,2])) else np.nan
    out["seasonality_summer_vs_winter_delta"] = None if np.isnan(summer) or np.isnan(winter) else float(summer - winter)

    # High-usage months (Pareto candidate)
    contrib = (df["kwh"] / df["kwh"].sum()).sort_values(ascending=False)
    cum = contrib.cumsum()
    top_idx = cum[cum <= 0.8].index
    out["pareto_top_months"] = [str(df.loc[i, "month"].date()) for i in top_idx]

    return out


def simple_benchmark(df: pd.DataFrame, household_size: int | None = None, region: str | None = None) -> dict:
    # Very rough synthetic benchmark if no external data: assume 250-350 kWh per person per month baseline
    per_person_kwh = df["kwh"].mean() / max(household_size or 1, 1)
    band = (250, 350)
    status = "within" if band[0] <= per_person_kwh <= band[1] else ("below" if per_person_kwh < band[0] else "above")
    return {
        "per_person_kwh": float(per_person_kwh),
        "band_min": band[0],
        "band_max": band[1],
        "status": status,
        "region": region,
    }


def generate_smart_goals(analysis: dict) -> list[dict]:
    goals = []
    # Example SMART goals
    if analysis.get("peak_share_mean") and analysis["peak_share_mean"] > 0.4:
        goals.append({
            "specific": "Shift 15% of peak-hour consumption to off-peak using timers and scheduling",
            "measurable": "Reduce peak share from {:.0f}% to 25%".format(analysis["peak_share_mean"]*100),
            "achievable": "Use appliance timers and utility TOU schedules",
            "relevant": "Peak energy is charged higher; shifting saves cost",
            "time_bound": "Within the next 3 billing cycles",
        })
    goals.append({
        "specific": "Lower monthly kWh by 10% via thermostat optimization and standby kill-switches",
        "measurable": "Reduce avg kWh from {:.0f} to {:.0f}".format(analysis.get("kwh_mean",0), analysis.get("kwh_mean",0)*0.9),
        "achievable": "Implement 1°C thermostat change and smart power strips",
        "relevant": "Lower consumption directly reduces bills",
        "time_bound": "Next 6 months",
    })
    return goals


def recommendations(df: pd.DataFrame, analysis: dict, benchmark: dict) -> dict:
    recs = {"quick_wins": [], "smart_shifts": [], "sustainable_future": []}

    # Quick Wins
    recs["quick_wins"].append("Set HVAC 1°C more efficient and use smart power strips to eliminate standby loads")
    if analysis.get("kwh_std",0) > analysis.get("kwh_mean",0)*0.2:
        recs["quick_wins"].append("Investigate high-variance months for leaks or malfunctioning appliances")

    # Smart Shifts
    if analysis.get("peak_share_mean") and analysis["peak_share_mean"] > 0.35:
        recs["smart_shifts"].append("Schedule laundry/dishwasher and EV charging to off-peak windows")

    # Sustainable Future
    recs["sustainable_future"].append("Evaluate solar PV sizing based on average daily kWh and roof aspect")
    recs["sustainable_future"].append("Upgrade to high Energy Star-rated appliances during next replacement cycle")

    # Personalize to benchmark
    if benchmark["status"] == "above":
        recs["quick_wins"].append("Your per-person usage is above typical. Target 15% reduction through behavior and efficiency.")

    return recs


def build_markdown_report(df: pd.DataFrame, analysis: dict, benchmark: dict, recs: dict, goals: list[dict]) -> str:
    lines = []
    lines.append("### 1. Solution Summary")
    lines.append(f"Average monthly consumption: {analysis['kwh_mean']:.0f} kWh; average cost: {analysis['cost_mean']:.2f}.")
    if analysis.get("peak_share_mean"):
        lines.append(f"Peak usage share around {analysis['peak_share_mean']*100:.0f}%. Consider shifting to off-peak.")

    lines.append("\n### 2. Problem Statement")
    problems = []
    if benchmark["status"] == "above":
        problems.append("Per-person consumption above benchmark")
    if analysis.get("seasonality_summer_vs_winter_delta") and analysis["seasonality_summer_vs_winter_delta"]>0:
        problems.append("Higher summer usage indicates cooling load")
    if analysis.get("peak_share_mean") and analysis["peak_share_mean"]>0.4:
        problems.append("High peak-hour usage inflates cost")
    if not problems:
        problems.append("No critical anomalies detected; optimization still possible")
    for p in problems:
        lines.append(f"- {p}")

    lines.append("\n### 3. Techniques")
    lines.append("- Pattern analysis of monthly usage")
    lines.append("- Benchmarking against synthetic averages")
    lines.append("- Pareto analysis of high-impact months")
    lines.append("- Sustainability recommendations")

    lines.append("\n### 4. Using Frameworks")
    lines.append("- Pareto Principle focusing on top-impact months")
    lines.append("- Energy Efficiency Rating standards guidance")
    lines.append("- SMART goals for actionable savings")

    lines.append("\n### 5. Steps")
    lines.append("- Immediate fixes: thermostat +1°C, standby cut, LED lighting")
    lines.append("- Medium-term: appliance scheduling, smart plugs, basic sub-metering")
    lines.append("- Long-term: solar PV evaluation, high-efficiency HVAC and appliances")

    lines.append("\n### 6. Suggested Data Requirements")
    lines.append("- Monthly kWh and cost; TOU (peak vs off-peak)")
    lines.append("- Household size or business type; appliance inventory")
    lines.append("- Region/tariff for realistic benchmarking")

    lines.append("\n### 7. Themes")
    lines.append("- \"Quick Wins\" → Immediate cost-saving tips")
    lines.append("- \"Smart Shifts\" → Optimizing time-of-use")
    lines.append("- \"Sustainable Future\" → Long-term eco-friendly investments")

    # Goals
    lines.append("\n### SMART Goals")
    for g in goals:
        lines.append(f"- Specific: {g['specific']}")
        lines.append(f"  - Measurable: {g['measurable']}")
        lines.append(f"  - Achievable: {g['achievable']}")
        lines.append(f"  - Relevant: {g['relevant']}")
        lines.append(f"  - Time-bound: {g['time_bound']}")

    return "\n".join(lines)
