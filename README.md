# DeviceCheck – Laptop Diagnostic Tool

DeviceCheck reads a laptop's hardware details, guides a technician through keyboard,
touchpad and speaker tests, and produces a clear **PASS / WARNING / FAIL** report
(HTML that prints to PDF, plus JSON for other systems).

It runs as a small local web app. A Python program reads the hardware, and the
browser shows the screens and runs the interactive tests. The server listens on
`127.0.0.1` only, so nothing on the network can reach it, and it never uses the internet.

---

## What it checks

| Area | Details |
|---|---|
| Device | Manufacturer, model, serial number |
| Motherboard & BIOS | Board maker, product, version, serial; BIOS vendor, version, date |
| CPU | Model, cores/threads, speed, temperature (Linux) |
| RAM | Total installed and usable; each slot: size, type, speed, maker, part number, serial; empty slots |
| Storage | Model, serial, size, type (NVMe / SSD / HDD), health; power-on hours, wear and bad sectors on Linux (see Windows differences) |
| Battery | Design vs full-charge capacity, **health %**, cycle count, charge %, charging status |
| Graphics & display | GPUs, screen resolution |
| Network | Wi-Fi / Ethernet adapters, MAC addresses, link status |
| Keyboard test | On-screen keyboard; keys turn green when pressed; missed keys listed |
| Touchpad test | Grid coverage %, left click, right click, scroll up/down |
| Speaker test | Left-only and right-only tones; technician marks each Pass/Fail |

If a value can't be read, DeviceCheck shows **"Not available (reason)"**, for example
"run with sudo". It never guesses or invents a value.

## The technician's flow

1. **Hardware scan** starts automatically when the page opens.
2. **Keyboard test**: press every key. Click a key with the mouse to mark it "not on this laptop".
3. **Touchpad test**: move over the whole grid, click both buttons, and scroll.
4. **Speaker test**: play left, then right, and mark each one.
5. **Report**: enter the technician name and notes, then click *Create report*. The report is saved and opened.

---

## How to run

### Linux (from source)

```bash
sudo apt install python3-venv smartmontools   # smartmontools = disk health (optional)
git clone https://github.com/arshadpareeth/devicecheck.git
cd devicecheck
python3 -m venv venv
venv/bin/pip install -r requirements.txt
sudo venv/bin/python app.py
```

Run it with `sudo`. Without it, Linux hides serial numbers, RAM slot details and disk health.
Under sudo, the browser is still opened as the normal user, because browsers refuse to run as root.

### Windows (from source)

Open PowerShell with **Run as administrator**, then:

```powershell
winget install -e --id Python.Python.3.12 --scope machine   # only if Python 3.12 isn't installed
git clone https://github.com/arshadpareeth/devicecheck.git
cd devicecheck
py -3.12 -m venv venv
venv\Scripts\pip install -r requirements.txt
venv\Scripts\python app.py
```

### Windows (.exe)

Build it once:

```powershell
venv\Scripts\python build.py
```

This creates `dist\DeviceCheck.exe`, a single file. When started, it asks for administrator rights,
opens a console window (the server's log), and a few seconds later the browser.
Reports are saved in a `reports` folder next to the `.exe`.

The browser opens at `http://127.0.0.1:5000/`. To stop DeviceCheck, close its console window or press Ctrl+C.

---

## How it works

```
Browser (HTML/CSS/JS)                       Python (Flask, 127.0.0.1:5000)
──────────────────────                       ──────────────────────────────
page opens  ── GET /api/scan ─────────────▶  collectors/ reads the hardware
            ◀────────────── JSON ──────────  (Linux or Windows version)
keyboard / touchpad / speaker tests
"Create report" ── POST /api/report ──────▶  report.py grades with config.py rules,
            ◀──── links to saved files ────  saves reports/<serial>_<date>.json + .html
```

| File | Job |
|---|---|
| `app.py` | Starts the local web server, defines the routes, opens the browser |
| `config.py` | Pass / Warning / Fail limits. The company can change these numbers without touching other code |
| `report.py` | Grades each part, works out the overall result, saves JSON + HTML |
| `build.py` | Builds the single-file program with PyInstaller |
| `collectors/__init__.py` | Picks the Linux or Windows collector and runs every section; one failing section never stops the scan |
| `collectors/common.py` | Shared helpers and `psutil` readings (cores, RAM, battery %, temperature) |
| `collectors/linux.py` | Linux: reads `/sys`, `/proc`, `dmidecode`, `lsblk`, `smartctl`, `lspci` |
| `collectors/windows.py` | Windows: PowerShell `Get-CimInstance` / `Get-PhysicalDisk`, output as JSON |
| `templates/index.html` | The 5-step page |
| `templates/report.html` | The report. Its CSS is inside the file, so a saved report opens on its own and prints cleanly |
| `static/js/app.js` | Step switching, shows the scan, sends results to Python |
| `static/js/keyboard.js` | Keyboard test (uses physical key codes, so it works with any language layout) |
| `static/js/touchpad.js` | Touchpad test |
| `static/js/speaker.js` | Speaker test (Web Audio API, `StereoPannerNode` for left/right) |

**Where each value comes from**

| Data | Linux | Windows |
|---|---|---|
| System, board, BIOS | `/sys/class/dmi/id/*` (serials need root) | `Win32_ComputerSystem`, `Win32_BaseBoard`, `Win32_BIOS` |
| CPU | `/proc/cpuinfo`, `cpufreq`, `psutil` temperatures | `Win32_Processor` (base speed), `psutil` |
| RAM slots | `dmidecode -t 17` (needs root) | `Win32_PhysicalMemory`, `Win32_PhysicalMemoryArray` |
| Storage | `lsblk`, `smartctl -j` (needs root) | `Get-PhysicalDisk` (NVMe serial from `AdapterSerialNumber`), `Get-StorageReliabilityCounter` for power-on hours (needs admin) |
| Battery | `/sys/class/power_supply/BAT*` | `Win32_Battery`, and Windows' own `powercfg /batteryreport /xml` for capacities, cycles, maker and chemistry |
| Graphics | `lspci`, `/sys/class/drm/*/modes` (native resolution) | `Win32_VideoController` (current resolution) |
| Network | `/sys/class/net/*`, `lspci` | `Win32_NetworkAdapter` (physical adapters) |

Dependencies: `flask`, `psutil`, and `pyinstaller` (only to build the program).
The interface is plain HTML, CSS and JavaScript, with no frameworks.

---

## Result rules

The limits are set in `config.py`.

| Part | Pass | Warning | Fail |
|---|---|---|---|
| Battery health | ≥ 80% | 60–79%, or no battery | < 60% |
| Storage | SMART health OK | OK but ≥ 80% of life used, bad sectors or media errors | SMART health FAILING |
| CPU | Detected | Temperature > 90 °C | – |
| Keyboard | Every key on the laptop pressed | – | Any key not pressed |
| Touchpad | Coverage ≥ 90% **and** left click, right click, scroll up/down all work | – | Otherwise |
| Speakers | Both sides marked Pass | – | Either side marked Fail |

**Overall:** any Fail → **FAIL**; otherwise any Warning or "Not tested" → **WARNING**; otherwise **PASS**.
A part becomes "Not tested" when its test wasn't done, or when its data couldn't be read (for example, not run as admin).
USB disks are left out of the storage grade, because they aren't part of the laptop.

## Reports

Each report is saved to `reports/` as `<serial>_<YYYYMMDD-HHMM>.html` and `.json`.
A report made for the same laptop in the same minute replaces the earlier one.

1. Device summary (manufacturer, model, serial, date, OS, technician, overall result), plus a results-at-a-glance table with the reason for each result
2. Motherboard & BIOS
3. CPU
4. RAM
5. Storage
6. Battery
7. Graphics & display
8. Network
9. Keyboard test
10. Touchpad test
11. Speaker test
12. Technician notes and known limits

The HTML report has a *Print / Save as PDF* button. When printed, sections are not split
across pages and the colours are kept. Sample reports are in [`samples/`](samples/).

---

## What was tested, and where

| Where | Result |
|---|---|
| **Linux**: ASUS VivoBook X571GT (i5-8300H, 8 GB DDR4, Intel 512 GB NVMe, GTX 1650), Ubuntu 24.04.3 LTS, kernel 7.0.0, Python 3.12.3, Chrome 142 / Brave | All sections read real values, with and without sudo. The keyboard, touchpad, speaker and report flow was run end to end, the report was printed to PDF (3 A4 pages), and every grading rule was checked at its limit values. A single-file Linux build (PyInstaller) was also built and run from another folder. |
| **Windows**: same laptop (dual boot), Windows 11 Pro (build 26200), Python 3.12.10 | All sections read real values as Administrator and without admin (then only disk power-on hours say "run as Administrator"). The values match the Linux run on the same laptop: system, board and disk serials, BIOS, RAM modules, MAC addresses, and battery health 81.2% on both. Four problems were found and fixed in this test: BIOS date format, NVMe disk serial, an unreliable disk wear value, and battery capacities (the usual WMI class failed). The keyboard, touchpad, speaker and report flow was run end to end, from source and from the single-file `DeviceCheck.exe` started from another folder (Desktop): it ran with admin rights, created `reports\` next to the `.exe`, and the report printed cleanly to PDF. |
| macOS, virtual machines, other laptop models | Not tested. |

## Known limits

- **Fn key:** it is handled by the keyboard's own controller and never reaches the operating system. Test it with Fn combos (volume, brightness); these appear under "Other keys".
- **Keys Windows keeps:** Windows reserves some keys from the browser (Win key, Alt+Tab, Ctrl+Alt+Del, sometimes PrintScreen).
  Tested: the Win key opens the Start menu; it still counts as pressed, but may stay blue ("held") because Windows keeps the key release.
  PrintScreen turns green and Windows also takes a screenshot.
- **Win key on Linux:** in the Ubuntu run the Win (Super) key never registered, while the same key worked on Windows.
  Linux desktops (GNOME) may grab the Win/Super key, so check it by hand there.
- **Software can't see chip faults:** it finds symptoms, not chip-level motherboard faults. L1–L3 technicians are still needed.
- **Admin rights:** some details need admin (Windows) or sudo (Linux). Without them, those values show "Not available".
- **Speakers:** the result is the technician's judgement. Software can play the sound but can't hear distortion.
- **Touchpad:** an external mouse would also pass the test, so unplug it first. Coverage shows the cursor reached every area; it doesn't map dead spots on the pad's surface exactly. Tap-to-click and physical clicks look the same to the browser.
- **Windows differences:**
  - CPU temperature isn't available without extra drivers.
  - CPU speed is the base speed, not turbo.
  - Screen resolution is the current setting, not necessarily the native one.
  - Wi-Fi vs Ethernet is worked out from the adapter name.
  - SSD wear isn't shown: on the test laptop Windows said 0% while the SSD itself reported 15% (smartctl on Linux), so the Windows value isn't trusted. Power-on hours were also empty for this NVMe disk. For full disk health, use the Linux version.
  - Windows doesn't name empty RAM slots, so they appear as "Slot 3", "Slot 4".
  - Battery capacities are in mWh (Linux shows mAh). The health % is the same.
  - The `.exe` isn't code-signed. It was built on the test laptop, where no SmartScreen warning appeared; on other PCs, SmartScreen or antivirus may warn about it.
- **Empty RAM slots** come from the BIOS's own table, which may list more slots than the laptop physically has. Check before promising a RAM upgrade.
- **Battery cycle count:** many batteries report a cycle count of 0 because they don't count cycles. The report says so instead of treating it as a new battery.
- **Virtual machines** show virtual hardware.
- **MacBooks:** Apple Silicon Macs can't boot a generic Linux USB, and Intel Macs may lose the built-in keyboard and touchpad under Linux. They need a separate macOS script (see roadmap).

---

## Roadmap: "without OS" and next steps

The task asks for a tool that works "on any OS or without OS". **The "without OS" part is not built yet.**
This is the plan:

- **Phase 2: bootable Linux USB.** A small live Linux USB that starts DeviceCheck automatically. It would test a laptop whatever is installed on it, even with a wiped or dead disk, and it runs as root, so every detail is available. The Linux collector already works for this.
- **Alternative: WinPE USB.** Familiar to a Windows team, but it has fewer drivers and tools (no SMART tools or audio by default).
- **Phase 3: ERPNext.** Send the JSON report to ERPNext against the device's Serial No (grade, battery health, test results), so stock records are updated without typing.
- **macOS.** A separate script using `system_profiler` and `ioreg`.
