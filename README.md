# ActivityWatch Bucket Merger

## Description

This script automatically merges [ActivityWatch](https://github.com/ActivityWatch/activitywatch) buckets from **multiple** exported JSON files by detecting bucket prefixes. It:

- **Supports multiple input files** - merge data from different exports
- **Reads aw-server databases** - a Python aw-server `peewee-sqlite.v2.db` (e.g. from a Windows partition) works as input; it is read from a temporary copy, so the source is never written to
- **Automatically detects and merges** all buckets starting with:
  - `aw-watcher-afk*` → merged into `aw-watcher-afk_{HOSTNAME}`
  - `aw-watcher-window*` → merged into `aw-watcher-window_{HOSTNAME}`
  - `aw-watcher-web-firefox*` → merged into `aw-watcher-web-firefox_{HOSTNAME}`
  - `aw-watcher-web-chrome*` → merged into `aw-watcher-web-chrome_{HOSTNAME}`
- **Drops duplicate events** - events with the same start and data (overlapping exports, watcher double writes) are kept once, with the longest duration, so overlapping inputs are safe
- Strips event ids, which collide across sources
- Deletes the old bucket entries
- Sets the given hostname for all buckets
- Other buckets keep their name; their events are deduplicated the same way

**No manual specification needed!** The script automatically finds and merges all matching buckets across all input files.

## Usage

Requires Python 3.11+, no dependencies.

```sh
python3 merge_buckets.py INPUT... -o OUTPUT --hostname HOSTNAME
```

Example:

```sh
python3 merge_buckets.py old-backup.json aw-buckets-export.json peewee-sqlite.v2.db \
    -o aw-buckets-merged.json --hostname my-desktop
```

`-o` defaults to `aw-buckets-merged.json`. Import the result in the ActivityWatch web UI
(Raw Data → Buckets → Import buckets) or via `POST /api/0/import`.
