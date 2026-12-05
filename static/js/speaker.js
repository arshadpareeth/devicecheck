// Speaker test: plays a tone in the LEFT speaker only, then the RIGHT only.
// The technician listens and marks each side Pass or Fail.
// Uses the browser's Web Audio API: Oscillator (makes the tone)
//   -> Gain (volume) -> StereoPanner (left/right) -> speakers.

let audioContext = null;  // created on the first click (browsers require a click first)

// "Not tested" until the technician clicks Pass or Fail.
const speakerResults = { left: "Not tested", right: "Not tested" };

// side: "left" or "right"
function playTone(side) {
    if (!audioContext) audioContext = new AudioContext();
    const now = audioContext.currentTime;
    const seconds = 2;

    const oscillator = audioContext.createOscillator();
    // A sweep from low to high pitch: a damaged speaker rattles or buzzes at some pitches.
    oscillator.frequency.setValueAtTime(250, now);
    oscillator.frequency.exponentialRampToValueAtTime(2000, now + seconds);

    const gain = audioContext.createGain();
    gain.gain.value = 0.3;  // not too loud

    const panner = audioContext.createStereoPanner();
    panner.pan.value = side === "left" ? -1 : 1;  // -1 = only left, +1 = only right

    oscillator.connect(gain).connect(panner).connect(audioContext.destination);
    oscillator.start(now);
    oscillator.stop(now + seconds);

    // Now that this side has been played, allow marking it.
    document.querySelectorAll(`.mark-button[data-side="${side}"]`)
        .forEach(button => (button.disabled = false));
}

function markSpeaker(side, result) {
    speakerResults[side] = result;
    // Highlight the chosen button for this side.
    document.querySelectorAll(`.mark-button[data-side="${side}"]`).forEach(button =>
        button.classList.toggle("chosen", button.dataset.result === result));
    const label = document.getElementById(`speaker-${side}-result`);
    label.textContent = result;
    label.className = result === "Pass" ? "green" : "red";
}

// Everything the report needs about the speaker test (a copy, so it can't be changed by mistake).
function speakerTestResults() {
    return { ...speakerResults };
}

function setupSpeakerTest() {
    document.querySelectorAll(".play-button").forEach(button =>
        button.addEventListener("click", () => playTone(button.dataset.side)));
    document.querySelectorAll(".mark-button").forEach(button =>
        button.addEventListener("click", () => markSpeaker(button.dataset.side, button.dataset.result)));
}
