"""Build a portable Windows x64 app with the embedded Python and app-local VC++ runtime."""
import os
from hashlib import sha256
from pathlib import Path
from shutil import copy2, make_archive, which
from subprocess import check_output, run
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

from PIL import Image
from PyQt5.QtWidgets import QApplication

from design import LOGO, vector

ROOT = Path(__file__).resolve().parent
URL = "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip"
DIGEST = "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3"


def build_launcher(app):
    vswhere = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio/Installer/vswhere.exe"
    vs = check_output([vswhere, "-latest", "-products", "*", "-requires",
                       "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property",
                       "installationPath", "-utf8"], encoding="utf-8").strip()
    work = app.parent
    qt = QApplication([])
    vector(LOGO, 128, 128).save(str(work / "icon.png"))
    with Image.open(work / "icon.png") as image:
        image.save(work / "app.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
    qt.quit()
    (work / "app.rc").write_text('1 ICON "app.ico"\n', encoding="ascii")
    copy2(ROOT / "launcher.c", work)
    setup = Path(vs) / "VC/Auxiliary/Build/vcvars64.bat"
    build = work / "compile.cmd"
    build.write_text(f'@call "{setup}" || exit /b 1\nrc /nologo app.rc || exit /b 1\n'
                     'cl /nologo /utf-8 /O1 /MT launcher.c app.res user32.lib shlwapi.lib '
                     '/link /subsystem:windows /out:InvoiceVision.exe\n', encoding="mbcs")
    run(["cmd.exe", "/d", "/c", build.name], cwd=work, check=True)
    copy2(work / "InvoiceVision.exe", app)
    crt = max(Path(vs).glob("VC/Redist/MSVC/*/x64/Microsoft.VC*.CRT"),
              key=lambda p: tuple(map(int, p.parents[1].name.split("."))))
    for dll in crt.glob("*.dll"):
        copy2(dll, app / "runtime")


def include(path):
    # Only ship the Qt widgets, SVG renderer and native Windows integration we use.
    if path.startswith("PyQt5/"):
        return path in {
            "PyQt5/__init__.py", "PyQt5/sip.cp312-win_amd64.pyd",
            "PyQt5/Qt5/plugins/platforms/qwindows.dll",
            "PyQt5/Qt5/plugins/styles/qwindowsvistastyle.dll",
        } or any(path in (f"PyQt5/Qt{part}.pyd", f"PyQt5/Qt5/bin/Qt5{part}.dll")
                 for part in ("Core", "Gui", "Widgets", "Svg"))
    # PDF layout models and the video and AVIF codecs are outside the supported input formats.
    return not (path.startswith(("pymupdf/layout/", "pymupdf/mupdf-devel/", "cv2/opencv_videoio_",
                                 "PIL/_avif.", "bin/")) or path == "onnxruntime/capi/onnxruntime.dll"
                or "/tests/" in path or path.endswith((".pyi", ".pyc")))


def build():
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=dist) as tmp:
        work = Path(tmp)
        app = work / "InvoiceVision"
        runtime = app / "runtime"
        archive = work / "python.zip"
        with urlopen(URL, timeout=60) as response:
            archive.write_bytes(response.read())
        if sha256(archive.read_bytes()).hexdigest() != DIGEST:
            raise ValueError("Python archive checksum mismatch")
        with ZipFile(archive) as z:
            z.extractall(runtime)
        (runtime / "python312._pth").write_text("python312.zip\n.\nLib/site-packages\nimport site\n")
        build_launcher(app)
        deps = work / "deps"
        run(["uv", "pip", "install", "--python", str(runtime / "python.exe"),
             "--target", str(deps), "--only-binary", ":all:", "-r", str(ROOT / "requirements.txt")],
            check=True)

        for file in deps.rglob("*"):
            relative = file.relative_to(deps)
            if file.is_file() and include(relative.as_posix()):
                target = runtime / "Lib/site-packages" / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                copy2(file, target)
        for name in ("InvoiceVision.py", "main.py", "MainAction.py", "OCRInvoice.py",
                     "layout.py", "export.py", "diagnose.py", "design.py"):
            copy2(ROOT / name, runtime)
        for name in ("LICENSE", "README_DEPLOYMENT.md"):
            copy2(ROOT / name, app)
        env = {"SystemRoot": os.environ["SystemRoot"], "PATH": os.environ["SystemRoot"] + r"\System32",
               "TEMP": tmp, "TMP": tmp, "USERPROFILE": tmp}
        run([str(runtime / "python.exe"), "-I", "-B", "diagnose.py", "--ocr"],
            cwd=runtime, env=env, check=True, timeout=90)
        run([str(runtime / "python.exe"), "-I", "-B", "-m", "unittest", "discover",
             "-s", str(ROOT / "tests")], cwd=runtime, env=env, check=True, timeout=240)
        zip_path = Path(make_archive(str(work / "InvoiceVision-win64"), "zip", work, app.name))
        print(zip_path.replace(dist / zip_path.name))

        seven = Path(which("7z.exe") or Path(os.environ["ProgramFiles"]) / "7-Zip/7z.exe")
        if seven.is_file() and seven.with_name("7z.sfx").exists():
            copy2(seven.with_name("License.txt"), app / "7-Zip-LICENSE.txt")
            exe = work / "InvoiceVision-win64-Extract.exe"
            run([str(seven), "a", "-t7z", "-mx=9", "-mmt=4", "-sfx7z.sfx",
                 str(exe), app.name], cwd=work, check=True)
            print(exe.replace(dist / exe.name))


if __name__ == "__main__":
    build()
