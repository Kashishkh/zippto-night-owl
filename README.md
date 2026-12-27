# Zippto Night Owl
Needs Python 3.12 or newer. Run from this folder:

    pip install -r requirements.txt
    python analysis.py       # clean, check, answer the 12 questions, run the experiment
    streamlit run app.py     # dashboard at http://localhost:8501

| File | Role |
|---|---|
| `sql/01_clean.sql` | cleaning rules and margin build-up (start reading here) |
| `sql/02_questions.sql` | the 12 queries |
| `etl.py` | runs the cleaning (called by `analysis.py`) |
| `analysis.py` | checks, economics, experiment, forecast |
| `app.py` | dashboard |
| `bonus.py` | ask-the-data box, day ordering, forecast, weeknight and store views (shown inside the dashboard) |

Outputs: `results.txt`, `ANSWERS.md`, `data/orders_clean.parquet`, `data/forecast.csv`.
Write-ups: `REPORT.md`, `MEMO.md`.
