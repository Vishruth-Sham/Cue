const examples = {
  trip: {
    brief: "Road trip to Big Sur, 4 friends, sunny morning. Breezy indie dance, warm vocals, nostalgic but not cheesy. Maya hates country and sad acoustic songs. Arjun wants a little Hindi or Bollywood every now and then. Start conversational, build energy after the first hour, make arrival feel cinematic.",
    sources: "https://open.spotify.com/playlist/37i9dQZF1DX2sUQwD7tbmL\nM83 - Midnight City\nKaytranada - Lite Spots\nThe Temper Trap - Sweet Disposition",
    group: "Maya: no country, no breakup songs.\nArjun: likes Kaytranada, old Bollywood, and Hindi hooks.\nSam: wants songs people recognize but not top-40 radio all night."
  },
  party: {
    brief: "Apartment pre-game, 12 people, starts at 9pm. Keep it social for 30 minutes, then go brighter and louder. No sad songs, no heavy techno, no 7-minute tracks.",
    sources: "Charli XCX\nKaytranada\nBad Bunny\nPinkPantheress\nRihanna\nDisclosure",
    group: "Nina hates aggressive EDM.\nDev wants some Afrobeats.\nHost says explicit is fine but nothing too abrasive."
  },
  dinner: {
    brief: "Dinner party for 6, low lights, people are talking. Warm, modern, not sleepy. Mostly background for the first hour, then a little more groove for dessert.",
    sources: "https://music.apple.com/us/playlist/example\nSade\nCleo Sol\nKhruangbin",
    group: "Ari: no country.\nLeah: likes Sade, Cleo Sol, Khruangbin.\nKeep vocals gentle and avoid anything too famous."
  }
};

const seedTracks = [
  { title: "Warm Windows", artist: "Mira Vale", vibe: "breezy indie dance", reason: "opens conversationally without feeling sleepy", provider: "mock" },
  { title: "Coast Road", artist: "North Arcade", vibe: "sunny synth pop", reason: "keeps the trip bright and familiar", provider: "mock" },
  { title: "Late Morning Signal", artist: "Kairo House", vibe: "soft electronic", reason: "matches the playlist DNA without going full club", provider: "mock" },
  { title: "Silver Vista", artist: "The Slow Lanes", vibe: "nostalgic indie", reason: "adds warmth while avoiding sad acoustic territory", provider: "mock" },
  { title: "Dil Se Drive", artist: "Asha Metro", vibe: "Hindi pop lift", reason: "honors Arjun's request as an occasional color", provider: "mock" },
  { title: "Sunroof Frequency", artist: "Local Current", vibe: "indie dance", reason: "raises energy after the warmup", provider: "mock" },
  { title: "Everywhere Soon", artist: "Juniper Club", vibe: "singalong", reason: "adds a recognizable group moment", provider: "mock" },
  { title: "Arrival Lights", artist: "Canyon Radio", vibe: "cinematic sunset", reason: "points the set toward destination energy", provider: "mock" }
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
  nudges: [],
  feedbackLog: [],
  submittedFeedbackTypes: new Set(),
  sessionActive: false,
  backendSessionId: null,
  backendBrain: "local frontend",
  queue: [],
  youtubeVideos: [],
  youtubeIndex: 0,
  youtubeLoaded: false,
  youtubeAutoplayRequested: false
};

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => Array.from(document.querySelectorAll(selector));
let youtubePlayer = null;
let youtubeApiReady = false;

window.onYouTubeIframeAPIReady = () => {
  youtubeApiReady = true;
  renderYouTubeStatus();
  if (state.youtubeVideos.length && !state.youtubeLoaded) loadCurrentYouTubeVideo(state.youtubeAutoplayRequested);
};

function loadYouTubeApi() {
  if (window.YT && window.YT.Player) {
    window.onYouTubeIframeAPIReady();
    return;
  }
  if ($("#youtubeIframeApi")) return;

  const tag = document.createElement("script");
  tag.id = "youtubeIframeApi";
  tag.src = "https://www.youtube.com/iframe_api";
  document.head.appendChild(tag);
}

function parseYouTubeVideos(text) {
  const candidates = text
    .split(/[\s\n,]+/)
    .map((value) => value.trim().replace(/^["'([{<]+|[.,;:!?)\]}>]+$/g, ""))
    .filter(Boolean);

  const ids = [];
  candidates.forEach((candidate) => {
    let id = "";
    try {
      const url = new URL(candidate);
      if (url.hostname.includes("youtu.be")) id = url.pathname.slice(1);
      if (url.hostname.includes("youtube.com")) {
        id = url.searchParams.get("v") || "";
        if (!id && url.pathname.startsWith("/shorts/")) id = url.pathname.split("/")[2] || "";
        if (!id && url.pathname.startsWith("/embed/")) id = url.pathname.split("/")[2] || "";
      }
    } catch {
      if (/^[a-zA-Z0-9_-]{11}$/.test(candidate)) id = candidate;
    }

    const cleanId = id.replace(/[^a-zA-Z0-9_-]/g, "").slice(0, 11);
    if (cleanId.length === 11) ids.push(cleanId);
  });

  return [...new Set(ids)].map((id, index) => ({
    id,
    title: `YouTube track ${index + 1}`,
    artist: "Connected source",
    vibe: "user supplied",
    reason: "loaded from your YouTube playback links",
    provider: "youtube"
  }));
}

function tracksFromBackendQueue(queue) {
  return queue.map((track) => ({
    id: track.id,
    title: track.title,
    artist: track.artist,
    vibe: [...(track.moods || []), ...(track.genres || [])].slice(0, 3).join(", ") || "graph candidate",
    reason: track.reason || "ranked by the Cue graph",
    provider: track.youtubeId ? "youtube" : "graph",
    youtubeId: track.youtubeId || "",
    youtubeQuery: track.youtubeQuery || "",
    score: track.score
  }));
}

function youtubeVideosFromTracks(tracks) {
  return tracks
    .filter((track) => track.youtubeId)
    .map((track) => ({
      id: track.youtubeId,
      title: track.title,
      artist: track.artist,
      vibe: track.vibe,
      reason: track.reason,
      provider: "youtube"
    }));
}

function requestJson(path, payload) {
  return new Promise((resolve, reject) => {
    const callback = `CueJsonp_${Date.now()}_${Math.random().toString(16).slice(2)}`;
    const script = document.createElement("script");
    const timeout = window.setTimeout(() => {
      cleanup();
      reject(new Error("JSONP request timed out"));
    }, 5000);
    const cleanup = () => {
      window.clearTimeout(timeout);
      delete window[callback];
      script.remove();
    };
    window[callback] = (data) => {
      cleanup();
      resolve(data);
    };
    script.onerror = () => {
      cleanup();
      reject(new Error("JSONP request failed"));
    };
    script.src = `${path}.jsonp?callback=${callback}&payload=${encodeURIComponent(JSON.stringify(payload))}`;
    document.head.appendChild(script);
  });
}

function getYouTubeWatchUrl(videoId) {
  return `https://www.youtube.com/watch?v=${videoId}`;
}

function getSessionText() {
  return [
    $("#sessionBrief")?.value || "",
    $("#setSources")?.value || "",
    $("#groupFeedback")?.value || ""
  ].join("\n");
}

function parseSetSources(text) {
  const lines = text
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
  const urls = lines.filter((line) => /^https?:\/\//i.test(line));
  const seeds = lines.filter((line) => !/^https?:\/\//i.test(line));
  return { urls, seeds, count: lines.length };
}

function getActiveTracks() {
  if (!state.sessionActive) return [];
  if (state.queue.length) return state.queue;
  if (state.youtubeVideos.length) return state.youtubeVideos;
  return seedTracks;
}

function getActiveTrack() {
  const tracks = getActiveTracks();
  if (!tracks.length) return null;
  return tracks[state.trackIndex % tracks.length];
}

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
  const tracks = getActiveTracks();

  if (!tracks.length) {
    board.innerHTML = '<p class="reasoning-empty">Start a session to see why Cue is choosing each next track.</p>';
    return;
  }

  const upcoming = Array.from({ length: Math.min(4, Math.max(0, tracks.length - 1)) }, (_, offset) => {
    const index = (state.trackIndex + offset + 1) % tracks.length;
    return tracks[index];
  });

  upcoming.forEach((track, index) => {
    const node = document.createElement("article");
    node.className = "reasoning-item";
    node.innerHTML = `
      <span>${index + 1}</span>
      <div>
        <strong>${track.title}</strong>
        <p>${track.reason || "Picked as the next best fit for the current session state."}</p>
      </div>
    `;
    board.appendChild(node);
  });
}

function renderQueue() {
  const list = $("#queueList");
  list.innerHTML = "";
  const tracks = getActiveTracks();
  if (!tracks.length) {
    list.innerHTML = '<li class="empty-state">Start a DJ session to build the queue.</li>';
    return;
  }
  const queue = Array.from({ length: Math.min(5, Math.max(0, tracks.length - 1)) }, (_, offset) => {
    const index = (state.trackIndex + offset + 1) % tracks.length;
    return tracks[index];
  });
  queue.forEach((track, index) => {
    const item = document.createElement("li");
    item.innerHTML = `
      <span class="track-number">${index + 1}</span>
      <div>
        <strong>${track.title}</strong>
        <div class="track-meta">${track.artist} - ${track.vibe}${track.score ? ` - score ${track.score}` : ""}</div>
      </div>
    `;
    list.appendChild(item);
  });
}

function renderNowPlaying() {
  const track = getActiveTrack();
  const phase = phases[state.phaseIndex];
  $("#phaseTitle").textContent = phase.name;
  $("#brainStatus").textContent = `Brain: ${state.backendBrain}`;
  $("#meterFill").style.width = `${phase.width}%`;
  $("#advanceTrack").disabled = !state.sessionActive;
  if (!track) {
    $("#phaseTitle").textContent = "Waiting for brief";
    $("#meterFill").style.width = "12%";
    $("#nowTrack").textContent = "No session yet";
    $("#nowReason").textContent = "Add the trip/vibe context, add set sources, then start a DJ session.";
    return;
  }
  $("#nowTrack").textContent = `${track.title} - ${track.artist}`;
  $("#nowReason").textContent = track.provider === "youtube" ? "Playing from YouTube." : track.vibe;
}

function renderYouTubeStatus() {
  const status = $("#youtubeStatus");
  if (!status) return;
  if (!state.youtubeVideos.length) {
    status.textContent = state.queue.length ? "Graph queue ready, no playable ID yet" : "No YouTube source detected";
    return;
  }
  const loadedText = state.youtubeLoaded ? "loaded" : "ready";
  status.textContent = `${state.youtubeIndex + 1}/${state.youtubeVideos.length} ${loadedText}`;
}

function showPlayerNotice(message = "", videoId = "") {
  const notice = $("#playerNotice");
  if (!notice) return;
  if (!message) {
    notice.hidden = true;
    notice.innerHTML = "";
    return;
  }

  const link = videoId ? `<a href="${getYouTubeWatchUrl(videoId)}" target="_blank" rel="noreferrer">Open on YouTube</a>` : "";
  notice.hidden = false;
  notice.innerHTML = `<strong>${message}</strong>${link}`;
}

function renderYouTubeActions() {
  $("#loadYoutube").disabled = !state.youtubeVideos.length;
  $("#nextYoutube").disabled = state.youtubeVideos.length < 2;
}

function renderSourceStatus() {
  const status = $("#sourceStatus");
  if (!status) return;
  const sources = parseSetSources($("#setSources")?.value || "");
  const parts = [];
  if (sources.urls.length) parts.push(`${sources.urls.length} link${sources.urls.length === 1 ? "" : "s"}`);
  if (sources.seeds.length) parts.push(`${sources.seeds.length} seed${sources.seeds.length === 1 ? "" : "s"}`);
  status.textContent = parts.length ? parts.join(" + ") : "0 sources";
}

function formatFeedbackLabel(value) {
  return value.replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function renderFeedback() {
  const status = $("#feedbackStatus");
  if (status) {
    const count = state.feedbackLog.length;
    status.textContent = state.sessionActive
      ? (count ? `${count} logged` : "Ready for live feedback")
      : "Start a session first";
  }

  const inactive = !state.sessionActive;
  const textButton = $("#submitGroupFeedback");
  if (textButton) textButton.disabled = inactive;

  $$("[data-feedback-type]").forEach((button) => {
    const submitted = state.submittedFeedbackTypes.has(button.dataset.feedbackType);
    button.disabled = inactive || submitted;
    button.textContent = submitted ? "Submitted" : formatFeedbackLabel(button.dataset.nudge);
  });
}

function renderAll() {
  renderNowPlaying();
  renderQueue();
  renderIntent();
  renderYouTubeStatus();
  renderYouTubeActions();
  renderSourceStatus();
  renderFeedback();
}

function localSessionFallback(text, groupText) {
  const extracted = extractIntent(text);
  const youtubeVideos = parseYouTubeVideos(text);
  return {
    sessionId: null,
    intent: {
      chips: extracted.intent,
      avoid: extracted.vetoes,
      source: "frontend fallback"
    },
    queue: [],
    llm: { provider: "frontend fallback" },
    youtubeVideos,
    groupText
  };
}

async function startSession() {
  const groupText = $("#groupFeedback").value.trim();
  const sourceText = $("#setSources").value.trim();
  const text = getSessionText();
  let result = localSessionFallback(text, groupText);
  state.backendBrain = "connecting to backend";
  renderAll();

  try {
    result = await requestJson("/api/session/start", {
      brief: `${$("#sessionBrief").value}\n\nSet sources:\n${sourceText}`,
      groupFeedback: groupText
    });
  } catch {
    result.llm.provider = "frontend fallback - backend offline";
  }

  const extracted = extractIntent(text);
  const backendQueue = result.queue ? tracksFromBackendQueue(result.queue) : [];
  const typedYouTubeVideos = parseYouTubeVideos(text);
  const backendYouTubeVideos = youtubeVideosFromTracks(backendQueue);
  const youtubeVideos = typedYouTubeVideos.length ? typedYouTubeVideos : backendYouTubeVideos;
  const intent = result.intent || {};
  const intentChips = [
    ...(intent.scenario ? [`scenario: ${intent.scenario}`] : []),
    ...(intent.moods || []).map((value) => `mood: ${value}`),
    ...(intent.genres || []).map((value) => `base: ${value}`),
    ...(intent.languages || []).map((value) => `language color: ${value}`),
    ...(intent.referenceUrls || []).map((value) => `reference: ${value}`),
    ...(intent.chips || []),
    ...extracted.intent
  ];
  const vetoes = [...(intent.avoid || []), ...extracted.vetoes];

  state = {
    trackIndex: 0,
    phaseIndex: 0,
    intent: [...new Set(intentChips)],
    vetoes: [...new Set(vetoes)],
    nudges: [],
    feedbackLog: groupText ? [{ type: "initial-group-context", text: groupText }] : [],
    submittedFeedbackTypes: new Set(),
    sessionActive: true,
    backendSessionId: result.sessionId || null,
    backendBrain: result.llm?.provider || "local frontend",
    queue: backendQueue,
    youtubeVideos,
    youtubeIndex: 0,
    youtubeLoaded: false,
    youtubeAutoplayRequested: youtubeVideos.length > 0
  };
  renderAll();
  if (state.youtubeVideos.length) loadCurrentYouTubeVideo(true);
}

function advanceTrack() {
  const tracks = getActiveTracks();
  if (!tracks.length) return;
  state.trackIndex = (state.trackIndex + 1) % tracks.length;
  if (state.youtubeVideos.length) {
    state.youtubeIndex = state.trackIndex % state.youtubeVideos.length;
    loadCurrentYouTubeVideo(true);
  }
  const phaseFromProgress = Math.min(phases.length - 1, Math.floor(state.trackIndex / 2));
  state.phaseIndex = Math.max(state.phaseIndex, phaseFromProgress);
  renderAll();
}

function applyBackendResult(result) {
  const backendQueue = result.queue ? tracksFromBackendQueue(result.queue) : [];
  if (backendQueue.length) {
    state.queue = backendQueue;
    const backendYouTubeVideos = youtubeVideosFromTracks(backendQueue);
    if (backendYouTubeVideos.length && !state.youtubeVideos.length) {
      state.youtubeVideos = backendYouTubeVideos;
    }
  }
  if (result.intent) {
    const intent = result.intent;
    const intentChips = [
      ...(intent.scenario ? [`scenario: ${intent.scenario}`] : []),
      ...(intent.moods || []).map((value) => `mood: ${value}`),
      ...(intent.genres || []).map((value) => `base: ${value}`),
      ...(intent.languages || []).map((value) => `language color: ${value}`),
      ...(intent.referenceUrls || []).map((value) => `reference: ${value}`)
    ];
    state.intent = [...new Set([...state.intent, ...intentChips])];
    state.vetoes = [...new Set([...state.vetoes, ...(intent.avoid || [])])];
  }
  state.backendBrain = result.llm?.provider || state.backendBrain;
}

async function rerankFromFeedback(type, feedback) {
  if (!state.backendSessionId) return;

  try {
    applyBackendResult(await requestJson("/api/feedback", {
      sessionId: state.backendSessionId,
      type,
      feedback,
      brief: $("#sessionBrief").value,
      groupFeedback: state.feedbackLog.map((item) => item.text).join("\n")
    }));
  } catch {
    state.backendBrain = `${state.backendBrain} (feedback offline)`;
  }
}

async function submitGroupFeedback() {
  if (!state.sessionActive) return;
  const field = $("#groupFeedback");
  const text = field.value.trim();
  if (!text) return;

  const extracted = extractIntent(text);
  state.intent = [...new Set([...state.intent, ...extracted.intent])];
  state.vetoes = [...new Set([...state.vetoes, ...extracted.vetoes])];
  state.feedbackLog.unshift({ type: "free-text", text });
  field.value = "";
  await rerankFromFeedback("free-text", text);
  renderAll();
}

async function submitStructuredFeedback(button) {
  if (!state.sessionActive) return;
  const type = button.dataset.feedbackType;
  const nudge = button.dataset.nudge;
  if (state.submittedFeedbackTypes.has(type)) return;

  state.submittedFeedbackTypes.add(type);
  state.nudges.unshift(nudge);
  state.nudges = state.nudges.slice(0, 4);
  state.feedbackLog.unshift({ type, text: nudge });
  if (nudge === "more energy") state.phaseIndex = Math.min(phases.length - 1, state.phaseIndex + 1);
  if (nudge === "less energy") state.phaseIndex = Math.max(0, state.phaseIndex - 1);
  await rerankFromFeedback(type, nudge);
  renderAll();
}

function loadCurrentYouTubeVideo(autoplay = false) {
  if (!state.youtubeVideos.length || !youtubeApiReady || !window.YT) {
    renderYouTubeStatus();
    return;
  }

  const video = state.youtubeVideos[state.youtubeIndex];
  state.youtubeAutoplayRequested = autoplay;
  showPlayerNotice();
  const playerVars = {
    playsinline: 1,
    rel: 0,
    modestbranding: 1,
    origin: window.location.origin
  };

  if (!youtubePlayer) {
    youtubePlayer = new YT.Player("youtubePlayer", {
      width: "100%",
      height: "100%",
      videoId: video.id,
      playerVars,
      events: {
        onReady: (event) => {
          state.youtubeLoaded = true;
          if (autoplay) event.target.playVideo();
          renderAll();
        },
        onStateChange: (event) => {
          if (event.data === YT.PlayerState.ENDED) advanceTrack();
        },
        onError: () => {
          $("#youtubeStatus").textContent = "Embed blocked";
          showPlayerNotice("This video cannot play inside Cue.", video.id);
        }
      }
    });
    return;
  }

  if (autoplay) {
    youtubePlayer.loadVideoById(video.id);
  } else {
    youtubePlayer.cueVideoById(video.id);
  }
  state.youtubeLoaded = true;
  renderAll();
}

$$("[data-example]").forEach((button) => {
  button.addEventListener("click", () => {
    const sample = examples[button.dataset.example];
    $("#sessionBrief").value = sample.brief;
    $("#setSources").value = sample.sources;
    $("#groupFeedback").value = sample.group;
    renderSourceStatus();
  });
});

$("#startSession").addEventListener("click", startSession);
$("#advanceTrack").addEventListener("click", advanceTrack);
$("#loadYoutube").addEventListener("click", () => loadCurrentYouTubeVideo(true));
$("#nextYoutube").addEventListener("click", advanceTrack);
$("#submitGroupFeedback").addEventListener("click", submitGroupFeedback);
$("#setSources").addEventListener("input", renderSourceStatus);

$$("[data-feedback-type]").forEach((button) => {
  button.addEventListener("click", () => {
    submitStructuredFeedback(button);
  });
});

loadYouTubeApi();
renderAll();
