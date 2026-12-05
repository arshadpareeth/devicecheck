"""DeviceCheck - laptop diagnostic tool.

Starts a small web server on this computer only (127.0.0.1)
and opens the browser to show the DeviceCheck page.
"""

import threading
import webbrowser

from flask import Flask, render_template

# 127.0.0.1 means "this computer only": nobody on the network can reach it.
HOST = "127.0.0.1"
PORT = 5000

app = Flask(__name__)


@app.route("/")
def index():
    """Home page."""
    return render_template("index.html")


def open_browser():
    """Open the DeviceCheck page in the default browser."""
    webbrowser.open(f"http://{HOST}:{PORT}/")


if __name__ == "__main__":
    # Wait 1 second so the server is ready before the browser asks for the page.
    threading.Timer(1, open_browser).start()
    print(f"DeviceCheck running at http://{HOST}:{PORT}/  (press Ctrl+C to stop)")
    app.run(host=HOST, port=PORT, debug=False)
