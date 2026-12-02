"""Fetch the pinned station member from the official CanHomT archive using HTTPS."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import tempfile
from urllib.request import Request, urlopen
import zipfile

DATA = Path(__file__).resolve().parent
TIMEOUT = 25


class RemoteZip:
    """Expose the seeks required by ZipFile without downloading the full archive."""

    def __init__(self, url: str) -> None:
        probe = Request(url, headers={"Range": "bytes=0-0", "Accept-Encoding": "identity"})
        with urlopen(probe, timeout=TIMEOUT) as response:
            bounds = response.headers.get("Content-Range", "")
            if response.status != 206 or not bounds.startswith("bytes 0-0/"):
                raise OSError("the archive endpoint did not honor a one-byte range request")
            self.size = int(bounds.rsplit("/", 1)[1])
            self.url = response.url
            self.etag = response.headers.get("ETag")
        self.position = 0

    def tell(self) -> int:
        return self.position

    def seekable(self) -> bool:
        return True

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        if whence == io.SEEK_END:
            offset += self.size
        elif whence == io.SEEK_CUR:
            offset += self.position
        elif whence != io.SEEK_SET:
            raise ValueError("invalid seek mode")
        if offset < 0:
            raise OSError("cannot seek before the beginning of the archive")
        self.position = offset
        return offset

    def read(self, amount: int = -1) -> bytes:
        end = self.size if amount < 0 else min(self.size, self.position + amount)
        if end <= self.position:
            return b""
        headers = {"Range": f"bytes={self.position}-{end - 1}", "Accept-Encoding": "identity"}
        if self.etag:
            headers["If-Match"] = self.etag
        with urlopen(Request(self.url, headers=headers), timeout=TIMEOUT) as response:
            expected = f"bytes {self.position}-{end - 1}/{self.size}"
            if response.status != 206 or response.headers.get("Content-Range") != expected:
                raise OSError("the archive endpoint returned a different byte range")
            raw_bytes = response.read()
        if len(raw_bytes) != end - self.position:
            raise OSError("the archive endpoint returned an incomplete byte range")
        self.position = end
        return raw_bytes


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DATA / "kamloops-tmax.txt.gz")
    args = parser.parse_args(argv)
    manifest = json.loads((DATA / "provenance.json").read_text(encoding="utf-8"))
    output: Path = args.output.resolve()
    try:
        remote = RemoteZip(manifest["archive_url"])
        with zipfile.ZipFile(remote) as archive:
            member = archive.getinfo(manifest["member"])
            if member.file_size != manifest["member_bytes"]:
                raise ValueError("station member size differs from the frozen provenance")
            raw = archive.read(member)
        if sha256(raw).hexdigest() != manifest["member_sha256"]:
            raise ValueError("station member checksum differs from the frozen provenance")
        with tempfile.TemporaryDirectory(prefix=".station-", dir=output.parent) as directory:
            compressed = Path(directory) / "station.txt.gz"
            compressed.write_bytes(gzip.compress(raw, mtime=0))
            compressed.replace(output)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        parser.exit(1, f"Station refresh failed: {error}\nUse the included frozen member for the offline rebuild.\n")
    print(f"Verified and wrote {output.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
