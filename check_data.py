import pandas as pd

files = {
    "ASF2": "data/20675726 Wastewater temp data ASF2.xlsx",
    "ASF3": "data/20675727 Wastewater temp data ASF3.xlsx",
    "SBR1": "data/20675731 Wastewater temp data SBR1.xlsx"
}

for facility, file in files.items():

    if facility == "ASF3":
        data = pd.read_excel(file, sheet_name="DATA", header=1)
    else:
        data = pd.read_excel(file, sheet_name="DATA", header=1)

    data = data.iloc[:, :3].copy()
    data.columns = ["Record", "Date_Time", "Temperature_C"]

    data["Date_Time"] = pd.to_datetime(
        data["Date_Time"], errors="coerce"
    )

    data["Temperature_C"] = pd.to_numeric(
        data["Temperature_C"], errors="coerce"
    )

    data = data.dropna(
        subset=["Date_Time", "Temperature_C"]
    ).sort_values("Date_Time")

    intervals = data["Date_Time"].diff().dt.total_seconds() / 60

    print("\n", "=" * 45)
    print("FACILITY:", facility)
    print("READINGS:", len(data))
    print("MEDIAN INTERVAL (minutes):", intervals.median())
    print("15-minute intervals:", (intervals == 15).sum())
    print("Intervals over 30 minutes:", (intervals > 30).sum())
    print("Duplicate timestamps:", data["Date_Time"].duplicated().sum())
    print("LARGEST GAP (minutes):", intervals.max())