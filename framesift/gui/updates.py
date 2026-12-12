"""On-demand GitHub release checks and verified downloads. No archive or Qt state."""

from __future__ import annotations

import hashlib
import json
import platform
import re
import ssl
import sys
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import certifi

from framesift import __version__
from framesift.engine.jobs import JobControl

RELEASES = "https://github.com/henzel/Framesift/releases"
LATEST = "https://api.github.com/repos/henzel/Framesift/releases/latest"
_MAX_METADATA = 1024 * 1024
_MAX_DOWNLOAD = 1024 * 1024 * 1024
_HOSTS = {
    "api.github.com",
    "github.com",
    "release-assets.githubusercontent.com",
    "objects.githubusercontent.com",
}


class InvalidRelease(Exception):
    """The release metadata or the package could not be verified."""


@dataclass(frozen=True)
class Release:
    version: str
    filename: str
    size: int
    sha256: str

    @property
    def url(self) -> str:
        return f"{RELEASES}/download/v{self.version}/{self.filename}"


def package_suffix(system: str, machine: str) -> str | None:
    arch = machine.lower()
    if system == "darwin" and arch in ("arm64", "x86_64"):
        return f"macos-{arch}.dmg"
    if arch in ("amd64", "x86_64"):
        return {"win32": "windows-x64.zip", "linux": "linux-x86_64.AppImage"}.get(system)
    return None


def _version(text: str) -> tuple[int, ...]:
    if not isinstance(text, str) or not re.fullmatch(r"[0-9]{1,9}(\.[0-9]{1,9}){2}", text):
        raise InvalidRelease
    return tuple(map(int, text.split(".")))


def newer_release(data: dict[str, Any], current: str, suffix: str | None) -> Release | None:
    if (
        not isinstance(data, dict)
        or data.get("draft") is not False
        or data.get("prerelease") is not False
    ):
        raise InvalidRelease
    tag = data.get("tag_name")
    if not isinstance(tag, str) or not tag.startswith("v"):
        raise InvalidRelease
    version = tag[1:]
    if _version(version) <= _version(current):
        return None
    filename = f"Framesift-{version}-{suffix}"
    assets = data.get("assets")
    if suffix and isinstance(assets, list):
        for asset in assets:
            if not isinstance(asset, dict) or asset.get("name") != filename:
                continue
            size, digest = asset.get("size"), asset.get("digest")
            if (
                asset.get("state") == "uploaded"
                and type(size) is int
                and 0 < size <= _MAX_DOWNLOAD
                and isinstance(digest, str)
                and re.fullmatch(r"sha256:[0-9a-f]{64}", digest)
            ):
                # Build the URL from our repository and the exact platform filename.
                return Release(version, filename, size, digest.removeprefix("sha256:"))
    raise InvalidRelease


def _check_url(url: str) -> None:
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.netloc not in _HOSTS:
        raise InvalidRelease


class _GitHubRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(url: str):
    _check_url(url)
    # A frozen Python installation may have no system OpenSSL certificate path.
    context = ssl.create_default_context(cafile=certifi.where())
    opener = urllib.request.build_opener(
        _GitHubRedirect(), urllib.request.HTTPSHandler(context=context)
    )
    request = urllib.request.Request(url, headers={"User-Agent": "Framesift-Update"})
    return opener.open(request, timeout=15)


def check_update(*, progress: Callable, control: JobControl) -> Release | None:
    control.check()
    with _open(LATEST) as response:
        body = response.read(_MAX_METADATA + 1)
    control.check()
    if len(body) > _MAX_METADATA:
        raise InvalidRelease
    return newer_release(
        json.loads(body), __version__, package_suffix(sys.platform, platform.machine())
    )


def download(
    release: Release, path: Path, progress: Callable[[dict], None], control: JobControl
) -> None:
    """The caller owns a private temporary directory and discards it on failure."""
    digest = hashlib.sha256()
    received = 0
    control.check()
    with _open(release.url) as response, path.open("xb") as output:
        while chunk := response.read(256 * 1024):
            control.check()
            received += len(chunk)
            if received > release.size:
                raise InvalidRelease
            digest.update(chunk)
            output.write(chunk)
            progress({"received": received, "total": release.size})
    control.check()
    if received != release.size or digest.hexdigest() != release.sha256:
        raise InvalidRelease
