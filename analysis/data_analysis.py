import os
import pandas as pd
import numpy as np
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.animation import FuncAnimation, PillowWriter


# ==========================================
# PROJECT CONFIGURATION
# ==========================================

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DATA_FILES = {
    "ASF2": "20675726 Wastewater temp data ASF2.xlsx",
    "ASF3": "20675727 Wastewater temp data ASF3.xlsx",
    "SBR1": "20675731 Wastewater temp data SBR1.xlsx"
}

DATA_DIR = os.path.join(BASE_DIR, "data")
STATIC_DIR = os.path.join(BASE_DIR, "static", "graphs")
ANIMATION_DIR = os.path.join(BASE_DIR, "static", "animations")
TABLE_DIR = os.path.join(BASE_DIR, "outputs", "tables")

for folder in [STATIC_DIR, ANIMATION_DIR, TABLE_DIR]:
    os.makedirs(folder, exist_ok=True)


# ==========================================
# 1. LOAD DATASET
# ==========================================

def load_dataset():
    datasets = []

    for facility, filename in DATA_FILES.items():

        file_path = os.path.join(DATA_DIR, filename)

        if not os.path.exists(file_path):
            raise FileNotFoundError(
                f"Dataset not found: {file_path}"
            )

        data = pd.read_excel(
            file_path,
            sheet_name="DATA",
            header=1
        )

        data = data.iloc[:, :3].copy()

        data.columns = [
            "Record",
            "Date_Time",
            "Temperature_C"
        ]

        data["Facility"] = facility

        datasets.append(data)

    combined = pd.concat(
        datasets,
        ignore_index=True
    )

    print("All datasets loaded successfully!")

    return combined


# ==========================================
# 2. CLEAN DATASET
# ==========================================

def clean_dataset(data):

    original_count = len(data)

    data = data.copy()

    data["Date_Time"] = pd.to_datetime(
        data["Date_Time"],
        errors="coerce"
    )

    data["Temperature_C"] = pd.to_numeric(
        data["Temperature_C"],
        errors="coerce"
    )

    data = data.dropna(
        subset=[
            "Date_Time",
            "Temperature_C",
            "Facility"
        ]
    )

    data = data.sort_values(
        ["Facility", "Date_Time"]
    )

    # Combine duplicate timestamps using their mean
    data = (
        data.groupby(
            ["Facility", "Date_Time"],
            as_index=False
        )
        .agg(
            Temperature_C=("Temperature_C", "mean"),
            Record=("Record", "first")
        )
    )

    data = data.sort_values(
        ["Facility", "Date_Time"]
    ).reset_index(drop=True)

    print("\nDATA CLEANING")
    print("Original records:", original_count)
    print("Cleaned records:", len(data))
    print("Removed records:", original_count - len(data))

    return data


# ==========================================
# 3. CALCULATE TEMPERATURE CHANGE RATE
# ==========================================

def calculate_temperature_rates(data):

    results = []

    for facility, group in data.groupby("Facility"):

        group = group.sort_values("Date_Time").copy()

        group["Previous_Temperature_C"] = (
            group["Temperature_C"].shift(1)
        )

        group["Previous_Date_Time"] = (
            group["Date_Time"].shift(1)
        )

        group["Elapsed_Minutes"] = (
            group["Date_Time"] -
            group["Previous_Date_Time"]
        ).dt.total_seconds() / 60

        group["Temperature_Change_C"] = (
            group["Temperature_C"] -
            group["Previous_Temperature_C"]
        )

        # Keep only intervals up to 30 minutes
        group = group[
            (group["Elapsed_Minutes"] > 0) &
            (group["Elapsed_Minutes"] <= 30)
        ].copy()

        group["Change_Rate_C_per_Hour"] = (
            group["Temperature_Change_C"] /
            (group["Elapsed_Minutes"] / 60)
        )

        if not group.empty:
            results.append(group)

    if not results:
        return pd.DataFrame(columns=[
            "Record",
            "Date_Time",
            "Temperature_C",
            "Facility",
            "Previous_Temperature_C",
            "Previous_Date_Time",
            "Elapsed_Minutes",
            "Temperature_Change_C",
            "Change_Rate_C_per_Hour"
        ])

    return pd.concat(results, ignore_index=True)


# ==========================================
# 4. CALCULATE STATISTICS
# ==========================================

def calculate_statistics(data, rates):

    # Descriptive statistics for the original temperature readings
    summary = (
        data.groupby("Facility")["Temperature_C"]
        .agg(
            Count="count",
            Mean="mean",
            Median="median",
            Standard_Deviation="std",
            Variance="var",
            Minimum="min",
            Maximum="max"
        )
        .reset_index()
    )

    # Rate statistics must be calculated from the separate rates dataset
    rate_summary = (
        rates.groupby("Facility")["Change_Rate_C_per_Hour"]
        .agg(
            Average_Rate="mean",
            Median_Rate="median",
            Rate_Standard_Deviation="std"
        )
        .reset_index()
    )

    return summary, rate_summary


# ==========================================
# 5. PREPARE TIME SERIES
# ==========================================

def prepare_time_series(data):

    daily = (
        data.set_index("Date_Time")
        .groupby("Facility")["Temperature_C"]
        .resample("D")
        .mean()
        .reset_index()
    )

    monthly = (
        data.set_index("Date_Time")
        .groupby("Facility")["Temperature_C"]
        .resample("MS")
        .mean()
        .reset_index()
    )

    return daily, monthly


# ==========================================
# 6. CREATE STATIC GRAPHS
# ==========================================

def create_static_graphs(data, daily, monthly):

    # GRAPH 1: Daily Temperature Trend

    plt.figure(figsize=(12, 6))

    for facility in DATA_FILES:

        subset = daily[
            daily["Facility"] == facility
        ]

        plt.plot(
            subset["Date_Time"],
            subset["Temperature_C"],
            label=facility,
            linewidth=1
        )

    plt.title("Daily Temperature Trends")
    plt.xlabel("Date")
    plt.ylabel("Temperature (°C)")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()

    plt.savefig(
        os.path.join(STATIC_DIR, "daily_temperature_trend.png"),
        dpi=150
    )

    plt.close()


    # GRAPH 2: Temperature Distribution

    plt.figure(figsize=(9, 6))

    groups = [
        data.loc[
            data["Facility"] == facility,
            "Temperature_C"
        ]
        for facility in DATA_FILES
    ]

    plt.boxplot(
        groups,
        tick_labels=list(DATA_FILES.keys())
    )

    plt.title("Temperature Distribution by Facility")
    plt.xlabel("Facility")
    plt.ylabel("Temperature (°C)")
    plt.grid(axis="y", alpha=0.3)
    plt.tight_layout()

    plt.savefig(
        os.path.join(STATIC_DIR, "temperature_distribution.png"),
        dpi=150
    )

    plt.close()


    # GRAPH 3: Monthly Average Temperature

    plt.figure(figsize=(12, 6))

    for facility in DATA_FILES:

        subset = monthly[
            monthly["Facility"] == facility
        ]

        plt.plot(
            subset["Date_Time"],
            subset["Temperature_C"],
            marker="o",
            label=facility
        )

    plt.title("Monthly Average Temperature")
    plt.xlabel("Month")
    plt.ylabel("Average Temperature (°C)")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()

    plt.savefig(
        os.path.join(STATIC_DIR, "monthly_temperature_average.png"),
        dpi=150
    )

    plt.close()

    print("\nThree static graphs created!")


# ==========================================
# 7. CREATE ANIMATIONS
# ==========================================

def create_animations(daily):

    facilities = list(DATA_FILES.keys())

    all_dates = daily["Date_Time"].dropna()

    frame_dates = pd.date_range(
        start=all_dates.min(),
        end=all_dates.max(),
        freq="MS"
    )

    if len(frame_dates) == 0:
        raise ValueError("No valid dates available for animations.")

    # ANIMATION 1: Temperature Progression

    fig, ax = plt.subplots(figsize=(10, 5))

    def update_temperature(frame):

        ax.clear()

        end_date = frame_dates[frame]

        for facility in facilities:

            subset = daily[
                (daily["Facility"] == facility) &
                (daily["Date_Time"] <= end_date)
            ]

            ax.plot(
                subset["Date_Time"],
                subset["Temperature_C"],
                label=facility
            )

        ax.set_title(
            f"Temperature Progression - {end_date:%B %Y}"
        )

        ax.set_xlabel("Date")
        ax.set_ylabel("Temperature (°C)")
        ax.legend()
        ax.grid(alpha=0.3)

        return []

    animation1 = FuncAnimation(
        fig,
        update_temperature,
        frames=len(frame_dates),
        interval=500,
        blit=False
    )

    animation1.save(
        os.path.join(
            ANIMATION_DIR,
            "temperature_progression.gif"
        ),
        writer=PillowWriter(fps=2)
    )

    plt.close(fig)


    # ANIMATION 2: Rolling Seven-Day Average

    fig, ax = plt.subplots(figsize=(10, 5))

    rolling_data = daily.copy()

    rolling_data["Rolling_7_Day"] = np.nan

    for facility in facilities:

        mask = rolling_data["Facility"] == facility

        subset = (
            rolling_data.loc[mask]
            .sort_values("Date_Time")
            .set_index("Date_Time")
        )

        rolling_data.loc[mask, "Rolling_7_Day"] = (
            subset["Temperature_C"]
            .rolling("7D", min_periods=1)
            .mean()
            .values
        )

    def update_rolling(frame):

        ax.clear()

        end_date = frame_dates[frame]

        for facility in facilities:

            subset = rolling_data[
                (rolling_data["Facility"] == facility) &
                (rolling_data["Date_Time"] <= end_date)
            ]

            ax.plot(
                subset["Date_Time"],
                subset["Rolling_7_Day"],
                label=facility
            )

        ax.set_title(
            f"Seven-Day Rolling Average - {end_date:%B %Y}"
        )

        ax.set_xlabel("Date")
        ax.set_ylabel("Temperature (°C)")
        ax.legend()
        ax.grid(alpha=0.3)

        return []

    animation2 = FuncAnimation(
        fig,
        update_rolling,
        frames=len(frame_dates),
        interval=500,
        blit=False
    )

    animation2.save(
        os.path.join(
            ANIMATION_DIR,
            "rolling_temperature_average.gif"
        ),
        writer=PillowWriter(fps=2)
    )

    plt.close(fig)

    print("Two animations created!")


# ==========================================
# 8. EXPORT TABLES
# ==========================================

def export_results(data, rates, summary, rate_summary, daily, monthly):

    data.to_csv(
        os.path.join(TABLE_DIR, "cleaned_temperature_data.csv"),
        index=False
    )

    rates.to_csv(
        os.path.join(TABLE_DIR, "temperature_change_rates.csv"),
        index=False
    )

    summary.to_csv(
        os.path.join(TABLE_DIR, "temperature_statistics.csv"),
        index=False
    )

    rate_summary.to_csv(
        os.path.join(TABLE_DIR, "rate_statistics.csv"),
        index=False
    )

    daily.to_csv(
        os.path.join(TABLE_DIR, "daily_temperature.csv"),
        index=False
    )

    monthly.to_csv(
        os.path.join(TABLE_DIR, "monthly_temperature.csv"),
        index=False
    )

    print("Analysis tables exported!")


# ==========================================
# 9. RUN COMPLETE ANALYSIS
# ==========================================

def run_analysis():

    print("\nSTARTING RESEARCH ANALYSIS")

    raw_data = load_dataset()

    cleaned_data = clean_dataset(raw_data)

    rates = calculate_temperature_rates(
        cleaned_data
    )

    summary, rate_summary = calculate_statistics(
        cleaned_data,
        rates
    )

    daily, monthly = prepare_time_series(
        cleaned_data
    )

    create_static_graphs(
        cleaned_data,
        daily,
        monthly
    )

    create_animations(daily)

    export_results(
        cleaned_data,
        rates,
        summary,
        rate_summary,
        daily,
        monthly
    )

    print("\nTEMPERATURE STATISTICS")
    print(summary.to_string(index=False))

    print("\nTEMPERATURE CHANGE RATE STATISTICS")
    print(rate_summary.to_string(index=False))

    print("\nRESEARCH ANALYSIS COMPLETED!")


if __name__ == "__main__":
    run_analysis()
