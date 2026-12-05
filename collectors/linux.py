"""Hardware collector for Linux.

Most values come from files the Linux kernel provides under /sys and /proc.
Serial numbers, RAM slot details and disk health need root (sudo).
"""

import glob
import json
import os
import shutil

from collectors.common import (
    bytes_to_gb,
    clean,
    get_battery_percent,
    get_cpu_counts,
    get_cpu_temperature,
    get_total_ram,
    is_admin,
    not_available,
    run_command,
)

DMI = "/sys/class/dmi/id/"  # motherboard / BIOS / product info from firmware
NEEDS_SUDO = "run with sudo"


def read_file(path):
    """Read a small text file. Returns 'Not available (...)' if it can't."""
    try:
        with open(path) as file:
            value = file.read().strip()
        return value if value else not_available("empty")
    except PermissionError:
        return not_available(NEEDS_SUDO)
    except FileNotFoundError:
        return not_available("not reported by this machine")


def read_number(path):
    """Read a file that holds a whole number. Returns None if it can't."""
    try:
        return int(read_file(path))
    except ValueError:
        return None


# ---------- 1. System and motherboard ----------

def get_system():
    return {
        "manufacturer": read_file(DMI + "sys_vendor"),
        "model": read_file(DMI + "product_name"),
        "family": read_file(DMI + "product_family"),
        "serial": read_file(DMI + "product_serial"),
    }


def get_motherboard():
    return {
        "board_manufacturer": read_file(DMI + "board_vendor"),
        "board_product": read_file(DMI + "board_name"),
        "board_version": read_file(DMI + "board_version"),
        "board_serial": read_file(DMI + "board_serial"),
        "bios_vendor": read_file(DMI + "bios_vendor"),
        "bios_version": read_file(DMI + "bios_version"),
        "bios_date": read_file(DMI + "bios_date"),
    }


# ---------- 2. CPU ----------

def get_cpu():
    # /proc/cpuinfo has one block per thread; the first "model name" line is enough.
    model = not_available()
    for line in read_file("/proc/cpuinfo").splitlines():
        if line.startswith("model name"):
            model = line.split(":", 1)[1].strip()
            break

    # Max speed is stored in kHz.
    max_khz = read_number("/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq")
    temperature = get_cpu_temperature()

    return {
        "model": model,
        **get_cpu_counts(),  # adds "cores" and "threads"
        "max_speed": f"{max_khz / 1_000_000:.2f} GHz" if max_khz else not_available("not reported"),
        "temperature_c": temperature if temperature is not None else not_available("no sensor found"),
    }


# ---------- 3. RAM ----------

def size_to_gb(size_text):
    """dmidecode writes sizes like '4 GB' or '4096 MB'. Return GB as a number."""
    number, unit = size_text.split()
    return int(number) / 1024 if unit == "MB" else int(number)


def get_memory():
    result = {"total_usable": get_total_ram()}

    if not is_admin():
        result["total_installed"] = not_available(NEEDS_SUDO)
        result["slots"] = not_available(NEEDS_SUDO)
        return result

    # "dmidecode -t 17" lists every RAM slot. Each slot starts with "Memory Device".
    output = run_command(["dmidecode", "-t", "17"])
    slots = []
    installed_gb = 0
    for block in output.split("Memory Device")[1:]:
        fields = {}
        for line in block.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                fields[key.strip()] = value.strip()

        size = fields.get("Size", "")
        if size == "No Module Installed" or not size:
            slots.append({"slot": fields.get("Locator", "?"), "size": "Empty"})
            continue

        installed_gb += size_to_gb(size)
        slots.append({
            "slot": fields.get("Locator", "?"),
            "size": size,
            "type": clean(fields.get("Type", "")),
            "speed": clean(fields.get("Speed", "")),
            "manufacturer": clean(fields.get("Manufacturer", "")),
            "part_number": clean(fields.get("Part Number", "")),
            "serial": clean(fields.get("Serial Number", "")),
        })

    result["total_installed"] = f"{installed_gb:g} GB"
    result["slots"] = slots
    return result


# ---------- 4. Storage ----------

def get_disk_health(device):
    """Read SMART health with smartctl (needs sudo and the smartmontools package)."""
    if not is_admin():
        return {"health": not_available(NEEDS_SUDO)}
    if not shutil.which("smartctl"):
        return {"health": not_available("smartctl not installed: sudo apt install smartmontools")}

    # smartctl's exit code is a bit-flag, not a simple error, so we just read its JSON.
    data = json.loads(run_command(["smartctl", "-j", "-H", "-A", device]))
    health = {}

    if "smart_status" in data:
        health["health"] = "OK" if data["smart_status"]["passed"] else "FAILING"
    else:
        health["health"] = not_available("disk does not report SMART")

    hours = data.get("power_on_time", {}).get("hours")
    if hours is not None:
        health["power_on_hours"] = hours

    # NVMe drives report wear (% of rated life used) and media errors.
    nvme = data.get("nvme_smart_health_information_log")
    if nvme:
        health["wear_percent_used"] = nvme.get("percentage_used")
        health["media_errors"] = nvme.get("media_errors")

    # SATA drives: attribute 5 = reallocated (bad, replaced) sectors.
    for attribute in data.get("ata_smart_attributes", {}).get("table", []):
        if attribute["id"] == 5:
            health["reallocated_sectors"] = attribute["raw"]["value"]

    return health


def get_storage():
    # -d = whole disks only (no partitions), -b = size in bytes, -J = JSON output
    output = run_command(["lsblk", "-J", "-d", "-b", "-o", "NAME,MODEL,SERIAL,SIZE,ROTA,TRAN,TYPE"])
    disks = []
    for device in json.loads(output)["blockdevices"]:
        # Skip loop devices (snap packages), CD drives and zram (RAM swap).
        if device["type"] != "disk" or device["name"].startswith("zram"):
            continue

        if device["tran"] == "nvme":
            kind = "NVMe SSD"
        elif device["rota"]:
            kind = "HDD"  # rota = rotational = spinning disk
        else:
            kind = "SSD"
        if device["tran"] == "usb":
            kind += " (USB)"

        path = "/dev/" + device["name"]
        disk = {
            "device": path,
            "model": device["model"] or not_available("not reported"),
            "serial": device["serial"] or not_available("not reported"),
            "size": bytes_to_gb(int(device["size"])),
            "type": kind,
        }
        try:
            disk.update(get_disk_health(path))
        except Exception as error:
            disk["health"] = not_available(f"SMART read failed: {error}")
        disks.append(disk)
    return disks


# ---------- 5. Battery ----------

def get_battery():
    batteries = sorted(glob.glob("/sys/class/power_supply/BAT*"))
    if not batteries:
        return {"present": False, "note": "No battery found"}
    path = batteries[0] + "/"

    # Some batteries report energy (µWh), others charge (µAh).
    # Health % is the same either way: full now ÷ full when new.
    if os.path.exists(path + "energy_full"):
        prefix, unit = "energy", "mWh"
    else:
        prefix, unit = "charge", "mAh"
    full = read_number(path + prefix + "_full")
    design = read_number(path + prefix + "_full_design")

    cycles = read_number(path + "cycle_count")
    if cycles == 0:
        cycles = "0 (many batteries report 0 when they don't count cycles)"
    elif cycles is None:
        cycles = not_available("not reported")

    result = {
        "present": True,
        "manufacturer": read_file(path + "manufacturer"),
        "model": read_file(path + "model_name"),
        "technology": read_file(path + "technology"),
        "status": read_file(path + "status"),  # Charging / Discharging / Full
        "design_capacity": f"{design // 1000} {unit}" if design else not_available(),
        "full_charge_capacity": f"{full // 1000} {unit}" if full else not_available(),
        "health_percent": round(full / design * 100, 1) if full and design else not_available(),
        "cycle_count": cycles,
    }
    result.update(get_battery_percent() or {})  # adds charge_percent, plugged_in
    return result


# ---------- 6. Graphics and display ----------

def get_graphics():
    gpu_types = ("VGA compatible controller", "3D controller", "Display controller")
    gpus = [
        line.split(": ", 1)[1]
        for line in run_command(["lspci"]).splitlines()
        if any(gpu_type in line for gpu_type in gpu_types)
    ]

    # Each screen connector is a folder like /sys/class/drm/card1-eDP-1.
    # The first line of its "modes" file is the screen's native resolution.
    displays = []
    for folder in sorted(glob.glob("/sys/class/drm/card*-*")):
        if read_file(folder + "/status") != "connected":
            continue
        connector = folder.split("-", 1)[1]  # e.g. "eDP-1" or "HDMI-A-1"
        displays.append({
            "connector": connector,
            "built_in": connector.startswith(("eDP", "LVDS", "DSI")),  # laptop panel types
            "resolution": read_file(folder + "/modes").splitlines()[0],
        })

    return {"gpus": gpus, "displays": displays}


# ---------- 7. Network ----------

def get_network():
    adapters = []
    for folder in sorted(glob.glob("/sys/class/net/*")):
        # Real hardware has a "device" link; virtual ones (lo, docker, VPN) don't.
        if not os.path.exists(folder + "/device"):
            continue

        # Ask lspci for the product name using the adapter's PCI address.
        pci_address = os.path.basename(os.path.realpath(folder + "/device"))
        lspci_line = run_command(["lspci", "-s", pci_address]).strip()

        adapters.append({
            "interface": os.path.basename(folder),
            "name": lspci_line.split(": ", 1)[1] if lspci_line else not_available("not a PCI device"),
            "type": "Wi-Fi" if os.path.exists(folder + "/wireless") else "Ethernet",
            "mac": read_file(folder + "/address"),
            "status": read_file(folder + "/operstate"),  # up / down
        })
    return adapters


# The sections of the scan, in report order. collectors/__init__.py runs each one.
SECTIONS = {
    "system": get_system,
    "motherboard": get_motherboard,
    "cpu": get_cpu,
    "memory": get_memory,
    "storage": get_storage,
    "battery": get_battery,
    "graphics": get_graphics,
    "network": get_network,
}
