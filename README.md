# AI Energy Bill Optimizer

A local Streamlit app that analyzes electricity usage and produces an optimization report following the structure described in `Problem.txt`.

## Features
- Upload CSV (required columns: `month`, `kwh`, `cost`; optional: `peak_kwh`, `offpeak_kwh`, `household_size`, `region`, `tariff`).
- Experimental PDF bill parsing via `pdfplumber` (best-effort; may return partial data).
- Pattern analysis, basic benchmarking, Pareto-style focus months, SMART goals, and actionable recommendations.
- Interactive charts and Markdown report download.

## Quickstart (Windows PowerShell)
1) Create and activate a virtual environment
```
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2) Install dependencies
```
pip install -r requirements.txt
```

3) Run the app
```
streamlit run app.py
```

Then open the local URL shown in the console (usually http://localhost:8501) if it does not open automatically.

## Data
- A `sample_data.csv` is provided to try the app without your own files.
- For your CSV, ensure at minimum: `month` (YYYY-MM or date), `kwh` (float), `cost` (float).

## Project Structure
- `app.py` — Streamlit UI and report rendering.
- `analysis.py` — Data preparation and analytics functions.
- `parsers.py` — CSV loader and experimental PDF parser.
- `sample_data.csv` — Example dataset.
- `requirements.txt` — Python dependencies.
- `Problem.txt` / `Prompt.txt` — Problem definition and instructions.

## Notes
- PDF parsing is heuristic and optional; for best results provide a clean CSV.
- Benchmarks are synthetic placeholders; adjust with local stats if available.
