# GitHub traffic snapshots

The public repo page has a traffic view, but GitHub keeps only 14 days. This
workflow stores a longer record in the `metrics` branch.

## What it stores

| File | Columns |
|---|---|
| `views.csv` | `date, views, uniques` |
| `clones.csv` | `date, clones, uniques` |
| `referrers.csv` | `snapshot_date, referrer, count, uniques` |
| `paths.csv` | `snapshot_date, path, title, count, uniques` |
| `raw/YYYY-MM-DD.json` | the four full API responses |

Views and clones are upserted by date. Referrers and paths are dated snapshots
of the current 14-day window. `uniques` is GitHub's approximate unique count.
The data is aggregate; it does not identify visitors or show geography.

## Where it lives

`https://github.com/last-mile-road/hanna/tree/metrics/metrics/github-traffic`

The workflow writes to a separate `metrics` branch so it does not need a pull
request and approval on `main` every week.

## One-time setup

The default `GITHUB_TOKEN` cannot read the traffic API; it returns 403. Add a
repository secret named `TRAFFIC_TOKEN`.

1. Create a fine-grained personal access token:
   `https://github.com/settings/personal-access-tokens/new`
   - Resource owner: `last-mile-road`
   - Repository access: only `last-mile-road/hanna`
   - Permissions: **`Administration: Read-only`**
   - Expiry: one year, or the longest your policy allows

   The traffic endpoints are under **Administration: Read-only**, not
   **Contents**. A token with only `Contents: Read and write` returns
   `403 Resource not accessible by personal access token`.

   If the token UI does not offer Administration, or the token still returns
   403, use a classic token with `repo` scope instead.

2. Add it as a repository secret:
   `https://github.com/last-mile-road/hanna/settings/secrets/actions`
   Name: `TRAFFIC_TOKEN`

3. Run the workflow once:
   `https://github.com/last-mile-road/hanna/actions/workflows/traffic-snapshot.yml`
   Choose **Run workflow** on `main`.

4. Check the `metrics` branch after the run.

## Schedule

The workflow runs every Monday at 06:17 UTC. It can also be started manually.
The 14-day API window means the schedule must not be less frequent than weekly.

## If it fails

- `403` on the fetch step: `TRAFFIC_TOKEN` is missing, expired, or lacks write
  access to the repository.
- `403` on the push step: the workflow token lacks `contents: write`; check the
  workflow permissions.
- No new commit: the values were unchanged, or the run failed before publishing.
