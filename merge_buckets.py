#!/usr/bin/env python3
"""
Merge ActivityWatch buckets from exported JSON files.
"""

import argparse
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

Bucket = dict[str, Any]
Event = dict[str, Any]

MERGE_PREFIXES: list[str] = [
    "aw-watcher-afk",
    "aw-watcher-window",
    "aw-watcher-web-firefox",
    "aw-watcher-web-chrome",
]


def parse_ts(ts: str) -> datetime:
    """Parse an ActivityWatch timestamp ("Z", "+00:00", space separator, nanoseconds) to UTC."""
    dt: datetime = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def load_export(path: Path) -> dict[str, Bucket]:
    """Load the buckets of an ActivityWatch JSON export."""
    with open(path, "r", encoding="utf-8") as f:
        data: dict[str, Any] = json.load(f)
    if "buckets" not in data:
        print(f"Warning: 'buckets' key not found in {path}, skipping")
        return {}
    return data["buckets"]


def merge_bucket_events(buckets: list[Bucket], hostname: str) -> tuple[Bucket, int]:
    """
    Merge multiple buckets into one by combining their events.

    Events with the same start and data are one event seen in several exports (or written twice
    by a watcher); the shorter copies lie inside the longest, so only the longest is kept.

    Returns:
        The merged bucket and the number of duplicate events dropped.
    """
    if not buckets:
        raise ValueError("No buckets to merge")

    # Use the first bucket as base; last_updated is stale after a merge
    merged: Bucket = {
        k: v for k, v in buckets[0].items() if k not in ("events", "last_updated")
    }
    merged["hostname"] = hostname
    created: list[str] = [b["created"] for b in buckets if b.get("created")]
    if created:
        merged["created"] = min(created, key=parse_ts)

    longest: dict[tuple[datetime, str], tuple[datetime, Event]] = {}
    total: int = 0
    for bucket in buckets:
        for event in bucket.get("events") or []:
            total += 1
            start: datetime = parse_ts(event["timestamp"])
            key: tuple[datetime, str] = (
                start,
                json.dumps(event["data"], sort_keys=True),
            )
            kept: tuple[datetime, Event] | None = longest.get(key)
            if kept is None or float(event["duration"]) > float(kept[1]["duration"]):
                # Event ids are per source DB and collide across sources
                longest[key] = (start, {k: v for k, v in event.items() if k != "id"})

    ordered: list[tuple[datetime, Event]] = sorted(
        longest.values(), key=lambda item: item[0]
    )
    if ordered:
        end: datetime = max(
            s + timedelta(seconds=float(e["duration"])) for s, e in ordered
        )
        merged["metadata"] = {
            "start": ordered[0][0].isoformat(),
            "end": end.isoformat(),
        }
    else:
        merged["metadata"] = {"start": None, "end": None}
    merged["events"] = [event for _, event in ordered]

    return merged, total - len(ordered)


def merge_aw_buckets(input_files: list[Path], output_file: Path, hostname: str) -> None:
    """
    Merge ActivityWatch buckets from multiple JSON export files.

    Args:
        input_files: List of paths to input JSON files
        output_file: Path to output JSON file
        hostname: Hostname to set for all buckets
    """
    all_buckets: dict[str, list[Bucket]] = {}

    for input_file in input_files:
        print(f"\nReading file: {input_file}")
        file_buckets: dict[str, Bucket] = load_export(input_file)

        for bucket_name, bucket_data in file_buckets.items():
            events: int = len(bucket_data.get("events") or [])
            print(f"  Found bucket: {bucket_name} ({events} events)")
            all_buckets.setdefault(bucket_name, []).append(bucket_data)

    print(f"\nTotal unique buckets collected: {len(all_buckets)}")

    groups: dict[str, list[str]] = {}
    for bucket_name in all_buckets:
        target_name: str = bucket_name
        for prefix in MERGE_PREFIXES:
            if bucket_name.startswith(prefix):
                target_name = f"{prefix}_{hostname}"
                break
        groups.setdefault(target_name, []).append(bucket_name)

    new_buckets: dict[str, Bucket] = {}

    print("\nMerging buckets:")
    for target_name, bucket_names in groups.items():
        buckets_to_merge: list[Bucket] = []
        for bucket_name in bucket_names:
            buckets_to_merge.extend(all_buckets[bucket_name])
            print(f"  {bucket_name}")

        merged_bucket: Bucket
        dropped: int
        merged_bucket, dropped = merge_bucket_events(buckets_to_merge, hostname)
        merged_bucket["id"] = target_name
        new_buckets[target_name] = merged_bucket
        if len(buckets_to_merge) > 1:
            print(f"→ Merged {len(buckets_to_merge)} buckets into: {target_name}")
        else:
            print(f"→ Kept: {target_name}")
        print(
            f"  Total events: {len(merged_bucket['events'])} ({dropped} duplicates dropped)"
        )

    output_data: dict[str, Any] = {"buckets": new_buckets}
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    print(f"\n{'=' * 60}")
    print(f"Success! Merged buckets written to: {output_file}")
    print(f"Input files processed: {len(input_files)}")
    print(f"Original buckets: {len(all_buckets)}")
    print(f"New buckets: {len(new_buckets)}")
    print(f"{'=' * 60}")


def main() -> None:
    """Main entry point."""
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "inputs",
        nargs="+",
        type=Path,
        help="ActivityWatch JSON exports",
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
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
    ) as e:
        print(f"Error: {e}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
