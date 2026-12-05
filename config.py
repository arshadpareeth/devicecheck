"""Pass / Warning / Fail rules for the report.

The company can change these numbers without touching any other code.
"""

# Battery health = full charge capacity ÷ design capacity × 100
BATTERY_PASS_PERCENT = 80      # 80% or more          -> Pass
BATTERY_WARNING_PERCENT = 60   # 60% to 79%           -> Warning
                               # below 60%            -> Fail

# CPU temperature (°C) above this -> Warning
CPU_TEMP_WARNING_C = 90

# Storage: SMART health "OK" -> Pass, "FAILING" -> Fail.
# An OK disk still gets a Warning if it has used this much of its rated life (SSD/NVMe)
# or has any bad (reallocated) sectors or media errors.
STORAGE_WEAR_WARNING_PERCENT = 80

# Touchpad: Pass only if coverage is at least this AND
# left click, right click, scroll up and scroll down all worked.
TOUCHPAD_PASS_COVERAGE = 90

# Keyboard: Pass only if every key on the laptop was pressed (no number to set).
# Speakers: Pass only if the technician marked both left and right as Pass.
# Overall:  any Fail -> FAIL; otherwise any Warning or Not tested -> WARNING; otherwise PASS.
