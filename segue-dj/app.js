const examples = {
  trip: {
    brief: "Road trip to Big Sur, 4 friends, sunny morning. Use this playlist as the starting DNA: https://open.spotify.com/playlist/37i9dQZF1DX2sUQwD7tbmL. Breezy indie dance, warm vocals, nostalgic but not cheesy. Maya hates country and sad acoustic songs. Arjun wants a little Hindi or Bollywood every now and then. Start conversational, build energy after the first hour, make arrival feel cinematic.",
    group: "Maya: no country, no breakup songs.\nArjun: likes Kaytranada, old Bollywood, and Hindi hooks.\nSam: wants songs people recognize but not top-40 radio all night."
  },
  party: {
    brief: "Apartment pre-game, 12 people, starts at 9pm. Use this pasted list as DNA: Charli XCX, Kaytranada, Bad Bunny, PinkPantheress, Rihanna, Disclosure. Keep it social for 30 minutes, then go brighter and louder. No sad songs, no heavy techno, no 7-minute tracks.",
    group: "Nina hates aggressive EDM.\nDev wants some Afrobeats.\nHost says explicit is fine but nothing too abrasive."
  },
  dinner: {
    brief: "Dinner party for 6, low lights, people are talking. Use this Apple Music playlist link as inspiration: https://music.apple.com/us/playlist/example. Warm, modern, not sleepy. Mostly background for the first hour, then a little more groove for dessert.",
    group: "Ari: no country.\nLeah: likes Sade, Cleo Sol, Khruangbin.\nKeep vocals gentle and avoid anything too famous."
  }
};

const seedTracks = [
  { title: "Warm Windows", artist: "Mira Vale", vibe: "breezy indie dance", reason: "opens conversationally without feeling sleepy" },
  { title: "Coast Road", artist: "North Arcade", vibe: "sunny synth pop", reason: "keeps the trip bright and familiar" },
  { title: "Late Morning Signal", artist: "Kairo House", vibe: "soft electronic", reason: "matches the playlist DNA without going full club" },
  { title: "Silver Vista", artist: "The Slow Lanes", vibe: "nostalgic indie", reason: "adds warmth while avoiding sad acoustic territory" },
  { title: "Dil Se Drive", artist: "Asha Metro", vibe: "Hindi pop lift", reason: "honors Arjun's request as an occasional color" },
  { title: "Sunroof Frequency", artist: "Local Current", vibe: "indie dance", reason: "raises energy after the warmup" },
  { title: "Everywhere Soon", artist: "Juniper Club", vibe: "singalong", reason: "adds a recognizable group moment" },
  { title: "Arrival Lights", artist: "Canyon Radio", vibe: "cinematic sunset", reason: "points the set toward destination energy" }
];

const phases = [
  { name: "Warmup", width: 18, copy: "Conversational, easy, low-friction." },
  { name: "Cruise", width: 36, copy: "Steady motion, playlist DNA, no sharp turns." },
  { name: "Lift", width: 58, copy: "More rhythm, brighter hooks, selective discovery." },
  { name: "Peak", width: 82, copy: "Shared songs, bigger energy, fewer experiments." },
  { name: "Arrival", width: 100, copy: "Cinematic, memorable, clean landing." }
];

let state = {
  trackIndex: 0,
  phaseIndex: 0,
  intent: [],
  vetoes: [],
  nudges: []
};

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => Array.from(document.querySelectorAll(selector));

function extractIntent(text) {
  const lower = text.toLowerCase();
  const intent = [];
  const vetoes = [];
  const urls = text.match(/https?:\/\/\S+/g) || [];

  if (urls.length) intent.push(`reference: ${urls[0].replace(/[.,)]$/, "")}`);
  if (/road|drive|trip|destination|arrival/.test(lower)) intent.push("scenario: trip");
  if (/party|pre-game|pregame|apartment/.test(lower)) intent.push("scenario: party");
  if (/dinner|talking|background/.test(lower)) intent.push("social mode: background");
  if (/sun|beach|coast|morning|warm/.test(lower)) intent.push("mood: sunny/warm");
  if (/build|lift|more energy|peak|louder/.test(lower)) intent.push("arc: gradual build");
  if (/familiar|recognize|singalong|nostalgic/.test(lower)) intent.push("familiarity: medium-high");
  if (/discover|weird|less mainstream|surprise/.test(lower)) intent.push("discovery: higher");
  if (/hindi|bollywood/.test(lower)) intent.push("language color: Hindi/Bollywood");
  if (/indie|electronic|dance|synth/.test(lower)) intent.push("base: indie/electronic");
  if (/afrobeats/.test(lower)) intent.push("base: Afrobeats accent");

  const noMatches = text.match(/(?:no|avoid|hates?|hate|without|not too much)\s+([^.\n,]+)/gi) || [];
  noMatches.forEach((match) => {
    const cleaned = match
      .replace(/^(no|avoid|hates?|hate|without|not too much)\s+/i, "")
      .trim();
    if (cleaned.length > 2) vetoes.push(cleaned);
  });

  return {
    intent: [...new Set(intent)],
    vetoes: [...new Set(vetoes)]
  };
}

function renderIntent() {
  const board = $("#intentChips");
  board.innerHTML = "";

  const chips = [
    ...state.intent.map((label) => ({ label, type: "strong" })),
    ...state.vetoes.map((label) => ({ label: `veto: ${label}`, type: "veto" })),
    ...state.nudges.map((label) => ({ label: `live: ${label}`, type: "" }))
  ];

  if (!chips.length) {
    board.innerHTML = '<span class="chip">No intent extracted yet</span>';
    return;
  }

  chips.forEach((chip) => {
    const node = document.createElement("span");
    node.className = `chip ${chip.type}`;
    node.textContent = chip.label;
    board.appendChild(node);
  });
}

function renderPlan() {
  const plan = $("#setPlan");
  plan.innerHTML = "";
  phases.forEach((phase, index) => {
    const item = document.createElement("article");
    item.className = `timeline-item ${index === state.phaseIndex ? "active" : ""}`;
    item.innerHTML = `<h4>${phase.name}</h4><p>${phase.copy}</p>`;
    plan.appendChild(item);
  });
}

function renderQueue() {
  const list = $("#queueList");
  list.innerHTML = "";
  const queue = seedTracks.slice(state.trackIndex + 1, state.trackIndex + 6);
  queue.forEach((track, index) => {
    const item = document.createElement("li");
    item.innerHTML = `
      <span class="track-number">${index + 1}</span>
      <div>
        <strong>${track.title}</strong>
        <div class="track-meta">${track.artist} - ${track.vibe}</div>
      </div>
    `;
    list.appendChild(item);
  });
}

function renderNowPlaying() {
  const track = seedTracks[state.trackIndex % seedTracks.length];
  const phase = phases[state.phaseIndex];
  $("#phaseTitle").textContent = phase.name;
  $("#meterFill").style.width = `${phase.width}%`;
  $("#nowTrack").textContent = `${track.title} - ${track.artist}`;
  $("#nowReason").textContent = `Why this: ${track.reason}.`;
}

function renderAll() {
  renderNowPlaying();
  renderQueue();
  renderIntent();
  renderPlan();
}

function startSession() {
  const text = `${$("#sessionBrief").value}\n${$("#groupNotes").value}`;
  const extracted = extractIntent(text);
  state = {
    trackIndex: 0,
    phaseIndex: 0,
    intent: extracted.intent,
    vetoes: extracted.vetoes,
    nudges: []
  };
  renderAll();
}

function advanceTrack() {
  state.trackIndex = (state.trackIndex + 1) % seedTracks.length;
  const phaseFromProgress = Math.min(phases.length - 1, Math.floor(state.trackIndex / 2));
  state.phaseIndex = Math.max(state.phaseIndex, phaseFromProgress);
  renderAll();
}

$$("[data-example]").forEach((button) => {
  button.addEventListener("click", () => {
    const sample = examples[button.dataset.example];
    $("#sessionBrief").value = sample.brief;
    $("#groupNotes").value = sample.group;
  });
});

$("#startSession").addEventListener("click", startSession);
$("#advanceTrack").addEventListener("click", advanceTrack);

$$("[data-nudge]").forEach((button) => {
  button.addEventListener("click", () => {
    state.nudges.unshift(button.dataset.nudge);
    state.nudges = state.nudges.slice(0, 4);
    if (button.dataset.nudge === "more energy") state.phaseIndex = Math.min(phases.length - 1, state.phaseIndex + 1);
    if (button.dataset.nudge === "less energy") state.phaseIndex = Math.max(0, state.phaseIndex - 1);
    renderAll();
  });
});

renderAll();
