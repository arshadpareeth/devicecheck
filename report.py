"""Builds the final report: grades each part using config.py,
then saves it as JSON + HTML in the reports/ folder."""

import json
import os
import re
import sys
from datetime import datetime

import config

PASS, WARNING, FAIL, NOT_TESTED = "Pass", "Warning", "Fail", "Not tested"

# Reports go in a "reports" folder next to app.py (or next to the .exe when built).
if getattr(sys, "frozen", False):  # True when running as a PyInstaller .exe
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR = os.path.join(BASE_DIR, "reports")

# Hardware sections shown in the report, in order.
SECTION_TITLES = {
    "motherboard": "Motherboard & BIOS",
    "cpu": "CPU",
    "memory": "RAM",
    "storage": "Storage",
    "battery": "Battery",
    "graphics": "Graphics & display",
    "network": "Network",
}

# Nicer names for keys that don't read well when just un-underscored.
LABELS = {
    "temperature_c": "Temperature (°C)",
    "health_percent": "Health (%)",
    "charge_percent": "Charge (%)",
    "wear_percent_used": "Wear (% of life used)",
    "power_on_hours": "Power-on hours",
    "total_usable": "Total (usable by OS)",
    "total_installed": "Total installed",
    "bios_vendor": "BIOS vendor",
    "bios_version": "BIOS version",
    "bios_date": "BIOS date",
    "gpus": "GPUs",
    "mac": "MAC address",
    "built_in": "Built-in screen",
    "tested": "Test done",
    "total_keys": "Keys on this laptop",
    "pressed": "Keys pressed",
    "missed": "Not pressed / not working",
    "not_on_this_laptop": "Marked as not on this laptop",
    "other_keys": "Other keys (Fn combos, media keys)",
    "has_numpad": "Number pad",
    "coverage_percent": "Coverage (%)",
    "left": "Left speaker",
    "right": "Right speaker",
}

KNOWN_LIMITS = [
    "Software finds symptoms, not chip-level motherboard faults. A technician is still needed for repairs.",
    "The Fn key is handled inside the laptop and never reaches software. It is tested through "
    "Fn combos, which appear under 'Other keys'.",
    "Windows reserves some keys (Win key, Alt+Tab, Ctrl+Alt+Del, sometimes PrintScreen) from the browser.",
    "Speaker results are the technician's judgement after listening.",
    "Touchpad coverage shows the cursor reached every area. Tap-to-click and button clicks look the same to software.",
    "In a virtual machine, virtual hardware is shown instead of the real laptop's.",
]


# ---------- Helpers ----------

def make_label(key):
    """'board_serial' -> 'Board serial' (unless LABELS has a better name)."""
    return LABELS.get(key, key.replace("_", " ").capitalize())


def table_columns(items):
    """Every key that appears in a list of dicts (empty RAM slots have fewer keys)."""
    columns = []
    for item in items:
        for key in item:
            if key not in columns:
                columns.append(key)
    return columns


def result(status, reason):
    return {"result": status, "reason": reason}


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def worst(statuses):
    """The worst status in a list: Fail, then Warning, then Not tested, then Pass."""
    for status in (FAIL, WARNING, NOT_TESTED):
        if status in statuses:
            return status
    return PASS


# ---------- Grading (rules come from config.py) ----------

def grade_cpu(cpu):
    temperature = cpu.get("temperature_c")
    if not is_number(temperature):
        return result(PASS, "Detected (temperature not available)")
    if temperature > config.CPU_TEMP_WARNING_C:
        return result(WARNING, f"Running hot: {temperature}°C (limit {config.CPU_TEMP_WARNING_C}°C)")
    return result(PASS, f"Detected, {temperature}°C")


def grade_disk(disk):
    name = disk.get("model")
    health = disk.get("health")
    if health == "FAILING":
        return result(FAIL, f"{name}: SMART health FAILING")
    if health == "WARNING":
        return result(WARNING, f"{name}: disk reports a health warning")
    if health != "OK":
        return result(NOT_TESTED, f"{name}: {health}")

    problems = []
    wear = disk.get("wear_percent_used")
    if is_number(wear) and wear >= config.STORAGE_WEAR_WARNING_PERCENT:
        problems.append(f"{wear}% of life used")
    for key in ("reallocated_sectors", "media_errors"):
        if is_number(disk.get(key)) and disk[key] > 0:
            problems.append(f"{disk[key]} {key.replace('_', ' ')}")
    if problems:
        return result(WARNING, f"{name}: " + ", ".join(problems))
    return result(PASS, f"{name}: health OK")


def grade_storage(disks):
    # USB disks (e.g. the stick DeviceCheck runs from) are not part of the laptop.
    internal = [disk for disk in disks if "(USB)" not in str(disk.get("type"))]
    if not internal:
        return result(NOT_TESTED, "No internal disk found")
    grades = [grade_disk(disk) for disk in internal]
    return result(worst([g["result"] for g in grades]), "; ".join(g["reason"] for g in grades))


def grade_battery(battery):
    if not battery.get("present"):
        return result(WARNING, "No battery found")
    health = battery.get("health_percent")
    if not is_number(health):
        return result(NOT_TESTED, f"Battery health: {health}")
    if health >= config.BATTERY_PASS_PERCENT:
        return result(PASS, f"Health {health}%")
    if health >= config.BATTERY_WARNING_PERCENT:
        return result(WARNING, f"Health {health}% (below {config.BATTERY_PASS_PERCENT}%)")
    return result(FAIL, f"Health {health}% (below {config.BATTERY_WARNING_PERCENT}%)")


def grade_keyboard(keyboard):
    if not keyboard.get("tested"):
        return result(NOT_TESTED, "Keyboard test not done")
    missed = keyboard.get("missed", [])
    if missed:
        return result(FAIL, f"{len(missed)} key(s) not pressed / not working: " + ", ".join(missed))
    return result(PASS, f"All {keyboard.get('total_keys')} keys work")


def grade_touchpad(touchpad):
    if not touchpad.get("tested"):
        return result(NOT_TESTED, "Touchpad test not done")
    problems = []
    coverage = touchpad.get("coverage_percent", 0)
    if coverage < config.TOUCHPAD_PASS_COVERAGE:
        problems.append(f"coverage {coverage}% (needs {config.TOUCHPAD_PASS_COVERAGE}%)")
    for check in ("left_click", "right_click", "scroll_up", "scroll_down"):
        if not touchpad.get(check):
            problems.append(make_label(check).lower() + " not detected")
    if problems:
        return result(FAIL, ", ".join(problems).capitalize())
    return result(PASS, f"Coverage {coverage}%, clicks and scroll work")


def grade_speakers(speaker):
    left, right = speaker.get("left", NOT_TESTED), speaker.get("right", NOT_TESTED)
    reason = f"Left: {left}, Right: {right}"
    if FAIL in (left, right):
        return result(FAIL, reason)
    if left == PASS and right == PASS:
        return result(PASS, reason)
    return result(NOT_TESTED, reason)


def grade_section(scan, key, grade_function):
    """Grade one scan section; if it couldn't be read, it is 'Not tested'."""
    section = scan.get(key)
    if section is None or (isinstance(section, dict) and "error" in section):
        return result(NOT_TESTED, f"Could not read {key}")
    try:
        return grade_function(section)
    except Exception as error:
        return result(NOT_TESTED, f"Could not grade {key}: {error}")


# ---------- Build and save ----------

def build_report(data):
    """data = what the browser sent: scan, keyboard, touchpad, speaker, technician, notes."""
    scan = data.get("scan") or {}
    tests = {
        "keyboard": data.get("keyboard") or {},
        "touchpad": data.get("touchpad") or {},
        "speaker": data.get("speaker") or {},
    }

    results = {
        "CPU": grade_section(scan, "cpu", grade_cpu),
        "Storage": grade_section(scan, "storage", grade_storage),
        "Battery": grade_section(scan, "battery", grade_battery),
        "Keyboard": grade_keyboard(tests["keyboard"]),
        "Touchpad": grade_touchpad(tests["touchpad"]),
        "Speakers": grade_speakers(tests["speaker"]),
    }
    # Overall: any Fail -> FAIL; any Warning or Not tested -> WARNING; else PASS.
    overall = worst([r["result"] for r in results.values()])
    overall = {FAIL: "FAIL", PASS: "PASS"}.get(overall, "WARNING")

    scan_info = scan.get("scan_info", {})
    limits = list(KNOWN_LIMITS)
    if not scan_info.get("running_as_admin"):
        limits.insert(0, "DeviceCheck was not run as admin/root, so some details are missing.")

    system = scan.get("system", {})
    return {
        "summary": {
            "manufacturer": system.get("manufacturer"),
            "model": system.get("model"),
            "serial": system.get("serial"),
            "test_date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "operating_system": scan_info.get("os"),
            "technician": data.get("technician") or "Not entered",
            "overall_result": overall,
        },
        "results": results,
        "hardware": {key: scan[key] for key in SECTION_TITLES if key in scan},
        "tests": tests,
        "notes": data.get("notes", ""),
        "known_limits": limits,
        "scan_info": scan_info,
    }


def give_to_normal_user(paths):
    """When started with sudo, new files belong to root. Give them back to the normal user."""
    uid, gid = os.environ.get("SUDO_UID"), os.environ.get("SUDO_GID")
    if uid and gid:
        for path in paths:
            os.chown(path, int(uid), int(gid))


def save_report(report, html):
    """Save the report as <serial>_<YYYYMMDD-HHMM>.json and .html. Returns the file name (no extension)."""
    os.makedirs(REPORTS_DIR, exist_ok=True)
    serial = str(report["summary"]["serial"] or "")
    if not serial or serial.startswith("Not available"):
        serial = "NO-SERIAL"
    safe_serial = re.sub(r"[^A-Za-z0-9-]", "_", serial)  # only characters safe in file names
    name = f"{safe_serial}_{datetime.now():%Y%m%d-%H%M}"

    json_path = os.path.join(REPORTS_DIR, name + ".json")
    html_path = os.path.join(REPORTS_DIR, name + ".html")
    with open(json_path, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=2, ensure_ascii=False)
    with open(html_path, "w", encoding="utf-8") as file:
        file.write(html)

    give_to_normal_user([REPORTS_DIR, json_path, html_path])
    return name
