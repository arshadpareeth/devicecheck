"""Builds DeviceCheck into a single program file with PyInstaller.

Run:  venv/bin/python build.py          (Linux)
      venv\\Scripts\\python build.py      (Windows)
Result: dist/DeviceCheck.exe on Windows, dist/DeviceCheck on Linux.
"""

import os
import platform

import PyInstaller.__main__

# os.pathsep is ";" on Windows and ":" on Linux: PyInstaller's "source<sep>destination" format.
options = [
    "app.py",
    "--name=DeviceCheck",
    "--onefile",                                   # everything in one file
    "--clean",                                     # fresh build every time
    f"--add-data=templates{os.pathsep}templates",  # HTML pages
    f"--add-data=static{os.pathsep}static",        # CSS and JavaScript
]

if platform.system() == "Windows":
    # Ask for "Run as administrator" when started, so disk and battery details can be read.
    options.append("--uac-admin")

PyInstaller.__main__.run(options)
