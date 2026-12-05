// Touchpad test: a grid of cells that turn green as the cursor moves over them,
// plus checks for left click, right click and two-finger scroll (up and down).

const GRID_COLUMNS = 16;
const GRID_ROWS = 9;

// What has worked so far. Coverage is counted from the green cells.
const touchpadChecks = {
    left_click: false,
    right_click: false,
    scroll_up: false,
    scroll_down: false,
};

const CHECK_LABELS = {
    left_click: "Left click",
    right_click: "Right click",
    scroll_up: "Scroll up",
    scroll_down: "Scroll down",
};

function drawTouchpadGrid() {
    const grid = document.getElementById("touchpad-grid");
    grid.style.gridTemplateColumns = `repeat(${GRID_COLUMNS}, 1fr)`;
    for (let i = 0; i < GRID_COLUMNS * GRID_ROWS; i++) {
        const cell = document.createElement("div");
        cell.className = "cell";
        grid.appendChild(cell);
    }
}

function coveragePercent() {
    const touched = document.querySelectorAll("#touchpad-grid .cell.touched").length;
    return Math.round(touched / (GRID_COLUMNS * GRID_ROWS) * 100);
}

// ---------- Events (only inside the grid) ----------

function handlePointerMove(event) {
    // event.target is the cell under the cursor.
    if (event.target.classList.contains("cell")) {
        event.target.classList.add("touched");
        updateTouchpadSummary();
    }
}

function handleMouseDown(event) {
    if (event.button === 0) touchpadChecks.left_click = true;   // 0 = left button
    if (event.button === 2) touchpadChecks.right_click = true;  // 2 = right button
    updateTouchpadSummary();
}

function handleWheel(event) {
    event.preventDefault();  // don't scroll the page while testing
    if (event.deltaY < 0) touchpadChecks.scroll_up = true;
    if (event.deltaY > 0) touchpadChecks.scroll_down = true;
    updateTouchpadSummary();
}

function resetTouchpadTest() {
    document.querySelectorAll("#touchpad-grid .cell").forEach(cell => cell.classList.remove("touched"));
    for (const check in touchpadChecks) touchpadChecks[check] = false;
    updateTouchpadSummary();
}

// ---------- Results ----------

// Everything the report needs about the touchpad test.
function touchpadResults() {
    const coverage = coveragePercent();
    const anyCheck = Object.values(touchpadChecks).some(done => done);
    return {
        tested: coverage > 0 || anyCheck,
        coverage_percent: coverage,
        ...touchpadChecks,  // left_click, right_click, scroll_up, scroll_down
    };
}

function updateTouchpadSummary() {
    document.getElementById("touchpad-coverage").textContent = `Coverage: ${coveragePercent()}%`;

    // One line per check: a tick when it worked, a cross while it hasn't.
    const list = document.getElementById("touchpad-checks");
    list.textContent = "";
    for (const [check, done] of Object.entries(touchpadChecks)) {
        const item = document.createElement("li");
        item.textContent = `${done ? "✔" : "✘"} ${CHECK_LABELS[check]}`;
        item.className = done ? "green" : "grey";
        list.appendChild(item);
    }
}

// ---------- Start ----------

function setupTouchpadTest() {
    drawTouchpadGrid();
    const grid = document.getElementById("touchpad-grid");
    grid.addEventListener("pointermove", handlePointerMove);
    grid.addEventListener("mousedown", handleMouseDown);
    grid.addEventListener("contextmenu", event => event.preventDefault());  // no right-click menu
    grid.addEventListener("wheel", handleWheel, { passive: false });  // passive:false allows preventDefault
    document.getElementById("touchpad-reset").addEventListener("click", resetTouchpadTest);
    updateTouchpadSummary();
}
