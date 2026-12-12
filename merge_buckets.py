#!/usr/bin/env python3
"""
Merge ActivityWatch buckets from exported JSON files.
"""

import argparse
import json
from pathlib import Path
from typing import Any

MERGE_PREFIXES: list[str] = [
    "aw-watcher-afk",
    "aw-watcher-window",
    "aw-watcher-web-firefox",
    "aw-watcher-web-chrome",
]


def merge_bucket_events(buckets: list[dict[str, Any]], hostname: str) -> dict[str, Any]:
    """
    Merge multiple buckets into one by combining their events.

    Args:
        buckets: List of bucket dictionaries to merge
        hostname: Hostname to set for the merged bucket

    Returns:
        Merged bucket dictionary
    """
    if not buckets:
        raise ValueError("No buckets to merge")

    # Use the first bucket as base
    merged: dict[str, Any] = buckets[0].copy()

    # Set hostname
    merged["hostname"] = hostname

    # Combine all events from all buckets
    all_events: list[dict[str, Any]] = []
    for bucket in buckets:
        if "events" in bucket:
            all_events.extend(bucket["events"])

    # Sort events by timestamp
    all_events.sort(key=lambda e: e.get("timestamp", ""))

    merged["events"] = all_events

    return merged


def merge_aw_buckets(input_files: list[Path], output_file: Path, hostname: str) -> None:
    """
    Merge ActivityWatch buckets from multiple JSON export files.

    Args:
        input_files: List of paths to input JSON files
        output_file: Path to output JSON file
        hostname: Hostname to set for all buckets
    """
    # Collect all buckets from all input files
    all_buckets: dict[str, Any] = {}

    for input_file in input_files:
        print(f"\nReading file: {input_file}")

        # Read input file
        with open(input_file, "r", encoding="utf-8") as f:
            data: dict[str, Any] = json.load(f)

        if "buckets" not in data:
            print(f"Warning: 'buckets' key not found in {input_file}, skipping")
            continue

        file_buckets: dict[str, Any] = data["buckets"]

        # Merge buckets from this file into all_buckets
        for bucket_name, bucket_data in file_buckets.items():
            if bucket_name in all_buckets:
                # Bucket already exists, merge events
                print(f"  Merging duplicate bucket: {bucket_name}")
                if "events" in bucket_data:
                    if "events" not in all_buckets[bucket_name]:
                        all_buckets[bucket_name]["events"] = []
                    all_buckets[bucket_name]["events"].extend(bucket_data["events"])
            else:
                # New bucket
                all_buckets[bucket_name] = bucket_data
                print(f"  Found bucket: {bucket_name}")

    print(f"\nTotal unique buckets collected: {len(all_buckets)}")

    # Group buckets by prefix
    bucket_groups: dict[str, list[str]] = {prefix: [] for prefix in MERGE_PREFIXES}
    processed_keys: set[str] = set()

    for bucket_name in all_buckets:
        for prefix in MERGE_PREFIXES:
            if bucket_name.startswith(prefix):
                bucket_groups[prefix].append(bucket_name)
                processed_keys.add(bucket_name)
                break

    # Create new buckets dictionary
    new_buckets: dict[str, Any] = {}

    # Process each group
    print("\nMerging buckets by prefix:")
    for prefix, bucket_names in bucket_groups.items():
        if not bucket_names:
            continue

        # Create target name with hostname
        target_name: str = f"{prefix}_{hostname}"

        buckets_to_merge: list[dict[str, Any]] = []
        for bucket_name in bucket_names:
            buckets_to_merge.append(all_buckets[bucket_name])
            print(f"  {bucket_name}")

        merged_bucket: dict[str, Any] = merge_bucket_events(buckets_to_merge, hostname)
        # Update bucket ID to match the target name
        merged_bucket["id"] = target_name
        new_buckets[target_name] = merged_bucket
        print(f"→ Merged {len(buckets_to_merge)} buckets into: {target_name}")
        print(f"  Total events: {len(merged_bucket.get('events', []))}")

    # Copy over any buckets that weren't part of merge groups and set their hostname
    print("\nKeeping unchanged buckets:")
    for key, bucket in all_buckets.items():
        if key not in processed_keys:
            bucket["hostname"] = hostname
            new_buckets[key] = bucket
            print(f"  {key}")

    # Create output data structure
    output_data: dict[str, Any] = {"buckets": new_buckets}

    # Write output file with proper formatting
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    print(f"\n{'=' * 60}")
    print(f"Success! Merged buckets written to: {output_file}")
    print(f"Input files processed: {len(input_files)}")
    print(f"Original buckets: {len(all_buckets)}")
    print(f"New buckets: {len(new_buckets)}")
    print(f"{'=' * 60}")

    # Format the output file for better readability
    print("\nFormatting output file...")
    with open(output_file, "r", encoding="utf-8") as f:
        formatted: dict[str, Any] = json.load(f)

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(formatted, f, indent=2, ensure_ascii=False, sort_keys=False)

    print("✓ Output file formatted successfully")


def main() -> None:
    """Main entry point."""
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "inputs", nargs="+", type=Path, help="ActivityWatch JSON exports"
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("aw-buckets-merged.json"),
        help="output JSON file",
    )
    parser.add_argument(
        "--hostname", required=True, help="hostname to set for all buckets"
    )
    args: argparse.Namespace = parser.parse_args()

    input_files: list[Path] = args.inputs
    output_file: Path = args.output
    hostname: str = args.hostname

    missing_files: list[Path] = [f for f in input_files if not f.exists()]
    if missing_files:
        print("Error: The following input files were not found:")
        for f in missing_files:
            print(f"  - {f}")
        raise SystemExit(1)

    if output_file.exists() and any(output_file.samefile(f) for f in input_files):
        print(f"Error: Output file {output_file} is also an input file")
        raise SystemExit(1)

    if output_file.exists():
        print(f"Warning: Output file {output_file} will be overwritten")

    try:
        merge_aw_buckets(input_files, output_file, hostname)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print(f"Error: {e}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
