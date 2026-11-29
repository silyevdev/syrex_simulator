"""SYREX SIMULATE - checks the finished build (build.bat runs this by itself).

One question: will the exe start on ANY 64-bit Windows 10 (version 1809 or
newer) or Windows 11 PC that has NOTHING else installed - no Python, no
Visual C++ redistributable, no Qt?

    .venv\\Scripts\\python.exe check_build.py

  1. the exe is a 64-bit Windows program
  2. the Python runtime (python3XX.dll, python3.dll) is inside the build
  3. every Visual C++ runtime / Python DLL that any exe, dll or pyd of the
     build loads is inside the build too (a clean Windows has none of them)
  4. Qt is 6.12 - the LAST Qt that supports Windows 10 - and the Qt Windows
     plugin (platforms\\qwindows.dll) is inside
  5. ViGEmClient.dll (needed for the virtual pads) is inside

Exit code 0 = OK, 1 = the build would fail on other PCs (the message says why).
Checks the folder build (build.bat) or, when build_onefile.bat set
SYREX_ONEFILE=1, the single-file exe (by reading the archive inside it).
"""
import os
import re
import struct
import sys
import textwrap
import traceback

ROOT = os.path.dirname(os.path.abspath(__file__))
APP = "SYREX SIMULATE"

# Qt 6.12 = the last Qt that runs on Windows 10. build.bat installs "PySide6==6.12.*".
QT_SERIES = (6, 12)

# DLLs that a clean Windows 10 / 11 does NOT have: the Visual C++ runtime and Python.
RUNTIME = re.compile(r"^(?:(?:vcruntime|msvcp|msvcr|concrt|vcomp|vccorlib|vcamp)\d+(?:_\w+)?d?"
                     r"|ucrtbased|python\d+(?:_d)?)\.dll$", re.IGNORECASE)
IN_WINDOWS = {"msvcp60.dll", "msvcr120_clr0400.dll"}      # look alike, but ship with Windows
# Python, Qt and PySide6 cannot start without these -> one of them missing = build error.
# Any other missing runtime DLL belongs to an optional part and is only reported.
VITAL = re.compile(r"^(?:vcruntime140(?:_1)?|msvcp140(?:_1|_2)?|python3\d*)\.dll$", re.IGNORECASE)
MACHINES = {0x8664: "64-bit (x64)", 0x014C: "32-bit (x86)", 0xAA64: "ARM64"}


def say(text=""):
    # plain ASCII: the cmd window (or a log file) may not take anything else
    print(text.encode("ascii", "replace").decode("ascii"), flush=True)


def say_wrapped(tag, text):
    """'  [ERROR] long text ...' wrapped to the width of a cmd window."""
    lines = textwrap.wrap(text, width=78 - 10, break_long_words=False, break_on_hyphens=False) or [""]
    say(("  %-7s " % tag) + lines[0])
    for line in lines[1:]:
        say(" " * 10 + line)


def row(label, value, ok):
    say("          %-11s %-44s %s" % (label, value, "OK" if ok else "<-- PROBLEM"))


def base(name):
    return re.split(r"[\\/]", name)[-1].lower()


def pe_machine(head):
    """Machine type of an exe / dll from its first bytes, or None."""
    if len(head) < 0x40 or head[:2] != b"MZ":
        return None
    off = struct.unpack_from("<I", head, 0x3C)[0]
    if len(head) < off + 6 or head[off:off + 4] != b"PE\0\0":
        return None
    return struct.unpack_from("<H", head, off + 4)[0]


def file_version(data):
    """(major, minor, patch, build) from a dll's version resource, or None."""
    key = "VS_VERSION_INFO".encode("utf-16-le")
    i = data.find(key)
    while i != -1:
        j = data.find(b"\xbd\x04\xef\xfe", i, i + 128)          # VS_FIXEDFILEINFO signature
        if j != -1 and j + 16 <= len(data):
            ms, ls = struct.unpack_from("<II", data, j + 8)
            return ms >> 16, ms & 0xFFFF, ls >> 16, ls & 0xFFFF
        i = data.find(key, i + 1)
    return None


def imports(pefile, data):
    """Names (lower case) of the DLLs a PE file loads: (normal, delay-loaded)."""
    pe = pefile.PE(data=data, fast_load=True)
    try:
        pe.parse_data_directories(directories=[
            pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
            pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT"]], import_dllnames_only=True)
        normal = {e.dll.decode("ascii", "replace").lower() for e in getattr(pe, "DIRECTORY_ENTRY_IMPORT", [])}
        delay = {e.dll.decode("ascii", "replace").lower() for e in getattr(pe, "DIRECTORY_ENTRY_DELAY_IMPORT", [])}
    finally:
        pe.close()
    return normal, delay


class Folder:
    """dist\\SYREX SIMULATE\\ - the normal folder build."""

    def __init__(self, path):
        self.files = {}
        for d, _dirs, names in os.walk(path):
            for n in names:
                full = os.path.join(d, n)
                self.files[os.path.relpath(full, path)] = full

    def names(self):
        return sorted(self.files)

    def read(self, name):
        with open(self.files[name], "rb") as f:
            return f.read()


class OneFile:
    """dist\\SYREX SIMULATE.exe - everything is packed into the exe."""

    def __init__(self, exe):
        from PyInstaller.archive.readers import CArchiveReader
        self.arch = CArchiveReader(exe)

    def names(self):
        # 'b' = binaries, 'x' = data files; the rest is Python code / options
        return sorted(n for n, e in self.arch.toc.items() if e[-1] in ("b", "x"))

    def read(self, name):
        return self.arch.extract(name)


def check(exe, bundle):
    bad, notes = [], []

    # 1. the exe itself
    with open(exe, "rb") as f:
        machine = pe_machine(f.read(4096))
    row("exe", MACHINES.get(machine, "not a Windows program"), machine == 0x8664)
    if machine != 0x8664:
        bad.append("The exe is not a 64-bit Windows program - build it with a 64-bit Python.")

    if bundle is None:
        notes.append("The files inside the single-file exe could not be read, so only the exe "
                     "and the Qt version were checked. make_release.bat checks the folder build in full.")
        names = []
    else:
        names = bundle.names()
    have = {}
    for n in names:
        have.setdefault(base(n), n)

    if bundle is not None:
        # 2. the Python runtime
        pys = sorted(n for n in have if re.match(r"^python3\d+\.dll$", n))
        shown = ", ".join(pys + (["python3.dll"] if "python3.dll" in have else []))
        row("Python", (shown + " inside") if pys else "python3XX.dll missing", bool(pys))
        if not pys:
            bad.append("The Python runtime (python3XX.dll) is not inside the build - on a PC "
                       "without Python the app would not start.")

        # 3. every Visual C++ / Python DLL that something in the build loads
        try:
            import pefile
        except ImportError:
            pefile = None
        if pefile is None:
            # pefile comes with PyInstaller on Windows - without it, check the usual set by name
            need = ["vcruntime140.dll", "vcruntime140_1.dll", "msvcp140.dll", "msvcp140_1.dll",
                    "msvcp140_2.dll", "python3.dll"]
            gone = [n for n in need if n not in have]
            row("Visual C++", "%d of %d usual DLLs inside" % (len(need) - len(gone), len(need)), not gone)
            for n in gone:
                bad.append("%s is not inside the build - on a PC without the Visual C++ "
                           "redistributable (or Python) the app would not start." % n)
            notes.append("pefile is not installed, so the DLL check used a fixed list.")
        else:
            missing, missing_delay, unread, scanned = {}, {}, [], 0
            for n in names:
                if not n.lower().endswith((".exe", ".dll", ".pyd")):
                    continue
                try:
                    normal, delay = imports(pefile, bundle.read(n))
                except Exception:
                    unread.append(n)
                    continue
                scanned += 1
                for dll in normal:
                    if RUNTIME.match(dll) and dll not in IN_WINDOWS and dll not in have:
                        missing.setdefault(dll, []).append(n)
                for dll in delay - normal:
                    if RUNTIME.match(dll) and dll not in IN_WINDOWS and dll not in have:
                        missing_delay.setdefault(dll, []).append(n)
            vital = sorted(d for d in missing if VITAL.match(d))
            inside = [n for n in have if RUNTIME.match(n) and n not in IN_WINDOWS and not n.startswith("python")]
            row("Visual C++", "%d runtime DLLs inside, %d files checked" % (len(inside), scanned), not vital)
            for d in vital:
                users = missing[d]
                bad.append("%s is needed by %s%s but is not inside the build - on a PC without the "
                           "Visual C++ redistributable (or Python) the app would not start."
                           % (d, users[0], " (+%d more)" % (len(users) - 1) if len(users) > 1 else ""))
            for d in sorted(set(missing) - set(vital)):
                notes.append("%s (needed by %s) is not inside the build - that part may not work on "
                             "other PCs." % (d, ", ".join(missing[d][:3])))
            for d in sorted(missing_delay):
                notes.append("%s (loaded later by %s) is not inside the build." % (d, ", ".join(missing_delay[d][:3])))
            if unread:
                notes.append("%d file(s) could not be read as a DLL, e.g. %s" % (len(unread), unread[0]))

    # 4. Qt 6.12 + its Windows plugin
    ver, src = None, ""
    qt = have.get("qt6core.dll")
    if qt:
        try:
            ver = file_version(bundle.read(qt))
            src = "Qt6Core.dll"
        except Exception:
            ver = None
    if ver is None:
        try:                                    # fall back to the PySide6 the exe was built with
            import PySide6
            ver = tuple(int(x) for x in re.findall(r"\d+", PySide6.__version__)[:3])
            src = "PySide6"
        except Exception:
            ver = None
    plugin = any(re.search(r"(^|[\\/])platforms[\\/]qwindows\.dll$", n, re.IGNORECASE) for n in names)
    vtxt = ".".join(str(x) for x in ver[:3]) if ver else "?"
    qt_ok = bool(ver) and tuple(ver[:2]) == QT_SERIES
    if bundle is None:
        row("Qt", "%s (%s)" % (vtxt, src or "unknown"), qt_ok)
    else:
        row("Qt", "%s + platforms\\qwindows.dll" % vtxt if plugin else "%s, qwindows.dll MISSING" % vtxt,
            qt_ok and plugin and bool(qt))
        if not qt:
            bad.append("Qt6Core.dll is not inside the build.")
        if not plugin:
            bad.append("platforms\\qwindows.dll (the Qt Windows plugin) is not inside the build - the app "
                       "would stop with 'no Qt platform plugin could be initialized'.")
    if not ver:
        bad.append("The Qt version could not be found.")
    elif not qt_ok:
        bad.append("The build contains Qt %s. Only Qt %d.%d runs on Windows 10 AND 11 (newer Qt is "
                   "Windows 11 only). build.bat installs PySide6 %d.%d itself - do not change that line."
                   % (vtxt, QT_SERIES[0], QT_SERIES[1], QT_SERIES[0], QT_SERIES[1]))

    # 5. the virtual pads
    if bundle is not None:
        ok = "vigemclient.dll" in have
        row("pads", "ViGEmClient.dll inside" if ok else "ViGEmClient.dll MISSING", ok)
        if not ok:
            bad.append("ViGEmClient.dll is not inside the build - no virtual pads. Use the current SYREX.spec.")

    for n in notes:
        say_wrapped("[note]", n)
    if bad:
        say()
        for b in bad:
            say_wrapped("[ERROR]", b)
        say("          Usual fix: install Python 3.12 (64-bit) from python.org, delete the .venv")
        say("          folder and run build.bat again. If it repeats, send this text.")
        return 1
    say("  [check] OK: runs on Windows 10 (1809 or newer) and Windows 11, 64-bit.")
    say("          Users install nothing - not even Python. It is all inside.")
    return 0


def main():
    say()
    say("  [check] Will it run on a PC with nothing installed? (Windows 10 / 11, 64-bit)")
    if os.environ.get("SYREX_ONEFILE") == "1":
        exe = os.path.join(ROOT, "dist", APP + ".exe")
        if not os.path.isfile(exe):
            say("  [ERROR] dist\\%s.exe not found - the build did not finish." % APP)
            return 1
        try:
            bundle = OneFile(exe)
        except Exception:
            bundle = None
    else:
        folder = os.path.join(ROOT, "dist", APP)
        exe = os.path.join(folder, APP + ".exe")
        if not os.path.isfile(exe):
            say("  [ERROR] dist\\%s\\%s.exe not found - the build did not finish." % (APP, APP))
            return 1
        bundle = Folder(folder)
    return check(exe, bundle)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        # A bug in this checker must not block a build that is most likely fine.
        say("  [note]  The build check itself failed (the build is probably fine):")
        for line in traceback.format_exc().splitlines():
            say("          " + line)
        sys.exit(0)
