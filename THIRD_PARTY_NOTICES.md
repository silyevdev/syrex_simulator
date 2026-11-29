# Third-party notices / مجوزها و منابع شخص ثالث

SYREX SIMULATE itself is MIT-licensed (see [LICENSE](LICENSE)). Everything it
ships with belongs to its own owners. This file lists them with their licenses.

## Fonts (embedded in `fonts_data.py`, `fonts_fa_data.py`)

| Font | Use | License | Source |
| --- | --- | --- | --- |
| Vazirmatn (Regular/Bold/Black) | Persian UI text | SIL Open Font License 1.1 | https://github.com/rastikerdar/vazirmatn |
| Chakra Petch Bold | Latin / brand UI text | SIL Open Font License 1.1 | https://github.com/google/fonts/tree/main/ofl/chakrapetch |

OFL 1.1 text: https://openfontlicense.org/

The public build embeds **no commercial fonts** (no Eurostile, no Yekan Bakh,
no Morabba). Anyone bundling their own commercial fonts must respect those
licenses — the embedded-font modules are plain base64 and are replaced per
license at your own responsibility.

## Driver

| Component | Use | License | Source |
| --- | --- | --- | --- |
| ViGEmBus 1.22.0 (downloaded into `redist/` at build time; not committed to git; SHA-256-verified) | kernel-mode virtual gamepad bus | BSD 3-Clause | https://github.com/nefarius/ViGEmBus |

The build downloads the driver from the official GitHub release and fetches its
BSD-3 license text automatically (byte-identical to the one that used to be in
`redist/`). You may redistribute the signed driver binary together with its
license — and the license text lands in `redist/` next to it at build time.

## Libraries (downloaded at build time via pip / installed separately)

| Component | License | Source |
| --- | --- | --- |
| Qt 6 / Qt for Python (PySide6, shiboken6) | LGPL-3.0 (dynamic linking; PyInstaller ships the Qt DLLs unmodified) | https://pypi.org/project/PySide6/ · https://www.qt.io/ |
| Python | PSF License | https://www.python.org/ |
| vgamepad | MIT | https://pypi.org/project/vgamepad/ |
| pygame / pygame-ce | LGPL 2.1 | https://pypi.org/project/pygame-ce/ |
| PyInstaller | GPLv2 with bootloader exception | https://pyinstaller.org/ |

Note on LGPL: the app is built with PyInstaller's onedir mode, which ships
PySide6/shiboken6 as separate unmodified shared libraries next to the
executable — consistent with LGPL-3.0 for unmodified binary distribution.
If you modify Qt itself, your modifications to Qt must also remain available
under the LGPL.

## Installer builder

| Component | License |
| --- | --- |
| Inno Setup (used to build the Setup.exe; not redistributed with it) | Free for **non-commercial** use; for commercial use purchase a license: https://jrsoftware.org/inno-setup/purchase |

## The opposite direction

These files are *not* yours to ignore: keep this file intact and keep
`redist/ViGEmBus_LICENSE.txt` in place when re-distributing.
