"""What differs between the download, made by package.py with PyInstaller, and a copy of the source run with Python."""
import os
import runpy
import sys
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))
HERE = Path(__file__).parent
HOST_FLAG = "--pob-host"  # the download has no separate Python, so it runs pob/host.py by calling itself with this
CERTIFICATES = ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt", "/etc/ssl/ca-bundle.pem")


def own_folder():
    """Where the download keeps the player's data. It is outside the program, because every version is a new folder."""
    home = Path.home()
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local") / "Ring of Exiles"
    if sys.platform == "darwin":
        return home / "Library" / "Application Support" / "Ring of Exiles"
    return Path(os.environ.get("XDG_DATA_HOME") or home / ".local" / "share") / "ring-of-exiles"


def data_folder():
    """The source keeps its cache folder. Without one it shares the download's data, so an AI agent sees the same setup."""
    if os.environ.get("ROE_DATA"):
        return Path(os.environ["ROE_DATA"])
    if FROZEN or (own_folder().is_dir() and not (HERE / "cache").is_dir()):
        return own_folder()
    return HERE / "cache"


def restore_library_path():
    """PyInstaller points this at our own libraries on Linux. A browser or LuaJIT started from here must not load those."""
    before = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
    os.environ.pop("LD_LIBRARY_PATH", None)
    if before:
        os.environ["LD_LIBRARY_PATH"] = before


def prepare():
    """Call first. In the download, this also takes over when it was started only to run Path of Building's calculator."""
    if not FROZEN:
        return
    if sys.platform.startswith("linux"):
        restore_library_path()
    if sys.platform != "win32" and not os.environ.get("SSL_CERT_FILE"):  # Python looks where the build machine kept these
        found = next((x for x in CERTIFICATES if os.path.exists(x)), None)
        if found:
            os.environ["SSL_CERT_FILE"] = found
    if sys.argv[1:2] == [HOST_FLAG]:
        script, sys.argv = sys.argv[2], sys.argv[2:]
        runpy.run_path(script, run_name="__main__")
        sys.exit(0)
