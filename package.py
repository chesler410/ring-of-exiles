"""Builds the download for the system this runs on, starts it, checks that it answers, and zips it into dist/.

Needs: pip install pyinstaller pillow. A build only works for the system it was made on, so .github/workflows/release.yml runs this on all three.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import server

HERE = Path(__file__).parent
NAME = "Ring of Exiles"
SYSTEM = {"win32": "Windows", "darwin": "Mac"}.get(sys.platform, "Linux")


def program(dist):
    return dist / {"Windows": f"{NAME}/{NAME}.exe", "Mac": f"{NAME}.app/Contents/MacOS/{NAME}", "Linux": f"{NAME}/{NAME}"}[SYSTEM]


def check(path):
    """Start the finished program with empty data on a spare port. /api/state downloads game tables, so this also proves https works."""
    with socket.create_server(("127.0.0.1", 0)) as free:
        port = free.getsockname()[1]
    address = f"http://127.0.0.1:{port}"
    # Temp cleanup may trip over a file Windows still holds for a moment.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        data = Path(folder) / "data"
        running = subprocess.Popen([str(path), "--no-browser"], env={**os.environ, "ROE_PORT": str(port), "ROE_DATA": str(data)}, cwd=folder)
        try:
            for _ in range(60):
                try:
                    page = urllib.request.urlopen(address + "/", timeout=5).read().decode()
                    break
                except OSError:
                    if running.poll() is not None:
                        sys.exit(f"The program stopped by itself, exit code {running.returncode}.")
                    time.sleep(0.5)
            else:
                sys.exit("The program did not answer within 30 seconds.")
            assert "<title>Ring of Exiles" in page
            for name in server.FILES:
                assert urllib.request.urlopen(address + name, timeout=10).status == 200, name
            state = json.load(urllib.request.urlopen(address + "/api/state", timeout=120))
            assert "characters" in state
            assert json.load(urllib.request.urlopen(address + "/api/setup", timeout=60))["packaged"] is True
            assert json.load(urllib.request.urlopen(address + "/api/credits", timeout=10))
            assert list(data.glob("gamedata-*.json")), "the data folder was not used"
            quit_it = urllib.request.Request(address + "/api/quit", data=b"{}", headers={"Content-Type": "application/json"})
            urllib.request.urlopen(quit_it, timeout=10).close()
            code = running.wait(20)
            assert code == 0, f"exit code {code} after Stop"
        finally:
            if running.poll() is None:
                running.kill()
    print(f"Checked: {path.name} starts, serves its files, downloads over https, and stops.")


def pack(dist):
    out = dist / f"Ring-of-Exiles-{SYSTEM}.zip"
    out.unlink(missing_ok=True)
    if SYSTEM == "Mac":  # keeps the links and signature inside the app, which a plain zip breaks
        subprocess.run(["ditto", "-c", "-k", "--keepParent", str(dist / f"{NAME}.app"), str(out)], check=True)
    else:
        shutil.make_archive(str(out.with_suffix("")), "zip", dist, NAME)
    print(f"{out.name}: {out.stat().st_size / 1e6:.1f} MB, version {server.VERSION}")


def main():
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN", "ring-of-exiles.spec"], cwd=HERE, check=True)
    check(program(HERE / "dist"))
    pack(HERE / "dist")


if __name__ == "__main__":
    main()
