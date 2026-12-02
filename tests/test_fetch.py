"""Exercise byte-range extraction and the pinned-snapshot write boundary."""

import gzip
from hashlib import sha256
import importlib.util
import io
import json
from pathlib import Path
import zipfile

import pytest


def load_fetcher():
    path = Path(__file__).resolve().parents[1] / "data/fetch_station.py"
    spec = importlib.util.spec_from_file_location("station_fetcher", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def fetched_zip(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    fetcher = load_fetcher()
    raw = b"station temperatures\n"
    member = "archive/station.txt"
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as local:
        local.writestr("station-not-requested.txt", "unrelated\n" * 1000)
        local.writestr(member, raw)
    payload = stream.getvalue()
    manifest = {
        "archive_url": "https://example.invalid/station.zip",
        "member": member,
        "member_bytes": len(raw),
        "member_sha256": sha256(raw).hexdigest(),
    }
    (tmp_path / "provenance.json").write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setattr(fetcher, "DATA", tmp_path)
    calls = []

    def read_range(request, timeout):
        header = request.get_header("Range")
        assert header is not None
        start, end = map(int, header.removeprefix("bytes=").split("-"))
        if calls:
            assert request.get_header("If-match") == '"test-tag"'
        calls.append((start, end))
        response = io.BytesIO(payload[start:end + 1])
        response.status = 206
        response.url = request.full_url
        response.headers = {
            "Content-Range": f"bytes {start}-{end}/{len(payload)}",
            "ETag": '"test-tag"',
        }
        return response

    monkeypatch.setattr(fetcher, "urlopen", read_range)
    return fetcher, raw, calls, manifest


def test_refresh_verifies_member_and_uses_partial_requests(fetched_zip, tmp_path: Path) -> None:
    fetcher, raw, calls, _ = fetched_zip
    output = tmp_path / "member.gz"
    assert fetcher.main(["--output", str(output)]) == 0
    assert gzip.decompress(output.read_bytes()) == raw
    assert calls[0] == (0, 0)
    assert len(calls) >= 3


def test_mismatched_refresh_preserves_existing_snapshot(
    fetched_zip, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fetcher, _, _, manifest = fetched_zip
    manifest["member_sha256"] = "0" * 64
    (tmp_path / "provenance.json").write_text(json.dumps(manifest), encoding="utf-8")
    output = tmp_path / "member.gz"
    output.write_bytes(b"old snapshot")
    with pytest.raises(SystemExit, match="1"):
        fetcher.main(["--output", str(output)])
    assert "checksum" in capsys.readouterr().err
    assert output.read_bytes() == b"old snapshot"
