SYREX SIMULATE - نسخه‌ی پرتابل (بدون نصب)
=========================================

۱) اول کل فایل zip را Extract کنید (روی zip کلیک راست ← Extract All).
   برنامه را از داخل خود zip اجرا نکنید؛ در آن حالت باز نمی‌شود.

۲) پوشه‌ی «SYREX SIMULATE» را هر جا خواستید بگذارید (مثلاً Desktop یا D:\Games)
   و فایل «SYREX SIMULATE.exe» را اجرا کنید.
   مهم: فقط فایل exe را تنها جای دیگری (مثلاً Desktop) کپی نکنید. exe بدون پوشه‌ی
   _internal کنارش باز نمی‌شود و خطای «Failed to load Python DLL» می‌دهد
   (این خطا ربطی به نصب پایتون ندارد؛ پایتون لازم نیست).
   برای آیکون روی Desktop: روی exe کلیک راست ← Send to ← Desktop (create shortcut)
   (در ویندوز ۱۱ اول Show more options را بزنید).

۳) دسته‌های مجازی به درایور ViGEmBus نیاز دارند (فقط یک بار برای هر کامپیوتر).
   اگر برنامه نوشت «درایور ViGEmBus پیدا نشد»:
     فایل driver\ViGEmBus_1.22.0_x64_x86_arm64.exe را اجرا کنید
     (یا داخل برنامه: تنظیمات ← نصب درایور)
   و بعد دوباره «شروع شبیه‌سازی» را بزنید.

۴) تنظیمات کنار همین exe ذخیره می‌شود (فایل syrex_simulate_config.json).
   اگر پوشه قابل نوشتن نباشد، در %APPDATA%\SYREX SIMULATE ذخیره می‌شود.
   برای آپدیت: نسخه‌ی جدید را Extract کنید و این فایل را از پوشه‌ی قبلی کنارش کپی کنید.

۵) اگر ویندوز پیام آبی «Windows protected your PC» نشان داد:
   More info ← Run anyway

نیازمندی: ویندوز ۱۰ (نسخه‌ی 1809 یا جدیدتر) یا ویندوز ۱۱، ۶۴ بیتی.
نصب پایتون یا هیچ برنامه‌ی دیگری لازم نیست؛ همه‌چیز داخل همین پوشه است.
راه ساده‌تر: نسخه‌ی نصبی (SYREX_Setup) همه‌ی این کارها، از جمله نصب درایور، را خودش انجام می‌دهد.


SYREX SIMULATE - portable version (no installation)
===================================================

1) Extract the whole zip first (right-click the zip > Extract All).
   Do not run the program from inside the zip - it will not start.

2) Put the "SYREX SIMULATE" folder anywhere (e.g. Desktop or D:\Games)
   and run "SYREX SIMULATE.exe".
   Important: do not copy only the exe somewhere else (e.g. the Desktop).
   Without the _internal folder next to it, it shows "Failed to load Python DLL"
   (that has nothing to do with Python - Python is not needed).
   For a Desktop icon: right-click the exe > Send to > Desktop (create shortcut)
   (Windows 11: click Show more options first).

3) The virtual controllers need the ViGEmBus driver (once per PC).
   If the app says "ViGEmBus driver not found":
     run driver\ViGEmBus_1.22.0_x64_x86_arm64.exe
     (or in the app: Settings > INSTALL DRIVER)
   then press START EMULATION again.

4) Settings are saved next to the exe (syrex_simulate_config.json),
   or in %APPDATA%\SYREX SIMULATE if that folder is read-only.
   To update: extract the new version and copy this file into it.

5) If Windows shows "Windows protected your PC":
   More info > Run anyway

Requires 64-bit Windows 10 (version 1809 or newer) or Windows 11.
No Python or anything else needs to be installed - it is all in this folder.
Easier: the installer (SYREX_Setup) does all of this for you, driver included.
