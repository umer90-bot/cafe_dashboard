# Cafe Sales Dashboard

Streamlit dashboard for `data/dirty_cafe_sales.csv` (10,000 transactions).
The file has many `ERROR`, `UNKNOWN` and blank cells; `cleaning.py` fixes what can be
recovered and labels the rest as Unknown.

## Folder

```
cafe_dashboard/
  app.py             dashboard
  cleaning.py        data cleaning rules
  data/
    dirty_cafe_sales.csv
  requirements.txt
  run.bat            Windows: double click to run
  run.sh             Mac / Linux
  .vscode/launch.json  press F5 in VS Code
```

## VS Code mein chalane ke steps

1. VS Code kholein: **File → Open Folder** → `cafe_dashboard` folder select karein.
2. Terminal kholein: **Terminal → New Terminal**.
3. Virtual environment banayein aur activate karein:

   Windows:
   ```
   python -m venv .venv
   .venv\Scripts\activate
   ```
   Mac / Linux:
   ```
   python3 -m venv .venv
   source .venv/bin/activate
   ```
4. Packages install karein:
   ```
   pip install -r requirements.txt
   ```
5. Dashboard chalayein:
   ```
   streamlit run app.py
   ```
6. Browser mein `http://localhost:8501` khul jayega.

**Shortcut:** Windows par `run.bat` par double click karein, ye sab khud kar deta hai.

## Apna naya data lagana

- Same columns wali CSV sidebar ke "Use a different CSV" se upload karein, ya
- `data/dirty_cafe_sales.csv` ko apni file se replace kar dein (naam wahi rakhein).

Required columns:
`Transaction ID, Item, Quantity, Price Per Unit, Total Spent, Payment Method, Location, Transaction Date`

## Currency badalna

`app.py` ke upar `CURRENCY = "$"` ko `"Rs "` kar dein.
