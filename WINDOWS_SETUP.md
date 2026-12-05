# Windows setup and Step 7 (TEMPORARY – delete this file at the end)

Instructions for Claude Code running on the **Windows** side of Arshad's laptop.
Read `CLAUDE.md` first. It has the full context, the honesty rules and the section
"Next: Step 7 on Windows". This file turns that into an ordered checklist.

## Rules (same as on Linux)
- Do **one step at a time**. Before each step, say briefly what you will do.
  After it, show the result, explain any code change in simple words, and **wait for Arshad's go-ahead**.
- Never fake or hard-code hardware values. If something can't be read, show "Not available (reason)".
- Keep code short and commented in plain English. Arshad must be able to explain every line.
- Deadline: **today, Saturday 5 Dec 2026, 4:30 PM Dubai time.** Prefer small, safe fixes.
- Claude's shell may be Git Bash. For Windows commands, call `powershell -NoProfile -Command "..."` or `cmd /c ...`.
- The server (`app.py`) runs until stopped, so start it in the background and stop it when you're done testing.

Already done by Arshad by hand: installed VS Code, Claude Code and Git; cloned the repo;
opened VS Code with **Run as administrator**.

---

## Step 1: Check the setup
1. Confirm the terminal is running as Administrator:
   `powershell -NoProfile -Command "([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole('Administrators')"` must print `True`.
   If not, ask Arshad to reopen VS Code with "Run as administrator".
2. Set the commit identity **for this repo only**. Never use the old "arshad-centrric" account.
   ```
   git config user.name "Arshad Pareeth"
   git config user.email "156743056+arshadpareeth@users.noreply.github.com"
   ```
3. Check whether Python 3.12 is already installed: `py -3.12 --version`.

## Step 2: Install Python 3.12 (skip it if Step 1 found it)
```
winget install -e --id Python.Python.3.12 --scope machine --silent --accept-package-agreements --accept-source-agreements
```
- The terminal won't see the new PATH until it restarts. Use the Python launcher `py -3.12`, which works straight away,
  or the full path `"C:\Program Files\Python312\python.exe"`.
- If winget is missing or fails, ask Arshad to install Python 3.12 from python.org with "Add python.exe to PATH" ticked.
- Check it: `py -3.12 --version`

## Step 3: Virtual environment and packages
```
py -3.12 -m venv venv
venv\Scripts\python -m pip install --upgrade pip
venv\Scripts\python -m pip install -r requirements.txt
venv\Scripts\python -c "import flask, psutil, PyInstaller; print('packages OK')"
```

## Step 4: Hardware scan on real Windows (the main risk)
`collectors/windows.py` has never run on real Windows. Run the scan without the web server:
```
venv\Scripts\python -c "import json; from collectors import collect_all; print(json.dumps(collect_all(), indent=2))"
```
- List every section that shows `"error"`, a crash, or a value that looks wrong.
- Cross-check with the same laptop's Linux values in `samples/linux_*.json`:
  same serials, board, BIOS version, RAM slots, disk model and serial, battery capacities (Windows uses mWh, Linux mAh).
- The likely problem spots are listed in CLAUDE.md under "Next: Step 7 on Windows".
- Fix `collectors/windows.py` one problem at a time, re-running the scan after each fix. Keep the same result keys as
  `linux.py`, because the page and the report depend on them.
- Also run the scan once from a terminal that is **not** admin, if possible. Admin-only values must show
  "Not available (run as Administrator)", not crash.

## Step 5: Run the full app and the browser tests
```
venv\Scripts\python app.py
```
The browser should open at http://127.0.0.1:5000/. Arshad does the 4 steps by hand. Then check:
- Do any PowerShell console windows flash during the scan? There shouldn't be any.
- Keyboard test: what happens with the Win key and PrintScreen? (Windows reserves some keys.)
- About the Linux sample: there, "Left Win" was marked "not on this laptop". Ask Arshad whether Ubuntu's desktop
  grabbed the key (it never turned green). If so, add to the README's known limits:
  "Linux desktops (GNOME) may also grab the Win/Super key."
- Create a report and check it opens, looks right, and prints to PDF.

## Step 6: Build the .exe
```
venv\Scripts\python build.py
```
- The result is `dist\DeviceCheck.exe`, built with `--uac-admin`, so it should ask for administrator rights when started.
- Test it **from another folder**, for example copy it to the Desktop and double-click it:
  the browser opens, the scan works, and `reports\` is created next to the .exe.
- If Windows SmartScreen or the antivirus warns about the unsigned .exe, note it for the README.
- `build/`, `dist/` and `*.spec` are gitignored. Don't commit the .exe.

## Step 7: Windows sample report
Arshad does one complete, real run (all tests, his real name, real notes).
Copy that report's `.html` and `.json` into `samples/` with a `windows_` prefix,
for example `samples/windows_<serial>_<date>.html`. Never write or edit sample values by hand.

## Step 8: Update the docs, clean up, push
1. `README.md`, section "What was tested, and where": replace the Windows "Not tested yet" row with what was really
   tested (Windows version, run from source and as .exe, what worked, what didn't).
   Add any new Windows limits found in Steps 4–6.
2. `CLAUDE.md`: update "Current status", and remove the "Next: Step 7 on Windows" section once it's done.
3. **Delete this file** (`WINDOWS_SETUP.md`).
4. Show Arshad the `git status` and `git diff` summary, and **ask before** committing and pushing:
   `git add -A && git commit -m "Step 7: Windows tested, .exe build, Windows sample" && git push`
