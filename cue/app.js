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
  nudges: [],
  feedbackLog: [],
  pendingFeedback: [],
  songFeedbackSubmitted: false,
  songFeedbackType: "",
  sessionActive: false,
  sessionEndedMessage: "",
  backendSessionId: null,
  backendBrain: "local frontend",
  poolMessage: "",
  queue: [],
  playedTrackIds: [],
  embeddingMap: null,
  youtubeVideos: [],
  youtubeIndex: 0,
  youtubeLoaded: false,
  youtubeAutoplayRequested: false,
  sessionVectorMeta: null,
  pendingWork: null
};

let spotifySources = [];

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => Array.from(document.querySelectorAll(selector));
let youtubePlayer = null;
let youtubeApiReady = false;
let recommendationTimers = [];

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

function resetInitialFormState() {
  ["#sessionBrief", "#spotifySourceInput"].forEach((selector) => {
    const field = $(selector);
    if (field) field.value = "";
  });
  spotifySources = [];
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
    vibe: [...(track.moods || []), ...(track.genres || [])].slice(0, 3).join(", ") || "playlist match",
    reason: track.reason || "Ranked from your session context and playlist pool.",
    provider: track.provider || (track.youtubeId ? "youtube" : "playlist"),
    youtubeId: track.youtubeId || "",
    youtubeQuery: track.youtubeQuery || "",
    score: track.score
  }));
}

function getPoolMessage() {
  return state.poolMessage || "Cue has no playable set tracks yet.";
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

async function requestJson(path, payload, timeoutMs = 30000) {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal: controller.signal
    });
    if (!response.ok) throw new Error(`Backend returned ${response.status}`);
    return await response.json();
  } finally {
    window.clearTimeout(timeout);
  }
}

async function requestGetJson(path, timeoutMs = 30000) {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(path, {
      method: "GET",
      signal: controller.signal
    });
    if (!response.ok) throw new Error(`Backend returned ${response.status}`);
    return await response.json();
  } finally {
    window.clearTimeout(timeout);
  }
}

function getYouTubeWatchUrl(videoId) {
  return `https://www.youtube.com/watch?v=${videoId}`;
}

function getYouTubeSearchUrl(track) {
  return `https://www.youtube.com/results?search_query=${encodeURIComponent(`${track.artist} ${track.title}`)}`;
}

function getSessionText() {
  return [
    $("#sessionBrief")?.value || "",
    buildSetSourcesPayload(),
    $("#groupFeedback")?.value || ""
  ].join("\n");
}

function containsUrl(text) {
  return /(https?:\/\/|www\.|open\.spotify\.com\/|youtube\.com\/|youtu\.be\/)/i.test(text);
}

function normalizeSpotifySource(value) {
  const trimmed = value.trim();
  if (!trimmed) return "";
  try {
    const url = new URL(trimmed);
    if (!url.hostname.includes("spotify.com")) return "";
    if (!url.pathname.startsWith("/playlist/")) return "";
    return `${url.origin}${url.pathname}`;
  } catch {
    return "";
  }
}

function buildSetSourcesPayload() {
  return spotifySources.join("\n");
}

function parseSetSources() {
  return {
    urls: [...spotifySources],
    count: spotifySources.length
  };
}

function setFormNotice(selector, message, tone = "neutral") {
  const node = $(selector);
  if (!node) return;
  node.textContent = message;
  node.dataset.tone = tone;
}

function renderSourceLists() {
  const spotifyList = $("#spotifySourceList");
  if (spotifyList) {
    spotifyList.innerHTML = spotifySources.length
      ? spotifySources.map((value, index) => `
        <li>
          <span>${value}</span>
          <button type="button" class="source-remove" data-source-kind="spotify" data-source-index="${index}" aria-label="Remove Spotify source ${index + 1}">Remove</button>
        </li>
      `).join("")
      : '<li class="source-empty">No Spotify playlists added yet.</li>';
  }
}

function renderBriefNotice() {
  const brief = $("#sessionBrief")?.value || "";
  if (containsUrl(brief)) {
    setFormNotice("#briefNotice", "Text only.", "warning");
    return false;
  }
  setFormNotice("#briefNotice", "Text only.", "neutral");
  return true;
}

function addSpotifySource() {
  const input = $("#spotifySourceInput");
  if (!input) return;
  const normalized = normalizeSpotifySource(input.value);
  if (!normalized) {
    setFormNotice("#sourceNotice", "Invalid Spotify link.", "warning");
    return;
  }
  if (spotifySources.includes(normalized)) {
    setFormNotice("#sourceNotice", "Already added.", "warning");
    input.value = "";
    return;
  }
  spotifySources.push(normalized);
  input.value = "";
  setFormNotice("#sourceNotice", "Playlist links only.", "neutral");
  renderAll();
}

function removeSource(kind, index) {
  const target = Number(index);
  if (!Number.isInteger(target) || target < 0) return;
  if (kind === "spotify") spotifySources.splice(target, 1);
  renderAll();
}

function getActiveTracks() {
  if (!state.sessionActive) return [];
  if (state.queue.length) return state.queue;
  if (state.youtubeVideos.length) return state.youtubeVideos;
  return [];
}

function getActiveTrack() {
  const tracks = getActiveTracks();
  if (!tracks.length) return null;
  return tracks[0];
}

function getPlayedTrackIds() {
  return [...state.playedTrackIds];
}

function formatMatchPercent(score) {
  if (!Number.isFinite(score)) return "";
  return `${Math.round(score * 100)}%`;
}

function renderQueue() {
  const list = $("#queueList");
  if (!list) return;
  list.innerHTML = "";
  const tracks = getActiveTracks();
  if (!tracks.length) {
    list.innerHTML = state.sessionActive
      ? `<li class="empty-state">${getPoolMessage()}</li>`
      : '<li class="empty-state">Start a DJ session to build the queue.</li>';
    return;
  }
  const queue = Array.from({ length: Math.min(5, Math.max(0, tracks.length - 1)) }, (_, offset) => {
    return tracks[offset + 1];
  });
  queue.forEach((track, index) => {
    const item = document.createElement("li");
    const action = track.youtubeId
      ? ""
      : `<a class="queue-action" href="${getYouTubeSearchUrl(track)}" target="_blank" rel="noreferrer">Search YouTube</a>`;
    item.innerHTML = `
      <span class="track-number">${index + 1}</span>
      <div class="queue-copy">
        <strong>${track.title}</strong>
        <div class="track-meta">${track.artist} - ${track.vibe}${Number.isFinite(track.score) ? ` - ${formatMatchPercent(track.score)} match` : ""}</div>
        <p class="queue-reason">${track.reason || "Picked as the next best fit for the current session state."}</p>
      </div>
      ${action}
    `;
    list.appendChild(item);
  });
}

function renderNowPlaying() {
  const button = $("#advanceTrack");
  if (button) button.disabled = !state.sessionActive;
}

function renderNowPlayingCard() {
  const card = $("#nowPlayingCard");
  if (!card) return;
  const track = getActiveTrack();
  if (!state.sessionActive || !track) {
    card.innerHTML = `
      <div class="now-playing-head">
        <span class="now-playing-orb">CU</span>
        <div>
          <strong>${state.sessionEndedMessage ? "Session complete" : "Waiting"}</strong>
          <p>${state.sessionEndedMessage || "Start a session."}</p>
        </div>
      </div>
    `;
    return;
  }

  card.innerHTML = `
    <div class="now-playing-head">
      <span class="now-playing-orb">${trackGlyph(track)}</span>
      <div>
        <strong>${track.title}</strong>
        <p>${track.artist}</p>
      </div>
    </div>
    <div class="now-playing-meta">
      <span>${track.vibe || "playlist match"}</span>
      <span>${Number.isFinite(track.score) ? `${formatMatchPercent(track.score)} match` : "live"}</span>
    </div>
  `;
}

function renderYouTubeStatus() {
  const status = $("#youtubeStatus");
  if (!status) return;
  if (!state.youtubeVideos.length) {
    status.textContent = state.queue.length ? "No video" : (state.sessionEndedMessage ? "Done" : "Idle");
    if (state.queue.length) {
      showPlayerNotice("No YouTube match.");
    } else if (state.sessionEndedMessage) {
      showPlayerNotice(state.sessionEndedMessage);
    }
    return;
  }
  showPlayerNotice();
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

function renderSourceStatus() {
  const status = $("#sourceStatus");
  if (!status) return;
  const sources = parseSetSources();
  const parts = [];
  if (sources.urls.length) parts.push(`${sources.urls.length} Spotify`);
  status.textContent = parts.length ? parts.join(" + ") : "0 sources";
}

function formatFeedbackLabel(value) {
  return value.replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function renderFeedback() {
  const status = $("#feedbackStatus");
  if (status) {
    const count = state.feedbackLog.length;
    const pending = state.pendingFeedback.length;
    status.textContent = state.sessionActive
      ? (state.songFeedbackSubmitted ? "Locked" : (pending ? `${pending} queued` : (count ? `${count} logged` : "Ready")))
      : "Idle";
  }

  const inactive = !state.sessionActive || Boolean(state.pendingWork);
  const textButton = $("#submitGroupFeedback");
  if (textButton) textButton.disabled = true;

  $$("[data-feedback-type]").forEach((button) => {
    const selected = state.songFeedbackType === button.dataset.feedbackType;
    const label = button.dataset.label || formatFeedbackLabel(button.dataset.nudge);
    button.disabled = inactive || state.songFeedbackSubmitted;
    button.textContent = selected ? `Selected: ${label}` : label;
  });
}

function clusterColor(clusterId) {
  const palette = [
    "rgba(139, 92, 246, 0.9)",
    "rgba(34, 211, 238, 0.9)",
    "rgba(236, 72, 153, 0.9)",
    "rgba(99, 102, 241, 0.9)",
    "rgba(16, 185, 129, 0.9)",
    "rgba(244, 114, 182, 0.9)"
  ];
  if (clusterId === -1) return "rgba(167, 167, 178, 0.55)";
  return palette[Math.abs(clusterId) % palette.length];
}

function escapeHtml(value) {
  return String(value || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll("\"", "&quot;");
}

function renderEmbeddingMap() {
  const map = $("#embeddingMap");
  const legend = $("#mapLegend");
  const status = $("#mapStatus");
  if (!map || !legend || !status) return;

  const points = state.embeddingMap?.points || [];
  if (!state.sessionActive && !state.sessionEndedMessage) {
    status.textContent = "Idle";
    map.innerHTML = '<div class="map-empty">Start a session.</div>';
    legend.innerHTML = "";
    return;
  }
  if (!points.length) {
    status.textContent = "Loading";
    map.innerHTML = '<div class="map-empty">Building map.</div>';
    legend.innerHTML = "";
    return;
  }

  const currentTrackId = getActiveTrack()?.id || state.embeddingMap?.current_song_id || "";
  const xs = points.map((point) => Number(point.x) || 0);
  const ys = points.map((point) => Number(point.y) || 0);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const minY = Math.min(...ys);
  const maxY = Math.max(...ys);
  const width = 920;
  const height = 360;
  const pad = 28;
  const spanX = Math.max(1e-6, maxX - minX);
  const spanY = Math.max(1e-6, maxY - minY);

  const circles = points.map((point) => {
    const x = pad + (((Number(point.x) || 0) - minX) / spanX) * (width - (pad * 2));
    const y = height - pad - (((Number(point.y) || 0) - minY) / spanY) * (height - (pad * 2));
    const active = point.song_id === currentTrackId;
    const radius = active ? 9 : 5.5;
    return `
      <g class="map-point-group ${active ? "is-active" : ""}">
        ${active ? `<circle cx="${x}" cy="${y}" r="${radius + 7}" fill="rgba(236,72,153,0.16)"></circle>` : ""}
        <circle
          class="map-point ${active ? "is-active" : ""}"
          cx="${x}"
          cy="${y}"
          r="${radius}"
          fill="${clusterColor(Number(point.cluster_id))}"
          data-song-id="${escapeHtml(point.song_id)}"
        >
          <title>${escapeHtml(point.title)} - ${escapeHtml(point.artist)} (cluster ${point.cluster_id})</title>
        </circle>
        ${active ? `<text x="${x + 12}" y="${y - 12}" class="map-point-label">Now</text>` : ""}
      </g>
    `;
  }).join("");

  map.innerHTML = `
    <svg class="map-svg" viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" aria-label="Song embedding map">
      <defs>
        <radialGradient id="mapGlow" cx="50%" cy="50%" r="70%">
          <stop offset="0%" stop-color="rgba(139,92,246,0.14)"></stop>
          <stop offset="100%" stop-color="rgba(139,92,246,0)"></stop>
        </radialGradient>
      </defs>
      <rect x="0" y="0" width="${width}" height="${height}" fill="url(#mapGlow)"></rect>
      ${circles}
    </svg>
  `;

  const clustered = new Set(points.map((point) => Number(point.cluster_id)).filter((value) => value >= 0));
  status.textContent = `${points.length} songs • ${clustered.size} clusters`;
  legend.innerHTML = `
    <span><i style="background:${clusterColor(0)}"></i> Clustered</span>
    <span><i style="background:${clusterColor(-1)}"></i> Unclustered</span>
    <span><i class="legend-ring"></i> Now</span>
  `;
}

function trackGlyph(track) {
  const title = String(track?.title || "").trim();
  if (!title) return "C";
  const parts = title.split(/\s+/).filter(Boolean);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0] || ""}${parts[1][0] || ""}`.toUpperCase();
}

function renderSessionProgress() {
  const panel = $("#sessionProgress");
  if (!panel) return;
  if (!state.pendingWork) {
    panel.hidden = true;
    return;
  }

  panel.hidden = false;
  $("#sessionProgressTitle").textContent = state.pendingWork.title;
  $("#sessionProgressDetail").textContent = state.pendingWork.detail;
}

function renderAll() {
  renderNowPlaying();
  renderNowPlayingCard();
  renderQueue();
  renderEmbeddingMap();
  renderYouTubeStatus();
  renderYouTubeActions();
  renderSourceLists();
  renderSourceStatus();
  renderBriefNotice();
  renderFeedback();
  renderSessionProgress();
}

function clearRecommendationCheckpoints() {
  recommendationTimers.forEach((timer) => window.clearTimeout(timer));
  recommendationTimers = [];
}

function renderYouTubeActions() {
  $("#loadYoutube").disabled = !state.youtubeVideos.length;
  $("#nextYoutube").disabled = state.youtubeVideos.length < 2;
}

function scheduleRecommendationCheckpoints(player) {
  clearRecommendationCheckpoints();
  if (!state.sessionActive || !state.backendSessionId || !player?.getDuration) return;

  const durationSeconds = Number(player.getDuration() || 0);
  const currentSeconds = Number(player.getCurrentTime?.() || 0);
  if (!durationSeconds || durationSeconds < 45) return;

  [
    { percent: 0.3, type: "checkpoint-30", label: "30%" },
    { percent: 0.6, type: "checkpoint-60", label: "60%" }
  ].forEach((checkpoint) => {
    const targetSeconds = durationSeconds * checkpoint.percent;
    const delayMs = Math.round((targetSeconds - currentSeconds) * 1000);
    if (delayMs < 1000) return;

    const timer = window.setTimeout(async () => {
      if (!state.sessionActive || state.pendingWork) return;
      const track = getActiveTrack();
      const trackText = track ? `${track.title} by ${track.artist}` : "the current track";
      const pendingText = state.pendingFeedback.length
        ? `Queued group feedback since last check: ${state.pendingFeedback.map((item) => `${item.type}: ${item.text}`).join("; ")}.`
        : "No new group feedback since last check.";
      await rerankFromFeedback(
        checkpoint.type,
        `Automatic ${checkpoint.label} playback check while playing ${trackText}. ${pendingText} Refresh next-song candidates.`
      );
      state.pendingFeedback = [];
      renderAll();
    }, delayMs);
    recommendationTimers.push(timer);
  });
}

function setPendingWork(title, detail, progress) {
  state.pendingWork = { title, detail, progress };
  renderAll();
}

function clearPendingWork() {
  state.pendingWork = null;
  renderAll();
}

function localSessionFallback(text, groupText) {
  const youtubeVideos = parseYouTubeVideos(text);
  return {
    sessionId: null,
    context: { provider: "frontend fallback" },
    queue: [],
    embeddingMap: null,
    youtubeVideos,
    groupText
  };
}

function uniqueTracks(tracks) {
  const seen = new Set();
  return tracks.filter((track) => {
    const key = track.id || `${track.title}::${track.artist}`;
    if (!key || seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

function syncYouTubeQueue() {
  state.youtubeVideos = youtubeVideosFromTracks(state.queue);
  state.youtubeIndex = 0;
}

function completeSession(message = "Session complete. All songs played.") {
  clearRecommendationCheckpoints();
  state.sessionActive = false;
  state.sessionEndedMessage = message;
  state.pendingFeedback = [];
  state.songFeedbackSubmitted = false;
  state.songFeedbackType = "";
  state.queue = [];
  state.youtubeVideos = [];
  state.youtubeIndex = 0;
  state.youtubeLoaded = false;
  if (youtubePlayer?.stopVideo) {
    youtubePlayer.stopVideo();
  }
  renderAll();
}

async function loadEmbeddingMap(sessionId) {
  if (!sessionId) {
    state.embeddingMap = null;
    renderAll();
    return;
  }
  try {
    state.embeddingMap = await requestGetJson(`/api/embedding-map?sessionId=${encodeURIComponent(sessionId)}`, 60000);
  } catch {
    state.embeddingMap = { points: [], error: "map-offline" };
  }
  renderAll();
}

async function startSession() {
  const groupText = $("#groupFeedback")?.value.trim() || "";
  const sourceText = buildSetSourcesPayload();
  if (!renderBriefNotice()) return;
  if (!sourceText) {
    setFormNotice("#sourceNotice", "Add a Spotify playlist.", "warning");
    return;
  }
  const text = getSessionText();
  let result = localSessionFallback(text, groupText);
  state.backendBrain = "connecting to backend";
  state.pendingWork = {
    title: "Preparing",
    detail: "Loading session.",
    progress: 18
  };
  renderAll();

  try {
    setPendingWork("Preparing", "Ranking first pass.", 54);
    result = await requestJson("/api/session/start", {
      brief: $("#sessionBrief").value,
      setSources: sourceText,
      groupFeedback: groupText
    }, 120000);
  } catch {
    result.context = { provider: "frontend fallback - backend offline" };
  }

  setPendingWork("Preparing", "Loading playback.", 86);

  const backendQueue = result.queue ? tracksFromBackendQueue(result.queue) : [];
  const typedYouTubeVideos = parseYouTubeVideos(text);
  const backendYouTubeVideos = youtubeVideosFromTracks(backendQueue);
  const youtubeVideos = typedYouTubeVideos.length ? typedYouTubeVideos : backendYouTubeVideos;

  state = {
    trackIndex: 0,
    phaseIndex: 0,
    nudges: [],
    feedbackLog: groupText ? [{ type: "initial-group-context", text: groupText }] : [],
    pendingFeedback: [],
    songFeedbackSubmitted: false,
    songFeedbackType: "",
    sessionActive: true,
    sessionEndedMessage: "",
    backendSessionId: result.sessionId || null,
    backendBrain: result.pool?.source ? `${result.context?.provider || "raw-text"} - ${result.pool.source}` : result.context?.provider || "raw-text",
    poolMessage: result.pool?.message || "",
    queue: uniqueTracks(backendQueue),
    playedTrackIds: [],
    embeddingMap: null,
    youtubeVideos,
    youtubeIndex: 0,
    youtubeLoaded: false,
    youtubeAutoplayRequested: youtubeVideos.length > 0,
    sessionVectorMeta: result.sessionVector || null,
    pendingWork: null
  };
  renderAll();
  await loadEmbeddingMap(state.backendSessionId);
  syncYouTubeQueue();
  if (!state.queue.length && result.sessionComplete) {
    completeSession(result.pool?.message || "Session complete. All songs played.");
    return;
  }
  if (state.youtubeVideos.length) loadCurrentYouTubeVideo(true);
}

function advanceTrack() {
  const currentTrack = getActiveTrack();
  if (!currentTrack) return;
  clearRecommendationCheckpoints();
  state.pendingFeedback = [];
  state.songFeedbackSubmitted = false;
  state.songFeedbackType = "";
  if (currentTrack.id && !state.playedTrackIds.includes(currentTrack.id)) {
    state.playedTrackIds = [...state.playedTrackIds, currentTrack.id];
  }
  state.trackIndex += 1;
  if (state.queue.length) {
    state.queue = state.queue.slice(1);
    syncYouTubeQueue();
  } else if (state.youtubeVideos.length) {
    state.youtubeVideos = state.youtubeVideos.slice(1);
    state.youtubeIndex = 0;
  }
  if (!getActiveTrack()) {
    completeSession("Session complete. All songs played.");
    return;
  }
  if (state.youtubeVideos.length) loadCurrentYouTubeVideo(true);
  const phaseFromProgress = Math.min(phases.length - 1, Math.floor(state.trackIndex / 2));
  state.phaseIndex = Math.max(state.phaseIndex, phaseFromProgress);
  renderAll();
}

function applyBackendResult(result) {
  const currentTrack = getActiveTrack();
  const backendQueue = uniqueTracks((result.queue ? tracksFromBackendQueue(result.queue) : []).filter(
    (track) => track.id && !state.playedTrackIds.includes(track.id)
  ));
  state.poolMessage = result.pool?.message || state.poolMessage;
  state.sessionVectorMeta = result.sessionVector || state.sessionVectorMeta;
  if (currentTrack) {
    const nextQueue = [currentTrack, ...backendQueue.filter((track) => track.id !== currentTrack.id)];
    state.queue = uniqueTracks(nextQueue);
    syncYouTubeQueue();
  } else if (backendQueue.length) {
    state.queue = backendQueue;
    syncYouTubeQueue();
  }
  state.backendBrain = result.context?.provider || state.backendBrain;
  if (result.sessionComplete && !state.queue.length) {
    completeSession(result.pool?.message || "Session complete. All songs played.");
    return;
  }
  if (result.embeddingMap && state.backendSessionId) {
    loadEmbeddingMap(state.backendSessionId);
  }
}

async function rerankFromFeedback(type, feedback) {
  if (!state.backendSessionId) return;
  const currentTrack = getActiveTrack();

  try {
    setPendingWork("Updating", "Refreshing session.", 64);
    applyBackendResult(await requestJson("/api/feedback", {
      sessionId: state.backendSessionId,
      type,
      feedback,
      brief: $("#sessionBrief").value,
      setSources: buildSetSourcesPayload(),
      groupFeedback: "",
      playedTrackIds: getPlayedTrackIds(),
      currentTrackId: currentTrack?.id || null,
      pendingFeedback: [...state.pendingFeedback]
    }, 60000));
  } catch {
    state.backendBrain = `${state.backendBrain} (feedback offline)`;
  } finally {
    clearPendingWork();
  }
}

async function submitStructuredFeedback(button) {
  if (!state.sessionActive) return;
  const type = button.dataset.feedbackType;
  const nudge = button.dataset.nudge;
  if (state.songFeedbackSubmitted) return;

  state.songFeedbackSubmitted = true;
  state.songFeedbackType = type;
  state.nudges.unshift(nudge);
  state.nudges = state.nudges.slice(0, 4);
  const feedbackEvent = { type, text: nudge };
  state.feedbackLog.unshift(feedbackEvent);
  state.pendingFeedback.push(feedbackEvent);
  if (nudge === "more energy") state.phaseIndex = Math.min(phases.length - 1, state.phaseIndex + 1);
  if (nudge === "less energy") state.phaseIndex = Math.max(0, state.phaseIndex - 1);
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
          if (event.data === YT.PlayerState.PLAYING) scheduleRecommendationCheckpoints(event.target);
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
  if (autoplay && youtubePlayer?.getPlayerState?.() === YT.PlayerState.PLAYING) {
    scheduleRecommendationCheckpoints(youtubePlayer);
  }
}

$("#startSession").addEventListener("click", startSession);
$("#advanceTrack")?.addEventListener("click", advanceTrack);
$("#loadYoutube").addEventListener("click", () => loadCurrentYouTubeVideo(true));
$("#nextYoutube").addEventListener("click", advanceTrack);
$("#sessionBrief").addEventListener("input", renderBriefNotice);
$("#addSpotifySource").addEventListener("click", addSpotifySource);
$("#spotifySourceInput").addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    addSpotifySource();
  }
});
document.addEventListener("click", (event) => {
  const target = event.target.closest("[data-source-kind]");
  if (!target) return;
  removeSource(target.dataset.sourceKind, target.dataset.sourceIndex);
});

$$("[data-feedback-type]").forEach((button) => {
  button.addEventListener("click", () => {
    submitStructuredFeedback(button);
  });
});

loadYouTubeApi();
resetInitialFormState();
renderAll();
