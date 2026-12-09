#!/usr/bin/env python3
"""
Final Duplicate ID Validator

This script checks all Devocional_year_*.json files for duplicate IDs across files.
"""

import json
import os
import sys
from collections import defaultdict

# Constants
MAX_DUPLICATES_TO_DISPLAY = 20  # Maximum number of duplicates to show in output


def validate_all_files():
    """Check all files for duplicate IDs globally"""
    # Use relative path from script location or environment variable
    base_path = os.environ.get(
        "DEVOTIONAL_PATH", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )

    all_ids = defaultdict(list)  # id -> list of (filename, date)

    # Discover every year file so new years/versions are never skipped.
    all_files = sorted(
        f
        for f in os.listdir(base_path)
        if f.startswith("Devocional_year_") and f.endswith(".json")
    )
    if not all_files:
        print(f"❌ No Devocional_year_*.json files found in {base_path}")
        return 1

    print("=" * 80)
    print("FINAL DUPLICATE ID VALIDATION")
    print("=" * 80)
    print()

    total_entries = 0

    for filename in all_files:
        filepath = os.path.join(base_path, filename)
        if not os.path.exists(filepath):
            print(f"⚠️  File not found: {filename}")
            continue

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)

            file_count = 0
            for lang_data in data.get("data", {}).values():
                for entries in lang_data.values():
                    for entry in entries:
                        entry_id = entry.get("id", "")
                        date = entry.get("date", "")
                        all_ids[entry_id].append((filename, date))
                        file_count += 1
                        total_entries += 1

            print(f"✓ {filename}: {file_count} entries")

        except Exception as e:  # noqa: BLE001
            print(f"❌ Error reading {filename}: {e!s}")

    print()
    print("=" * 80)
    print("VALIDATION RESULTS")
    print("=" * 80)
    print(f"Total entries checked: {total_entries}")
    print()

    # Check for duplicates
    duplicates = {
        id_val: locations for id_val, locations in all_ids.items() if len(locations) > 1
    }

    if duplicates:
        print(f"⚠️  FOUND {len(duplicates)} DUPLICATE IDs:")
        print()
        for id_val, locations in sorted(duplicates.items())[
            :MAX_DUPLICATES_TO_DISPLAY
        ]:  # Show limited number
            print(f"ID: {id_val}")
            for filename, date in locations:
                print(f"  - {filename} (date: {date})")
            print()

        if len(duplicates) > MAX_DUPLICATES_TO_DISPLAY:
            print(
                f"... and {len(duplicates) - MAX_DUPLICATES_TO_DISPLAY} more duplicates"
            )

        return 1
    else:
        print("✅ NO DUPLICATE IDs FOUND!")
        print()
        print("All devotional files have unique IDs. ✨")
        return 0


if __name__ == "__main__":
    sys.exit(validate_all_files())
