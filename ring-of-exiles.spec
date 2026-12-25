# How PyInstaller builds the download. Run package.py, which uses this file.
import sys
from pathlib import Path

sys.path.insert(0, SPECPATH)
import server

NAME = "Ring of Exiles"
data = [("index.html", "."), ("*.js", "."), ("credits.json", "."), ("fellowship.json", "."), ("LICENSE", "."), ("icon.png", "."), ("pob", "pob"), ("sounds/*.mp3", "sounds")]
# Python itself is inside the download, so its licence has to be too.
base = Path(sys.base_prefix)
python = [p for p in (base / "LICENSE.txt", base / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "LICENSE.txt") if p.is_file()]
if not python:
    raise SystemExit("Python's licence file was not found, and the download needs it.")
# Not "python": the Mac build has a file called Python in the same place, and its disk ignores upper and lower case.
data.append((str(python[0]), "python-licence"))

a = Analysis(["server.py"], datas=data, hiddenimports=["ctypes"], excludes=["tkinter", "unittest", "pydoc"])
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name=NAME, console=False, icon="icon.png", upx=False)
folder = COLLECT(exe, a.binaries, a.datas, name=NAME, upx=False)
if sys.platform == "darwin":
    # LSUIElement: no Dock icon, because the page in the browser is the whole interface
    BUNDLE(folder, name=NAME + ".app", icon="icon.png", bundle_identifier="io.github.chesler410.ring-of-exiles", version=server.VERSION,
           info_plist={"LSUIElement": True})
