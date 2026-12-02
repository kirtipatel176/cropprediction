"""Unit tests for Kaggle mandi dataset downloader and Parquet verifier."""

from __future__ import annotations

import sys
import types
from pathlib import Path

import pandas as pd

from farmprice.ingest.kaggle_mandi import (
    MANIFEST_FILENAME,
    compute_sha256,
    download_kaggle_mandi_dataset,
    verify_parquet_file,
)


def test_verify_parquet_file_valid_and_corrupt(tmp_path: Path) -> None:
    valid_path = tmp_path / "valid.parquet"
    pd.DataFrame({"State": ["Gujarat"], "Modal_Price": [1500.0]}).to_parquet(
        valid_path, index=False
    )

    ok, rows, cols, err = verify_parquet_file(valid_path)
    assert ok is True
    assert rows == 1
    assert cols == ["State", "Modal_Price"]
    assert err is None

    corrupt_path = tmp_path / "corrupt.parquet"
    corrupt_path.write_bytes(b"not-a-parquet-file")
    ok_bad, rows_bad, cols_bad, err_bad = verify_parquet_file(corrupt_path)
    assert ok_bad is False
    assert rows_bad is None
    assert cols_bad == []
    assert err_bad is not None


def test_download_kaggle_mandi_preserves_files_and_skips_repeat(
    tmp_path: Path, monkeypatch
) -> None:
    cache_dir = tmp_path / "kaggle_cache" / "versions" / "3"
    cache_dir.mkdir(parents=True)
    pq_file = cache_dir / "2024.parquet"
    pd.DataFrame(
        {
            "State": ["Gujarat", "Maharashtra"],
            "Market": ["Surat", "Lasalgaon"],
            "Commodity": ["Onion", "Onion"],
            "Arrival_Date": ["2024-01-10", "2024-01-10"],
            "Modal_Price": [1800.0, 1900.0],
        }
    ).to_parquet(pq_file, index=False)

    calls: list[tuple[str, bool]] = []
    fake_mod = types.ModuleType("kagglehub")

    def _fake_download(dataset_id: str, force_download: bool = False) -> str:
        calls.append((dataset_id, force_download))
        return str(cache_dir)

    fake_mod.dataset_download = _fake_download  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "kagglehub", fake_mod)

    target_dir = tmp_path / "raw" / "kaggle_mandi"
    manifest1 = download_kaggle_mandi_dataset(
        dataset_id="owner/test-ds", target_dir=target_dir, force=False
    )
    assert manifest1.status == "success"
    assert manifest1.dataset_version == "3"
    assert manifest1.total_files == 1
    assert manifest1.parquet_files == 1
    assert manifest1.total_rows == 2
    assert (target_dir / MANIFEST_FILENAME).exists()
    assert manifest1.files[0].sha256 == compute_sha256(target_dir / "2024.parquet")
    assert len(calls) == 1

    # Second call should reuse verified local files without invoking kagglehub again
    manifest2 = download_kaggle_mandi_dataset(
        dataset_id="owner/test-ds", target_dir=target_dir, force=False
    )
    assert manifest2.total_rows == 2
    assert len(calls) == 1
