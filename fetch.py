"""Fetch only the pinned official Harbor 85 kit. Never execute or install it."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
from zipfile import ZipFile

URL = "https://glyphs.maxbridgland.com/neuron/harbor/Neuron-Harbor.zip"
ARCHIVE = "02eaebb867b5f713a893039338c5f9c264a87cdacad8bb18bb9b8e453b4cb31b"
FONT = "d8a266adb5b3a3e24e7b277065dd559819b1e033d2cd4b8a2775ede81485ae9e"
PATH = Path("kit/Neuron-Harbor.ttf")


def check(data, digest):
    if sha256(data).hexdigest() != digest:
        raise SystemExit("Unexpected SHA-256. Check the upstream version before continuing.")


if __name__ == "__main__":
    if PATH.exists():
        check(PATH.read_bytes(), FONT)
        print("Pinned font is already present.")
        raise SystemExit(0)
    data = subprocess.check_output(["curl", "-fsSL", "--proto", "=https",
                                    "--max-time", "90", "--max-filesize", "24000000", URL])
    check(data, ARCHIVE)
    with ZipFile(BytesIO(data)) as archive:
        check(archive.read(PATH.name), FONT)
        PATH.parent.mkdir(exist_ok=False)
        archive.extractall(PATH.parent)
    print("Verified Harbor 85. Keep the kit and its credits together in kit/.")
