"""
Clean the Camp Fire Gold File for analysis.
10-step data cleaning pipeline from raw DINS data to analysis-ready CSV.
"""

import pandas as pd
import numpy as np
from pathlib import Path

from src.config import DAMAGE_LABELS, RAW_DIR, PROCESSED_DIR


def clean_gold_file(src_path: Path = None, out_path: Path = None) -> pd.DataFrame:
    """
    Run the full 10-step cleaning pipeline on the Camp Fire gold file.

    Args:
        src_path: Path to raw camp_fire_full_with_addresses.csv
        out_path: Path to save cleaned CSV

    Returns:
        Cleaned DataFrame.
    """
    if src_path is None:
        src_path = RAW_DIR / "camp_fire_full_with_addresses.csv"
    if out_path is None:
        out_path = PROCESSED_DIR / "camp_fire_clean.csv"

    out_path.parent.mkdir(parents=True, exist_ok=True)

    print("Loading source file...")
    df = pd.read_csv(src_path)
    print(f"  Loaded: {len(df)} rows, {len(df.columns)} columns")

    # Step 1: Remove Happy Camp Complex buildings
    print("\n--- Step 1: Remove Happy Camp Complex buildings ---")
    before = len(df)
    happy_camp_mask = df["* Incident Name"].str.strip() == "Happy Camp Complex"
    coord_outlier_mask = (df["Latitude"] > 40) | (df["Latitude"] < 39.5)
    remove_mask = happy_camp_mask | coord_outlier_mask
    df = df[~remove_mask].copy()
    print(f"  Removed: {remove_mask.sum()} buildings ({before} -> {len(df)})")

    # Step 2-3: Fix Year Built invalid values
    print("\n--- Step 2-3: Fix Year Built ---")
    n_fixed = ((df["Year Built (parcel)"] == 0) | (df["Year Built (parcel)"] == 1)).sum()
    df.loc[df["Year Built (parcel)"].isin([0, 1]), "Year Built (parcel)"] = np.nan
    print(f"  Fixed {n_fixed} invalid Year Built values")

    # Step 4: Damage score column
    print("\n--- Step 4: Damage score ---")
    df["damage_score"] = df["* Damage"].map(DAMAGE_LABELS)
    print(f"  Damage score distribution:\n{df['damage_score'].value_counts().sort_index().to_string()}")

    # Step 5: Binary is_destroyed
    df["is_destroyed"] = df["* Damage"] == "Destroyed (>50%)"
    print(f"\n  Destroyed: {df['is_destroyed'].sum()} ({df['is_destroyed'].mean()*100:.1f}%)")

    # Step 6: Drop NAD83 x/y columns
    df = df.drop(columns=["x", "y"], errors="ignore")

    # Step 7: Rename columns
    print("\n--- Step 7: Rename columns ---")
    rename_map = {
        "* Damage": "damage",
        "* Structure Type": "structure_type",
        "* Street Number": "street_number",
        "* Street Name": "street_name",
        "* City": "city",
        "* CAL FIRE Unit": "cal_fire_unit",
        "* Incident Name": "incident_name",
        "Incident Start Date": "incident_start_date",
        "* Roof Construction": "roof",
        "* Eaves": "eaves",
        "* Vent Screen": "vent_screen",
        "* Exterior Siding": "exterior_siding",
        "* Window Pane": "window_pane",
        "* Deck/Porch On Grade": "deck_on_grade",
        "* Deck/Porch Elevated": "deck_elevated",
        "* Patio Cover/Carport Attached to Structure": "patio_carport",
        "* Fence Attached to Structure": "fence",
        "Assessed Improved Value (parcel)": "assessed_value",
        "Year Built (parcel)": "year_built",
        "Site Address (parcel)": "site_address",
        "APN (parcel)": "apn",
        "Latitude": "lat",
        "Longitude": "lon",
        "Structure Defense Actions Taken": "defense_actions",
        "Structure Category": "structure_category",
        "# Units in Structure (if multi unit)": "num_units",
        "# of Damaged Outbuildings < 120 SQFT": "damaged_outbuildings",
        "# of Non Damaged Outbuildings < 120 SQFT": "undamaged_outbuildings",
        "# of Damaged or Destroyed Cars on Property": "damaged_cars",
        "Distance - Propane Tank to Structure": "propane_tank_distance",
        "Fire Name (Secondary)": "secondary_fire",
        "Hazard Type": "hazard_type",
        "If Affected - Where did fire start?": "fire_start_location",
        "If Affected - What started fire?": "fire_start_cause",
        "OBJECTID": "objectid",
        "GLOBALID": "globalid",
        "State": "state",
        "County": "county",
        "Community": "community",
        "Battalion": "battalion",
        "Zip Code": "zip_code",
    }

    for col in df.columns:
        if "Street Type" in col:
            rename_map[col] = "street_type"
        elif "Street Suffix" in col:
            rename_map[col] = "street_suffix"
        elif "Incident Number" in col:
            rename_map[col] = "incident_number"
        elif "Utility" in col and "Distance" in col:
            rename_map[col] = "utility_structure_distance"

    df = df.rename(columns=rename_map)
    print(f"  Final columns: {len(df.columns)}")

    # Step 8: Building vulnerability features
    print("\n--- Step 8: Vulnerability features ---")
    df["roof_combustible"] = df["roof"].apply(
        lambda v: None if pd.isna(v) else not any(nc in str(v).upper() for nc in ["TILE", "METAL", "CONCRETE"])
    )
    df["eaves_open"] = df["eaves"].apply(
        lambda v: None if pd.isna(v) or "UNKNOWN" in str(v).upper() else "UNENCLOSED" in str(v).upper()
    )
    df["has_combustible_deck"] = df.apply(
        lambda r: any(
            pd.notna(r[c]) and any(k in str(r[c]).upper() for k in ["WOOD", "COMBUSTIBLE"])
            for c in ["deck_on_grade", "deck_elevated"]
        ),
        axis=1,
    )
    df["single_pane_windows"] = df["window_pane"].apply(
        lambda v: None if pd.isna(v) or "UNKNOWN" in str(v).upper() else "SINGLE" in str(v).upper()
    )
    df["combustible_siding"] = df["exterior_siding"].apply(
        lambda v: None if pd.isna(v) or "UNKNOWN" in str(v).upper() else "COMBUSTIBLE" in str(v).upper()
    )
    df["has_combustible_fence"] = df["fence"].apply(
        lambda v: None if pd.isna(v) or "UNKNOWN" in str(v).upper() else "COMBUSTIBLE" in str(v).upper()
    )

    vuln_cols = [
        "roof_combustible", "eaves_open", "has_combustible_deck",
        "single_pane_windows", "combustible_siding", "has_combustible_fence",
    ]
    df["vulnerability_score"] = df[vuln_cols].fillna(False).astype(int).sum(axis=1)

    for col in vuln_cols:
        true_n = (df[col] == True).sum()
        print(f"    {col}: True={true_n}")
    print(f"  Vulnerability score dist:\n{df['vulnerability_score'].value_counts().sort_index().to_string()}")

    # Step 9: Save
    df.to_csv(out_path, index=False)
    print(f"\nSaved cleaned file: {out_path} ({len(df)} rows)")

    return df


if __name__ == "__main__":
    clean_gold_file()
