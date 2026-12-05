// Controls the page: switching between steps and showing the hardware scan.

// Section titles in the order the scan returns them.
const SECTION_TITLES = {
    system: "System",
    motherboard: "Motherboard & BIOS",
    cpu: "CPU",
    memory: "RAM",
    storage: "Storage",
    battery: "Battery",
    graphics: "Graphics & display",
    network: "Network",
};

// These sections contain tables with many columns, so they use the full width.
const WIDE_SECTIONS = ["memory", "storage", "network"];

// Nicer names for keys that don't read well when just un-underscored.
const LABELS = {
    temperature_c: "Temperature (°C)",
    health_percent: "Health (%)",
    charge_percent: "Charge (%)",
    wear_percent_used: "Wear (% of life used)",
    power_on_hours: "Power-on hours",
    total_usable: "Total (usable by OS)",
    total_installed: "Total installed",
    bios_vendor: "BIOS vendor",
    bios_version: "BIOS version",
    bios_date: "BIOS date",
    gpus: "GPUs",
    mac: "MAC address",
    built_in: "Built-in screen",
};

let scanData = null;  // the latest scan result (sent with the report in a later step)

// ---------- Steps ----------

function showStep(name) {
    document.querySelectorAll(".step").forEach(section =>
        section.classList.toggle("hidden", section.id !== "step-" + name));
    document.querySelectorAll("#steps button").forEach(button =>
        button.classList.toggle("active", button.dataset.step === name));

    // Only listen to the keyboard while its test is on screen.
    keyboardActive = (name === "keyboard");
    document.activeElement.blur();  // so a focused button doesn't react to key presses
}

// ---------- Hardware scan ----------

async function runScan() {
    const button = document.getElementById("scan-button");
    const status = document.getElementById("scan-status");
    button.disabled = true;
    status.textContent = "Scanning hardware... (this can take a few seconds)";
    const startTime = Date.now();

    try {
        const response = await fetch("/api/scan");
        scanData = await response.json();
        renderScan(scanData);
        status.textContent = `Scan finished in ${((Date.now() - startTime) / 1000).toFixed(1)} s`;
    } catch (error) {
        status.textContent = "Scan failed: " + error;
    } finally {
        button.disabled = false;
    }
}

function renderScan(data) {
    // Line with time, OS and admin rights, plus a warning if not admin.
    const info = document.getElementById("scan-info");
    const scan = data.scan_info;
    info.textContent = `Scanned ${scan.scan_time} on ${scan.os}. ` +
        `Running as admin: ${scan.running_as_admin ? "yes" : "no"}.`;
    if (!scan.running_as_admin) {
        const warning = document.createElement("div");
        warning.className = "warning-box";
        warning.textContent = "Not running as admin, so serial numbers, RAM slots, disk health and " +
            "battery details may be missing. Restart DeviceCheck with sudo (Linux) or " +
            "'Run as administrator' (Windows).";
        info.appendChild(warning);
    }

    // One card per section.
    const cards = document.getElementById("scan-results");
    cards.textContent = "";
    for (const [section, title] of Object.entries(SECTION_TITLES)) {
        if (!(section in data)) continue;
        const card = document.createElement("div");
        card.className = "card";
        if (WIDE_SECTIONS.includes(section)) card.classList.add("wide");
        const heading = document.createElement("h2");
        heading.textContent = title;
        card.appendChild(heading);
        card.appendChild(renderValue(data[section]));
        cards.appendChild(card);
    }
}

// ---------- Turning scan data into HTML ----------

// "board_serial" -> "Board serial" (unless LABELS has a better name)
function makeLabel(key) {
    if (LABELS[key]) return LABELS[key];
    const text = key.replaceAll("_", " ");
    return text.charAt(0).toUpperCase() + text.slice(1);
}

// Builds HTML for any value: text, list, or object. Calls itself for nested data.
// Uses textContent everywhere, so hardware names are always shown as plain text.
function renderValue(value) {
    // A list of objects (disks, RAM slots, adapters) -> table with one row each.
    if (Array.isArray(value) && value.length && typeof value[0] === "object") {
        return renderTable(value);
    }
    // A list of plain values (e.g. GPU names) -> one per line.
    if (Array.isArray(value)) {
        const div = document.createElement("div");
        div.textContent = value.length ? value.join("\n") : "None found";
        div.style.whiteSpace = "pre-line";
        return div;
    }
    // An object -> two-column table: label | value.
    if (value !== null && typeof value === "object") {
        const table = document.createElement("table");
        for (const [key, item] of Object.entries(value)) {
            const row = table.insertRow();
            const th = document.createElement("th");
            th.textContent = makeLabel(key);
            row.appendChild(th);
            row.insertCell().appendChild(renderValue(item));
        }
        return table;
    }
    // A single value.
    const span = document.createElement("span");
    if (value === true) span.textContent = "Yes";
    else if (value === false) span.textContent = "No";
    else if (value === null || value === undefined) span.textContent = "";
    else span.textContent = value;
    if (String(value).startsWith("Not available")) span.className = "not-available";
    return span;
}

function renderTable(items) {
    // Columns = every key that appears in any item (empty RAM slots have fewer keys).
    const columns = [];
    for (const item of items) {
        for (const key of Object.keys(item)) {
            if (!columns.includes(key)) columns.push(key);
        }
    }
    const table = document.createElement("table");
    const header = table.insertRow();
    for (const column of columns) {
        const th = document.createElement("th");
        th.textContent = makeLabel(column);
        header.appendChild(th);
    }
    for (const item of items) {
        const row = table.insertRow();
        for (const column of columns) {
            row.insertCell().appendChild(renderValue(item[column]));
        }
    }
    return table;
}

// ---------- Report ----------

// Send the scan and all test results to Python, which grades and saves the report.
async function createReport() {
    const status = document.getElementById("report-status");
    const technician = document.getElementById("technician").value.trim();
    if (!technician) {
        status.textContent = "Please enter the technician name.";
        return;
    }
    if (!scanData) {
        status.textContent = "Please wait for the hardware scan to finish.";
        return;
    }

    status.textContent = "Creating report...";
    try {
        const response = await fetch("/api/report", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                scan: scanData,
                keyboard: keyboardResults(),
                touchpad: touchpadResults(),
                speaker: speakerTestResults(),
                technician: technician,
                notes: document.getElementById("notes").value,
            }),
        });
        if (!response.ok) throw new Error("server answered " + response.status);
        const saved = await response.json();
        showReportLinks(saved);
    } catch (error) {
        status.textContent = "Could not create the report: " + error;
    }
}

function showReportLinks(saved) {
    const status = document.getElementById("report-status");
    status.textContent = "";

    const result = document.createElement("p");
    result.textContent = `Report saved. Overall result: ${saved.overall}`;
    result.className = "report-result " + saved.overall.toLowerCase();

    const open = document.createElement("a");
    open.href = saved.html_url;
    open.target = "_blank";  // open in a new tab
    open.textContent = "Open report";
    open.className = "button-link";

    const json = document.createElement("a");
    json.href = saved.json_url;
    json.target = "_blank";
    json.textContent = "Open JSON";
    json.className = "button-link";

    const where = document.createElement("p");
    where.textContent = `Saved in ${saved.folder} as ${saved.file_name}.html and .json`;

    status.append(result, open, json, where);
}

// ---------- Start ----------

document.querySelectorAll("#steps button").forEach(button =>
    button.addEventListener("click", () => showStep(button.dataset.step)));
document.getElementById("scan-button").addEventListener("click", runScan);
document.getElementById("report-button").addEventListener("click", createReport);

setupKeyboardTest();
setupTouchpadTest();
setupSpeakerTest();
runScan();  // scan automatically when the page opens
