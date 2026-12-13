"""Fetch the pinned search runtime for local development and GitHub Pages.

Verify each npm tarball against its integrity digest, then check each extracted
file against the committed SHA-256 in vendor.json before writing it.
"""

import argparse
import base64
import hashlib
import io
import json
import tarfile
import urllib.request
from pathlib import Path

MANIFEST = Path(__file__).with_name("vendor.json")
REGISTRY = "https://registry.npmjs.org"


def _get(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=300) as response:
        return response.read()


def package(name: str, version: str) -> tuple[tarfile.TarFile, dict]:
    """Download a package tarball, verified against the registry's integrity."""
    meta = json.loads(_get(f"{REGISTRY}/{name}/{version}"))
    data = _get(meta["dist"]["tarball"])
    algorithm, _, expected = meta["dist"]["integrity"].partition("-")
    actual = base64.b64encode(hashlib.new(algorithm, data).digest()).decode()
    if actual != expected:
        raise SystemExit(f"{name}@{version}: tarball does not match the registry")
    return tarfile.open(fileobj=io.BytesIO(data)), meta


def _read(tar: tarfile.TarFile, file: str) -> bytes:
    member = tar.extractfile(f"package/{file}")
    if member is None:
        raise SystemExit(f"package/{file} is not a file")
    return member.read()


def fetch(out_dir: Path) -> None:
    """Write every manifest file under out_dir, or fail on any hash mismatch."""
    entries = json.loads(MANIFEST.read_text(encoding="utf-8"))["files"]
    tars: dict[tuple[str, str], tarfile.TarFile] = {}
    for entry in entries:
        target = out_dir / entry["path"]
        if target.exists() and _sha256(target.read_bytes()) == entry["sha256"]:
            continue
        key = (entry["package"], entry["version"])
        if key not in tars:
            tars[key] = package(*key)[0]
        data = _read(tars[key], entry["file"])
        if _sha256(data) != entry["sha256"]:
            raise SystemExit(f"{entry['path']}: sha256 does not match vendor.json")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        print(f"{entry['path']}: {len(data):,} bytes, hash ok")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out_dir", type=Path, help="directory for the verified runtime files")
    fetch(parser.parse_args().out_dir)
