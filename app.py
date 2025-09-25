import io
from typing import Optional

import streamlit as st
import pandas as pd
import plotly.express as px

from analysis import (
    prepare_dataframe,
    pattern_analysis,
    simple_benchmark,
    generate_smart_goals,
    recommendations,
    build_markdown_report,
)
from parsers import load_csv, parse_pdf_bill

st.set_page_config(page_title="AI Energy Bill Optimizer", layout="wide")

st.title("AI Energy Bill Optimizer")

with st.expander("Instructions", expanded=False):
    st.markdown(
        """
        - Upload a CSV of monthly electricity usage or a PDF bill (experimental parser), or enter data manually.
        - Expected columns for CSV: `month`, `kwh`, `cost` (optional: `peak_kwh`, `offpeak_kwh`, `household_size`, `region`, `tariff`).
        - Use the sidebar to provide context like household size and region for benchmarking.
        - The app will produce a structured report following the required format.
        """
    )

# Sidebar inputs for context
st.sidebar.header("Context")
household_size = st.sidebar.number_input("Household size (people)", min_value=1, max_value=20, value=3)

# India states/UTs for dropdown
INDIAN_STATES = [
    "Andhra Pradesh","Arunachal Pradesh","Assam","Bihar","Chhattisgarh",
    "Goa","Gujarat","Haryana","Himachal Pradesh","Jharkhand","Karnataka",
    "Kerala","Madhya Pradesh","Maharashtra","Manipur","Meghalaya","Mizoram",
    "Nagaland","Odisha","Punjab","Rajasthan","Sikkim","Tamil Nadu","Telangana",
    "Tripura","Uttar Pradesh","Uttarakhand","West Bengal",
    "Andaman and Nicobar Islands","Chandigarh","Dadra and Nagar Haveli and Daman and Diu",
    "Delhi","Jammu and Kashmir","Ladakh","Lakshadweep","Puducherry"
]

# Default tariff label per state (editable by user)
STATE_TARIFFS = {
    "Maharashtra": "Domestic LT-1",
    "Delhi": "Domestic",
    "Karnataka": "LT-2(a) Domestic",
    "Tamil Nadu": "Tariff I-A Domestic",
    "Gujarat": "Residential LT-1",
    "Uttar Pradesh": "Domestic LMV-1",
    "West Bengal": "Domestic",
    "Telangana": "LT Domestic",
    "Kerala": "LT-1(A) Domestic",
    "Rajasthan": "Domestic",
    "Punjab": "Domestic",
    "Haryana": "Domestic",
    "Madhya Pradesh": "Domestic LV-1",
    "Bihar": "DS-I Domestic",
    "Odisha": "Domestic",
    # Fallbacks for other states
}

# Maintain selected state and auto-update tariff when state changes
if "selected_state" not in st.session_state:
    st.session_state.selected_state = "Maharashtra"

selected_state = st.sidebar.selectbox(
    "Region / State (India)",
    options=INDIAN_STATES,
    index=INDIAN_STATES.index(st.session_state.selected_state) if st.session_state.selected_state in INDIAN_STATES else 0,
)

default_tariff = STATE_TARIFFS.get(selected_state, "Domestic")

if "tariff" not in st.session_state:
    st.session_state.tariff = default_tariff
elif st.session_state.get("last_state") != selected_state:
    # Update tariff to state default when user switches state
    st.session_state.tariff = default_tariff

st.session_state.last_state = selected_state

tariff = st.sidebar.text_input("Tariff Plan (auto-filled; editable)", key="tariff")

# Region variable used downstream equals selected state
region = selected_state

# Data ingestion
st.header("1) Data Ingestion")
upload = st.file_uploader("Upload CSV or PDF bill", type=["csv", "pdf"], accept_multiple_files=False)
manual = st.checkbox("Enter a few rows manually instead")

input_df: Optional[pd.DataFrame] = None

if upload is not None:
    if upload.type == "text/csv" or upload.name.lower().endswith(".csv"):
        try:
            input_df = load_csv(upload.getvalue())
            st.success("CSV loaded")
        except Exception as e:
            st.error(f"Failed to read CSV: {e}")
    elif upload.type == "application/pdf" or upload.name.lower().endswith(".pdf"):
        st.info("Parsing PDF. This is best-effort and may not extract all fields.")
        try:
            parsed = parse_pdf_bill(upload.getvalue())
            if parsed is not None:
                input_df = parsed
                st.success("PDF parsed into a single-row dataset. You can add CSV later for a fuller analysis.")
            else:
                st.warning("Could not extract structured data from the PDF. Please provide a CSV.")
        except Exception as e:
            st.error(f"Failed to parse PDF: {e}")

if manual and input_df is None:
    st.write("Enter a few rows of data (at least month, kwh, cost):")
    editor = st.data_editor(
        pd.DataFrame(
            {
                "month": ["2024-01", "2024-02", "2024-03"],
                "kwh": [320, 300, 340],
                "cost": [70, 66, 74],
                "peak_kwh": [120, 110, 130],
                "offpeak_kwh": [200, 190, 210],
            }
        ),
        num_rows="dynamic",
    )
    if st.button("Use manual table"):
        input_df = editor

# Load sample if none provided
if input_df is None:
    st.info("No data provided yet. You can also use the sample dataset below.")
    with st.expander("Show sample and load it", expanded=False):
        sample = pd.read_csv("sample_data.csv")
        st.dataframe(sample, use_container_width=True)
        if st.button("Load sample data"):
            input_df = sample

if input_df is not None:
    st.subheader("Raw Input Preview")
    st.dataframe(input_df.head(50), use_container_width=True)

    # Attach sidebar context when missing
    if "household_size" not in input_df.columns:
        input_df["household_size"] = household_size
    if "region" not in input_df.columns:
        input_df["region"] = region
    if "tariff" not in input_df.columns and tariff:
        input_df["tariff"] = tariff

    try:
        df = prepare_dataframe(input_df.copy())
    except Exception as e:
        st.error(f"Data preparation failed: {e}")
        st.stop()

    # Basic charts
    chart_col1, chart_col2 = st.columns(2)
    with chart_col1:
        fig1 = px.line(df, x="month", y="kwh", markers=True, title="Monthly kWh")
        st.plotly_chart(fig1, use_container_width=True)
    with chart_col2:
        fig2 = px.line(df, x="month", y="cost", markers=True, title="Monthly Cost")
        st.plotly_chart(fig2, use_container_width=True)

    # Analysis
    ana = pattern_analysis(df)
    bench = simple_benchmark(df, household_size=int(df.get("household_size", pd.Series([household_size])).iloc[0]), region=region)
    goals = generate_smart_goals(ana)
    recs = recommendations(df, ana, bench)

    # Render structured report
    st.header("2) Structured Report")

    st.markdown("### 1. Solution Summary")
    st.write(f"Average monthly consumption: {ana['kwh_mean']:.0f} kWh; average cost: {ana['cost_mean']:.2f}.")
    if ana.get("peak_share_mean"):
        st.write(f"Peak usage share around {ana['peak_share_mean']*100:.0f}%.")

    st.markdown("### 2. Problem Statement")
    problems = []
    if bench["status"] == "above":
        problems.append("Per-person consumption above benchmark")
    if ana.get("seasonality_summer_vs_winter_delta") and ana["seasonality_summer_vs_winter_delta"]>0:
        problems.append("Higher summer usage indicates cooling load")
    if ana.get("peak_share_mean") and ana["peak_share_mean"]>0.4:
        problems.append("High peak-hour usage inflates cost")
    if not problems:
        problems.append("No critical anomalies detected; optimization still possible")
    for p in problems:
        st.write(f"- {p}")

    st.markdown("### 3. Techniques")
    st.write("- OCR / Text Extraction (for PDF bills, best-effort)")
    st.write("- Pattern analysis of monthly usage")
    st.write("- Benchmarking against average households")
    st.write("- Sustainability recommendations")

    st.markdown("### 4. Using Frameworks")
    st.write("- Pareto Principle (focus on top-impact months)")
    st.write("- Energy Efficiency Rating standards guidance")
    st.write("- SMART goals for actionable savings")

    st.markdown("### 5. Steps")
    st.write("- Immediate fixes: thermostat +1°C, standby cut, LED lighting")
    st.write("- Medium-term: appliance scheduling, smart plugs, basic sub-metering")
    st.write("- Long-term: solar PV evaluation, high-efficiency HVAC and appliances")

    st.markdown("### 6. Suggested Data Requirements")
    st.write("- Monthly energy consumption (kWh) and cost; TOU (peak vs off-peak)")
    st.write("- Household size or business type; appliance inventory")
    st.write("- Region or tariff plan (for benchmarking)")

    st.markdown("### 7. Themes")
    st.write('- "Quick Wins" → Immediate cost-saving tips')
    st.write('- "Smart Shifts" → Optimizing time-of-use')
    st.write('- "Sustainable Future" → Long-term eco-friendly investments')

    st.markdown("### SMART Goals")
    for g in goals:
        st.write(f"- Specific: {g['specific']}")
        st.write(f"  - Measurable: {g['measurable']}")
        st.write(f"  - Achievable: {g['achievable']}")
        st.write(f"  - Relevant: {g['relevant']}")
        st.write(f"  - Time-bound: {g['time_bound']}")

    # Download report as Excel
    output = io.BytesIO()
    # Prepare recommendations table
    rec_rows = []
    for theme, items in recs.items():
        for item in items:
            rec_rows.append({"theme": theme, "recommendation": item})
    rec_df = pd.DataFrame(rec_rows) if rec_rows else pd.DataFrame(columns=["theme", "recommendation"]) 

    goals_df = pd.DataFrame(goals) if goals else pd.DataFrame(columns=["specific","measurable","achievable","relevant","time_bound"]) 

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Data")
        pd.DataFrame([ana]).to_excel(writer, index=False, sheet_name="Analysis")
        pd.DataFrame([bench]).to_excel(writer, index=False, sheet_name="Benchmark")
        rec_df.to_excel(writer, index=False, sheet_name="Recommendations")
        goals_df.to_excel(writer, index=False, sheet_name="SMART_Goals")

    st.download_button(
        "Download Excel Report",
        data=output.getvalue(),
        file_name="energy_report.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
else:
    st.stop()
