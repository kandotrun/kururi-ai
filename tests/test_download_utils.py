from pathlib import Path
from types import SimpleNamespace

import pytest

from cli.download_utils import ensure_checkpoint, sha256_file


class _MockResponse:
    def __init__(self, data: bytes):
        self._data = data
        self._read_offset = 0
        self.headers = {"Content-Length": str(len(data))}

    def read(self, size: int) -> bytes:
        if self._read_offset >= len(self._data):
            return b""
        chunk = self._data[self._read_offset : self._read_offset + size]
        self._read_offset += len(chunk)
        return chunk

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        return False


def test_sha256_file(tmp_path: Path):
    data = b"abc123"
    target = tmp_path / "file.bin"
    target.write_bytes(data)
    assert (
        sha256_file(target)
        == "6ca13d52ca70c883e0f0bb101e425a89e8624de51db2d2392593af6a84118090"
    )


def test_ensure_checkpoint_downloads_and_verifies(monkeypatch, tmp_path: Path):
    data = b"hello"
    expected_hash = "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"
    dest = tmp_path / "model.pth"

    def _urlopen(_req, timeout):
        return _MockResponse(data)

    monkeypatch.setattr("cli.download_utils.urllib.request.urlopen", _urlopen)
    ensure_checkpoint(dest, "http://example.com/model.pth", expected_hash, timeout=5)
    assert dest.read_bytes() == data


def test_ensure_checkpoint_checksum_fail(monkeypatch, tmp_path: Path):
    data = b"bad"
    dest = tmp_path / "model.pth"

    def _urlopen(_req, timeout):
        return _MockResponse(data)

    monkeypatch.setattr("cli.download_utils.urllib.request.urlopen", _urlopen)
    with pytest.raises(RuntimeError):
        ensure_checkpoint(dest, "http://example.com/model.pth", "deadbeef", timeout=5)


def test_timeout_removes_partial_download(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    class InterruptedResponse(_MockResponse):
        def read(self, size: int) -> bytes:
            if self._read_offset:
                raise TimeoutError("interrupted")
            return super().read(2)

    monkeypatch.setattr(
        "cli.download_utils.urllib.request.urlopen",
        lambda request, timeout: InterruptedResponse(b"model"),
    )
    dest = tmp_path / "model.pth"
    with pytest.raises(RuntimeError, match="Download failed"):
        ensure_checkpoint(dest, "https://example.com/model.pth", None, timeout=5)
    assert list(tmp_path.iterdir()) == []


def test_short_response_preserves_existing_model(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from cli.download_utils import download_file

    dest = tmp_path / "model.pth"
    dest.write_bytes(b"original")
    response = _MockResponse(b"part")
    response.headers["Content-Length"] = "9"
    monkeypatch.setattr(
        "cli.download_utils.urllib.request.urlopen", lambda request, timeout: response
    )

    with pytest.raises(RuntimeError, match="expected 9 bytes, got 4"):
        download_file("https://example.com/model.pth", dest, timeout=5)
    assert dest.read_bytes() == b"original"
    assert list(tmp_path.iterdir()) == [dest]


@pytest.mark.parametrize("declared_length", [True, False])
def test_empty_download_preserves_model(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, declared_length: bool
) -> None:
    from cli.download_utils import download_file

    dest = tmp_path / "model.pth"
    dest.write_bytes(b"original")
    response = _MockResponse(b"")
    if not declared_length:
        response.headers.clear()
    monkeypatch.setattr(
        "cli.download_utils.urllib.request.urlopen", lambda request, timeout: response
    )

    with pytest.raises(RuntimeError, match="empty download"):
        download_file("https://example.com/model.pth", dest, timeout=5)
    assert dest.read_bytes() == b"original"
    assert list(tmp_path.iterdir()) == [dest]


def test_ensure_checkpoint_accepts_uppercase_and_padded_sha256(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    data = b"hello"
    expected_hash = (
        "  2CF24DBA5FB0A30E26E83B2AC5B9E29E1B161E5C1FA7425E73043362938B9824 \n"
    )
    dest = tmp_path / "model.pth"
    dest.write_bytes(data)

    def _unexpected_urlopen(_req: object, timeout: int) -> _MockResponse:
        raise AssertionError("existing valid checkpoint must not be re-downloaded")

    monkeypatch.setattr(
        "cli.download_utils.urllib.request.urlopen", _unexpected_urlopen
    )
    ensure_checkpoint(dest, "https://example.com/model.pth", expected_hash, timeout=5)
    assert dest.read_bytes() == data
