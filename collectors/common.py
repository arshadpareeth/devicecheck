"""Shared helpers and psutil-based readings that work on every OS."""

import ctypes
import os
import platform
import subprocess
from datetime import datetime

import psutil


def not_available(reason=""):
    """Standard text for a value we could not read. Never fake data."""
    return f"Not available ({reason})" if reason else "Not available"


# Placeholder text that firmware puts in place of real data.
JUNK_VALUES = (
    "", "unknown", "not specified", "none", "default string",
    "to be filled by o.e.m.", "system serial number", "system product name",
)


def clean(value):
    """Turn blanks, 'Unknown', 'Default string', '0000' etc. into 'Not available'."""
    text = str(value).strip() if value is not None else ""
    if text.lower() in JUNK_VALUES or set(text) == {"0"}:
        return not_available("not reported by the hardware")
    return text


def run_command(command):
    """Run a command and return its text output.
    Raises an error if the command is not installed or takes over 30 seconds."""
    result = subprocess.run(command, capture_output=True, text=True, timeout=30)
    return result.stdout


def bytes_to_gb(num_bytes):
    """Turn a number of bytes into text like '476.9 GB'."""
    return f"{num_bytes / (1024 ** 3):.1f} GB"


def is_admin():
    """True if running as root (Linux) or Administrator (Windows)."""
    if platform.system() == "Windows":
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    return os.geteuid() == 0


def get_scan_info():
    """When the scan ran, on which OS, and with which rights."""
    return {
        "scan_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "os": f"{platform.system()} {platform.release()}",
        "os_details": platform.platform(),
        "running_as_admin": is_admin(),
    }


def get_cpu_counts():
    """Number of physical cores and logical threads."""
    return {
        "cores": psutil.cpu_count(logical=False),
        "threads": psutil.cpu_count(logical=True),
    }


def get_total_ram():
    """RAM the operating system can use (a bit less than installed)."""
    return bytes_to_gb(psutil.virtual_memory().total)


def get_battery_percent():
    """Current charge % and whether the charger is plugged in."""
    battery = psutil.sensors_battery()
    if battery is None:
        return None
    return {
        "charge_percent": round(battery.percent),
        "plugged_in": battery.power_plugged,
    }


def get_cpu_temperature():
    """CPU temperature in °C, or None if this OS / machine doesn't expose it."""
    # psutil only supports temperatures on Linux (not on Windows).
    if not hasattr(psutil, "sensors_temperatures"):
        return None
    sensors = psutil.sensors_temperatures()
    # coretemp = Intel CPUs, k10temp = AMD CPUs
    for name in ("coretemp", "k10temp"):
        if name in sensors and sensors[name]:
            return sensors[name][0].current
    return None
