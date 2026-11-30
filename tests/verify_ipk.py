"""Verify a webOS release IPK with Python 3, Pillow and GNU ar."""
from html.parser import HTMLParser
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tarfile

from PIL import Image


class PageAssets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script" and "src" in attrs:
            self.paths.append(attrs["src"])
        if tag == "link" and attrs.get("rel") == "stylesheet":
            self.paths.append(attrs["href"])


def verify(path):
    def member(name):
        return subprocess.check_output(["ar", "p", path, name])

    assert member("debian-binary").strip() == b"2.0"
    with tarfile.open(fileobj=BytesIO(member("data.tar.gz"))) as payload:
        names = [entry.name.removeprefix("./") for entry in payload]
        forbidden = {".git", ".github", ".gitignore", "node_modules", "tests", "dist", ".env"}
        assert not any(forbidden.intersection(Path(n).parts) for n in names)

        def read(name):
            return payload.extractfile(name).read()

        app = "usr/palm/applications/com.codex.jtvwebos/"
        meta = json.loads(read(app + "appinfo.json"))
        assets = PageAssets()
        assets.feed(read(app + meta["main"]).decode())
        for asset in assets.paths:
            assert read(app + asset), asset
        for key, size in [("icon", 80), ("largeIcon", 130)]:
            raw = read(app + meta[key])
            with Image.open(BytesIO(raw)) as image:
                image.verify()
            with Image.open(BytesIO(raw)) as image:
                image.load()
                assert image.format == "PNG" and image.size == (size, size)
                assert image.convert("RGBA").getchannel("A").getextrema() == (255, 255)
                assert image.convert("RGB").getcolors(32) is None
        service = "usr/palm/services/" + meta["id"] + ".service/"
        package = json.loads(read(service + "package.json"))
        assert package["version"] == meta["version"]
        assert read(service + package["main"]) and read(service + "hls_utils.js")
        assert json.loads(read(service + "services.json"))["id"] == package["name"]
        assert path.name == f'{meta["id"]}_{meta["version"]}_all.ipk'
    print("Verified package identity, app assets, launcher PNGs, service and archive contents.")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
