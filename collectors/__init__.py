"""Picks the right hardware collector for this operating system and runs it."""

import platform

from collectors.common import get_scan_info, not_available


def collect_all():
    """Run every section of the scan and return one dict with all results."""
    system = platform.system()
    if system == "Linux":
        from collectors import linux as os_collector
    elif system == "Windows":
        from collectors import windows as os_collector
    else:
        return {"scan_info": get_scan_info(), "error": not_available(f"{system} is not supported yet")}

    results = {"scan_info": get_scan_info()}
    for name, function in os_collector.SECTIONS.items():
        # One broken section must never stop the rest of the scan.
        try:
            results[name] = function()
        except Exception as error:
            results[name] = {"error": not_available(str(error))}
    return results
