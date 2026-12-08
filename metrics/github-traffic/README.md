# GitHub traffic snapshots

Weekly snapshots of the GitHub traffic API for `last-mile-road/hanna`.

GitHub only exposes the last 14 days, so the schedule must run at least weekly.
Views and clones are upserted by date. Referrers and paths are dated snapshots of
the current 14-day window.

| File | Columns |
|---|---|
| `views.csv` | `date, views, uniques` |
| `clones.csv` | `date, clones, uniques` |
| `referrers.csv` | `snapshot_date, referrer, count, uniques` |
| `paths.csv` | `snapshot_date, path, title, count, uniques` |
| `raw/YYYY-MM-DD.json` | the four full API responses |

`uniques` is GitHub's approximate unique count. This data is aggregate; it does
not identify visitors or show geography.
