"""Hardware collector for Windows.

Each section runs a short PowerShell script. The script reads Windows' hardware
database (CIM/WMI), builds an object with our own key names, and prints it as
JSON. Python then reads the JSON and cleans the values.
Disk wear/hours and battery capacities need "Run as administrator".
"""

import json
import re
import subprocess

from collectors.common import (
    bytes_to_gb,
    clean,
    get_battery_percent,
    get_cpu_counts,
    get_total_ram,
    is_admin,
    not_available,
)

NEEDS_ADMIN = "run as Administrator"
NOT_SUPPORTED = "not reported by this machine"


def run_powershell(script):
    """Run a PowerShell script and return its result as a Python list."""
    # UTF-8 so names like "Intel(R) Core(TM)" or "™" come through correctly.
    # "-InputObject @(...)" makes the JSON always a list, even for one item.
    full_script = (
        "[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
        f"ConvertTo-Json -Depth 3 -InputObject @({script})"
    )
    result = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", full_script],
        capture_output=True, text=True, encoding="utf-8", timeout=60,
        creationflags=subprocess.CREATE_NO_WINDOW,  # no black window popping up
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip()[:300])
    return json.loads(result.stdout) if result.stdout.strip() else []


def number_or(value, reason):
    """Return the number, or 'Not available (reason)' if Windows gave nothing."""
    return value if value is not None else not_available(reason)


# ---------- 1. System and motherboard ----------

def get_system():
    data = run_powershell("""
        $cs = Get-CimInstance Win32_ComputerSystem
        $bios = Get-CimInstance Win32_BIOS
        [pscustomobject]@{
            manufacturer = $cs.Manufacturer; model = $cs.Model
            family = $cs.SystemFamily; serial = $bios.SerialNumber
        }
    """)[0]
    return {key: clean(value) for key, value in data.items()}


def get_motherboard():
    data = run_powershell("""
        $board = Get-CimInstance Win32_BaseBoard
        $bios = Get-CimInstance Win32_BIOS
        [pscustomobject]@{
            board_manufacturer = $board.Manufacturer; board_product = $board.Product
            board_version = $board.Version; board_serial = $board.SerialNumber
            bios_vendor = $bios.Manufacturer; bios_version = $bios.SMBIOSBIOSVersion
            bios_date = if ($bios.ReleaseDate) { $bios.ReleaseDate.ToString('MM/dd/yyyy') }
        }
    """)[0]
    return {key: clean(value) for key, value in data.items()}


# ---------- 2. CPU ----------

def get_cpu():
    data = run_powershell("""
        Get-CimInstance Win32_Processor | ForEach-Object {
            [pscustomobject]@{ name = $_.Name; max_mhz = $_.MaxClockSpeed }
        }
    """)[0]
    return {
        "model": clean(data["name"]),
        **get_cpu_counts(),  # adds "cores" and "threads"
        # Windows reports the base speed here, not the turbo speed.
        "max_speed": f"{data['max_mhz'] / 1000:.2f} GHz (base speed)" if data["max_mhz"] else not_available(),
        "temperature_c": not_available("Windows does not expose CPU temperature without extra drivers"),
    }


# ---------- 3. RAM ----------

# Windows stores the RAM type as a number (SMBIOS standard).
RAM_TYPES = {20: "DDR", 21: "DDR2", 24: "DDR3", 26: "DDR4", 29: "LPDDR3",
             30: "LPDDR4", 34: "DDR5", 35: "LPDDR5"}


def get_memory():
    modules = run_powershell("""
        Get-CimInstance Win32_PhysicalMemory | ForEach-Object {
            [pscustomobject]@{
                slot = $_.DeviceLocator; bytes = $_.Capacity; type = $_.SMBIOSMemoryType
                speed = $_.Speed; manufacturer = $_.Manufacturer
                part_number = $_.PartNumber; serial = $_.SerialNumber
            }
        }
    """)
    total_slots = run_powershell("(Get-CimInstance Win32_PhysicalMemoryArray).MemoryDevices")

    slots = []
    installed_gb = 0
    for module in modules:
        size_gb = module["bytes"] / (1024 ** 3)
        installed_gb += size_gb
        slots.append({
            "slot": clean(module["slot"]),
            "size": f"{size_gb:g} GB",
            "type": RAM_TYPES.get(module["type"], not_available("unknown type code")),
            "speed": f"{module['speed']} MT/s" if module["speed"] else not_available(),
            "manufacturer": clean(module["manufacturer"]),
            "part_number": clean(module["part_number"]),
            "serial": clean(module["serial"]),
        })

    # Windows only lists filled slots, so we add the empty ones from the slot count.
    if total_slots and total_slots[0]:
        for number in range(len(modules), total_slots[0]):
            slots.append({"slot": f"Slot {number + 1}", "size": "Empty"})

    return {
        "total_usable": get_total_ram(),
        "total_installed": f"{installed_gb:g} GB",
        "slots": slots,
    }


# ---------- 4. Storage ----------

# Get-PhysicalDisk gives these as numbers; the tables turn them into words.
MEDIA_TYPES = {0: "Unspecified", 3: "HDD", 4: "SSD", 5: "SCM"}
BUS_TYPES = {7: "USB", 11: "SATA", 17: "NVMe", 8: "RAID", 10: "SAS"}
HEALTH = {0: "OK", 1: "WARNING", 2: "FAILING", 5: "Unknown"}


def lookup(table, value):
    """Number → word from the table. If Windows already gave a word, keep it."""
    return table.get(value, str(value))


def get_storage():
    # Get-StorageReliabilityCounter (hours, wear) only works as Administrator.
    disks = run_powershell("""
        Get-PhysicalDisk | ForEach-Object {
            $counter = $_ | Get-StorageReliabilityCounter -ErrorAction SilentlyContinue
            [pscustomobject]@{
                number = $_.DeviceId; model = $_.FriendlyName; serial = $_.SerialNumber
                bytes = $_.Size; media = $_.MediaType; bus = $_.BusType
                health = $_.HealthStatus
                hours = $counter.PowerOnHours; wear = $counter.Wear
            }
        }
    """)
    reason = NEEDS_ADMIN if not is_admin() else NOT_SUPPORTED
    result = []
    for disk in disks:
        bus = lookup(BUS_TYPES, disk["bus"])
        media = lookup(MEDIA_TYPES, disk["media"])
        if bus == "NVMe":
            kind = "NVMe SSD"
        elif media in ("HDD", "SSD"):
            kind = media
        else:
            kind = not_available("Windows did not say SSD or HDD")
        if bus == "USB":
            kind += " (USB)"

        health = lookup(HEALTH, disk["health"])
        if health == "Healthy":  # in case Windows gave the word instead of the number
            health = "OK"

        result.append({
            "device": f"Disk {disk['number']}",
            "model": clean(disk["model"]),
            "serial": clean(disk["serial"]),
            "size": bytes_to_gb(disk["bytes"]),
            "type": kind,
            "health": health,
            "power_on_hours": number_or(disk["hours"], reason),
            "wear_percent_used": number_or(disk["wear"], reason),
        })
    return result


# ---------- 5. Battery ----------

CHEMISTRY = {3: "Lead Acid", 4: "NiCd", 5: "NiMH", 6: "Li-ion", 7: "Zinc air", 8: "Li-polymer"}


def get_battery():
    # Capacities come from the "root\wmi" namespace (values in mWh).
    found = run_powershell(r"""
        $battery = Get-CimInstance Win32_Battery | Select-Object -First 1
        if ($battery) {
            $static = Get-CimInstance -Namespace root\wmi -ClassName BatteryStaticData -ErrorAction SilentlyContinue | Select-Object -First 1
            $full = Get-CimInstance -Namespace root\wmi -ClassName BatteryFullChargedCapacity -ErrorAction SilentlyContinue | Select-Object -First 1
            $cycles = Get-CimInstance -Namespace root\wmi -ClassName BatteryCycleCount -ErrorAction SilentlyContinue | Select-Object -First 1
            [pscustomobject]@{
                name = $battery.Name; chemistry = $battery.Chemistry
                manufacturer = $static.ManufactureName
                design = $static.DesignedCapacity; full = $full.FullChargedCapacity
                cycles = $cycles.CycleCount
            }
        }
    """)
    if not found:
        return {"present": False, "note": "No battery found"}
    data = found[0]
    design, full, cycles = data["design"], data["full"], data["cycles"]
    reason = NEEDS_ADMIN if not is_admin() else NOT_SUPPORTED

    if cycles == 0:
        cycles = "0 (many batteries report 0 when they don't count cycles)"

    result = {
        "present": True,
        "manufacturer": clean(data["manufacturer"]),
        "model": clean(data["name"]),
        "technology": CHEMISTRY.get(data["chemistry"], not_available("unknown chemistry code")),
        "design_capacity": f"{design} mWh" if design else not_available(reason),
        "full_charge_capacity": f"{full} mWh" if full else not_available(reason),
        "health_percent": round(full / design * 100, 1) if full and design else not_available(reason),
        "cycle_count": number_or(cycles, reason),
    }
    percent = get_battery_percent()  # charge_percent, plugged_in
    if percent:
        result["status"] = "Plugged in" if percent["plugged_in"] else "On battery"
        result.update(percent)
    return result


# ---------- 6. Graphics and display ----------

def get_graphics():
    controllers = run_powershell("""
        Get-CimInstance Win32_VideoController | ForEach-Object {
            [pscustomobject]@{
                name = $_.Name
                width = $_.CurrentHorizontalResolution; height = $_.CurrentVerticalResolution
            }
        }
    """)
    gpus = [clean(gpu["name"]) for gpu in controllers]
    # Windows gives the current resolution of the screen each GPU is driving.
    # On laptops with two GPUs, usually only one of them drives the screen.
    displays = [
        {"connector": f"via {gpu['name']}", "resolution": f"{gpu['width']}x{gpu['height']} (current setting)"}
        for gpu in controllers if gpu["width"]
    ]
    return {"gpus": gpus, "displays": displays}


# ---------- 7. Network ----------

CONNECTION_STATUS = {0: "disabled", 2: "up", 7: "down"}


def get_network():
    # PhysicalAdapter = True skips virtual adapters (VPN, Hyper-V, etc.).
    adapters = run_powershell("""
        Get-CimInstance Win32_NetworkAdapter -Filter 'PhysicalAdapter = True' | ForEach-Object {
            [pscustomobject]@{
                connection = $_.NetConnectionID; name = $_.Name
                mac = $_.MACAddress; status = $_.NetConnectionStatus
            }
        }
    """)
    result = []
    for adapter in adapters:
        if not adapter["mac"]:
            continue
        # Windows has no simple "is Wi-Fi" flag here, so we check the names.
        names = f"{adapter['name']} {adapter['connection']}"
        if "bluetooth" in names.lower():
            kind = "Bluetooth"
        elif re.search(r"wi-?fi|wireless|802\.11|wlan", names, re.IGNORECASE):
            kind = "Wi-Fi"
        else:
            kind = "Ethernet"
        result.append({
            "interface": clean(adapter["connection"]),
            "name": clean(adapter["name"]),
            "type": kind,
            "mac": adapter["mac"].lower(),
            "status": CONNECTION_STATUS.get(adapter["status"], "other"),
        })
    return result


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
