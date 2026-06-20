const stage = document.querySelector(".product-stage");
const playToggle = document.querySelector("#playToggle");
const progress = document.querySelector("#timelineProgress");
const elapsedTime = document.querySelector("#elapsedTime");
const steeringButtons = [...document.querySelectorAll("[data-steer]")];

const variants = {
  lift: {
    title: "Midnight City",
    artist: "M83",
    match: "91%",
    note: "Raises the energy without breaking the bright, cinematic direction."
  },
  familiar: {
    title: "Electric Feel",
    artist: "MGMT",
    match: "93%",
    note: "A more recognizable handoff that preserves the warm electronic palette."
  },
  vibe: {
    title: "Sweet Disposition",
    artist: "The Temper Trap",
    match: "89%",
    note: "Stays close to the current texture and keeps the room moving."
  }
};

let isPlaying = true;
let elapsed = 68;
const duration = 238;

function renderProgress() {
  const percent = Math.min(100, (elapsed / duration) * 100);
  progress.style.width = `${percent}%`;
  const minutes = Math.floor(elapsed / 60);
  const seconds = String(elapsed % 60).padStart(2, "0");
  elapsedTime.textContent = `${minutes}:${seconds}`;
}

playToggle.addEventListener("click", () => {
  isPlaying = !isPlaying;
  stage.classList.toggle("is-paused", !isPlaying);
  playToggle.setAttribute("aria-label", isPlaying ? "Pause preview" : "Play preview");
});

steeringButtons.forEach((button) => {
  button.addEventListener("click", () => {
    steeringButtons.forEach((item) => item.classList.remove("is-active"));
    button.classList.add("is-active");
    const variant = variants[button.dataset.steer];
    document.querySelector("#nextTitle").textContent = variant.title;
    document.querySelector("#nextArtist").textContent = variant.artist;
    document.querySelector("#nextMatch").textContent = variant.match;
    document.querySelector("#decisionNote").textContent = variant.note;
  });
});

window.setInterval(() => {
  if (!isPlaying) return;
  elapsed = elapsed >= duration ? 0 : elapsed + 1;
  renderProgress();
}, 1000);

renderProgress();
