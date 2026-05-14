"""
Generate a bundled Shiller CAPE dataset for offline/China use.
Based on known historical CAPE milestones from Robert Shiller's research.
This is an approximation — live data from econ.yale.edu is preferred.
"""
import numpy as np
import pandas as pd

# Known CAPE milestones (year, month, cape_value)
MILESTONES = [
    (1881, 1, 18.5),
    (1890, 1, 15.0),
    (1900, 1, 22.0),
    (1910, 1, 15.0),
    (1918, 1, 5.5),
    (1921, 1, 5.0),   # Post-WWI low
    (1929, 9, 33.0),  # Pre-crash peak
    (1932, 6, 5.5),   # Great Depression bottom
    (1937, 1, 22.0),  # Pre-war peak
    (1942, 1, 9.0),   # WWII low
    (1949, 1, 10.0),
    (1955, 1, 16.0),
    (1960, 1, 18.0),
    (1966, 1, 24.0),  # Go-go years peak
    (1970, 1, 16.0),
    (1974, 9, 8.0),   # Oil crisis bottom
    (1980, 1, 9.0),
    (1982, 8, 7.5),   # Volcker bottom, start of great bull
    (1987, 9, 18.0),  # Pre-crash
    (1990, 1, 16.0),
    (1995, 1, 20.0),
    (1999, 12, 44.0), # Dot-com bubble peak (CAPE all-time high)
    (2003, 3, 22.0),  # Post dot-com bottom
    (2007, 10, 27.0), # Pre-GFC peak
    (2009, 3, 13.0),  # GFC bottom
    (2011, 1, 23.0),
    (2013, 1, 22.0),
    (2015, 1, 26.0),
    (2017, 1, 28.0),
    (2018, 12, 27.0),
    (2019, 12, 30.0),
    (2020, 3, 24.0),  # COVID crash
    (2020, 12, 33.0),
    (2021, 6, 37.0),
    (2021, 12, 38.0),
    (2022, 6, 30.0),  # 2022 bear market
    (2022, 10, 27.0),
    (2023, 6, 30.0),
    (2023, 12, 32.0),
    (2024, 6, 34.0),
    (2024, 12, 37.0),
    (2025, 3, 35.0),
    (2025, 6, 36.0),
    (2025, 9, 37.0),
    (2025, 12, 38.0),
    (2026, 3, 37.5),
    (2026, 5, 38.0),
]


def generate_cape_data() -> pd.DataFrame:
    """Interpolate monthly CAPE data from milestones."""
    xs = np.array([y + (m - 1) / 12 for y, m, v in MILESTONES])
    ys = np.array([v for _, _, v in MILESTONES])

    # Generate monthly points
    monthly_xs = []
    for y in range(1881, 2027):
        for m in range(1, 13):
            monthly_xs.append(y + (m - 1) / 12)
    monthly_xs = np.array(monthly_xs)

    # Linear interpolation between milestones
    monthly_ys = np.interp(monthly_xs, xs, ys)

    # Build DataFrame
    dates = pd.date_range(start="1881-01-01", periods=len(monthly_xs), freq="MS")
    df = pd.DataFrame({"date": dates, "cape": np.round(monthly_ys, 2)})

    # Clamp to reasonable bounds
    df["cape"] = df["cape"].clip(4.0, 50.0)

    return df


if __name__ == "__main__":
    df = generate_cape_data()
    output = "D:/Claude/sp500-monitor/data/bundled_cape.csv"
    df.to_csv(output, index=False)
    print(f"Generated {len(df)} rows -> {output}")
    print(f"CAPE range: {df['cape'].min():.1f} - {df['cape'].max():.1f}")
    print(f"Mean: {df['cape'].mean():.1f}, Median: {df['cape'].median():.1f}")
    print(f"Latest: {df['cape'].iloc[-1]:.1f} ({df['date'].iloc[-1].date()})")
