from __future__ import annotations

import argparse
import sys

from app.collectors.orchestrator import run_source_sync
from app.db.session import SessionLocal

PRIMARY_SOURCE_CODES = ["kariyer_kapisi", "resmi_gazete", "osym"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="KPSS Akıllı Atama Asistanı — Resmî Kaynak Senkronizasyon Aracı",
    )
    parser.add_argument(
        "--primary",
        action="store_true",
        help="Yalnızca 3 ana merkezi (SBB Kamu İlan, Resmî Gazete, ÖSYM) tarar.",
    )
    parser.add_argument(
        "--sources",
        nargs="*",
        default=None,
        help="Belirli kaynak kodlarını tarar (örn: kariyer_kapisi resmi_gazete osym).",
    )
    args = parser.parse_args(argv)

    target_codes = PRIMARY_SOURCE_CODES if args.primary else args.sources
    db = SessionLocal()
    try:
        results = run_source_sync(db, source_codes=target_codes)
        for item in results:
            print(
                f"[{item.get('source_code')}] durum={item.get('status')} "
                f"cekilen={item.get('fetched_count', 0)} yeni={item.get('new_count', 0)} "
                f"guncellenen={item.get('updated_count', 0)}"
                + (f" hata={item.get('error')}" if item.get("error") else "")
            )
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
