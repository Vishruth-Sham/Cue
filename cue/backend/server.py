#!/usr/bin/env python3
"""Tiny Cue backend: static files, LLM intent extraction, and graph ranking."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
GRAPH_PATH = ROOT / "data" / "music_graph.json"


def load_env_file(path: Path) -> None:
  if not path.exists():
    return
  for raw_line in path.read_text(encoding="utf-8").splitlines():
    line = raw_line.strip()
    if not line or line.startswith("#") or "=" not in line:
      continue
    key, value = line.split("=", 1)
    key = key.strip()
    value = value.strip().strip('"').strip("'")
    if key and key not in os.environ:
      os.environ[key] = value


load_env_file(ROOT / ".env")

DEFAULT_MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")
EMBEDDING_MODEL = os.environ.get("GEMINI_EMBEDDING_MODEL", "gemini-embedding-2")
EMBEDDING_DIMENSIONS = int(os.environ.get("CUE_EMBEDDING_DIMENSIONS", "256"))
LASTFM_API_ROOT = "https://ws.audioscrobbler.com/2.0/"


def load_graph() -> dict[str, Any]:
  with GRAPH_PATH.open("r", encoding="utf-8") as graph_file:
    return json.load(graph_file)


GRAPH = load_graph()
TRACKS = GRAPH["tracks"]
TRACK_BY_ID = {track["id"]: track for track in TRACKS}


def json_response(handler: SimpleHTTPRequestHandler, status: int, payload: dict[str, Any]) -> None:
  data = json.dumps(payload, indent=2).encode("utf-8")
  handler.send_response(status)
  handler.send_header("Content-Type", "application/json; charset=utf-8")
  handler.send_header("Content-Length", str(len(data)))
  handler.end_headers()
  handler.wfile.write(data)


def javascript_response(handler: SimpleHTTPRequestHandler, status: int, source: str) -> None:
  data = source.encode("utf-8")
  handler.send_response(status)
  handler.send_header("Content-Type", "application/javascript; charset=utf-8")
  handler.send_header("Content-Length", str(len(data)))
  handler.end_headers()
  handler.wfile.write(data)


def read_json(handler: SimpleHTTPRequestHandler) -> dict[str, Any]:
  length = int(handler.headers.get("Content-Length", "0"))
  if length <= 0:
    return {}
  raw = handler.rfile.read(length)
  return json.loads(raw.decode("utf-8"))


def extract_urls(text: str) -> list[str]:
  return [url.rstrip(".,);]") for url in re.findall(r"https?://\S+", text)]


def gemini_headers() -> dict[str, str] | None:
  api_key = os.environ.get("GEMINI_API_KEY")
  bearer_token = os.environ.get("GEMINI_BEARER_TOKEN")
  if not api_key and not bearer_token:
    return None

  headers = {"Content-Type": "application/json"}
  if bearer_token:
    headers["Authorization"] = f"Bearer {bearer_token}"
  else:
    headers["x-goog-api-key"] = api_key
  return headers


def embed_text(text: str) -> dict[str, Any]:
  headers = gemini_headers()
  if not headers:
    return {
      "model": None,
      "dimensions": EMBEDDING_DIMENSIONS,
      "values": [],
      "error": "missing-gemini-key"
    }

  url = f"https://generativelanguage.googleapis.com/v1beta/models/{EMBEDDING_MODEL}:embedContent"
  payload = {
    "content": {"parts": [{"text": text}]},
    "output_dimensionality": EMBEDDING_DIMENSIONS
  }
  request = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers=headers,
    method="POST"
  )

  try:
    with urllib.request.urlopen(request, timeout=12) as response:
      body = json.loads(response.read().decode("utf-8"))
      values = body.get("embedding", {}).get("values", [])
      return {
        "model": EMBEDDING_MODEL,
        "dimensions": len(values),
        "values": values
      }
  except Exception as exc:
    return {
      "model": EMBEDDING_MODEL,
      "dimensions": EMBEDDING_DIMENSIONS,
      "values": [],
      "error": type(exc).__name__
    }


def config_status() -> dict[str, Any]:
  return {
    "geminiApiKey": bool(os.environ.get("GEMINI_API_KEY")),
    "lastfmApiKey": bool(os.environ.get("LASTFM_API_KEY")),
    "geminiModel": DEFAULT_MODEL,
    "embeddingModel": EMBEDDING_MODEL,
    "embeddingDimensions": EMBEDDING_DIMENSIONS,
    "envFileLoaded": (ROOT / ".env").exists()
  }


def lastfm_request(method: str, params: dict[str, Any]) -> dict[str, Any]:
  api_key = os.environ.get("LASTFM_API_KEY")
  if not api_key:
    return {"error": "missing-lastfm-api-key"}

  query = {
    "method": method,
    "api_key": api_key,
    "format": "json",
    **params
  }
  url = f"{LASTFM_API_ROOT}?{urllib.parse.urlencode(query)}"
  request = urllib.request.Request(url, headers={"User-Agent": "CueMVP/0.1"})

  try:
    with urllib.request.urlopen(request, timeout=12) as response:
      return json.loads(response.read().decode("utf-8"))
  except urllib.error.HTTPError as exc:
    message = ""
    try:
      message = json.loads(exc.read().decode("utf-8")).get("message", "")
    except Exception:
      message = exc.reason or ""
    return {"error": "lastfm-http-error", "status": exc.code, "message": message}
  except Exception as exc:
    return {"error": "lastfm-request-error", "message": type(exc).__name__}


def normalize_lastfm_tags(raw_tags: Any, limit: int = 12) -> list[dict[str, Any]]:
  tags = []
  if isinstance(raw_tags, dict):
    raw_tags = raw_tags.get("tag", [])
  if isinstance(raw_tags, dict):
    raw_tags = [raw_tags]
  if not isinstance(raw_tags, list):
    return tags

  for tag in raw_tags[:limit]:
    if not isinstance(tag, dict):
      continue
    name = str(tag.get("name", "")).strip()
    if not name:
      continue
    count = tag.get("count")
    try:
      count = int(count)
    except (TypeError, ValueError):
      count = None
    tags.append({
      "name": name,
      "count": count,
      "source": "lastfm"
    })
  return tags


def lastfm_enrich_track(payload: dict[str, Any]) -> dict[str, Any]:
  artist = str(payload.get("artist", "")).strip()
  track = str(payload.get("track", "") or payload.get("title", "")).strip()
  mbid = str(payload.get("mbid", "")).strip()
  if not mbid and (not artist or not track):
    return {"error": "missing-track-or-artist"}

  base_params: dict[str, Any] = {"autocorrect": 1}
  if mbid:
    base_params["mbid"] = mbid
  else:
    base_params["artist"] = artist
    base_params["track"] = track

  info = lastfm_request("track.getInfo", base_params)
  top_tags = lastfm_request("track.getTopTags", base_params)

  if info.get("error") and top_tags.get("error"):
    return {
      "artist": artist,
      "track": track,
      "error": info.get("error"),
      "tagError": top_tags.get("error")
    }

  track_info = info.get("track", {}) if isinstance(info, dict) else {}
  tag_root = top_tags.get("toptags", {}) if isinstance(top_tags, dict) else {}
  tags = normalize_lastfm_tags(tag_root.get("tag", []))
  if not tags:
    tags = normalize_lastfm_tags(track_info.get("toptags", {}))

  wiki = track_info.get("wiki", {}) if isinstance(track_info, dict) else {}
  album = track_info.get("album", {}) if isinstance(track_info, dict) else {}
  artist_info = track_info.get("artist", {}) if isinstance(track_info, dict) else {}

  description_bits = [
    f"Title: {track_info.get('name') or track}",
    f"Artist: {artist_info.get('name') or artist}",
  ]
  if tags:
    description_bits.append("Last.fm tags: " + ", ".join(tag["name"] for tag in tags[:8]))
  if wiki.get("summary"):
    description_bits.append("Last.fm summary: " + re.sub(r"<[^>]+>", "", wiki["summary"])[:500])

  return {
    "source": "lastfm",
    "artist": artist_info.get("name") or artist,
    "track": track_info.get("name") or track,
    "mbid": track_info.get("mbid") or mbid,
    "url": track_info.get("url"),
    "durationMs": int(track_info.get("duration") or 0) or None,
    "listeners": int(track_info.get("listeners") or 0) or None,
    "playcount": int(track_info.get("playcount") or 0) or None,
    "album": {
      "title": album.get("title"),
      "artist": album.get("artist"),
      "url": album.get("url")
    },
    "tags": tags,
    "wikiSummary": re.sub(r"<[^>]+>", "", wiki.get("summary", ""))[:700],
    "embeddingText": "\n".join(description_bits),
    "provenance": {
      "methods": ["track.getInfo", "track.getTopTags"],
      "sourceUrls": [value for value in [track_info.get("url")] if value]
    }
  }


def heuristic_intent(text: str) -> dict[str, Any]:
  lower = text.lower()
  avoid = []
  for match in re.findall(r"(?:no|avoid|hates?|hate|without|not too much)\s+([^.\n,]+)", text, flags=re.I):
    cleaned = match.strip()
    if cleaned:
      avoid.append(cleaned)

  moods = []
  for keyword, mood in [
    ("sun", "sunny"),
    ("warm", "warm"),
    ("night", "night drive"),
    ("late", "night drive"),
    ("cinematic", "cinematic"),
    ("nostalgic", "nostalgic"),
    ("groove", "groovy"),
    ("dance", "dance"),
    ("chill", "smooth"),
    ("background", "background"),
  ]:
    if keyword in lower and mood not in moods:
      moods.append(mood)

  genres = []
  for keyword, genre in [
    ("indie", "indie"),
    ("electronic", "electronic"),
    ("synth", "synth pop"),
    ("bollywood", "Bollywood"),
    ("hindi", "Hindi pop"),
    ("afrobeats", "Afrobeats"),
    ("dance", "dance"),
  ]:
    if keyword in lower and genre not in genres:
      genres.append(genre)

  languages = []
  if "hindi" in lower or "bollywood" in lower:
    languages.append("Hindi")

  scenario = "trip" if re.search(r"road|drive|trip|arrival|destination", lower) else None
  if re.search(r"party|pre-game|pregame|apartment", lower):
    scenario = "party"
  if re.search(r"dinner|talking|background", lower):
    scenario = "dinner"

  energy_target = 0.62
  if re.search(r"more energy|build|lift|peak|louder|dance", lower):
    energy_target = 0.76
  if re.search(r"chill|background|dinner|less energy|low", lower):
    energy_target = 0.48

  return {
    "scenario": scenario,
    "moods": moods,
    "genres": genres,
    "languages": languages,
    "avoid": sorted(set(avoid)),
    "energyTarget": energy_target,
    "familiarityTarget": "medium-high" if re.search(r"familiar|recognize|singalong|nostalgic", lower) else "medium",
    "discoveryTarget": "high" if re.search(r"weird|discover|surprise|less mainstream", lower) else "medium",
    "referenceUrls": extract_urls(text),
    "source": "heuristic"
  }


def gemini_intent(text: str) -> tuple[dict[str, Any], str]:
  api_key = os.environ.get("GEMINI_API_KEY")
  bearer_token = os.environ.get("GEMINI_BEARER_TOKEN")

  if not api_key and not bearer_token:
    return heuristic_intent(text), "local-heuristic"

  schema_prompt = {
    "task": "Extract a structured music DJ session intent from free text.",
    "rules": [
      "Return JSON only.",
      "Do not invent facts.",
      "Preserve vetoes and group preferences.",
      "Use short lowercase mood/genre labels where possible."
    ],
    "jsonShape": {
      "scenario": "string|null",
      "moods": ["string"],
      "genres": ["string"],
      "languages": ["string"],
      "avoid": ["string"],
      "energyTarget": "number from 0 to 1",
      "familiarityTarget": "low|medium|medium-high|high",
      "discoveryTarget": "low|medium|high",
      "referenceUrls": ["string"]
    },
    "input": text
  }

  url = f"https://generativelanguage.googleapis.com/v1beta/models/{DEFAULT_MODEL}:generateContent"
  payload = {
    "contents": [{"parts": [{"text": json.dumps(schema_prompt)}]}],
    "generationConfig": {
      "response_mime_type": "application/json",
      "temperature": 0.2
    }
  }
  headers = {"Content-Type": "application/json"}
  if bearer_token:
    headers["Authorization"] = f"Bearer {bearer_token}"
  else:
    headers["x-goog-api-key"] = api_key

  request = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers=headers,
    method="POST"
  )

  auth_mode = "bearer" if bearer_token else "api-key"

  try:
    with urllib.request.urlopen(request, timeout=12) as response:
      body = json.loads(response.read().decode("utf-8"))
      text_part = body["candidates"][0]["content"]["parts"][0]["text"]
      intent = json.loads(text_part)
      intent["referenceUrls"] = sorted(set(intent.get("referenceUrls", []) + extract_urls(text)))
      intent["source"] = DEFAULT_MODEL
      return intent, DEFAULT_MODEL
  except urllib.error.HTTPError as exc:
    fallback = heuristic_intent(text)
    message = ""
    try:
      error_body = json.loads(exc.read().decode("utf-8"))
      message = error_body.get("error", {}).get("message", "")
    except Exception:
      message = exc.reason or ""
    fallback["source"] = "local-heuristic-after-gemini-error"
    fallback["llmError"] = {
      "authMode": auth_mode,
      "status": exc.code,
      "message": message[:240]
    }
    return fallback, "local-heuristic-after-gemini-error"
  except (KeyError, json.JSONDecodeError, TimeoutError, urllib.error.URLError):
    fallback = heuristic_intent(text)
    fallback["source"] = "local-heuristic-after-gemini-error"
    fallback["llmError"] = {
      "authMode": auth_mode,
      "status": "network-or-parse-error"
    }
    return fallback, "local-heuristic-after-gemini-error"


def tokenize(values: list[str]) -> set[str]:
  tokens: set[str] = set()
  for value in values:
    tokens.update(re.findall(r"[a-z0-9]+", value.lower()))
  return tokens


def mentioned_seed_ids(text: str) -> set[str]:
  lower = text.lower()
  seeds = set()
  for track in TRACKS:
    if track["title"].lower() in lower or track["artist"].lower() in lower:
      seeds.add(track["id"])
  return seeds


def neighbor_bonus(seed_ids: set[str]) -> dict[str, float]:
  bonuses: dict[str, float] = {}
  for edge in GRAPH["edges"]:
    if edge["from"] in seed_ids:
      bonuses[edge["to"]] = max(bonuses.get(edge["to"], 0), edge["weight"])
    if edge["to"] in seed_ids:
      bonuses[edge["from"]] = max(bonuses.get(edge["from"], 0), edge["weight"] * 0.85)
  return bonuses


def score_tracks(intent: dict[str, Any], text: str) -> list[dict[str, Any]]:
  mood_tokens = tokenize(intent.get("moods", []))
  genre_tokens = tokenize(intent.get("genres", []))
  language_tokens = tokenize(intent.get("languages", []))
  avoid_tokens = tokenize(intent.get("avoid", []))
  energy_target = float(intent.get("energyTarget") or 0.62)
  seed_ids = mentioned_seed_ids(text)
  bonuses = neighbor_bonus(seed_ids)
  scored = []

  for track in TRACKS:
    track_tokens = tokenize(track["moods"] + track["genres"] + track["languages"] + [track["title"], track["artist"]])
    if avoid_tokens and avoid_tokens.intersection(track_tokens):
      continue

    score = 0.0
    score += len(mood_tokens.intersection(track_tokens)) * 2.0
    score += len(genre_tokens.intersection(track_tokens)) * 1.5
    score += len(language_tokens.intersection(track_tokens)) * 1.4
    score += max(0, 1 - abs(float(track["energy"]) - energy_target)) * 1.6
    score += float(track["familiarity"]) * 0.45
    score += bonuses.get(track["id"], 0) * 1.8
    if track["id"] in seed_ids:
      score += 0.25

    reason_bits = []
    matched_moods = sorted(mood_tokens.intersection(track_tokens))
    matched_genres = sorted(genre_tokens.intersection(track_tokens))
    if matched_moods:
      reason_bits.append(f"matches {', '.join(matched_moods[:3])}")
    if matched_genres:
      reason_bits.append(f"fits {', '.join(matched_genres[:2])}")
    if track["id"] in bonuses:
      reason_bits.append("near the seed songs in the graph")
    if not reason_bits:
      reason_bits.append("keeps the session arc moving")

    scored.append({
      **track,
      "score": round(score, 3),
      "reason": "; ".join(reason_bits)
    })

  return sorted(scored, key=lambda item: item["score"], reverse=True)


def start_session(payload: dict[str, Any]) -> dict[str, Any]:
  brief = payload.get("brief", "")
  group_feedback = payload.get("groupFeedback", "")
  combined = f"{brief}\n{group_feedback}".strip()
  intent, llm_provider = gemini_intent(combined)
  ranked = score_tracks(intent, combined)
  queue = ranked[:8]

  return {
    "sessionId": f"cue_{uuid.uuid4().hex[:12]}",
    "createdAt": int(time.time()),
    "intent": intent,
    "queue": queue,
    "graph": {
      "tracks": len(TRACKS),
      "edges": len(GRAPH["edges"]),
      "seedIds": sorted(mentioned_seed_ids(combined))
    },
    "llm": {
      "provider": llm_provider,
      "model": DEFAULT_MODEL if os.environ.get("GEMINI_API_KEY") else None
    },
    "eventLog": [
      {"type": "session_started", "text": brief},
      {"type": "group_context", "text": group_feedback} if group_feedback else None
    ]
  }


def handle_feedback(payload: dict[str, Any]) -> dict[str, Any]:
  session_text = "\n".join([
    payload.get("brief", ""),
    payload.get("groupFeedback", ""),
    payload.get("feedback", "")
  ])
  intent, llm_provider = gemini_intent(session_text)
  queue = score_tracks(intent, session_text)[:8]
  return {
    "intent": intent,
    "queue": queue,
    "llm": {"provider": llm_provider},
    "event": {"type": payload.get("type", "feedback"), "text": payload.get("feedback", "")}
  }


class CueHandler(SimpleHTTPRequestHandler):
  def __init__(self, *args: Any, **kwargs: Any) -> None:
    super().__init__(*args, directory=str(ROOT), **kwargs)

  def do_GET(self) -> None:
    parsed = urllib.parse.urlparse(self.path)
    if parsed.path == "/api/config/status":
      json_response(self, 200, config_status())
      return
    if parsed.path in ["/api/session/start.jsonp", "/api/feedback.jsonp"]:
      params = urllib.parse.parse_qs(parsed.query)
      callback = params.get("callback", [""])[0]
      if not re.match(r"^CueJsonp_[a-zA-Z0-9_]+$", callback):
        javascript_response(self, 400, "throw new Error('Invalid callback');")
        return
      payload_raw = params.get("payload", ["{}"])[0]
      payload = json.loads(payload_raw)
      result = start_session(payload) if parsed.path.endswith("start.jsonp") else handle_feedback(payload)
      javascript_response(self, 200, f"{callback}({json.dumps(result)});")
      return
    if self.path == "/api/graph":
      json_response(self, 200, {
        "version": GRAPH["version"],
        "tracks": TRACKS,
        "edges": GRAPH["edges"],
      })
      return
    super().do_GET()

  def do_POST(self) -> None:
    try:
      payload = read_json(self)
      if self.path == "/api/session/start":
        json_response(self, 200, start_session(payload))
        return
      if self.path == "/api/feedback":
        json_response(self, 200, handle_feedback(payload))
        return
      if self.path == "/api/embed":
        text = payload.get("text", "")
        json_response(self, 200, embed_text(text))
        return
      if self.path == "/api/enrich/lastfm":
        json_response(self, 200, lastfm_enrich_track(payload))
        return
      json_response(self, 404, {"error": "Unknown endpoint"})
    except Exception as exc:
      json_response(self, 500, {"error": str(exc)})


def main() -> None:
  port = int(os.environ.get("PORT", "4173"))
  server = ThreadingHTTPServer(("127.0.0.1", port), CueHandler)
  print(f"Cue backend serving http://127.0.0.1:{port}")
  server.serve_forever()


if __name__ == "__main__":
  main()
