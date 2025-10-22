# ActivityWatch Bucket Merger

## Description

This script automatically merges [ActivityWatch](https://github.com/ActivityWatch/activitywatch) buckets from **multiple** exported JSON files by detecting bucket prefixes. It:

- **Supports multiple input files** - merge data from different exports
- **Automatically detects and merges** all buckets starting with:
  - `aw-watcher-afk*` → merged into `aw-watcher-afk_{HOSTNAME}`
  - `aw-watcher-window*` → merged into `aw-watcher-window_{HOSTNAME}`
  - `aw-watcher-web-firefox*` → merged into `aw-watcher-web-firefox_{HOSTNAME}`
  - `aw-watcher-web-chrome*` → merged into `aw-watcher-web-chrome_{HOSTNAME}`
- **Handles duplicate buckets** across files by merging their events
- Deletes the old bucket entries
- Sets the hostname from the `HOSTNAME` constant for all buckets
- Preserves all other buckets unchanged

**No manual specification needed!** The script automatically finds and merges all matching buckets across all input files.

## Configuration

Edit the constants at the top of the script:

```python
# Configuration
INPUT_FILES: List[str] = [
    "aw-buckets-export.json",
    # "another-export.json",
    # "yet-another-export.json",
]
OUTPUT_FILE: str = "aw-buckets-merged.json"
HOSTNAME: str = "my-desktop"
```
