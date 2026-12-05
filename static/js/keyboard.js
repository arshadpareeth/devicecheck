// Keyboard test: draws a laptop keyboard and turns each key green when pressed.
// We use event.code, which is the PHYSICAL key position (e.g. "KeyQ"),
// so the test works with any language layout (English, Arabic, ...).

// app.js sets this to true only while the keyboard step is on screen.
let keyboardActive = false;

// Keys pressed that are not drawn on our keyboard (e.g. volume, brightness).
const otherKeys = new Set();

// ---------- Layout ----------
// Each key is [code, label, width]. Width 1 = a normal key.

function letterKeys(letters) {
    return letters.split("").map(letter => ["Key" + letter, letter]);
}

function functionKeys() {
    const keys = [];
    for (let n = 1; n <= 12; n++) keys.push(["F" + n, "F" + n]);
    return keys;
}

const MAIN_ROWS = [
    [["Escape", "Esc"], ...functionKeys(), ["PrintScreen", "PrtSc"], ["Insert", "Ins"], ["Delete", "Del"],
     ["Home", "Home"], ["End", "End"], ["PageUp", "PgUp"], ["PageDown", "PgDn"]],
    [["Backquote", "`"], ["Digit1", "1"], ["Digit2", "2"], ["Digit3", "3"], ["Digit4", "4"], ["Digit5", "5"],
     ["Digit6", "6"], ["Digit7", "7"], ["Digit8", "8"], ["Digit9", "9"], ["Digit0", "0"],
     ["Minus", "-"], ["Equal", "="], ["Backspace", "Backspace", 2]],
    [["Tab", "Tab", 1.5], ...letterKeys("QWERTYUIOP"), ["BracketLeft", "["], ["BracketRight", "]"], ["Backslash", "\\", 1.5]],
    [["CapsLock", "Caps", 1.75], ...letterKeys("ASDFGHJKL"), ["Semicolon", ";"], ["Quote", "'"], ["Enter", "Enter", 2.25]],
    [["ShiftLeft", "Shift", 2.25], ...letterKeys("ZXCVBNM"), ["Comma", ","], ["Period", "."], ["Slash", "/"], ["ShiftRight", "Shift", 2.75]],
    [["ControlLeft", "Ctrl", 1.25], ["Fn", "Fn"], ["MetaLeft", "Win", 1.25], ["AltLeft", "Alt", 1.25], ["Space", "Space", 5],
     ["AltRight", "Alt", 1.25], ["ContextMenu", "Menu"], ["ControlRight", "Ctrl", 1.25],
     ["ArrowLeft", "←"], ["ArrowUp", "↑"], ["ArrowDown", "↓"], ["ArrowRight", "→"]],
];

const NUMPAD_ROWS = [
    [["NumLock", "Num"], ["NumpadDivide", "/"], ["NumpadMultiply", "*"], ["NumpadSubtract", "-"]],
    [["Numpad7", "7"], ["Numpad8", "8"], ["Numpad9", "9"], ["NumpadAdd", "+"]],
    [["Numpad4", "4"], ["Numpad5", "5"], ["Numpad6", "6"]],
    [["Numpad1", "1"], ["Numpad2", "2"], ["Numpad3", "3"], ["NumpadEnter", "Enter"]],
    [["Numpad0", "0", 2], ["NumpadDecimal", "."]],
];

// ---------- Drawing ----------

function drawKeys(container, rows) {
    for (const row of rows) {
        const rowDiv = document.createElement("div");
        rowDiv.className = "key-row";
        for (const [code, label, width = 1] of row) {
            const key = document.createElement("div");
            key.className = "key";
            key.dataset.code = code;
            key.textContent = label;
            key.style.flex = width;  // wide keys take more space
            if (code === "Fn") {
                key.classList.add("untestable");
                key.title = "Fn is handled inside the laptop and never reaches the computer";
            } else {
                key.title = "Click to mark as not on this laptop";
                key.addEventListener("click", () => toggleNotPresent(key));
            }
            rowDiv.appendChild(key);
        }
        container.appendChild(rowDiv);
    }
}

// ---------- Helpers ----------

function numpadShown() {
    return document.getElementById("numpad-toggle").checked;
}

// The keys that count for this laptop (Fn excluded, numpad only if ticked).
function testableKeys() {
    let keys = [...document.querySelectorAll("#keyboard-main .key:not(.untestable)")];
    if (numpadShown()) {
        keys = keys.concat([...document.querySelectorAll("#keyboard-numpad .key")]);
    }
    return keys;
}

function findKey(code) {
    return testableKeys().find(key => key.dataset.code === code);
}

// A readable name for lists, e.g. "Left Shift" or "Numpad 7".
function keyName(key) {
    const code = key.dataset.code;
    const label = key.textContent;
    if (code.startsWith("Numpad")) return "Numpad " + label;
    // Keys that exist twice: ShiftLeft -> "Left Shift", ControlRight -> "Right Ctrl"
    const side = code.match(/^(Shift|Control|Alt|Meta)(Left|Right)$/);
    if (side) return side[2] + " " + label;
    return label;
}

// ---------- Events ----------

function handleKeyDown(event) {
    if (!keyboardActive) return;
    event.preventDefault();  // stop Tab, F5, Backspace etc. from acting on the page

    const key = findKey(event.code);
    if (key) {
        key.classList.remove("not-present");  // it was pressed, so it exists
        key.classList.add("pressed", "down");
    } else {
        // Media keys sometimes have no code, so fall back to the key name.
        otherKeys.add(event.code || event.key);
    }
    updateKeyboardSummary();
}

function handleKeyUp(event) {
    if (!keyboardActive) return;
    event.preventDefault();

    const key = findKey(event.code);
    if (key) {
        key.classList.remove("down");
        // Windows sends only a "key up" for PrintScreen, so count it here too.
        key.classList.add("pressed");
    }
    updateKeyboardSummary();
}

function toggleNotPresent(key) {
    if (key.classList.contains("pressed")) return;  // a working key is clearly present
    key.classList.toggle("not-present");
    updateKeyboardSummary();
}

function resetKeyboardTest() {
    document.querySelectorAll(".key").forEach(key => key.classList.remove("pressed", "down", "not-present"));
    otherKeys.clear();
    updateKeyboardSummary();
}

// ---------- Results ----------

// Everything the report needs about the keyboard test.
function keyboardResults() {
    const keys = testableKeys();
    const present = keys.filter(key => !key.classList.contains("not-present"));
    const missed = present.filter(key => !key.classList.contains("pressed"));
    return {
        tested: present.length > missed.length,  // at least one key was pressed
        total_keys: present.length,
        pressed: present.length - missed.length,
        missed: missed.map(keyName),
        not_on_this_laptop: keys.filter(key => key.classList.contains("not-present")).map(keyName),
        other_keys: [...otherKeys],
        has_numpad: numpadShown(),
    };
}

function updateKeyboardSummary() {
    const r = keyboardResults();
    const allWork = r.missed.length === 0;
    const lines = [
        `Pressed ${r.pressed} of ${r.total_keys} keys. ` +
        (allWork ? "All keys work." : "Not pressed yet: " + r.missed.join(", ")),
    ];
    if (r.not_on_this_laptop.length) lines.push("Marked as not on this laptop: " + r.not_on_this_laptop.join(", "));
    if (r.other_keys.length) lines.push("Other keys: " + r.other_keys.join(", "));

    // textContent (not innerHTML) so key names are always shown as plain text.
    const summary = document.getElementById("keyboard-summary");
    summary.textContent = "";
    lines.forEach((line, index) => {
        const div = document.createElement("div");
        div.textContent = line;
        if (index === 0 && allWork) div.className = "green";
        summary.appendChild(div);
    });
}

// ---------- Start ----------

function setupKeyboardTest() {
    drawKeys(document.getElementById("keyboard-main"), MAIN_ROWS);
    drawKeys(document.getElementById("keyboard-numpad"), NUMPAD_ROWS);

    document.addEventListener("keydown", handleKeyDown);
    document.addEventListener("keyup", handleKeyUp);

    document.getElementById("numpad-toggle").addEventListener("change", event => {
        document.getElementById("keyboard-numpad").classList.toggle("hidden", !event.target.checked);
        event.target.blur();  // so Space doesn't toggle the box again
        updateKeyboardSummary();
    });
    document.getElementById("keyboard-reset").addEventListener("click", event => {
        event.target.blur();
        resetKeyboardTest();
    });
    updateKeyboardSummary();
}
