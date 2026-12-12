import os
import io
from pathlib import Path

import pandas as pd

from flask import (
    Flask,
    render_template,
    redirect,
    url_for,
    flash,
    request,
    Response
)

from flask_login import (
    LoginManager,
    login_user,
    logout_user,
    login_required,
    current_user
)

from flask_wtf.csrf import CSRFProtect

from models import db, User
from forms import SignUpForm, SignInForm


# ==================================================
# FLASK APPLICATION CONFIGURATION
# ==================================================

app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parent
TABLES_DIR = BASE_DIR / "outputs" / "tables"

RESEARCH_CSV_PATH = (
    TABLES_DIR / "cleaned_temperature_data.csv"
)

app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY",
    "temporary-development-key-change-before-submission"
)

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///research.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Session security settings
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["REMEMBER_COOKIE_HTTPONLY"] = True


# ==================================================
# SECURITY AND DATABASE INITIALIZATION
# ==================================================

csrf = CSRFProtect(app)

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "signin"


@login_manager.user_loader
def load_user(user_id):
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


# ==================================================
# PREVENT PRIVATE PAGE CACHING
# ==================================================

@app.after_request
def prevent_private_page_caching(response):

    response.headers["Cache-Control"] = (
        "no-store, no-cache, must-revalidate, private, max-age=0"
    )

    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"

    return response


# ==================================================
# CSV READING FUNCTIONS
# ==================================================

def read_csv_file(filename):
    """
    Read a CSV file from outputs/tables.
    Return an empty DataFrame if the file is missing
    or cannot be read.
    """

    file_path = TABLES_DIR / filename

    if not file_path.exists():
        app.logger.warning("CSV file not found: %s", file_path)
        return pd.DataFrame()

    try:
        return pd.read_csv(file_path)

    except Exception as error:
        app.logger.error(
            "Error reading %s: %s",
            filename,
            error
        )
        return pd.DataFrame()


def get_number(value):
    """
    Safely convert a value into a number.
    Return None if conversion is not possible.
    """

    converted = pd.to_numeric(
        pd.Series([value]),
        errors="coerce"
    ).iloc[0]

    if pd.isna(converted):
        return None

    return float(converted)


def find_column(dataframe, possible_names):
    """
    Find a dataset column using common possible names.
    Matching is case-insensitive.
    """

    if dataframe.empty:
        return None

    column_lookup = {
        str(column).strip().lower(): column
        for column in dataframe.columns
    }

    # Exact matches first
    for name in possible_names:
        if name.lower() in column_lookup:
            return column_lookup[name.lower()]

    # Partial matches as fallback
    for column in dataframe.columns:
        column_name = str(column).strip().lower()

        for name in possible_names:
            if name.lower() in column_name:
                return column

    return None


def load_research_dataset():
    """
    Load the cleaned research dataset.
    """

    if not RESEARCH_CSV_PATH.exists():
        app.logger.warning(
            "Research dataset not found: %s",
            RESEARCH_CSV_PATH
        )
        return pd.DataFrame()

    try:
        return pd.read_csv(RESEARCH_CSV_PATH)

    except Exception as error:
        app.logger.error(
            "Unable to load research dataset: %s",
            error
        )
        return pd.DataFrame()


# ==================================================
# DASHBOARD DATA
# ==================================================

def load_dashboard_data():
    """
    Load research data and prepare values
    for the Flask dashboard.
    """

    cleaned_data = read_csv_file(
        "cleaned_temperature_data.csv"
    )

    temperature_stats = read_csv_file(
        "temperature_statistics.csv"
    )

    rate_stats = read_csv_file(
        "rate_statistics.csv"
    )

    daily_data = read_csv_file(
        "daily_temperature.csv"
    )

    monthly_data = read_csv_file(
        "monthly_temperature.csv"
    )

    # TOTAL CLEANED RECORDS

    if not cleaned_data.empty:
        total_records = len(cleaned_data)

    elif (
        not temperature_stats.empty
        and "Count" in temperature_stats.columns
    ):
        total_records = int(
            pd.to_numeric(
                temperature_stats["Count"],
                errors="coerce"
            ).fillna(0).sum()
        )

    else:
        total_records = 0

    # FACILITY STATISTICS

    facility_stats = []

    if (
        not temperature_stats.empty
        and "Facility" in temperature_stats.columns
    ):

        for _, row in temperature_stats.iterrows():

            count_value = get_number(
                row.get("Count", 0)
            )

            facility_stats.append({
                "facility": str(row["Facility"]),
                "count": int(count_value or 0),
                "mean": get_number(row.get("Mean")),
                "median": get_number(row.get("Median")),
                "minimum": get_number(row.get("Minimum")),
                "maximum": get_number(row.get("Maximum"))
            })

    facility_count = len(facility_stats)

    # TEMPERATURE CHANGE RATE STATISTICS

    rate_statistics = []

    if (
        not rate_stats.empty
        and "Facility" in rate_stats.columns
    ):

        for _, row in rate_stats.iterrows():

            rate_statistics.append({
                "facility": str(row["Facility"]),
                "average_rate": get_number(
                    row.get("Average_Rate")
                ),
                "median_rate": get_number(
                    row.get("Median_Rate")
                ),
                "rate_std": get_number(
                    row.get("Rate_Standard_Deviation")
                )
            })

    # DATA AVAILABILITY

    return {
        "total_records": total_records,
        "facility_count": facility_count,
        "visualization_count": 5,
        "facility_stats": facility_stats,
        "rate_statistics": rate_statistics,
        "daily_data_available": not daily_data.empty,
        "monthly_data_available": not monthly_data.empty
    }


# ==================================================
# RESEARCH DATA FILTERING
# ==================================================

def get_filtered_research_data():
    """
    Load and filter the cleaned dataset using:
    - Search text
    - Facility
    - Start date
    - End date
    """

    dataframe = load_research_dataset()

    if dataframe.empty:
        return dataframe, []

    # Detect facility and date columns

    facility_column = find_column(
        dataframe,
        [
            "facility",
            "plant",
            "treatment_unit",
            "treatment unit"
        ]
    )

    date_column = find_column(
        dataframe,
        [
            "timestamp",
            "datetime",
            "date_time",
            "date",
            "time"
        ]
    )

    # Read filter values

    search_query = request.args.get(
        "search", ""
    ).strip()

    selected_facility = request.args.get(
        "facility", ""
    ).strip()

    start_date = request.args.get(
        "start_date", ""
    ).strip()

    end_date = request.args.get(
        "end_date", ""
    ).strip()

    # FACILITY OPTIONS

    if facility_column:
        facilities = sorted(
            dataframe[facility_column]
            .dropna()
            .astype(str)
            .unique()
            .tolist()
        )
    else:
        facilities = []

    # FACILITY FILTER

    if facility_column and selected_facility:
        dataframe = dataframe[
            dataframe[facility_column]
            .astype(str)
            == selected_facility
        ]

    # DATE FILTER

    if date_column and (start_date or end_date):

        parsed_dates = pd.to_datetime(
            dataframe[date_column],
            errors="coerce"
        )

        valid_dates = parsed_dates.notna()

        if start_date:
            start = pd.to_datetime(
                start_date,
                errors="coerce"
            )

            if not pd.isna(start):
                valid_dates &= parsed_dates >= start

        if end_date:
            end = pd.to_datetime(
                end_date,
                errors="coerce"
            )

            if not pd.isna(end):
                end = end + pd.Timedelta(days=1)
                valid_dates &= parsed_dates < end

        dataframe = dataframe.loc[valid_dates]

    # SEARCH FILTER

    if search_query:

        search_mask = dataframe.astype(str).apply(
            lambda column: column.str.contains(
                search_query,
                case=False,
                na=False,
                regex=False
            )
        ).any(axis=1)

        dataframe = dataframe.loc[search_mask]

    return dataframe, facilities


# ==================================================
# HOME PAGE
# ==================================================

@app.route("/")
def home():
    return render_template("index.html")


# ==================================================
# SIGN UP
# ==================================================

@app.route("/signup", methods=["GET", "POST"])
def signup():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    form = SignUpForm()

    if form.validate_on_submit():

        email = form.email.data.lower().strip()

        existing_user = User.query.filter_by(
            email=email
        ).first()

        if existing_user:
            flash(
                "Email already registered.",
                "danger"
            )

            return render_template(
                "signup.html",
                form=form
            )

        new_user = User(
            username=form.username.data.strip(),
            email=email
        )

        new_user.set_password(form.password.data)

        db.session.add(new_user)
        db.session.commit()

        flash(
            "Account created successfully! Please sign in.",
            "success"
        )

        return redirect(url_for("signin"))

    return render_template(
        "signup.html",
        form=form
    )


# ==================================================
# SIGN IN
# ==================================================

@app.route("/signin", methods=["GET", "POST"])
def signin():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    form = SignInForm()

    if form.validate_on_submit():

        email = form.email.data.lower().strip()

        user = User.query.filter_by(
            email=email
        ).first()

        if user and user.check_password(form.password.data):

            login_user(user)

            flash(
                "Welcome back!",
                "success"
            )

            return redirect(url_for("dashboard"))

        flash(
            "Invalid email or password.",
            "danger"
        )

    return render_template(
        "signin.html",
        form=form
    )


# ==================================================
# RESEARCH DASHBOARD
# ==================================================

@app.route("/dashboard")
@login_required
def dashboard():

    research_data = load_dashboard_data()

    return render_template(
        "dashboard.html",
        user=current_user,
        **research_data
    )


# ==================================================
# RESEARCH DATA MANAGEMENT PAGE
# ==================================================

@app.route("/research-data")
@login_required
def research_data():

    dataframe, facilities = get_filtered_research_data()

    total_records = len(dataframe)

    # PAGINATION

    per_page = 25

    page = request.args.get(
        "page",
        1,
        type=int
    )

    total_pages = max(
        1,
        (total_records + per_page - 1) // per_page
    )

    page = max(
        1,
        min(page, total_pages)
    )

    start_index = (page - 1) * per_page
    end_index = start_index + per_page

    page_data = dataframe.iloc[
        start_index:end_index
    ].copy()

    # Replace missing values for display

    page_data = page_data.astype(object).where(
        pd.notna(page_data),
        ""
    )

    columns = page_data.columns.tolist()
    rows = page_data.values.tolist()

    return render_template(
        "research_data.html",
        user=current_user,
        columns=columns,
        rows=rows,
        facilities=facilities,

        selected_facility=request.args.get(
            "facility", ""
        ),

        search_query=request.args.get(
            "search", ""
        ),

        start_date=request.args.get(
            "start_date", ""
        ),

        end_date=request.args.get(
            "end_date", ""
        ),

        total_records=total_records,
        page=page,
        total_pages=total_pages,
        per_page=per_page,

        has_previous=page > 1,
        has_next=page < total_pages
    )


# ==================================================
# DOWNLOAD FILTERED RESEARCH DATA
# ==================================================

@app.route("/download-research-data")
@login_required
def download_research_data():

    dataframe, _ = get_filtered_research_data()

    output = io.StringIO()

    dataframe.to_csv(
        output,
        index=False
    )

    csv_content = output.getvalue()

    return Response(
        csv_content,
        mimetype="text/csv; charset=utf-8",
        headers={
            "Content-Disposition":
                "attachment; filename=filtered_research_data.csv"
        }
    )


# ==================================================
# LOGOUT
# ==================================================

@app.route("/logout", methods=["POST"])
@login_required
def logout():

    logout_user()

    flash(
        "You have signed out successfully.",
        "success"
    )

    return redirect(url_for("signin"))


# ==================================================
# DATABASE INITIALIZATION
# ==================================================

with app.app_context():
    db.create_all()


# ==================================================
# RUN APPLICATION
# ==================================================

if __name__ == "__main__":
    app.run(debug=True)