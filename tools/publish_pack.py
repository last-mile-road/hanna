"""Publish a live form pack into the ledger, without touching ground truth.

The Studio publishes its editable draft (`form.<variant>.studio.yaml`). When the
live pack on disk is newer than that draft — Mozambique's back page is — this
tool freezes the live pack directly. `tools/load_pack.py` is not used for this:
it re-seeds ground truth and would score the existing sheets against the wrong
form on a back pack.

    python tools/publish_pack.py --country mozambique --form-file form.back.yaml
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sqlalchemy import text

from core import store
from core.db import connect
from core.forms import load_form_pack
from load_pack import PROFILES


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--country", required=True)
    ap.add_argument("--form-file", required=True)
    args = ap.parse_args()

    pack = load_form_pack(args.country, args.form_file)
    variant = pack.form.get("variant")
    if not variant:
        raise SystemExit(
            f"{args.form_file} does not declare form.variant; refusing to guess"
        )

    with connect() as conn:
        country_id = store.upsert_country(conn, args.country, args.country.title())
        store.upsert_concepts(conn, pack.concepts)
        current = conn.execute(
            text("SELECT coalesce(max(version), 0) FROM forms WHERE form_key = :k"),
            {"k": pack.form["id"]},
        ).scalar()
        version = int(current) + 1
        form_id = store.upsert_form(
            conn, country_id, pack, version=version, status="published"
        )
        conn.execute(
            text(
                "UPDATE forms SET definition = definition || CAST(:v AS jsonb) "
                "WHERE id = :id"
            ),
            {"v": json.dumps({"variant": variant}), "id": form_id},
        )
        for profile in PROFILES:
            store.upsert_profile(conn, profile)
        conn.commit()

    print(
        json.dumps(
            {
                "form_id": form_id,
                "form_key": pack.form["id"],
                "variant": variant,
                "version": version,
                "blocks": len(pack.blocks),
                "pairs": len(pack.pairs),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
