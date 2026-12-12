# IND-03 Wastewater Temperature Research Website

A Flask-based research website for exploring wastewater treatment-plant temperature records from ASF2, ASF3, and SBR1. The project includes account registration and sign-in, a research dashboard, filtered research-data browsing, CSV export, and a separate Python analysis pipeline that generates statistics, tables, charts, and animations.

## Main features

- User registration and sign-in with hashed passwords.
- Login-protected dashboard and research-data page.
- Facility, date-range, and text filtering of the cleaned research data.
- CSV export of the currently filtered research data.
- Temperature summaries and temperature-change-rate summaries.
- Static charts and animated visualizations generated directly into the Flask-served `static/` folders.

## Project structure

```text
EDS_TUPM-26-3485_Nolla/
├── analysis/
│   └── data_analysis.py
├── data/
│   ├── 20675726 Wastewater temp data ASF2.xlsx
│   ├── 20675727 Wastewater temp data ASF3.xlsx
│   ├── 20675731 Wastewater temp data SBR1.xlsx
│   └── Wastewater_package_plants.xlsx
├── outputs/
│   ├── animations/
│   ├── static/
│   └── tables/
├── static/
│   ├── animations/
│   ├── graphs/
│   └── style.css
├── templates/
├── app.py
├── check_data.py
├── forms.py
├── models.py
├── requirements.txt
└── README.md
```

## Run locally (Windows PowerShell)

1. Open this project folder in VS Code.
2. Create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Start the website:

   ```powershell
   python app.py
   ```

5. Open the local address printed by Flask (usually `http://127.0.0.1:5000`).

The website reads its prepared research tables from `outputs/tables/`. The analysis script writes website images to `static/graphs/` and `static/animations/`. If the tables or images need to be regenerated, run:

```powershell
python analysis/data_analysis.py
```

Run the analysis script from the project root so its relative data/output folders resolve as expected.

## Research interpretation note

The calculated temperature-change rates describe differences between consecutive treatment-unit sensor readings, restricted to intervals of up to 30 minutes. They should not be presented as verified effluent outlet cooling rates unless outlet-specific measurements and sampling conditions independently support that interpretation.

## GitHub preparation

Before pushing the project:

- Keep `.venv/`, `.env`, local SQLite databases, and Python cache files out of Git; the included `.gitignore` handles these.
- Do not commit passwords, secret keys, or other credentials.
- Review the Excel source files and confirm you have permission to publish them in a public repository. If the raw datasets are not approved for public release, keep them out of the repository and document how authorized users can obtain them.
- Set a strong `SECRET_KEY` environment variable for any deployed instance. The fallback key in `app.py` is only for local development and must not be used in production.

## Notes

The app creates its SQLite database in Flask's instance directory when run locally. The database is intentionally excluded from this repository package; each local installation will create its own database and users.
