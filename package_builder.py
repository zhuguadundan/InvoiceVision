"""Build a self-contained Windows x64 zip using the CPython embeddable distribution."""
from hashlib import sha256
from pathlib import Path
from shutil import copy2, make_archive
from subprocess import run
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
URL = "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip"
DIGEST = "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3"


def build():
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=dist) as tmp:
        app = Path(tmp) / "InvoiceVision"
        runtime = app / "runtime"
        archive = Path(tmp) / "python.zip"
        with urlopen(URL, timeout=60) as response:
            archive.write_bytes(response.read())
        if sha256(archive.read_bytes()).hexdigest() != DIGEST:
            raise ValueError("Python archive checksum mismatch")
        with ZipFile(archive) as z:
            z.extractall(runtime)
        (runtime / "python312._pth").write_text("python312.zip\n.\n..\nLib/site-packages\nimport site\n")
        run(["uv", "pip", "install", "--python", str(runtime / "python.exe"),
             "--target", str(runtime / "Lib/site-packages"), "--only-binary", ":all:",
             "-r", str(ROOT / "requirements.txt")], check=True)
        for name in ("InvoiceVision.py", "main.py", "MainAction.py", "OCRInvoice.py",
                     "layout.py", "export.py", "diagnose.py", "LICENSE", "README_DEPLOYMENT.md"):
            copy2(ROOT / name, app)
        (app / "InvoiceVision.bat").write_text(
            '@echo off\ncd /d "%~dp0"\nstart "" "runtime\\pythonw.exe" main.py\n', encoding="ascii")
        run([str(runtime / "python.exe"), "-B", "diagnose.py", "--ocr"], cwd=app, check=True)
        print(make_archive(str(dist / "InvoiceVision-win64"), "zip", tmp, app.name))


if __name__ == "__main__":
    build()
