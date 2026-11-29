# SYREX SIMULATE

**Virtual Xbox 360 controllers for Windows — made for gamers with PC/mobile pads.**
**شبیه‌ساز دسته‌ی Xbox 360 برای ویندوز — برای گیمرهایی که دسته‌های واقعی/موبایلی دارند.**

![SYREX SIMULATE](main_window.png)

SYREX SIMULATE reads your physical controllers (USB / wireless / phone-as-pad, anything
pygame can see) and creates **virtual Xbox 360 pads** in Windows through the ViGEmBus
driver — so games that only support Xbox 360 controllers "just work". Map up to **4
players**, remap any button/axis/hat, pick a theme, or run the whole thing in Persian.

- فارسی: [**درباره برنامه و ساختن از سورس**](#درباره-برنامه)
- English: [About & build](#what-it-does)

## What it does

- Turns any controller Windows/pygame can see into up to **4 virtual Xbox 360 pads**.
- Per-pad remapping of sticks, triggers, bumpers, face buttons, D-pad, start/back, L3/R3.
- Live deadzone and settings per player; the choice survives restarts.
- 7 accent theme presets + a custom colour wheel, dark/light modes — the theme picker is
  the coloured circles next to **START EMULATION**.
- Full **Persian** UI (right-to-left) and English UI.
- Ships as a normal Windows installer (per-user, no admin for the app itself).

## Requirements

| | |
| --- | --- |
| Runs on | **64-bit Windows 10 (version 1809 or newer) and Windows 11.** |
| Not supported | Windows 7 / 8 / 8.1, 32-bit Windows, S mode. |
| Runtime deps | **None.** Python, Qt and the Visual C++ runtime are bundled inside. |
| Driver | [ViGEmBus](https://github.com/nefarius/ViGEmBus) 1.22 — bundled and auto-installed on first run (needs admin **once**, for the driver only). |
| Unsigned build | SmartScreen / Smart App Control may warn because the app is not code-signed yet — choose *More info → Run anyway*. |

## Install (end users)

Download the latest `SYREX_Setup_x.y.z.exe` from the
[Releases](../../releases) page and run it. Your games will see the virtual pads
immediately after the first launch and driver install.

## Build from source

You need **64-bit Python 3.10–3.15** (Windows) and an internet connection for the
first build (it downloads the build-time packages). For the installer you also want
[Inno Setup](https://jrsoftware.org/isdl.php) 7 (or 6).

```bat
make_release.bat
```

The first build **downloads the ViGEmBus driver automatically** from the
official Nefarius GitHub release and verifies it by SHA-256 - you don't need
to place anything in `redist/` yourself.

Outputs land in `installer_out\`:

- `SYREX_Setup_<version>.exe` — the installer (recommended)
- `SYREX_SIMULATE_Portable_<version>.zip` — portable build

Other build options:

- `build.bat` — only the app (`dist\SYREX SIMULATE\`), no installer.
- `build_onefile.bat` — one single `.exe` (slower start, more AV false positives).

Developer run: `pip install -r requirements.txt` then `python app.py`.

## Repository layout

| File | Purpose |
| --- | --- |
| `app.py` | the whole application (PySide6 / Qt 6) |
| `fonts_data.py`, `fonts_fa_data.py` | embedded UI fonts (OFL) |
| `logo_data.py`, `app_icon_data.py`, `pad_image.py`, `app.py` internals | embedded artwork & icons |
| `SYREX.spec`, `build.bat`, `build_onefile.bat`, `make_release.bat` | PyInstaller build pipeline |
| `check_build.py` | post-build audit — fails the build if anything needed at runtime is missing |
| `make_portable.py` | creates the portable zip |
| `installer.iss` | Inno Setup installer script (blocks unsupported Windows with a clear message) |
| `redist/` | (not committed) ViGEmBus driver + license, fetched and SHA-256-verified at build time |
| `BUILD_AND_PROTECT_FA.md`, `PORTABLE_README.txt` | docs (Persian) |

## License & third parties

The code in this repository is released under the **MIT License** — see [LICENSE](LICENSE).

Everything else shipped here belongs to its own owners — see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). In short: **Qt / Qt for Python (LGPL),
PySide6 (LGPL), Vazirmatn & Chakra Petch fonts (OFL), ViGEmBus (BSD-3), vgamepad (MIT),
pygame-ce (LGPL), PyInstaller (GPLv2 + bootloader exception), Inno Setup
(free for non-commercial use; commercial users should purchase a license).**

No Eurostile/Yekan/Morabba or any other commercial font is shipped in the public build.

## Contributing

Issues and pull requests are welcome. Please keep the theme picker intact and don't
add telemetry or network calls — the app works fully offline.

## درباره برنامه

**کاری که می‌کند:** دسته‌های فیزیکی‌ات (هر چیزی که پایتون/pygame بتواند بخواند، از USB
و بی‌سیم تا موبایل) را به **دسته‌های مجازی Xbox 360** تبدیل می‌کند، تا بازی‌هایی که
فقط این دسته را می‌شناسند بفهمند. تا **۴ نفر** را نقشه‌برداری کن، هر دکمه/اهرم/hat را
remap کن، تم را عوض کن (دایره‌های رنگی کنار **START EMULATION** هستند) و اگر خواستی
صفحه را کامل فارسی کن.

**نسخه‌ی عمومی از چه چیزهایی ساخته شده:** فقط منابع آزاد — به THIRD_PARTY_NOTICES.md
نگاه کن. فونت‌های تجاری (مثل Eurostile) داخل این نسخه نیستند.

**روش نصب برای کاربر نهایی:** فایل `SYREX_Setup_x.y.z.exe` را از صفحه‌ی **Releases**
دانلود و اجرا کنید. پایتون لازم ندارید؛ همه‌چیز داخل بسته است. برای نصب درایور فقط
**یک بار** اجازه‌ی Administrator لازم است. اگر هشدار SmartScreen گرفتید: «More info ←
Run anyway». نسخه‌های قدیمی ویندوز (۷ / ۸ / ۸.۱) و ویندوز ۳۲ بیتی پشتیبانی نمی‌شوند.

**روش ساختن از سورس:** پایتون ۶۴ بیتی 3.10 تا 3.15 و اینترنت (بار اول) لازم است.
برای ساخت Setup هم [Inno Setup](https://jrsoftware.org/isdl.php) 7 یا 6.

```bat
make_release.bat
```

و خروجی‌ها در پوشه‌ی `installer_out` ساخته می‌شوند. اگر فقط خود برنامه را می‌خواهید،
`build.bat` کافی است.

**حریم خصوصی:** هیچ دیتایی از کامپیوتر شما جایی نمی‌فرستد؛ برنامه کاملاً آفلاین کار می‌کند.

**همکاری:** Issue و Pull Request خوش‌آمدند. لطفاً دایره‌های تم را سالم نگه دارید و
تله‌متری/اتصال شبکه اضافه نکنید.

## Screenshots / اسکرین‌شات‌ها

**Main window** — دسته‌ی RGB و رابط انگلیسی

![SYREX SIMULATE main window](shots%20%281%29.jpg)

**Settings** — چراغ دور دسته و نوار ARGB، زبان، بازیکنان

![SYREX SIMULATE settings – edge light and ARGB bar](shots%20%282%29.jpg)

**Settings** — بازیکنان، deadzone و دکمه‌ی INSTALL DRIVER

![SYREX SIMULATE settings – players and driver](shots%20%283%29.jpg)

**چهار بازیکن** — دسته‌ها شمارش‌شده و همه پنل‌ها یکی

![SYREX SIMULATE four players](shots%20%284%29.jpg)

**سه بازیکن** — چیدمان اختصاصی با یک دسته‌ی بزرگ

![SYREX SIMULATE three players](shots%20%285%29.jpg)

**دو بازیکن** — حالت ۲ نفره

![SYREX SIMULATE two players](shots%20%286%29.jpg)
