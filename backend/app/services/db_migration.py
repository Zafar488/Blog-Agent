from __future__ import annotations

from typing import Any, Dict, List

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from app.database.session import Base, normalize_postgres_url
import app.models  # noqa: F401


def migrate_sqlite_to_postgres(
    sqlite_url: str,
    postgres_url: str,
    dry_run: bool = True,
) -> Dict[str, Any]:
    """
    Non-destructively copy records from an existing SQLite database into
    PostgreSQL, skipping existing primary keys and never deleting SQLite data.
    """
    src_engine = create_engine(sqlite_url, connect_args={"check_same_thread": False})
    dst_engine = create_engine(normalize_postgres_url(postgres_url), pool_pre_ping=True)

    if not dry_run:
        Base.metadata.create_all(bind=dst_engine, checkfirst=True)

    SrcSession = sessionmaker(bind=src_engine)
    DstSession = sessionmaker(bind=dst_engine)

    table_counts: Dict[str, Dict[str, int]] = {}
    ordered_tables = [t.name for t in Base.metadata.sorted_tables]

    with SrcSession() as src_db, DstSession() as dst_db:
        src_insp = inspect(src_engine)
        existing_src = set(src_insp.get_table_names())
        for tname in ordered_tables:
            if tname not in existing_src:
                continue
            rows = src_db.execute(text(f'SELECT * FROM "{tname}"')).mappings().all()
            inserted = 0
            skipped = 0
            if not dry_run and rows:
                dst_insp = inspect(dst_engine)
                if tname in set(dst_insp.get_table_names()):
                    existing_ids = {
                        r[0] for r in dst_db.execute(text(f'SELECT id FROM "{tname}"')).all()
                    } if "id" in rows[0] else set()
                    table_obj = Base.metadata.tables[tname]
                    for row in rows:
                        row_dict = dict(row)
                        if "id" in row_dict and row_dict["id"] in existing_ids:
                            skipped += 1
                            continue
                        dst_db.execute(table_obj.insert().values(**row_dict))
                        inserted += 1
                    dst_db.commit()
            table_counts[tname] = {
                "source_rows": len(rows),
                "would_migrate" if dry_run else "inserted": len(rows) if dry_run else inserted,
                "skipped_existing": skipped,
            }

    return {
        "dry_run": dry_run,
        "tables": table_counts,
    }
