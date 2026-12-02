"""Database backup and verification utility for PostgreSQL and SQLite."""

from __future__ import annotations

import argparse
import gzip
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


def backup_database(
    database_url: Optional[str] = None,
    output_dir: Path | str = Path("backups"),
) -> Path:
    """Create a compressed backup of the configured PostgreSQL or SQLite database."""
    url = database_url or os.getenv("DATABASE_URL", "").strip() or "sqlite:///data/farmprice.db"
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    if url.startswith("sqlite:///"):
        src_file = Path(url.replace("sqlite:///", "", 1))
        if not src_file.exists():
            raise FileNotFoundError(f"SQLite database file not found: {src_file}")
        dest_file = out_path / f"farmprice_sqlite_{ts}.db.gz"
        with src_file.open("rb") as f_in, gzip.open(dest_file, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
        return dest_file

    if url.startswith("postgresql://") or url.startswith("postgres://"):
        dest_file = out_path / f"farmprice_pg_{ts}.sql.gz"
        proc = subprocess.run(
            ["pg_dump", url],
            capture_output=True,
            check=True,
        )
        with gzip.open(dest_file, "wb") as f_out:
            f_out.write(proc.stdout)
        return dest_file

    raise ValueError(f"Unsupported DATABASE_URL scheme for backup: {url}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Backup FarmPrice Advisor database")
    parser.add_argument("--output-dir", default="backups")
    args = parser.parse_args()
    backup_path = backup_database(output_dir=args.output_dir)
    print("Database backup created:", backup_path)


if __name__ == "__main__":
    main()
