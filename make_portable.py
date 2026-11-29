"""SYREX SIMULATE - packs the PORTABLE zip (runs without installing).

    .venv\\Scripts\\python.exe make_portable.py        (make_release.bat calls this)

Input    dist\\SYREX SIMULATE\\           the normal folder build from build.bat
         redist\\ViGEmBus_*.exe           official ViGEmBus driver setup (+ licence)
         PORTABLE_README.txt             instructions for the user
Output   installer_out\\SYREX_SIMULATE_Portable_<version>.zip

Inside the zip everything sits in ONE folder, "SYREX SIMULATE\\", so extracting it
never scatters files over the user's Downloads folder:

    SYREX SIMULATE\\SYREX SIMULATE.exe
    SYREX SIMULATE\\_internal\\...                 (the app's dlls / Qt / pygame)
    SYREX SIMULATE\\driver\\ViGEmBus_1.22.0_x64_x86_arm64.exe  (+ licence)
    SYREX SIMULATE\\README_FIRST.txt

Never packed: settings / log that a test run may have left in dist\\ (the user would
start with the developer's settings), and stray .py files next to the exe.
The version comes from version_info.txt (ProductVersion) - the same number the exe
and the installer show.
"""
import glob
import hashlib
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
APP = "SYREX SIMULATE"
SRC = os.path.join(ROOT, "dist", APP)
OUT_DIR = os.path.join(ROOT, "installer_out")
REDIST = os.path.join(ROOT, "redist")
README = os.path.join(ROOT, "PORTABLE_README.txt")
NEVER = {"syrex_simulate_config.json", "syrex_pad_config.json", "syrex_log.txt", ".syrex_write_test"}


def fail(msg):
    print("\n  [ERROR] " + msg + "\n")
    sys.exit(1)


def version():
    try:
        with open(os.path.join(ROOT, "version_info.txt"), encoding="utf-8") as f:
            txt = f.read()
    except OSError:
        fail("version_info.txt not found next to make_portable.py")
    m = re.search(r"""StringStruct\(\s*["']ProductVersion["']\s*,\s*["']([^"']+)["']""", txt)
    if not m:
        fail("no ProductVersion in version_info.txt")
    return m.group(1).strip()


def main():
    exe = os.path.join(SRC, APP + ".exe")
    if not os.path.isfile(exe):
        fail("dist\\%s\\%s.exe not found - run build.bat first (the normal folder build, "
             "not build_onefile.bat)." % (APP, APP))
    if not glob.glob(os.path.join(SRC, "**", "ViGEmClient.dll"), recursive=True):
        fail("ViGEmClient.dll is missing from dist\\%s - rebuild with the current SYREX.spec." % APP)
    drivers = sorted(glob.glob(os.path.join(REDIST, "ViGEmBus*.exe")))
    if not drivers:
        fail("redist\\ViGEmBus_1.22.0_x64_x86_arm64.exe is missing (official ViGEmBus setup).")
    licence = os.path.join(REDIST, "ViGEmBus_LICENSE.txt")
    if not os.path.isfile(licence):
        fail("redist\\ViGEmBus_LICENSE.txt is missing (it has to ship with the driver).")
    if not os.path.isfile(README):
        fail("PORTABLE_README.txt is missing.")

    ver = version()
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, "SYREX_SIMULATE_Portable_%s.zip" % ver)
    tmp = out + ".part"

    count, skipped = 0, []
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for root, dirs, files in os.walk(SRC):
            dirs.sort()
            top = os.path.normcase(root) == os.path.normcase(SRC)
            for name in sorted(files):
                low = name.lower()
                if low in NEVER or (top and low.endswith((".py", ".pyc"))):
                    skipped.append(os.path.relpath(os.path.join(root, name), SRC))
                    continue
                full = os.path.join(root, name)
                z.write(full, APP + "/" + os.path.relpath(full, SRC).replace(os.sep, "/"))
                count += 1
        drv = drivers[-1]
        z.write(drv, APP + "/driver/" + os.path.basename(drv))
        z.write(licence, APP + "/driver/ViGEmBus_LICENSE.txt")
        z.write(README, APP + "/README_FIRST.txt")
        count += 3
    if os.path.exists(out):
        os.remove(out)
    os.replace(tmp, out)

    with open(out, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    print("  portable zip : %s" % out)
    print("  files        : %d   size: %.1f MB" % (count, os.path.getsize(out) / 1048576.0))
    print("  SHA-256      : %s" % digest)
    if skipped:
        print("  left out     : " + ", ".join(skipped))


if __name__ == "__main__":
    main()
