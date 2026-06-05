from __future__ import annotations

from pathlib import Path

import pytest

from app.services.storage import safe_write_bytes


@pytest.mark.asyncio
async def test_safe_write_bytes_creates_parent_dirs(tmp_path: Path) -> None:
    target = tmp_path / "a" / "b" / "c.bin"
    await safe_write_bytes(target, b"hello world")
    assert target.read_bytes() == b"hello world"


@pytest.mark.asyncio
async def test_safe_write_bytes_overwrites_existing(tmp_path: Path) -> None:
    target = tmp_path / "x.bin"
    await safe_write_bytes(target, b"v1")
    await safe_write_bytes(target, b"v2")
    assert target.read_bytes() == b"v2"


@pytest.mark.asyncio
async def test_safe_write_bytes_retries_on_sharing_violation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "y.bin"
    attempts = {"n": 0}
    real_write = Path.write_bytes

    def flaky(self: Path, data: bytes) -> int:
        attempts["n"] += 1
        if attempts["n"] < 3:
            err = OSError(13, "sharing violation")
            err.winerror = 32  # type: ignore[attr-defined]
            raise err
        return real_write(self, data)

    monkeypatch.setattr(Path, "write_bytes", flaky)
    await safe_write_bytes(target, b"data")
    assert attempts["n"] == 3
    assert target.read_bytes() == b"data"
