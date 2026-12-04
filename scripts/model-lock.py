#!/usr/bin/env python3
"""Generate packs/<id>/model.lock.json from packs/<id>/model.yaml (M5a, ADR 0025). Maintainers only; needs the
network.

An image-model pack is a runtime (release zips, of which only the listed members are kept) plus model files.
The lock records, for every file Switchboard downloads, its pinned URL, size and sha256, and for every zip
member the sha256 of the member. hostprobe is stdlib-only and never reads YAML, so the lock carries everything
it needs. Review its diff like code.

    python3 scripts/model-lock.py sdcpp-flux2-klein
    python3 scripts/model-lock.py sdcpp-flux2-klein --from ~/Downloads     # reuse zips already downloaded
    python3 scripts/model-lock.py --check sdcpp-flux2-klein                  # exit 1 if the lock is stale

Release zips: GitHub's published sha256 digest. Hugging Face files: the LFS sha256 (`X-Linked-Etag`) and size
of the file at a pinned commit. The zips are downloaded (or read from --from) to hash their members.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import sys
import tempfile
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PACKS = ROOT / "packs"
LOCK_VERSION = 1


def _get_json(url: str) -> dict:
    req = urllib.request.Request(
        url, headers={"Accept": "application/vnd.github+json", "User-Agent": "switchboard"}
    )
    with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310 - fixed https hosts
        return json.load(r)


def _hf_head(url: str) -> tuple[str, int]:
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):  # noqa: ANN002, ANN003
            return None

    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "switchboard"})
    opener = urllib.request.build_opener(NoRedirect)
    try:
        r = opener.open(req, timeout=60)
        headers = r.headers
    except urllib.error.HTTPError as e:  # the 302 to the CDN carries the LFS headers
        headers = e.headers
    sha = (headers.get("X-Linked-Etag") or "").strip('"')
    size = headers.get("X-Linked-Size")
    if len(sha) != 64 or not size:
        raise SystemExit(f"{url}: no LFS sha256/size headers (is it an LFS file at a pinned commit?)")
    return sha, int(size)


def _sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _download(url: str, dest: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "switchboard"})
    with urllib.request.urlopen(req, timeout=600) as r, dest.open("wb") as f:  # noqa: S310
        while chunk := r.read(1 << 20):
            f.write(chunk)


def runtime_entry(rt: dict, src_dir: Path | None, tmp: Path) -> dict:
    repo, tag = rt["release"].removeprefix("github:").split("@", 1)
    rel = _get_json(f"https://api.github.com/repos/{repo}/releases/tags/{urllib.parse.quote(tag)}")
    asset = next((a for a in rel["assets"] if a["name"] == rt["asset"]), None)
    if asset is None:
        raise SystemExit(f"{rt['asset']} is not in {repo}@{tag}")
    digest = (asset.get("digest") or "").removeprefix("sha256:")
    local = (src_dir / rt["asset"]) if src_dir and (src_dir / rt["asset"]).is_file() else None
    if local is None:
        local = tmp / rt["asset"]
        print(f"downloading {rt['asset']} ({asset['size'] / 1e6:.0f} MB)", file=sys.stderr)
        _download(asset["browser_download_url"], local)
    got = _sha256_file(local)
    if digest and got != digest:
        raise SystemExit(f"{rt['asset']}: sha256 {got} doesn't match GitHub's digest {digest}")
    members = {}
    with zipfile.ZipFile(local) as z:
        for info in z.infolist():
            name = info.filename
            if info.is_dir() or "/" in name or not any(fnmatch.fnmatch(name, pat) for pat in rt["members"]):
                continue
            h = hashlib.sha256()
            with z.open(info) as f:
                for chunk in iter(lambda f=f: f.read(1 << 20), b""):
                    h.update(chunk)
            members[name] = {"sha256": h.hexdigest(), "size": info.file_size}
    if not members:
        raise SystemExit(f"{rt['asset']}: no member matches {rt['members']}")
    return {
        "url": asset["browser_download_url"],
        "name": rt["asset"],
        "sha256": got,
        "size": asset["size"],
        "licence": rt["licence"],
        "members": dict(sorted(members.items())),
    }


def file_entry(f: dict) -> dict:
    # hf:<owner>/<repo>@<commit>/<path in the repo>
    owner, rest = f["source"].removeprefix("hf:").split("/", 1)
    name_rev, path = rest.split("/", 1)
    name, rev = name_rev.split("@", 1)
    repo = f"{owner}/{name}"
    url = f"https://huggingface.co/{repo}/resolve/{rev}/{path}"
    sha, size = _hf_head(url)
    return {
        "role": f["role"],
        "flag": f["flag"],
        "name": f.get("name") or path.rsplit("/", 1)[-1],
        "url": url,
        "sha256": sha,
        "size": size,
        "licence": f["licence"],
        "source": f"https://huggingface.co/{repo}",
    }


def build(pid: str, src_dir: Path | None) -> dict:
    spec = yaml.safe_load((PACKS / pid / "model.yaml").read_text())
    if spec.get("id") != pid:
        raise SystemExit(f"model.yaml id {spec.get('id')} != {pid}")
    with tempfile.TemporaryDirectory() as t:
        runtime = [runtime_entry(rt, src_dir, Path(t)) for rt in spec["runtime"]]
    files = [file_entry(f) for f in spec["files"]]
    version = (
        spec["runtime"][0]["release"].rsplit("-", 1)[-1]
        + "-"
        + hashlib.sha256("".join(f["sha256"] for f in files).encode()).hexdigest()[:8]
    )
    return {
        "lock_version": LOCK_VERSION,
        "kind": "image-model",
        "id": pid,
        "name": spec["name"],
        "summary": spec.get("summary", ""),
        "version": version,
        "platform": spec["platform"],
        "min_vram_mb": spec.get("min_vram_mb"),
        "runtime": runtime,
        "files": files,
        "run": spec["run"],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pack")
    ap.add_argument(
        "--from", dest="src", type=Path, help="folder holding the release zips already downloaded"
    )
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    lock = build(a.pack, a.src.expanduser() if a.src else None)
    out = PACKS / a.pack / "model.lock.json"
    text = json.dumps(lock, indent=1) + "\n"
    if a.check:
        same = out.is_file() and out.read_text() == text
        print("lock is current" if same else "lock is stale: regenerate it")
        sys.exit(0 if same else 1)
    out.write_text(text)
    print(f"wrote {out.relative_to(ROOT)} ({lock['version']})")


if __name__ == "__main__":
    main()
