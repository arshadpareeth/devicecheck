"""DeviceCheck - laptop diagnostic tool.

Starts a small web server on this computer only (127.0.0.1)
and opens the browser to show the DeviceCheck page.
"""

import os
import subprocess
import sys
import threading
import webbrowser

from flask import Flask, jsonify, render_template, request, send_from_directory

from collectors import collect_all
from collectors.common import is_admin
from report import REPORTS_DIR, SECTION_TITLES, build_report, make_label, save_report, table_columns

# 127.0.0.1 means "this computer only": nobody on the network can reach it.
HOST = "127.0.0.1"
PORT = 5000
URL = f"http://{HOST}:{PORT}/"

# Where templates/ and static/ are. Normally next to app.py; inside the .exe,
# PyInstaller unpacks them to a temporary folder whose path is in sys._MEIPASS.
RESOURCE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))

app = Flask(
    __name__,
    template_folder=os.path.join(RESOURCE_DIR, "templates"),
    static_folder=os.path.join(RESOURCE_DIR, "static"),
)
app.json.sort_keys = False  # keep report sections in our order, not A-Z


@app.route("/")
def index():
    """Home page."""
    return render_template("index.html")


@app.route("/api/scan")
def scan():
    """Read all hardware details and return them as JSON."""
    return jsonify(collect_all())


@app.route("/api/report", methods=["POST"])
def create_report():
    """The browser sends the scan + test results. We grade them, save JSON + HTML, return the links."""
    report = build_report(request.get_json())
    html = render_template(
        "report.html", report=report,
        label=make_label, columns=table_columns, titles=SECTION_TITLES,
    )
    name = save_report(report, html)
    return jsonify({
        "html_url": f"/reports/{name}.html",
        "json_url": f"/reports/{name}.json",
        "folder": REPORTS_DIR,
        "file_name": name,
        "overall": report["summary"]["overall_result"],
    })


@app.route("/reports/<path:filename>")
def report_file(filename):
    """Serve a saved report. send_from_directory blocks paths outside reports/."""
    return send_from_directory(REPORTS_DIR, filename)


def open_browser():
    """Open the DeviceCheck page in the default browser."""
    sudo_user = os.environ.get("SUDO_USER")
    if sudo_user:
        # Started with sudo on Linux: open the browser as the normal user,
        # because browsers refuse (or misbehave) when run as root.
        uid = os.environ["SUDO_UID"]
        subprocess.Popen([
            "sudo", "-u", sudo_user, "env",
            f"XDG_RUNTIME_DIR=/run/user/{uid}",
            f"DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/{uid}/bus",
            "xdg-open", URL,
        ])
    else:
        webbrowser.open(URL)


if __name__ == "__main__":
    if not is_admin():
        print("Note: not running as admin/root, so some details will show 'Not available'.")
        print("  Linux:   sudo venv/bin/python app.py")
        print("  Windows: open the terminal with 'Run as administrator', then python app.py")
    # Wait 1 second so the server is ready before the browser asks for the page.
    threading.Timer(1, open_browser).start()
    print(f"DeviceCheck running at {URL}  (press Ctrl+C to stop)")
    app.run(host=HOST, port=PORT, debug=False)
