"""Resumable KaggleHub downloader and Parquet verifier for nationwide Indian mandi prices."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import pyarrow.parquet as pq
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

DEFAULT_KAGGLE_DATASET = "khandelwalmanas/daily-commodity-prices-india"
DEFAULT_KAGGLE_RAW_DIR = Path("data/raw/kaggle_mandi")
MANIFEST_FILENAME = "download_manifest.json"


class DownloadedFileRecord(BaseModel):
    """Metadata and verification record for a single downloaded file."""

    relative_path: str
    size_bytes: int
    sha256: str
    is_parquet: bool
    readable: bool
    row_count: Optional[int] = None
    column_names: list[str] = Field(default_factory=list)
    error: Optional[str] = None


class KaggleDownloadManifest(BaseModel):
    """Structured manifest for a Kaggle dataset download."""

    dataset_id: str
    downloaded_at_utc: str
    source_cache_path: str
    dataset_version: Optional[str] = None
    status: str
    total_files: int
    parquet_files: int
    total_size_bytes: int
    total_rows: int
    files: list[DownloadedFileRecord]
    error: Optional[str] = None


def compute_sha256(path: Path, chunk_size: int = 8 * 1024 * 1024) -> str:
    """Compute SHA-256 hex digest streaming in fixed-size chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def verify_parquet_file(path: Path) -> tuple[bool, int | None, list[str], str | None]:
    """Verify a Parquet file is readable and extract row count and column names from metadata."""
    try:
        pf = pq.ParquetFile(path)
        meta = pf.metadata
        schema = pf.schema_arrow
        # Read first row group (if any) with 1 column to confirm data pages are readable
        if meta.num_row_groups > 0 and len(schema.names) > 0:
            pf.read_row_group(0, columns=[schema.names[0]])
        return True, int(meta.num_rows), list(schema.names), None
    except Exception as exc:
        return False, None, [], str(exc)


def _extract_version_from_cache_path(cache_path: Path) -> str | None:
    """Extract KaggleHub version number from cache path (e.g. .../versions/1)."""
    parts = cache_path.parts
    for idx, part in enumerate(parts[:-1]):
        if part == "versions":
            return parts[idx + 1]
    return None


def _manifest_matches_existing(manifest_path: Path, target_dir: Path, dataset_id: str) -> bool:
    """Check whether an existing manifest and all its files are intact on disk."""
    if not manifest_path.exists():
        return False
    try:
        manifest = KaggleDownloadManifest.model_validate_json(
            manifest_path.read_text(encoding="utf-8")
        )
    except Exception:
        return False

    if manifest.dataset_id != dataset_id or manifest.status != "success" or not manifest.files:
        return False

    for rec in manifest.files:
        fpath = target_dir / rec.relative_path
        if not fpath.exists() or fpath.stat().st_size != rec.size_bytes:
            return False
        if rec.is_parquet and not rec.readable:
            return False
    return True


def _copy_preserving_structure(src_root: Path, dst_root: Path) -> list[Path]:
    """Copy files from KaggleHub cache into target_dir without overwriting identical files."""
    copied_or_existing: list[Path] = []
    for src_file in sorted(p for p in src_root.rglob("*") if p.is_file()):
        rel = src_file.relative_to(src_root)
        dst_file = dst_root / rel
        dst_file.parent.mkdir(parents=True, exist_ok=True)
        if dst_file.exists() and dst_file.stat().st_size == src_file.stat().st_size:
            copied_or_existing.append(dst_file)
            continue
        shutil.copy2(src_file, dst_file)
        copied_or_existing.append(dst_file)
    return copied_or_existing


def download_kaggle_mandi_dataset(
    dataset_id: str = DEFAULT_KAGGLE_DATASET,
    target_dir: Path | str = DEFAULT_KAGGLE_RAW_DIR,
    force: bool = False,
) -> KaggleDownloadManifest:
    """Download the Kaggle mandi dataset via kagglehub and verify Parquet integrity."""
    out_dir = Path(target_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / MANIFEST_FILENAME

    if not force and _manifest_matches_existing(manifest_path, out_dir, dataset_id):
        logger.info("Existing verified Kaggle dataset found at %s; skipping download.", out_dir)
        return KaggleDownloadManifest.model_validate_json(
            manifest_path.read_text(encoding="utf-8")
        )

    import kagglehub  # Imported lazily so core package remains lightweight

    logger.info("Downloading Kaggle dataset %s via kagglehub...", dataset_id)
    try:
        cache_dir_str = kagglehub.dataset_download(dataset_id, force_download=force)
        cache_dir = Path(cache_dir_str)
    except Exception as exc:
        err_manifest = KaggleDownloadManifest(
            dataset_id=dataset_id,
            downloaded_at_utc=datetime.now(timezone.utc).isoformat(),
            source_cache_path="",
            dataset_version=None,
            status="failed",
            total_files=0,
            parquet_files=0,
            total_size_bytes=0,
            total_rows=0,
            files=[],
            error=str(exc),
        )
        manifest_path.write_text(err_manifest.model_dump_json(indent=2), encoding="utf-8")
        raise RuntimeError(f"Kaggle dataset download failed for {dataset_id}: {exc}") from exc

    files_on_disk = _copy_preserving_structure(cache_dir, out_dir)
    records: list[DownloadedFileRecord] = []
    total_size = 0
    total_rows = 0
    parquet_count = 0
    any_unreadable = False

    for fpath in files_on_disk:
        if fpath.name == MANIFEST_FILENAME:
            continue
        rel_path = str(fpath.relative_to(out_dir))
        size_bytes = int(fpath.stat().st_size)
        sha256 = compute_sha256(fpath)
        is_parquet = fpath.suffix.lower() == ".parquet"

        if is_parquet:
            parquet_count += 1
            readable, row_count, cols, err = verify_parquet_file(fpath)
            if not readable:
                any_unreadable = True
            total_rows += row_count or 0
        else:
            readable, row_count, cols, err = True, None, [], None

        total_size += size_bytes
        records.append(
            DownloadedFileRecord(
                relative_path=rel_path,
                size_bytes=size_bytes,
                sha256=sha256,
                is_parquet=is_parquet,
                readable=readable,
                row_count=row_count,
                column_names=cols,
                error=err,
            )
        )

    manifest = KaggleDownloadManifest(
        dataset_id=dataset_id,
        downloaded_at_utc=datetime.now(timezone.utc).isoformat(),
        source_cache_path=str(cache_dir),
        dataset_version=_extract_version_from_cache_path(cache_dir),
        status="partial_error" if any_unreadable else "success",
        total_files=len(records),
        parquet_files=parquet_count,
        total_size_bytes=total_size,
        total_rows=total_rows,
        files=records,
        error=(
            "One or more Parquet files failed readability verification"
            if any_unreadable
            else None
        ),
    )
    manifest_path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
    logger.info(
        "Kaggle dataset ready at %s: %d files (%d parquet), %d rows, %.2f MB",
        out_dir,
        manifest.total_files,
        manifest.parquet_files,
        manifest.total_rows,
        manifest.total_size_bytes / (1024 * 1024),
    )
    return manifest


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Download Kaggle Indian mandi price archive")
    parser.add_argument("--dataset", default=DEFAULT_KAGGLE_DATASET, help="Kaggle dataset ID")
    parser.add_argument(
        "--target-dir",
        default=str(DEFAULT_KAGGLE_RAW_DIR),
        help="Destination directory for raw Kaggle files",
    )
    parser.add_argument("--force", action="store_true", help="Force re-download and re-verify")
    args = parser.parse_args()

    manifest = download_kaggle_mandi_dataset(
        dataset_id=args.dataset,
        target_dir=Path(args.target_dir),
        force=args.force,
    )
    print(json.dumps(manifest.model_dump(exclude={"files"}), indent=2))


if __name__ == "__main__":
    main()
