# DeviceCheck – Laptop Diagnostic Tool (interview task)

## Context
- Interview task for a Senior ERP Developer role at a laptop/IT refurbishing and trading company in Sharjah, UAE.
- Today they test devices by hand (speakers, every key, storage, RAM, board details) and with a tool called AIKEN, which they find slow and whose reports are unpleasant to read. They want their own diagnostic app.
- Task given: "Create an application in any stack that extracts all motherboard details and its condition, checks keyboard, touchpad and speaker condition, and gives a report. It should work on any OS or without OS."
- **Deadline: Saturday 5 December 2026, 4:30 PM (Dubai time).**
- Developer: Muhammed Arshad P P. He must be able to explain every file and every line in the interview, so simplicity beats cleverness.
- Dev machine: dual-boot laptop (Linux + Windows). The company uses Windows. Build and test on Linux first, then on Windows on the same laptop. Git is used to move code between the two.

## Honesty rules
- Never fake or hard-code hardware data. If a value can't be read, show "Not available" with the reason (e.g. "needs admin/sudo").
- The README must state exactly what was tested, where, and the known limits.
- Do not claim features that were not built. "Without OS" is a documented roadmap, not a built feature.

## Decisions (already agreed)
- **Python 3 + Flask** local web server bound to 127.0.0.1 only (no internet use). Opens the browser automatically.
- **UI: plain HTML, CSS and vanilla JavaScript** (no frontend frameworks). Same UI on every OS.
- **OS-specific hardware collectors**, chosen with `platform.system()`:
  - Linux: `/sys/class/dmi/id/*` (readable without root; serials need root), `dmidecode` (RAM slots, serials; needs sudo), `lscpu`, `lsblk`, `smartctl` (if installed), `/sys/class/power_supply/BAT*`, `lspci`, `ip link`.
  - Windows: PowerShell `Get-CimInstance` (Win32_BaseBoard, Win32_BIOS, Win32_ComputerSystem, Win32_Processor, Win32_PhysicalMemory, Win32_VideoController, Win32_NetworkAdapter), `Get-PhysicalDisk` (HealthStatus, MediaType), battery from `root\wmi` (BatteryStaticData, BatteryFullChargedCapacity, BatteryCycleCount). Parse output as JSON (`ConvertTo-Json`).
  - `psutil` for shared bits (CPU cores, total RAM, battery percent, temperatures where available).
- Every collector function returns plain dicts; wrap each in try/except so one failure never stops the scan.
- Reports saved to `reports/` as **JSON + HTML**, named `<serial>_<YYYYMMDD-HHMM>`. HTML report must print cleanly to PDF.
- Windows `.exe` built with **PyInstaller** on the Windows side of the laptop.
- Dependencies only: `flask`, `psutil`, `pyinstaller` (build only).

## Planned structure (create folders as needed)
```
devicecheck/
  app.py                 # Flask app: routes, starts server, opens browser
  config.py              # Pass/Warning/Fail thresholds (company can change)
  collectors/
    __init__.py          # picks linux or windows collector
    common.py            # psutil-based shared functions
    linux.py
    windows.py
  templates/
    index.html           # scan results + guided tests
    report.html          # final report
  static/
    css/style.css
    js/keyboard.js
    js/touchpad.js
    js/speaker.js
    js/app.js            # flow between steps, sends results to Python
  reports/               # generated (gitignored)
  samples/               # sample reports from the real laptop (Linux + Windows)
  requirements.txt
  README.md
  CLAUDE.md
```

## Report contents
1. Device summary: manufacturer, model, serial, test date/time, OS used, technician name, overall result.
2. Motherboard & BIOS: board maker, product, serial, version; BIOS vendor, version, date.
3. CPU: model, cores/threads, speed, temperature if available.
4. RAM: total; per slot size, type, speed, maker, part number.
5. Storage: model, serial, size, type (SSD/HDD/NVMe), health; Linux SMART power-on hours / reallocated sectors if available.
6. Battery: design capacity, full-charge capacity, health %, cycle count, charging status.
7. Graphics & display: GPU name, screen resolution.
8. Network: Wi-Fi / Ethernet adapters, MAC.
9. Keyboard test: on-screen layout, keys turn green when pressed; pressed/total and list of missed keys.
10. Touchpad test: grid coverage %, left click, right click, scroll.
11. Speaker test: left tone, right tone (Web Audio API, StereoPannerNode); technician marks Pass/Fail.
12. Notes & known limits.

Result rules (in config.py): battery ≥80% Pass, 60–79% Warning, <60% Fail; storage health OK = Pass; CPU temp >90°C Warning; keyboard Pass only if all keys pressed; touchpad Pass if coverage ≥90% and all clicks/scroll work. Overall: any Fail → FAIL; else any Warning or Not tested → WARNING; else PASS.

## Known limits to document in README
- Fn key is handled by the keyboard controller/firmware and never reaches the OS; test it via Fn combos.
- Windows reserves some keys (Win key, Alt+Tab, Ctrl+Alt+Del, sometimes PrintScreen) from the browser.
- Software detects symptoms, not chip-level motherboard faults; L1–L3 technicians are still needed.
- Some details need admin (Windows) or sudo (Linux).
- Virtual machines show virtual hardware.
- MacBooks: Apple Silicon can't boot a generic Linux USB; Intel Macs may lose built-in keyboard/touchpad. Needs a separate macOS script (roadmap).

## "Without OS" roadmap (README only)
- Phase 2: Linux live USB that auto-starts DeviceCheck, so it works whatever OS is installed (even a wiped/dead disk).
- Alternative: WinPE USB (familiar to a Windows team, fewer drivers/tools).
- Phase 3: send the JSON report to ERPNext against the device Serial No (grade, battery health, test results).

## Build steps (one at a time)
1. Project setup, git init, requirements.txt, Flask skeleton that opens the browser.
2. Linux collector, tested on this laptop.
3. Windows collector.
4. Index page: show scan results + keyboard test.
5. Touchpad and speaker tests.
6. Report page + save JSON/HTML.
7. Test on Windows, build .exe with PyInstaller, save sample reports.
8. README: how to run, architecture, results rules, limits, roadmap, what was tested where.
9. Final review so Arshad can explain each file.

## How to work with Arshad
- Do one step at a time. Before editing, say briefly what you will create or change.
- After each step: stop, list the files changed, explain the new code in simple words, give the command to run it, and wait for his go-ahead.
- Keep code short, readable and commented in plain English. No clever tricks or unnecessary abstraction.
- Run and test on the machine after each step and fix errors before moving on.

## Current status (updated 5 Dec 2026, on Linux)
- Steps 1–6 are done and tested on Linux (Ubuntu 24.04, ASUS VivoBook X571GT). Step 7 prep is done on Linux:
  `app.py` uses `RESOURCE_DIR` (`sys._MEIPASS` inside the .exe) for templates/static; `build.py` runs PyInstaller
  (one file, adds templates/ and static/, `--uac-admin` on Windows). A Linux build was built and tested.
- README.md is written (Step 8). Its "What was tested" Windows row says "Not tested yet" and must be updated.
- Files added beyond the planned structure: `report.py` (grading + saving), `build.py` (PyInstaller build).
- Linux runs need sudo; the app re-opens the browser as SUDO_USER. Reports go to `reports/` (gitignored).
- GitHub: https://github.com/arshadpareeth/devicecheck (personal account; never use the old "arshad-centrric" account).

## Next: Step 7 on Windows (same laptop, dual boot)
**Follow `WINDOWS_SETUP.md` (temporary checklist; delete it when Step 7 is done).**
`collectors/windows.py` has NEVER run on real Windows. It was only checked by feeding it sample PowerShell output.
Things most likely to need fixing:
- `Get-PhysicalDisk`: MediaType / BusType / HealthStatus may come back as numbers or as words (`lookup()` handles both; check).
- `root\wmi` battery classes may need admin, or may not exist on this laptop. The result must then say "Not available", not crash.
- `$bios.ReleaseDate.ToString(...)`, network type guessing (Wi-Fi vs Ethernet by name), RAM empty-slot count.
- PowerShell is started with `subprocess` + `CREATE_NO_WINDOW`; check that no console windows flash.
Steps on Windows:
1. Run as Administrator: `venv\Scripts\python app.py`, open `/api/scan`. Fix any section that shows `"error"` or wrong values.
   Compare with the Linux values in samples/ (same laptop) as a cross-check.
2. Run all 4 steps in the browser; check the Win key / PrintScreen behaviour in the keyboard test.
3. Build: `venv\Scripts\python build.py` → `dist\DeviceCheck.exe`. Test it from another folder (reports must appear next to the .exe).
4. Save a real Windows sample report (both .html and .json) to `samples/`, created by Arshad doing the real tests.
5. Update the README "What was tested" Windows row and any Windows limits found. Commit and push.
