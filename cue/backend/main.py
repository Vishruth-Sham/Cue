#!/usr/bin/env python3
"""Cue backend: static files, enrichment, and playlist-bounded ranking."""

from __future__ import annotations

import json
import hashlib
import logging
from logging.handlers import RotatingFileHandler
import os
import re
import sqlite3
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEPS_PATH = ROOT / ".deps" / "python"
if DEPS_PATH.exists():
  sys.path.insert(0, str(DEPS_PATH))

import uvicorn
import certifi
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from backend.models.requests import (
  EmbedRequest,
  FeedbackRequest,
  LastFmEnrichRequest,
  SessionStartRequest,
  YouTubeSearchRequest,
)
from backend.services.embedding_map_service import EmbeddingMapService, SongEmbedding


GRAPH_PATH = ROOT / "data" / "music_graph.json"
FEEDBACK_POLICY_PATH = ROOT / "data" / "feedback_policy.json"
MEMORY_DB_PATH = ROOT / "data" / "cue_memory.sqlite3"
LOG_DIR = ROOT / "logs"
LOG_FILE = LOG_DIR / "cue.log"
ERROR_LOG_FILE = LOG_DIR / "cue.error.log"
ARTIFACTS_DIR = ROOT / "artifacts"
EMBEDDING_MAP_REDUCER_PATH = ARTIFACTS_DIR / "embedding_map_reducer.joblib"
EMBEDDING_MAP_CLUSTERER_PATH = ARTIFACTS_DIR / "embedding_map_clusterer.joblib"


def configure_logging() -> logging.Logger:
  LOG_DIR.mkdir(parents=True, exist_ok=True)
  logger = logging.getLogger("cue")
  logger.setLevel(os.environ.get("CUE_LOG_LEVEL", "INFO").upper())
  logger.propagate = False
  if logger.handlers:
    return logger

  formatter = logging.Formatter(
    "%(asctime)s %(levelname)s [%(name)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
  )
  console_handler = logging.StreamHandler()
  console_handler.setFormatter(formatter)
  app_file_handler = RotatingFileHandler(LOG_FILE, maxBytes=2_000_000, backupCount=5)
  app_file_handler.setFormatter(formatter)
  error_file_handler = RotatingFileHandler(ERROR_LOG_FILE, maxBytes=2_000_000, backupCount=3)
  error_file_handler.setLevel(logging.ERROR)
  error_file_handler.setFormatter(formatter)

  logger.addHandler(console_handler)
  logger.addHandler(app_file_handler)
  logger.addHandler(error_file_handler)
  return logger


LOGGER = configure_logging()
PROVIDER_HEALTH: dict[str, dict[str, Any]] = {}


def record_provider_event(
  provider: str,
  operation: str,
  ok: bool,
  status: Any = None,
  message: str = "",
) -> None:
  key = f"{provider}:{operation}"
  now = int(time.time())
  event = PROVIDER_HEALTH.setdefault(key, {
    "provider": provider,
    "operation": operation,
    "successes": 0,
    "failures": 0,
  })
  if ok:
    event["successes"] += 1
    event["lastSuccessAt"] = now
    LOGGER.info("provider_ok provider=%s operation=%s status=%s", provider, operation, status or "ok")
    return

  event["failures"] += 1
  event["lastFailureAt"] = now
  event["lastStatus"] = status
  event["lastMessage"] = message[:240]
  LOGGER.warning(
    "provider_failed provider=%s operation=%s status=%s message=%s failures=%s",
    provider,
    operation,
    status,
    message[:240],
    event["failures"],
  )


def provider_health_status() -> dict[str, Any]:
  return {
    "events": sorted(PROVIDER_HEALTH.values(), key=lambda value: (value["provider"], value["operation"]))
  }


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

GEMINI_EMBEDDING_MODEL = os.environ.get("GEMINI_EMBEDDING_MODEL", "gemini-embedding-2")
LOCAL_EMBEDDING_MODEL = os.environ.get("CUE_LOCAL_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
EMBEDDING_PROVIDER = os.environ.get("CUE_EMBEDDING_PROVIDER", "local").strip().lower()
EMBEDDING_FALLBACK_PROVIDER = os.environ.get("CUE_EMBEDDING_FALLBACK_PROVIDER", "gemini").strip().lower()
LOCAL_EMBEDDINGS_ENABLED = os.environ.get("CUE_LOCAL_EMBEDDINGS_ENABLED", "true").strip().lower() in {"1", "true", "yes", "on"}
EMBEDDING_DIMENSIONS = int(os.environ.get("CUE_EMBEDDING_DIMENSIONS", "384" if EMBEDDING_PROVIDER == "local" else "256"))
LASTFM_API_ROOT = "https://ws.audioscrobbler.com/2.0/"
SPOTIFY_API_ROOT = "https://api.spotify.com/v1"
YOUTUBE_API_ROOT = "https://www.googleapis.com/youtube/v3"
SPOTIFY_CLIENT_ID = os.environ.get("SPOTIFY_CLIENT_ID", "")
SPOTIFY_CLIENT_SECRET = os.environ.get("SPOTIFY_CLIENT_SECRET", "")
YOUTUBE_API_KEY = os.environ.get("YOUTUBE_API_KEY", "")
YOUTUBE_SEARCH_ENABLED = os.environ.get("CUE_YOUTUBE_SEARCH_ENABLED", "true").strip().lower() in {"1", "true", "yes", "on"}
YOUTUBE_SEARCH_LIMIT = int(os.environ.get("CUE_YOUTUBE_SEARCH_LIMIT", "1"))
SEMANTIC_RERANK_ENABLED = os.environ.get("CUE_SEMANTIC_RERANK_ENABLED", "true").strip().lower() in {"1", "true", "yes", "on"}
SEMANTIC_RERANK_WEIGHT = float(os.environ.get("CUE_SEMANTIC_RERANK_WEIGHT", "0.82"))
SEMANTIC_EXCLUDE_PLAYED = os.environ.get("CUE_SEMANTIC_EXCLUDE_PLAYED", "true").strip().lower() in {"1", "true", "yes", "on"}
BGE_RERANK_ENABLED = os.environ.get("CUE_BGE_RERANK_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
BGE_RERANK_MODEL = os.environ.get("CUE_BGE_RERANK_MODEL", "BAAI/bge-reranker-v2-m3")
BGE_RERANK_TOP_K = int(os.environ.get("CUE_BGE_RERANK_TOP_K", "30"))
BGE_RERANK_WEIGHT = float(os.environ.get("CUE_BGE_RERANK_WEIGHT", "1.0"))
BGE_RERANK_MAX_LENGTH = int(os.environ.get("CUE_BGE_RERANK_MAX_LENGTH", "512"))
SESSION_POOL_CENTROID_WEIGHT = float(os.environ.get("CUE_SESSION_POOL_CENTROID_WEIGHT", "0.55"))
SESSION_TRACK_CONTINUITY_WEIGHT = float(os.environ.get("CUE_SESSION_TRACK_CONTINUITY_WEIGHT", "0.9"))
HTTPS_CONTEXT = ssl.create_default_context(cafile=certifi.where())
LOCAL_EMBEDDING_MODEL_INSTANCE: Any | None = None
BGE_RERANKER: dict[str, Any] | None = None
SPOTIFY_TOKEN_CACHE: dict[str, Any] = {}
EMBEDDING_MAP_SERVICE = EmbeddingMapService(
  reducer_path=str(EMBEDDING_MAP_REDUCER_PATH),
  clusterer_path=str(EMBEDDING_MAP_CLUSTERER_PATH),
)


def load_graph() -> dict[str, Any]:
  with GRAPH_PATH.open("r", encoding="utf-8") as graph_file:
    return json.load(graph_file)


def load_feedback_policy() -> dict[str, Any]:
  with FEEDBACK_POLICY_PATH.open("r", encoding="utf-8") as policy_file:
    return json.load(policy_file)


GRAPH = load_graph()
TRACKS = GRAPH["tracks"]
TRACK_BY_ID = {track["id"]: track for track in TRACKS}
SESSIONS: dict[str, dict[str, Any]] = {}


def init_memory_store() -> None:
  MEMORY_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
  ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
  with sqlite3.connect(MEMORY_DB_PATH) as connection:
    connection.execute("""
      CREATE TABLE IF NOT EXISTS track_memory (
        cache_key TEXT PRIMARY KEY,
        artist TEXT NOT NULL,
        title TEXT NOT NULL,
        source_text TEXT NOT NULL,
        source_provider TEXT,
        source_id TEXT,
        source_playlist_id TEXT,
        source_json TEXT,
        profile_json TEXT,
        tag_names TEXT,
        embedding_json TEXT,
        embedding_count INTEGER,
        embedding_preview TEXT,
        embedding_model TEXT,
        embedding_dimensions INTEGER,
        youtube_id TEXT,
        youtube_title TEXT,
        youtube_channel TEXT,
        youtube_confidence REAL,
        youtube_matched_at INTEGER,
        enriched_at INTEGER,
        embedded_at INTEGER,
        updated_at INTEGER NOT NULL
      )
    """)
    connection.execute("CREATE INDEX IF NOT EXISTS idx_track_memory_artist_title ON track_memory (artist, title)")
    connection.execute("""
      CREATE TABLE IF NOT EXISTS song_embedding_map (
        song_id TEXT NOT NULL,
        projection_version TEXT NOT NULL,
        title TEXT NOT NULL,
        artist TEXT NOT NULL,
        x REAL NOT NULL,
        y REAL NOT NULL,
        cluster_id INTEGER NOT NULL,
        cluster_probability REAL,
        embedding_model TEXT,
        generated_at INTEGER NOT NULL,
        PRIMARY KEY (song_id, projection_version)
      )
    """)
    connection.execute("CREATE INDEX IF NOT EXISTS idx_song_embedding_map_projection ON song_embedding_map (projection_version)")
    existing_columns = {
      row[1] for row in connection.execute("PRAGMA table_info(track_memory)").fetchall()
    }
    if "embedding_count" not in existing_columns:
      connection.execute("ALTER TABLE track_memory ADD COLUMN embedding_count INTEGER")
    if "embedding_preview" not in existing_columns:
      connection.execute("ALTER TABLE track_memory ADD COLUMN embedding_preview TEXT")
    if "tag_names" not in existing_columns:
      connection.execute("ALTER TABLE track_memory ADD COLUMN tag_names TEXT")
    for column_name, column_type in [
      ("source_provider", "TEXT"),
      ("source_id", "TEXT"),
      ("source_playlist_id", "TEXT"),
      ("source_json", "TEXT"),
      ("youtube_id", "TEXT"),
      ("youtube_title", "TEXT"),
      ("youtube_channel", "TEXT"),
      ("youtube_confidence", "REAL"),
      ("youtube_matched_at", "INTEGER"),
    ]:
      if column_name not in existing_columns:
        connection.execute(f"ALTER TABLE track_memory ADD COLUMN {column_name} {column_type}")
    rows = connection.execute("""
      SELECT cache_key, profile_json, embedding_json
      FROM track_memory
      WHERE tag_names IS NULL OR embedding_count IS NULL OR embedding_preview IS NULL
    """).fetchall()
    for cache_key, profile_json, embedding_json in rows:
      tag_names = None
      embedding_count = None
      embedding_preview = None
      if profile_json:
        try:
          profile = json.loads(profile_json)
          tags = [tag.get("name", "") for tag in profile.get("tags", []) if tag.get("name")]
          tag_names = ", ".join(tags[:12]) if tags else None
        except (TypeError, json.JSONDecodeError):
          tag_names = None
      if embedding_json:
        try:
          values = json.loads(embedding_json)
          embedding_count = len(values)
          embedding_preview = ", ".join(str(round(float(value), 4)) for value in values[:6])
        except (TypeError, ValueError, json.JSONDecodeError):
          embedding_count = None
          embedding_preview = None
      connection.execute(
        """
        UPDATE track_memory
        SET tag_names = COALESCE(tag_names, ?),
          embedding_count = COALESCE(embedding_count, ?),
          embedding_preview = COALESCE(embedding_preview, ?)
        WHERE cache_key = ?
        """,
        (tag_names, embedding_count, embedding_preview, cache_key)
      )
    connection.execute("DROP VIEW IF EXISTS track_memory_summary")
    connection.execute("""
      CREATE VIEW IF NOT EXISTS track_memory_summary AS
      SELECT
        cache_key,
        artist,
        title,
        source_provider,
        source_id,
        source_playlist_id,
        tag_names,
        embedding_model,
        embedding_dimensions,
        embedding_count,
        embedding_preview,
        youtube_id,
        youtube_title,
        youtube_channel,
        youtube_confidence,
        enriched_at,
        embedded_at,
        updated_at,
        profile_json IS NOT NULL AS has_profile,
        embedding_json IS NOT NULL AS has_embedding
      FROM track_memory
    """)
  LOGGER.info("memory_store_ready path=%s", MEMORY_DB_PATH.relative_to(ROOT))


init_memory_store()


def parse_set_sources(text: str) -> dict[str, Any]:
  lines = [line.strip() for line in text.splitlines() if line.strip()]
  urls = [line for line in lines if re.match(r"^https?://", line, flags=re.I)]
  seeds = [line for line in lines if line not in urls]
  return {
    "lines": lines,
    "urls": urls,
    "seeds": seeds,
  }


def extract_spotify_playlist_id(url: str) -> str | None:
  try:
    parsed = urllib.parse.urlparse(url)
  except ValueError:
    return None
  if "spotify.com" not in parsed.netloc:
    return None
  parts = [part for part in parsed.path.split("/") if part]
  if len(parts) >= 2 and parts[0] == "playlist":
    return parts[1]
  return None


def spotify_access_token() -> str | None:
  if not SPOTIFY_CLIENT_ID or not SPOTIFY_CLIENT_SECRET:
    record_provider_event("spotify", "auth", False, "missing-key", "SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET are required.")
    return None
  now = int(time.time())
  if SPOTIFY_TOKEN_CACHE.get("access_token") and SPOTIFY_TOKEN_CACHE.get("expires_at", 0) > now + 30:
    return str(SPOTIFY_TOKEN_CACHE["access_token"])

  credentials = f"{SPOTIFY_CLIENT_ID}:{SPOTIFY_CLIENT_SECRET}".encode("utf-8")
  import base64
  request = urllib.request.Request(
    "https://accounts.spotify.com/api/token",
    data=urllib.parse.urlencode({"grant_type": "client_credentials"}).encode("utf-8"),
    headers={
      "Authorization": f"Basic {base64.b64encode(credentials).decode('ascii')}",
      "Content-Type": "application/x-www-form-urlencoded",
    },
    method="POST",
  )
  try:
    with urllib.request.urlopen(request, timeout=12, context=HTTPS_CONTEXT) as response:
      body = json.loads(response.read().decode("utf-8"))
      token = body.get("access_token")
      expires_in = int(body.get("expires_in", 3600))
      if token:
        SPOTIFY_TOKEN_CACHE["access_token"] = token
        SPOTIFY_TOKEN_CACHE["expires_at"] = now + expires_in
        record_provider_event("spotify", "auth", True, response.status)
        return str(token)
  except urllib.error.HTTPError as exc:
    message = ""
    try:
      message = json.loads(exc.read().decode("utf-8")).get("error_description", "")
    except Exception:
      message = exc.reason or ""
    record_provider_event("spotify", "auth", False, exc.code, message)
    return None
  except Exception as exc:
    message = f"{type(exc).__name__}: {str(exc)[:220]}"
    record_provider_event("spotify", "auth", False, "network-or-parse-error", message)
    return None
  record_provider_event("spotify", "auth", False, "missing-token", "Spotify auth response did not include access_token.")
  return None


def spotify_get(path_or_url: str, token: str) -> dict[str, Any]:
  url = path_or_url if path_or_url.startswith("http") else f"{SPOTIFY_API_ROOT}{path_or_url}"
  request = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
  try:
    with urllib.request.urlopen(request, timeout=15, context=HTTPS_CONTEXT) as response:
      record_provider_event("spotify", "api", True, response.status)
      return json.loads(response.read().decode("utf-8"))
  except urllib.error.HTTPError as exc:
    message = ""
    try:
      body = json.loads(exc.read().decode("utf-8"))
      message = body.get("error", {}).get("message", "")
    except Exception:
      message = exc.reason or ""
    record_provider_event("spotify", "api", False, exc.code, message)
    return {"error": "spotify-http-error", "status": exc.code, "message": message}
  except Exception as exc:
    message = f"{type(exc).__name__}: {str(exc)[:220]}"
    record_provider_event("spotify", "api", False, "network-or-parse-error", message)
    return {"error": "spotify-request-error", "message": message}


def spotify_track_to_pool_track(track: dict[str, Any], playlist_id: str, index: int) -> dict[str, Any] | None:
  if not track or track.get("type") != "track":
    return None
  artists = [artist.get("name", "") for artist in track.get("artists", []) if artist.get("name")]
  title = str(track.get("name", "")).strip()
  primary_artist = artists[0] if artists else "Unknown artist"
  if not title:
    return None
  album = track.get("album", {}) if isinstance(track.get("album"), dict) else {}
  spotify_id = track.get("id") or track.get("uri") or f"{playlist_id}_{index}"
  query = f"{primary_artist} - {title}"
  return {
    "id": f"spotify_{re.sub(r'[^a-zA-Z0-9]+', '_', str(spotify_id)).strip('_')[:48]}",
    "title": title,
    "artist": primary_artist,
    "artists": artists,
    "album": album.get("name", ""),
    "durationMs": track.get("duration_ms"),
    "explicit": bool(track.get("explicit")),
    "popularity": track.get("popularity"),
    "isrc": (track.get("external_ids") or {}).get("isrc"),
    "genres": [],
    "moods": [],
    "languages": [],
    "energy": 0.5,
    "familiarity": min(1, max(0, float(track.get("popularity") or 50) / 100)),
    "youtubeId": "",
    "youtubeQuery": query,
    "score": round(1 - (index * 0.001), 3),
    "reason": "",
    "provider": "spotify",
    "source": {
      "provider": "spotify",
      "id": spotify_id,
      "playlistId": playlist_id,
      "uri": track.get("uri"),
      "album": album.get("name", ""),
      "durationMs": track.get("duration_ms"),
      "explicit": bool(track.get("explicit")),
      "popularity": track.get("popularity"),
      "isrc": (track.get("external_ids") or {}).get("isrc"),
      "artists": artists,
    },
  }


def fetch_spotify_playlist_tracks(playlist_id: str, limit: int = 100) -> dict[str, Any]:
  token = spotify_access_token()
  if not token:
    return {"tracks": [], "error": "spotify-auth-unavailable"}
  fields = "items(track(id,uri,type,name,artists(name),album(name),duration_ms,explicit,popularity,external_ids)),next"
  url = f"{SPOTIFY_API_ROOT}/playlists/{playlist_id}/tracks?limit=50&fields={urllib.parse.quote(fields)}"
  imported: list[dict[str, Any]] = []
  page = 0
  while url and len(imported) < limit and page < 4:
    page += 1
    body = spotify_get(url, token)
    if body.get("error"):
      return {"tracks": imported, "error": body.get("error"), "message": body.get("message")}
    for item in body.get("items", []):
      converted = spotify_track_to_pool_track(item.get("track", {}), playlist_id, len(imported) + 1)
      if converted:
        imported.append(converted)
      if len(imported) >= limit:
        break
    url = body.get("next")
  LOGGER.info("spotify_playlist_imported playlist=%s tracks=%s", playlist_id, len(imported))
  return {"tracks": imported, "playlistId": playlist_id}


def youtube_match_confidence(artist: str, title: str, video_title: str, channel: str) -> float:
  haystack = f"{video_title} {channel}".lower()
  score = 0.35
  if artist.lower() in haystack:
    score += 0.3
  if title.lower() in haystack:
    score += 0.3
  if re.search(r"official|audio|video|topic|vevo", haystack):
    score += 0.05
  return round(min(score, 1.0), 3)


def search_youtube_top_result(artist: str, title: str, query: str = "") -> dict[str, Any]:
  if not YOUTUBE_SEARCH_ENABLED:
    message = "YouTube search is disabled by CUE_YOUTUBE_SEARCH_ENABLED."
    record_provider_event("youtube", "search", False, "disabled", message)
    return {"error": "youtube-search-disabled", "message": message}
  if not YOUTUBE_API_KEY:
    message = "YOUTUBE_API_KEY is not configured."
    record_provider_event("youtube", "search", False, "missing-key", message)
    return {"error": "missing-youtube-api-key", "message": message}
  search_query = query or f"{artist} - {title} official audio"
  params = {
    "part": "snippet",
    "type": "video",
    "maxResults": max(1, min(YOUTUBE_SEARCH_LIMIT, 5)),
    "q": search_query,
    "key": YOUTUBE_API_KEY,
    "videoCategoryId": "10",
  }
  url = f"{YOUTUBE_API_ROOT}/search?{urllib.parse.urlencode(params)}"
  request = urllib.request.Request(url, headers={"User-Agent": "CueMVP/0.1"})
  try:
    with urllib.request.urlopen(request, timeout=12, context=HTTPS_CONTEXT) as response:
      body = json.loads(response.read().decode("utf-8"))
      items = body.get("items", [])
      record_provider_event("youtube", "search", True, response.status)
      if not items:
        return {"error": "youtube-no-results", "query": search_query}
      item = items[0]
      snippet = item.get("snippet", {})
      video_id = (item.get("id") or {}).get("videoId", "")
      video_title = snippet.get("title", "")
      channel = snippet.get("channelTitle", "")
      return {
        "provider": "youtube",
        "videoId": video_id,
        "title": video_title,
        "channel": channel,
        "query": search_query,
        "confidence": youtube_match_confidence(artist, title, video_title, channel),
      }
  except urllib.error.HTTPError as exc:
    message = ""
    try:
      body = json.loads(exc.read().decode("utf-8"))
      message = body.get("error", {}).get("message", "")
    except Exception:
      message = exc.reason or ""
    record_provider_event("youtube", "search", False, exc.code, message)
    return {"error": "youtube-http-error", "status": exc.code, "message": message[:240], "query": search_query}
  except Exception as exc:
    message = f"{type(exc).__name__}: {str(exc)[:220]}"
    record_provider_event("youtube", "search", False, "network-or-parse-error", message)
    return {"error": "youtube-request-error", "message": message, "query": search_query}


def manual_track_from_seed(seed: str, index: int) -> dict[str, Any]:
  normalized = re.sub(r"\s+", " ", seed).strip(" -")
  if " - " in normalized:
    artist, title = [part.strip() for part in normalized.split(" - ", 1)]
  elif " by " in normalized.lower():
    parts = re.split(r"\s+by\s+", normalized, maxsplit=1, flags=re.I)
    title, artist = [part.strip() for part in parts]
  else:
    title = normalized
    artist = "Unknown artist"

  return {
    "id": f"manual_{index}_{re.sub(r'[^a-z0-9]+', '_', normalized.lower()).strip('_')[:48]}",
    "title": title or normalized,
    "artist": artist or "Unknown artist",
    "genres": [],
    "moods": [],
    "languages": [],
    "energy": 0.5,
    "familiarity": 0.5,
    "youtubeId": "",
    "youtubeQuery": normalized,
    "score": round(1 - (index * 0.001), 3),
    "reason": "Included from the set tracks you provided.",
    "provider": "manual",
  }


def normalize_cache_text(value: str) -> str:
  return re.sub(r"\s+", " ", value.strip().lower())


def track_cache_key(artist: str, title: str) -> str:
  raw_key = f"{normalize_cache_text(artist)}::{normalize_cache_text(title)}"
  return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:24]


def dedupe_pool_tracks(tracks: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
  deduped: list[dict[str, Any]] = []
  seen_keys: set[str] = set()
  removed = 0
  for track in tracks:
    source = track.get("source") or {}
    spotify_id = str(source.get("id") or "").strip()
    if spotify_id:
      dedupe_key = f"spotify:{spotify_id}"
    else:
      dedupe_key = f"text:{track_cache_key(str(track.get('artist', '')), str(track.get('title', '')))}"
    if dedupe_key in seen_keys:
      removed += 1
      continue
    seen_keys.add(dedupe_key)
    deduped.append(track)
  return deduped, removed


def read_track_memory(cache_key: str) -> dict[str, Any] | None:
  with sqlite3.connect(MEMORY_DB_PATH) as connection:
    connection.row_factory = sqlite3.Row
    row = connection.execute(
      "SELECT * FROM track_memory WHERE cache_key = ?",
      (cache_key,)
    ).fetchone()
  if not row:
    return None
  return dict(row)


def write_youtube_match(cache_key: str, match: dict[str, Any]) -> None:
  if not match.get("videoId"):
    return
  now = int(time.time())
  with sqlite3.connect(MEMORY_DB_PATH) as connection:
    connection.execute(
      """
      UPDATE track_memory
      SET youtube_id = ?, youtube_title = ?, youtube_channel = ?,
        youtube_confidence = ?, youtube_matched_at = ?, updated_at = ?
      WHERE cache_key = ?
      """,
      (
        match.get("videoId"),
        match.get("title"),
        match.get("channel"),
        match.get("confidence"),
        now,
        now,
        cache_key,
      )
    )


def write_track_memory(
  cache_key: str,
  artist: str,
  title: str,
  source_text: str,
  profile: dict[str, Any] | None,
  embedding: dict[str, Any] | None,
  source: dict[str, Any] | None = None,
  youtube_match: dict[str, Any] | None = None,
) -> None:
  now = int(time.time())
  embedding_values = embedding.get("values", []) if embedding else []
  embedding_preview = ", ".join(str(round(float(value), 4)) for value in embedding_values[:6]) if embedding_values else None
  tags = [tag.get("name", "") for tag in (profile or {}).get("tags", []) if tag.get("name")]
  tag_names = ", ".join(tags[:12]) if tags else None
  source = source or {}
  youtube_match = youtube_match or {}
  with sqlite3.connect(MEMORY_DB_PATH) as connection:
    connection.execute(
      """
      INSERT INTO track_memory (
        cache_key, artist, title, source_text, source_provider, source_id,
        source_playlist_id, source_json, profile_json, tag_names,
        embedding_json, embedding_count, embedding_preview, embedding_model, embedding_dimensions,
        youtube_id, youtube_title, youtube_channel, youtube_confidence, youtube_matched_at,
        enriched_at, embedded_at, updated_at
      )
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
      ON CONFLICT(cache_key) DO UPDATE SET
        artist = excluded.artist,
        title = excluded.title,
        source_text = excluded.source_text,
        source_provider = COALESCE(excluded.source_provider, track_memory.source_provider),
        source_id = COALESCE(excluded.source_id, track_memory.source_id),
        source_playlist_id = COALESCE(excluded.source_playlist_id, track_memory.source_playlist_id),
        source_json = COALESCE(excluded.source_json, track_memory.source_json),
        profile_json = COALESCE(excluded.profile_json, track_memory.profile_json),
        tag_names = COALESCE(excluded.tag_names, track_memory.tag_names),
        embedding_json = COALESCE(excluded.embedding_json, track_memory.embedding_json),
        embedding_count = COALESCE(excluded.embedding_count, track_memory.embedding_count),
        embedding_preview = COALESCE(excluded.embedding_preview, track_memory.embedding_preview),
        embedding_model = COALESCE(excluded.embedding_model, track_memory.embedding_model),
        embedding_dimensions = COALESCE(excluded.embedding_dimensions, track_memory.embedding_dimensions),
        youtube_id = COALESCE(excluded.youtube_id, track_memory.youtube_id),
        youtube_title = COALESCE(excluded.youtube_title, track_memory.youtube_title),
        youtube_channel = COALESCE(excluded.youtube_channel, track_memory.youtube_channel),
        youtube_confidence = COALESCE(excluded.youtube_confidence, track_memory.youtube_confidence),
        youtube_matched_at = COALESCE(excluded.youtube_matched_at, track_memory.youtube_matched_at),
        enriched_at = COALESCE(excluded.enriched_at, track_memory.enriched_at),
        embedded_at = COALESCE(excluded.embedded_at, track_memory.embedded_at),
        updated_at = excluded.updated_at
      """,
      (
        cache_key,
        artist,
        title,
        source_text,
        source.get("provider"),
        source.get("id"),
        source.get("playlistId"),
        json.dumps(source) if source else None,
        json.dumps(profile) if profile and not profile.get("error") else None,
        tag_names,
        json.dumps(embedding_values) if embedding_values else None,
        len(embedding_values) if embedding_values else None,
        embedding_preview,
        embedding.get("model") if embedding_values else None,
        embedding.get("dimensions") if embedding_values else None,
        youtube_match.get("videoId"),
        youtube_match.get("title"),
        youtube_match.get("channel"),
        youtube_match.get("confidence"),
        now if youtube_match.get("videoId") else None,
        now if profile and not profile.get("error") else None,
        now if embedding_values else None,
        now,
      )
    )
  LOGGER.info(
    "track_memory_saved artist=%s title=%s profile=%s embedding=%s",
    artist,
    title,
    bool(profile and not profile.get("error")),
    bool(embedding_values),
  )


def memory_status() -> dict[str, Any]:
  with sqlite3.connect(MEMORY_DB_PATH) as connection:
    total = connection.execute("SELECT COUNT(*) FROM track_memory").fetchone()[0]
    embedded = connection.execute("SELECT COUNT(*) FROM track_memory WHERE embedding_json IS NOT NULL").fetchone()[0]
    enriched = connection.execute("SELECT COUNT(*) FROM track_memory WHERE profile_json IS NOT NULL").fetchone()[0]
  return {
    "database": str(MEMORY_DB_PATH.relative_to(ROOT)),
    "tracks": total,
    "enrichedTracks": enriched,
    "embeddedTracks": embedded,
    "embeddingProvider": EMBEDDING_PROVIDER,
    "embeddingModel": active_embedding_model_name(),
    "embeddingDimensions": active_embedding_dimensions(),
  }


def memory_tracks(limit: int = 50) -> dict[str, Any]:
  with sqlite3.connect(MEMORY_DB_PATH) as connection:
    connection.row_factory = sqlite3.Row
    rows = connection.execute(
      """
      SELECT cache_key, artist, title, embedding_model, embedding_dimensions,
        embedding_count, embedding_preview, tag_names, enriched_at, embedded_at,
        has_profile, has_embedding
      FROM track_memory_summary
      ORDER BY updated_at DESC
      LIMIT ?
      """,
      (limit,)
    ).fetchall()
  return {
    "tracks": [dict(row) for row in rows],
  }


def policy_status() -> dict[str, Any]:
  policy = load_feedback_policy()
  return {
    "file": str(FEEDBACK_POLICY_PATH.relative_to(ROOT)),
    "version": policy.get("version"),
    "defaultHalfLifeMinutes": policy.get("defaultHalfLifeMinutes"),
    "eventTypes": sorted(policy.get("eventTypes", {}).keys()),
  }


def log_status() -> dict[str, Any]:
  files = []
  for path in [LOG_FILE, ERROR_LOG_FILE]:
    files.append({
      "path": str(path.relative_to(ROOT)),
      "exists": path.exists(),
      "bytes": path.stat().st_size if path.exists() else 0,
    })
  return {
    "directory": str(LOG_DIR.relative_to(ROOT)),
    "level": logging.getLevelName(LOGGER.level),
    "files": files,
  }


def clamp(value: float, minimum: float, maximum: float) -> float:
  return max(minimum, min(maximum, value))


def decay_weight(base_weight: float, age_seconds: float, half_life_minutes: float) -> float:
  half_life_seconds = max(1.0, half_life_minutes * 60)
  return base_weight * (0.5 ** (max(0.0, age_seconds) / half_life_seconds))


def append_session_event(session_id: str | None, event_type: str, text: str) -> None:
  append_session_event_with_metadata(session_id, event_type, text)


def append_session_event_with_metadata(
  session_id: str | None,
  event_type: str,
  text: str,
  track_id: str | None = None,
) -> None:
  if not session_id or session_id not in SESSIONS:
    LOGGER.info("session_event_ignored session=%s type=%s reason=missing-session", session_id, event_type)
    return
  event = {
    "type": event_type,
    "text": text,
    "createdAt": int(time.time()),
  }
  if track_id:
    event["trackId"] = track_id
  SESSIONS[session_id].setdefault("events", []).append(event)
  LOGGER.info("session_event session=%s type=%s text_len=%s", session_id, event_type, len(text or ""))


def feedback_adjustments(session_id: str | None) -> dict[str, Any]:
  if not session_id or session_id not in SESSIONS:
    return {
      "energyDelta": 0.0,
      "familiarityDelta": 0.0,
      "discoveryDelta": 0.0,
      "continueDirection": 0.0,
      "activeEvents": [],
    }

  policy = load_feedback_policy()
  event_types = policy.get("eventTypes", {})
  now = int(time.time())
  max_adjustment = float(policy.get("maxAdjustment", 0.22))
  totals = {
    "energyDelta": 0.0,
    "familiarityDelta": 0.0,
    "discoveryDelta": 0.0,
    "continueDirection": 0.0,
  }
  active_events = []

  for event in SESSIONS[session_id].get("events", []):
    event_policy = event_types.get(event.get("type"), {})
    base_weight = float(event_policy.get("weight", 0.45))
    half_life = float(event_policy.get("halfLifeMinutes", policy.get("defaultHalfLifeMinutes", 18)))
    weight = decay_weight(base_weight, now - int(event.get("createdAt", now)), half_life)
    if weight < 0.01:
      continue

    for key in totals:
      totals[key] += float(event_policy.get(key, 0.0)) * weight
    active_events.append({
      "type": event.get("type"),
      "weight": round(weight, 3),
      "ageSeconds": max(0, now - int(event.get("createdAt", now))),
    })

  return {
    "energyDelta": round(clamp(totals["energyDelta"], -max_adjustment, max_adjustment), 3),
    "familiarityDelta": round(clamp(totals["familiarityDelta"], -max_adjustment, max_adjustment), 3),
    "discoveryDelta": round(clamp(totals["discoveryDelta"], -max_adjustment, max_adjustment), 3),
    "continueDirection": round(clamp(totals["continueDirection"], -max_adjustment, max_adjustment), 3),
    "activeEvents": active_events[-12:],
  }


def parse_cached_json(value: Any, fallback: Any) -> Any:
  if not value:
    return fallback
  try:
    return json.loads(value)
  except json.JSONDecodeError:
    return fallback


def normalize_track_reason(reason: Any) -> str:
  text = str(reason or "").strip()
  prefix = "Imported from your Spotify playlist."
  if text.startswith(prefix):
    text = text[len(prefix):].strip()
  return text


def append_track_reason(base_reason: Any, addition: str) -> str:
  prefix = normalize_track_reason(base_reason)
  suffix = str(addition or "").strip()
  if prefix and suffix:
    return f"{prefix} {suffix}".strip()
  return prefix or suffix


def compact_embedding_text(track: dict[str, Any], profile: dict[str, Any] | None) -> str:
  if profile and profile.get("embeddingText"):
    return profile["embeddingText"]
  return "\n".join([
    f"Title: {track.get('title', '')}",
    f"Artist: {track.get('artist', '')}",
    f"Album: {track.get('album', '')}",
    f"Source: {track.get('provider', 'manual')} set track",
  ])


def hydrate_track_memory(track: dict[str, Any]) -> dict[str, Any]:
  artist = str(track.get("artist", "")).strip()
  title = str(track.get("title", "")).strip()
  cache_key = track_cache_key(artist, title)
  cached = read_track_memory(cache_key)
  profile = parse_cached_json(cached.get("profile_json"), None) if cached else None
  embedding_values = parse_cached_json(cached.get("embedding_json"), []) if cached else []

  profile_from_cache = bool(profile)
  embedding_from_cache = bool(embedding_values)
  LOGGER.info(
    "track_memory_lookup artist=%s title=%s profile_cached=%s embedding_cached=%s",
    artist,
    title,
    profile_from_cache,
    embedding_from_cache,
  )

  if not profile:
    profile = lastfm_enrich_track({"artist": artist, "track": title})

  embedding = None
  if not embedding_values:
    embedding = embed_text(compact_embedding_text(track, profile))
    embedding_values = embedding.get("values", [])

  if not (profile_from_cache and embedding_from_cache):
    write_track_memory(
      cache_key,
      artist,
      title,
      track.get("youtubeQuery", f"{artist} - {title}"),
      profile,
      embedding,
      source=track.get("source"),
    )

  youtube_match = None
  if cached and cached.get("youtube_id"):
    youtube_match = {
      "videoId": cached.get("youtube_id"),
      "title": cached.get("youtube_title"),
      "channel": cached.get("youtube_channel"),
      "confidence": cached.get("youtube_confidence"),
      "cached": True,
    }
  elif track.get("provider") in {"spotify", "manual"}:
    youtube_match = search_youtube_top_result(artist, title, track.get("youtubeQuery", f"{artist} - {title} official audio"))
    if youtube_match.get("videoId"):
      write_youtube_match(cache_key, youtube_match)

  tags = [tag.get("name", "") for tag in (profile or {}).get("tags", []) if tag.get("name")]
  hydrated = {
    **track,
    "reason": normalize_track_reason(track.get("reason")),
    "youtubeId": (youtube_match or {}).get("videoId") or track.get("youtubeId", ""),
    "genres": tags[:3] or track.get("genres", []),
    "moods": tags[3:6] or track.get("moods", []),
    "memory": {
      "cacheKey": cache_key,
      "profileCached": profile_from_cache,
      "embeddingCached": embedding_from_cache,
      "profileAvailable": bool(profile and not profile.get("error")),
      "embeddingAvailable": bool(embedding_values),
      "embeddingModel": cached.get("embedding_model") if cached else (embedding or {}).get("model"),
      "embeddingDimensions": cached.get("embedding_dimensions") if cached else len(embedding_values),
      "tags": tags[:8],
      "youtubeMatched": bool((youtube_match or {}).get("videoId")),
    }
  }
  if tags:
    base_reason = normalize_track_reason(hydrated.get("reason"))
    tag_reason = f"Last.fm tags: {', '.join(tags[:4])}."
    hydrated["reason"] = f"{base_reason} {tag_reason}".strip()
  return hydrated


def build_session_pool(payload: dict[str, Any]) -> dict[str, Any]:
  sources = parse_set_sources(str(payload.get("setSources", "")))
  imported_tracks: list[dict[str, Any]] = []
  pending_imports: list[str] = []
  import_errors: list[dict[str, Any]] = []
  for url in sources["urls"]:
    spotify_playlist_id = extract_spotify_playlist_id(url)
    if spotify_playlist_id:
      result = fetch_spotify_playlist_tracks(spotify_playlist_id)
      if result.get("error"):
        import_errors.append({"url": url, "provider": "spotify", "error": result.get("error"), "message": result.get("message")})
      imported_tracks.extend(result.get("tracks", []))
    else:
      pending_imports.append(url)
  manual_tracks = [
    hydrate_track_memory(manual_track_from_seed(seed, index))
    for index, seed in enumerate(sources["seeds"], start=1)
  ]
  hydrated_imports = [
    hydrate_track_memory(track)
    for track in imported_tracks
  ]
  combined_tracks, deduped_count = dedupe_pool_tracks(hydrated_imports + manual_tracks)
  if deduped_count:
    LOGGER.info("session_pool_deduped removed=%s kept=%s", deduped_count, len(combined_tracks))
  return {
    "tracks": combined_tracks,
    "urls": sources["urls"],
    "importedTracks": len(hydrated_imports),
    "dedupedTracks": deduped_count,
    "sourceLineCount": len(sources["lines"]),
    "pendingImports": pending_imports,
    "importErrors": import_errors,
  }


def cosine_similarity(left: list[float], right: list[float]) -> float | None:
  if not left or not right or len(left) != len(right):
    return None
  dot = 0.0
  left_norm = 0.0
  right_norm = 0.0
  for left_value, right_value in zip(left, right):
    dot += left_value * right_value
    left_norm += left_value * left_value
    right_norm += right_value * right_value
  if not left_norm or not right_norm:
    return None
  return dot / ((left_norm ** 0.5) * (right_norm ** 0.5))


def base_context_text(payload: dict[str, Any]) -> str:
  parts = [
    payload.get("brief", ""),
    payload.get("groupFeedback", ""),
    payload.get("feedback", ""),
  ]
  return "\n".join(part for part in parts if str(part).strip())


def get_track_embedding_values(track: dict[str, Any]) -> list[float]:
  cache_key = (track.get("memory") or {}).get("cacheKey")
  cached = read_track_memory(cache_key) if cache_key else None
  return parse_cached_json(cached.get("embedding_json"), []) if cached else []


def song_embedding_rows(tracks: list[dict[str, Any]]) -> list[SongEmbedding]:
  rows: list[SongEmbedding] = []
  for track in tracks:
    values = get_track_embedding_values(track)
    if not values:
      continue
    rows.append(SongEmbedding(
      song_id=str(track.get("id", "")),
      title=str(track.get("title", "")),
      artist=str(track.get("artist", "")),
      embedding=values,
    ))
  return rows


def read_embedding_map_points(projection_version: str) -> list[dict[str, Any]]:
  with sqlite3.connect(MEMORY_DB_PATH) as connection:
    connection.row_factory = sqlite3.Row
    rows = connection.execute(
      """
      SELECT song_id, title, artist, x, y, cluster_id, cluster_probability, embedding_model, generated_at
      FROM song_embedding_map
      WHERE projection_version = ?
      ORDER BY cluster_id, title, artist
      """,
      (projection_version,),
    ).fetchall()
  return [dict(row) for row in rows]


def write_embedding_map_points(
  projection_version: str,
  embedding_model: str,
  points: list[dict[str, Any]],
) -> None:
  now = int(time.time())
  with sqlite3.connect(MEMORY_DB_PATH) as connection:
    connection.executemany(
      """
      INSERT INTO song_embedding_map (
        song_id, projection_version, title, artist, x, y,
        cluster_id, cluster_probability, embedding_model, generated_at
      )
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
      ON CONFLICT(song_id, projection_version) DO UPDATE SET
        title = excluded.title,
        artist = excluded.artist,
        x = excluded.x,
        y = excluded.y,
        cluster_id = excluded.cluster_id,
        cluster_probability = excluded.cluster_probability,
        embedding_model = excluded.embedding_model,
        generated_at = excluded.generated_at
      """,
      [
        (
          point["song_id"],
          projection_version,
          point["title"],
          point["artist"],
          point["x"],
          point["y"],
          point["cluster_id"],
          point["cluster_probability"],
          embedding_model,
          now,
        )
        for point in points
      ],
    )


def ensure_embedding_map(
  session_id: str,
  tracks: list[dict[str, Any]],
) -> dict[str, Any]:
  embeddings = song_embedding_rows(tracks)
  if len(embeddings) < 3:
    return {
      "projectionVersion": None,
      "points": [],
      "generatedAt": None,
      "embeddingModel": active_embedding_model_name(),
      "reducer": None,
      "clusterer": None,
      "error": "not-enough-embedded-songs",
    }

  projection_version = EMBEDDING_MAP_SERVICE.projection_version(embeddings, active_embedding_model_name())
  cached_points = read_embedding_map_points(projection_version)
  if not cached_points:
    built_points, meta = EMBEDDING_MAP_SERVICE.build_map(embeddings)
    cached_points = [
      {
        "song_id": point.song_id,
        "title": point.title,
        "artist": point.artist,
        "x": point.x,
        "y": point.y,
        "cluster_id": point.cluster_id,
        "cluster_probability": point.cluster_probability,
      }
      for point in built_points
    ]
    write_embedding_map_points(projection_version, active_embedding_model_name(), cached_points)
  else:
    meta = {
      "reducer": "cached",
      "clusterer": "cached",
      "songs": len(cached_points),
    }

  SESSIONS.setdefault(session_id, {})["embeddingMap"] = {
    "projectionVersion": projection_version,
    "generatedAt": int(time.time()),
    "points": cached_points,
    "embeddingModel": active_embedding_model_name(),
    **meta,
  }
  return SESSIONS[session_id]["embeddingMap"]


def normalize_vector(values: list[float]) -> list[float]:
  if not values:
    return []
  norm = sum(value * value for value in values) ** 0.5
  if not norm:
    return []
  return [value / norm for value in values]


def add_scaled_vector(target: list[float], source: list[float], scale: float) -> list[float]:
  if not source or not scale:
    return target
  if not target:
    return [value * scale for value in source]
  if len(target) != len(source):
    return target
  return [left + (scale * right) for left, right in zip(target, source)]


def average_vectors(vectors: list[list[float]]) -> list[float]:
  usable = [vector for vector in vectors if vector]
  if not usable:
    return []
  total = [0.0 for _ in usable[0]]
  count = 0
  for vector in usable:
    if len(vector) != len(total):
      continue
    total = [left + right for left, right in zip(total, vector)]
    count += 1
  if not count:
    return []
  return normalize_vector([value / count for value in total])


def event_embedding_text(event_type: str, text: str) -> str:
  default_map = {
    "session-started": "session brief and desired vibe",
    "initial-group-context": "shared group context and taste",
    "energy-up": "more energy more lift brighter rhythm",
    "energy-down": "less energy softer calmer gentler",
    "familiarity-up": "more familiar recognizable known songs",
    "discovery-up": "more discovery less obvious deeper cuts",
    "save-vibe": "keep this vibe continue this direction",
    "kill-direction": "switch direction move away from this vibe",
    "checkpoint-30": "continue current direction",
    "checkpoint-60": "continue current direction",
    "song-completed": "carry this direction forward",
    "skip": "move away from this direction",
    "owner-override": "owner override session direction",
  }
  cleaned = str(text or "").strip()
  return cleaned or default_map.get(event_type, event_type.replace("-", " "))


def build_session_vector(
  session_id: str | None,
  tracks: list[dict[str, Any]],
  payload: dict[str, Any],
) -> tuple[list[float], dict[str, Any]]:
  pool_vectors = [get_track_embedding_values(track) for track in tracks]
  pool_centroid = average_vectors(pool_vectors)
  vector = [value * SESSION_POOL_CENTROID_WEIGHT for value in pool_centroid] if pool_centroid else []
  active_components: list[dict[str, Any]] = []
  track_map = {str(track.get("id")): track for track in tracks if track.get("id")}

  if session_id and session_id in SESSIONS:
    policy = load_feedback_policy()
    event_types = policy.get("eventTypes", {})
    now = int(time.time())
    for event in SESSIONS[session_id].get("events", []):
      event_type = str(event.get("type", "feedback"))
      event_policy = event_types.get(event_type, {})
      base_weight = float(event_policy.get("weight", 0.45))
      half_life = float(event_policy.get("halfLifeMinutes", policy.get("defaultHalfLifeMinutes", 18)))
      weight = decay_weight(base_weight, now - int(event.get("createdAt", now)), half_life)
      if weight < 0.01:
        continue

      component_vector: list[float] = []
      component_kind = "text"
      scale = weight
      track_id = str(event.get("trackId") or "")
      if event_type in {"save-vibe", "checkpoint-30", "checkpoint-60", "song-completed"} and track_id in track_map:
        component_vector = get_track_embedding_values(track_map[track_id])
        component_kind = "track"
        scale *= SESSION_TRACK_CONTINUITY_WEIGHT
      elif event_type in {"kill-direction", "skip"} and track_id in track_map:
        component_vector = get_track_embedding_values(track_map[track_id])
        component_kind = "track-negative"
        scale *= -SESSION_TRACK_CONTINUITY_WEIGHT
      else:
        event_vector = embed_text(event_embedding_text(event_type, str(event.get("text", "")))).get("values", [])
        component_vector = event_vector
      if not component_vector:
        continue
      vector = add_scaled_vector(vector, component_vector, scale)
      active_components.append({
        "type": event_type,
        "weight": round(scale, 3),
        "kind": component_kind,
      })
  else:
    base_text = base_context_text(payload)
    if base_text:
      vector = add_scaled_vector(vector, embed_text(base_text).get("values", []), 1.0)
      active_components.append({"type": "base-context", "weight": 1.0, "kind": "text"})

  normalized = normalize_vector(vector)
  return normalized, {
    "dimensions": len(normalized),
    "components": active_components[-12:],
    "poolCentroid": bool(pool_centroid),
  }


def semantic_rerank_tracks(
  tracks: list[dict[str, Any]],
  query_values: list[float],
  played_track_ids: set[str] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
  played_track_ids = played_track_ids or set()
  if not SEMANTIC_RERANK_ENABLED:
    return tracks, {"enabled": False, "reason": "disabled"}

  candidates = [
    track for track in tracks
    if not (SEMANTIC_EXCLUDE_PLAYED and track.get("id") in played_track_ids)
  ]
  if not candidates:
    return [], {
      "enabled": True,
      "reason": "no-candidates-after-played-exclusion",
      "excludedPlayed": len(tracks),
    }

  if not query_values:
    return candidates, {
      "enabled": True,
      "reason": "query-embedding-unavailable",
      "provider": "session-vector",
      "error": "empty-session-vector",
    }

  ranked = []
  skipped = 0
  for index, track in enumerate(candidates):
    cache_key = (track.get("memory") or {}).get("cacheKey")
    cached = read_track_memory(cache_key) if cache_key else None
    track_values = parse_cached_json(cached.get("embedding_json"), []) if cached else []
    similarity = cosine_similarity(query_values, track_values)
    if similarity is None:
      skipped += 1
      semantic_score = 0.0
    else:
      semantic_score = (similarity + 1) / 2
    base_score = float(track.get("score") or 0)
    combined_score = (SEMANTIC_RERANK_WEIGHT * semantic_score) + ((1 - SEMANTIC_RERANK_WEIGHT) * base_score)
    ranked.append({
      **track,
      "score": round(combined_score, 3),
      "semanticScore": round(semantic_score, 3),
      "reason": append_track_reason(track.get("reason"), f"Semantic match {semantic_score:.2f}."),
    })

  ranked.sort(key=lambda track: track.get("score", 0), reverse=True)
  LOGGER.info(
    "semantic_rerank candidates=%s excluded_played=%s skipped=%s provider=%s dimensions=%s",
    len(candidates),
    len(played_track_ids),
    skipped,
    "session-vector",
    len(query_values),
  )
  return ranked, {
    "enabled": True,
    "provider": "session-vector",
    "model": active_embedding_model_name(),
    "dimensions": len(query_values),
    "candidates": len(candidates),
    "excludedPlayed": len(played_track_ids),
    "skippedIncompatible": skipped,
    "weight": SEMANTIC_RERANK_WEIGHT,
  }


def bge_track_passage(track: dict[str, Any]) -> str:
  source = track.get("source") or {}
  memory = track.get("memory") or {}
  parts = [
    f"Title: {track.get('title', '')}",
    f"Artist: {track.get('artist', '')}",
    f"Album: {track.get('album') or source.get('album', '')}",
    f"Source: {track.get('provider', '')}",
    f"Tags: {', '.join(memory.get('tags', []))}",
    f"Popularity: {track.get('popularity', '')}",
    f"Reason: {track.get('reason', '')}",
  ]
  return "\n".join(part for part in parts if str(part).strip())


def load_bge_reranker() -> dict[str, Any]:
  global BGE_RERANKER
  if BGE_RERANKER is not None:
    return BGE_RERANKER
  try:
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
  except ImportError as exc:
    raise RuntimeError("transformers and torch are required for BGE reranking.") from exc

  tokenizer = AutoTokenizer.from_pretrained(BGE_RERANK_MODEL)
  model = AutoModelForSequenceClassification.from_pretrained(BGE_RERANK_MODEL)
  model.eval()
  BGE_RERANKER = {
    "tokenizer": tokenizer,
    "model": model,
    "torch": torch,
  }
  return BGE_RERANKER


def normalize_scores(values: list[float]) -> list[float]:
  if not values:
    return []
  low = min(values)
  high = max(values)
  if high == low:
    return [0.5 for _ in values]
  return [(value - low) / (high - low) for value in values]


def bge_rerank_tracks(
  tracks: list[dict[str, Any]],
  context_text: str,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
  if not BGE_RERANK_ENABLED:
    return tracks, {"enabled": False, "reason": "disabled"}

  candidates = tracks[:max(1, BGE_RERANK_TOP_K)]
  remainder = tracks[len(candidates):]
  if not candidates:
    return tracks, {"enabled": True, "reason": "no-candidates"}

  started = time.perf_counter()
  try:
    reranker = load_bge_reranker()
    tokenizer = reranker["tokenizer"]
    model = reranker["model"]
    torch = reranker["torch"]
    pairs = [[context_text, bge_track_passage(track)] for track in candidates]
    inputs = tokenizer(
      pairs,
      padding=True,
      truncation=True,
      max_length=BGE_RERANK_MAX_LENGTH,
      return_tensors="pt",
    )
    with torch.no_grad():
      outputs = model(**inputs)
      logits = outputs.logits.view(-1).detach().cpu().tolist()
  except Exception as exc:
    message = f"{type(exc).__name__}: {str(exc)[:220]}"
    record_provider_event("local-reranker", "bge", False, "runtime-error", message)
    return tracks, {
      "enabled": True,
      "reason": "bge-unavailable",
      "model": BGE_RERANK_MODEL,
      "error": message,
    }

  normalized = normalize_scores([float(value) for value in logits])
  reranked = []
  for track, raw_score, normalized_score in zip(candidates, logits, normalized):
    prior_score = float(track.get("score") or 0)
    combined_score = (BGE_RERANK_WEIGHT * normalized_score) + ((1 - BGE_RERANK_WEIGHT) * prior_score)
    reranked.append({
      **track,
      "score": round(combined_score, 3),
      "rerankScore": round(float(normalized_score), 3),
      "rerankLogit": round(float(raw_score), 3),
      "reason": append_track_reason(track.get("reason"), f"BGE rerank {normalized_score:.2f}."),
    })
  reranked.sort(key=lambda track: track.get("score", 0), reverse=True)
  duration_ms = round((time.perf_counter() - started) * 1000, 1)
  record_provider_event("local-reranker", "bge", True, "ok")
  LOGGER.info(
    "bge_rerank candidates=%s model=%s duration_ms=%.1f",
    len(candidates),
    BGE_RERANK_MODEL,
    duration_ms,
  )
  return reranked + remainder, {
    "enabled": True,
    "model": BGE_RERANK_MODEL,
    "candidates": len(tracks),
    "scored": len(candidates),
    "skipped": 0,
    "durationMs": duration_ms,
    "weight": BGE_RERANK_WEIGHT,
  }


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


def load_local_embedding_model() -> Any:
  global LOCAL_EMBEDDING_MODEL_INSTANCE
  if LOCAL_EMBEDDING_MODEL_INSTANCE is not None:
    return LOCAL_EMBEDDING_MODEL_INSTANCE
  try:
    from sentence_transformers import SentenceTransformer
  except ImportError as exc:
    raise RuntimeError("sentence-transformers is not installed. Run `uv add sentence-transformers`.") from exc
  LOCAL_EMBEDDING_MODEL_INSTANCE = SentenceTransformer(LOCAL_EMBEDDING_MODEL)
  return LOCAL_EMBEDDING_MODEL_INSTANCE


def local_embedding_dimensions() -> int | None:
  model = LOCAL_EMBEDDING_MODEL_INSTANCE
  if model and hasattr(model, "get_embedding_dimension"):
    try:
      return int(model.get_embedding_dimension())
    except (TypeError, ValueError):
      return None
  if model and hasattr(model, "get_sentence_embedding_dimension"):
    try:
      return int(model.get_sentence_embedding_dimension())
    except (TypeError, ValueError):
      return None
  return None


def active_embedding_model_name() -> str:
  return LOCAL_EMBEDDING_MODEL if EMBEDDING_PROVIDER == "local" else GEMINI_EMBEDDING_MODEL


def active_embedding_dimensions() -> int:
  if EMBEDDING_PROVIDER == "local":
    return local_embedding_dimensions() or EMBEDDING_DIMENSIONS
  return EMBEDDING_DIMENSIONS


def local_embed_text(text: str) -> dict[str, Any]:
  if not LOCAL_EMBEDDINGS_ENABLED:
    message = "Local embeddings are disabled by CUE_LOCAL_EMBEDDINGS_ENABLED."
    record_provider_event("local-embedding", "embed", False, "disabled", message)
    return {
      "provider": "local",
      "model": LOCAL_EMBEDDING_MODEL,
      "dimensions": EMBEDDING_DIMENSIONS,
      "values": [],
      "error": "local-embeddings-disabled",
      "message": message,
    }
  try:
    model = load_local_embedding_model()
    values = model.encode(text, normalize_embeddings=True).tolist()
    record_provider_event("local-embedding", "embed", True, "ok")
    return {
      "provider": "local",
      "model": LOCAL_EMBEDDING_MODEL,
      "dimensions": len(values),
      "values": values,
    }
  except Exception as exc:
    message = f"{type(exc).__name__}: {str(exc)[:220]}"
    record_provider_event("local-embedding", "embed", False, "runtime-error", message)
    return {
      "provider": "local",
      "model": LOCAL_EMBEDDING_MODEL,
      "dimensions": EMBEDDING_DIMENSIONS,
      "values": [],
      "error": type(exc).__name__,
      "message": message,
    }


def gemini_embed_text(text: str) -> dict[str, Any]:
  headers = gemini_headers()
  if not headers:
    record_provider_event("gemini", "embed", False, "missing-key", "GEMINI_API_KEY or GEMINI_BEARER_TOKEN is not configured.")
    return {
      "provider": "gemini",
      "model": None,
      "dimensions": EMBEDDING_DIMENSIONS,
      "values": [],
      "error": "missing-gemini-key"
    }

  url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_EMBEDDING_MODEL}:embedContent"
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
    with urllib.request.urlopen(request, timeout=12, context=HTTPS_CONTEXT) as response:
      body = json.loads(response.read().decode("utf-8"))
      values = body.get("embedding", {}).get("values", [])
      record_provider_event("gemini", "embed", True, response.status)
      return {
        "provider": "gemini",
        "model": GEMINI_EMBEDDING_MODEL,
        "dimensions": len(values),
        "values": values
      }
  except urllib.error.HTTPError as exc:
    message = ""
    try:
      error_body = json.loads(exc.read().decode("utf-8"))
      message = error_body.get("error", {}).get("message", "")
    except Exception:
      message = exc.reason or ""
    record_provider_event("gemini", "embed", False, exc.code, message)
    return {
      "provider": "gemini",
      "model": GEMINI_EMBEDDING_MODEL,
      "dimensions": EMBEDDING_DIMENSIONS,
      "values": [],
      "error": "gemini-http-error",
      "status": exc.code,
      "message": message[:240]
    }
  except Exception as exc:
    message = f"{type(exc).__name__}: {str(exc)[:220]}"
    record_provider_event("gemini", "embed", False, "network-or-parse-error", message)
    return {
      "provider": "gemini",
      "model": GEMINI_EMBEDDING_MODEL,
      "dimensions": EMBEDDING_DIMENSIONS,
      "values": [],
      "error": type(exc).__name__,
      "message": message
    }


def embed_text(text: str) -> dict[str, Any]:
  if EMBEDDING_PROVIDER == "local":
    result = local_embed_text(text)
    if result.get("values") or EMBEDDING_FALLBACK_PROVIDER != "gemini":
      return result
    LOGGER.info("embedding_fallback from=local to=gemini reason=%s", result.get("error"))
    return gemini_embed_text(text)
  if EMBEDDING_PROVIDER == "gemini":
    result = gemini_embed_text(text)
    if result.get("values") or EMBEDDING_FALLBACK_PROVIDER != "local":
      return result
    LOGGER.info("embedding_fallback from=gemini to=local reason=%s", result.get("error"))
    return local_embed_text(text)
  message = f"Unknown CUE_EMBEDDING_PROVIDER={EMBEDDING_PROVIDER!r}. Use local or gemini."
  record_provider_event("embedding-config", "embed", False, "invalid-provider", message)
  return {
    "provider": EMBEDDING_PROVIDER,
    "model": None,
    "dimensions": EMBEDDING_DIMENSIONS,
    "values": [],
    "error": "invalid-embedding-provider",
    "message": message,
  }


def config_status() -> dict[str, Any]:
  return {
    "geminiApiKey": bool(os.environ.get("GEMINI_API_KEY")),
    "lastfmApiKey": bool(os.environ.get("LASTFM_API_KEY")),
    "spotifyClientId": bool(SPOTIFY_CLIENT_ID),
    "spotifyClientSecret": bool(SPOTIFY_CLIENT_SECRET),
    "youtubeApiKey": bool(YOUTUBE_API_KEY),
    "youtubeSearchEnabled": YOUTUBE_SEARCH_ENABLED,
    "semanticRerankEnabled": SEMANTIC_RERANK_ENABLED,
    "semanticRerankWeight": SEMANTIC_RERANK_WEIGHT,
    "semanticExcludePlayed": SEMANTIC_EXCLUDE_PLAYED,
    "bgeRerankEnabled": BGE_RERANK_ENABLED,
    "bgeRerankModel": BGE_RERANK_MODEL,
    "bgeRerankTopK": BGE_RERANK_TOP_K,
    "bgeRerankWeight": BGE_RERANK_WEIGHT,
    "embeddingProvider": EMBEDDING_PROVIDER,
    "embeddingFallbackProvider": EMBEDDING_FALLBACK_PROVIDER,
    "localEmbeddingsEnabled": LOCAL_EMBEDDINGS_ENABLED,
    "localEmbeddingModel": LOCAL_EMBEDDING_MODEL,
    "geminiEmbeddingModel": GEMINI_EMBEDDING_MODEL,
    "embeddingModel": active_embedding_model_name(),
    "embeddingDimensions": active_embedding_dimensions(),
    "configuredEmbeddingDimensions": EMBEDDING_DIMENSIONS,
    "memory": memory_status(),
    "feedbackPolicy": policy_status(),
    "providers": provider_health_status(),
    "logs": log_status(),
    "envFileLoaded": (ROOT / ".env").exists()
  }


def lastfm_request(method: str, params: dict[str, Any]) -> dict[str, Any]:
  api_key = os.environ.get("LASTFM_API_KEY")
  if not api_key:
    record_provider_event("lastfm", method, False, "missing-key", "LASTFM_API_KEY is not configured.")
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
    with urllib.request.urlopen(request, timeout=12, context=HTTPS_CONTEXT) as response:
      body = json.loads(response.read().decode("utf-8"))
      if isinstance(body, dict) and body.get("error"):
        record_provider_event("lastfm", method, False, body.get("error"), body.get("message", ""))
      else:
        record_provider_event("lastfm", method, True, response.status)
      return body
  except urllib.error.HTTPError as exc:
    message = ""
    try:
      message = json.loads(exc.read().decode("utf-8")).get("message", "")
    except Exception:
      message = exc.reason or ""
    record_provider_event("lastfm", method, False, exc.code, message)
    return {"error": "lastfm-http-error", "status": exc.code, "message": message}
  except Exception as exc:
    message = f"{type(exc).__name__}: {str(exc)[:220]}"
    record_provider_event("lastfm", method, False, "network-or-parse-error", message)
    return {"error": "lastfm-request-error", "message": message}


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
      "message": info.get("message"),
      "tagError": top_tags.get("error"),
      "tagMessage": top_tags.get("message")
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


def mentioned_seed_ids(text: str) -> set[str]:
  lower = text.lower()
  seeds = set()
  for track in TRACKS:
    if track["title"].lower() in lower or track["artist"].lower() in lower:
      seeds.add(track["id"])
  return seeds


def start_session(payload: dict[str, Any]) -> dict[str, Any]:
  brief = payload.get("brief", "")
  set_sources = payload.get("setSources", "")
  group_feedback = payload.get("groupFeedback", "")
  combined = f"{brief}\n{set_sources}\n{group_feedback}".strip()
  session_id = f"cue_{uuid.uuid4().hex[:12]}"
  SESSIONS[session_id] = {
    "createdAt": int(time.time()),
    "brief": brief,
    "setSources": set_sources,
    "events": [],
  }
  append_session_event(session_id, "session-started", brief)
  if group_feedback:
    append_session_event(session_id, "initial-group-context", group_feedback)
  adjustments = feedback_adjustments(session_id)
  pool = build_session_pool(payload)
  session_vector, session_vector_meta = build_session_vector(session_id, pool["tracks"], payload)
  context_text = base_context_text(payload)
  ranked_tracks, semantic_meta = semantic_rerank_tracks(
    pool["tracks"],
    session_vector,
    set(),
  )
  ranked_tracks, bge_meta = bge_rerank_tracks(ranked_tracks, context_text)
  queue = ranked_tracks[:8]
  embedding_map = ensure_embedding_map(session_id, pool["tracks"]) if pool["tracks"] else {
    "projectionVersion": None,
    "points": [],
    "generatedAt": None,
    "embeddingModel": active_embedding_model_name(),
  }
  if queue:
    SESSIONS[session_id]["currentTrackId"] = queue[0].get("id")
  if pool["tracks"]:
    recommendation_source = "session-setlist-pool"
    pool_message = None
  elif pool["importErrors"]:
    recommendation_source = "provider-import-error"
    pool_message = "Playlist import failed. Check /api/config/status and cue/logs/cue.log for provider errors."
  elif pool["urls"]:
    recommendation_source = "pending-provider-import"
    pool_message = "Playlist import is not implemented yet. Cue will wait for real imported tracks instead of using fallback graph songs."
  else:
    recommendation_source = "empty-setlist-pool"
    pool_message = "Add pasted artist - title lines or playlist sources to build the session queue."
  LOGGER.info(
    "session_started session=%s source=%s queue=%s set_tracks=%s urls=%s context_chars=%s",
    session_id,
    recommendation_source,
    len(queue),
    len(pool["tracks"]),
    len(pool["urls"]),
    len(context_text),
  )

  event_log = [{"type": "session_started", "text": brief}]
  if group_feedback:
    event_log.append({"type": "group_context", "text": group_feedback})

  return {
    "sessionId": session_id,
    "createdAt": int(time.time()),
    "context": {
      "provider": "raw-text",
      "referenceUrls": extract_urls(combined),
      "characters": len(context_text),
      "ranking": "session-vector",
    },
    "queue": queue,
    "pool": {
      "source": recommendation_source,
      "tracks": len(pool["tracks"]),
      "importedTracks": pool["importedTracks"],
      "urls": len(pool["urls"]),
      "pendingImports": pool["pendingImports"],
      "importErrors": pool["importErrors"],
      "message": pool_message
    },
    "graph": {
      "tracks": len(TRACKS),
      "edges": len(GRAPH["edges"]),
      "seedIds": sorted(mentioned_seed_ids(combined))
    },
    "eventLog": event_log,
    "feedbackPolicy": {
      "energyDelta": adjustments["energyDelta"],
      "familiarityDelta": adjustments["familiarityDelta"],
      "discoveryDelta": adjustments["discoveryDelta"],
      "continueDirection": adjustments["continueDirection"],
      "activeEvents": adjustments["activeEvents"],
    },
    "semantic": semantic_meta,
    "sessionVector": session_vector_meta,
    "embeddingMap": {
      "projectionVersion": embedding_map.get("projectionVersion"),
      "points": len(embedding_map.get("points", [])),
      "embeddingModel": embedding_map.get("embeddingModel"),
    },
    "reranker": bge_meta,
  }


def handle_feedback(payload: dict[str, Any]) -> dict[str, Any]:
  session_id = payload.get("sessionId")
  current_track_id = payload.get("currentTrackId")
  if session_id in SESSIONS and current_track_id:
    SESSIONS[session_id]["currentTrackId"] = current_track_id
  for pending in payload.get("pendingFeedback", []):
    append_session_event_with_metadata(
      session_id,
      str(pending.get("type", "feedback")),
      str(pending.get("text", "")),
      current_track_id,
    )
  append_session_event_with_metadata(
    session_id,
    payload.get("type", "feedback"),
    payload.get("feedback", ""),
    current_track_id,
  )
  pool = build_session_pool(payload)
  adjustments = feedback_adjustments(session_id)
  session_text = "\n".join([
    payload.get("brief", ""),
    payload.get("groupFeedback", ""),
    payload.get("feedback", ""),
  ])
  played_track_ids = set(payload.get("playedTrackIds", []) if SEMANTIC_EXCLUDE_PLAYED else [])
  embedding_map = ensure_embedding_map(session_id, pool["tracks"]) if pool["tracks"] else {
    "projectionVersion": None,
    "points": [],
    "generatedAt": None,
    "embeddingModel": active_embedding_model_name(),
  }
  session_vector, session_vector_meta = build_session_vector(session_id, pool["tracks"], payload)
  context_text = base_context_text(payload)
  ranked_tracks, semantic_meta = semantic_rerank_tracks(
    pool["tracks"],
    session_vector,
    played_track_ids,
  )
  ranked_tracks, bge_meta = bge_rerank_tracks(ranked_tracks, context_text)
  session_complete = False
  if pool["tracks"]:
    queue = ranked_tracks[:8]
    pool_source = "session-setlist-pool"
    if queue:
      pool_message = None
    elif played_track_ids and len(played_track_ids) >= len(pool["tracks"]):
      session_complete = True
      pool_message = "Session complete. All songs played."
    else:
      pool_message = "No ranked songs available right now."
  elif pool["importErrors"]:
    queue = []
    pool_source = "provider-import-error"
    pool_message = "Playlist import failed. Check /api/config/status and cue/logs/cue.log for provider errors."
  elif pool["urls"]:
    queue = []
    pool_source = "pending-provider-import"
    pool_message = "Playlist import is not implemented yet. Cue will wait for real imported tracks instead of using fallback graph songs."
  else:
    queue = []
    pool_source = "empty-setlist-pool"
    pool_message = "Add pasted artist - title lines or playlist sources to build the session queue."
  LOGGER.info(
    "feedback_applied session=%s type=%s source=%s queue=%s context_chars=%s",
    session_id,
    payload.get("type", "feedback"),
    pool_source,
    len(queue),
    len(context_text),
  )
  return {
    "context": {
      "provider": "session-history",
      "referenceUrls": extract_urls(session_text),
      "characters": len(context_text),
      "ranking": "session-vector",
    },
    "queue": queue,
    "sessionComplete": session_complete,
    "pool": {
      "source": pool_source,
      "tracks": len(pool["tracks"]),
      "importedTracks": pool["importedTracks"],
      "urls": len(pool["urls"]),
      "pendingImports": pool["pendingImports"],
      "importErrors": pool["importErrors"],
      "message": pool_message,
    },
    "event": {"type": payload.get("type", "feedback"), "text": payload.get("feedback", "")},
    "feedbackPolicy": {
      "energyDelta": adjustments["energyDelta"],
      "familiarityDelta": adjustments["familiarityDelta"],
      "discoveryDelta": adjustments["discoveryDelta"],
      "continueDirection": adjustments["continueDirection"],
      "activeEvents": adjustments["activeEvents"],
    },
    "semantic": semantic_meta,
    "sessionVector": session_vector_meta,
    "embeddingMap": {
      "projectionVersion": embedding_map.get("projectionVersion"),
      "points": len(embedding_map.get("points", [])),
      "embeddingModel": embedding_map.get("embeddingModel"),
    },
    "reranker": bge_meta,
  }


app = FastAPI(
  title="Cue Backend",
  version="0.1.0",
  description="Local API for Cue sessions, feedback, embeddings, and enrichment.",
)


@app.middleware("http")
async def request_log(request: Request, call_next: Any) -> Response:
  started = time.perf_counter()
  try:
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - started) * 1000
    LOGGER.info(
      "request method=%s path=%s status=%s elapsed_ms=%.1f",
      request.method,
      request.url.path,
      response.status_code,
      elapsed_ms,
    )
    return response
  except Exception:
    elapsed_ms = (time.perf_counter() - started) * 1000
    LOGGER.exception("request_failed method=%s path=%s elapsed_ms=%.1f", request.method, request.url.path, elapsed_ms)
    raise


@app.get("/api/config/status")
def get_config_status() -> dict[str, Any]:
  return config_status()


@app.get("/api/memory/status")
def get_memory_status() -> dict[str, Any]:
  return memory_status()


@app.get("/api/memory/tracks")
def get_memory_tracks(limit: int = 50) -> dict[str, Any]:
  return memory_tracks(limit)


@app.get("/api/logs/status")
def get_log_status() -> dict[str, Any]:
  return log_status()


@app.get("/api/policy/feedback")
def get_feedback_policy() -> dict[str, Any]:
  return load_feedback_policy()


@app.get("/api/graph")
def get_graph() -> dict[str, Any]:
  return {
    "version": GRAPH["version"],
    "tracks": TRACKS,
    "edges": GRAPH["edges"],
  }


@app.get("/api/embedding-map")
def get_embedding_map(sessionId: str) -> dict[str, Any]:
  session = SESSIONS.get(sessionId)
  if not session:
    return {"points": [], "error": "unknown-session"}
  embedding_map = session.get("embeddingMap") or {}
  points = embedding_map.get("points", [])
  return {
    "points": points,
    "current_song_id": session.get("currentTrackId"),
    "generated_at": embedding_map.get("generatedAt"),
    "embedding_model": embedding_map.get("embeddingModel"),
    "projection_version": embedding_map.get("projectionVersion"),
    "reducer": embedding_map.get("reducer"),
    "clusterer": embedding_map.get("clusterer"),
  }


@app.post("/api/embedding-map/rebuild")
def post_embedding_map_rebuild(sessionId: str) -> dict[str, Any]:
  session = SESSIONS.get(sessionId)
  if not session:
    return {"status": "error", "error": "unknown-session"}
  pool = build_session_pool({"setSources": session.get("setSources", "")})
  embedding_map = ensure_embedding_map(sessionId, pool["tracks"]) if pool["tracks"] else {
    "projectionVersion": None,
    "points": [],
  }
  points = embedding_map.get("points", [])
  cluster_ids = {point.get("cluster_id") for point in points if point.get("cluster_id", -1) >= 0}
  return {
    "status": "completed",
    "songs_processed": len(points),
    "clusters_created": len(cluster_ids),
    "unclustered_songs": len([point for point in points if point.get("cluster_id") == -1]),
  }


@app.post("/api/session/start")
def post_session_start(payload: SessionStartRequest) -> dict[str, Any]:
  return start_session(payload.model_dump())


@app.get("/api/session/start.jsonp")
def get_session_start_jsonp(callback: str, payload: str = "{}") -> Response:
  return jsonp_response(callback, start_session(json.loads(payload)))


@app.post("/api/feedback")
def post_feedback(payload: FeedbackRequest) -> dict[str, Any]:
  return handle_feedback(payload.model_dump())


@app.get("/api/feedback.jsonp")
def get_feedback_jsonp(callback: str, payload: str = "{}") -> Response:
  return jsonp_response(callback, handle_feedback(json.loads(payload)))


@app.post("/api/embed")
def post_embed(payload: EmbedRequest) -> dict[str, Any]:
  return embed_text(payload.text)


@app.post("/api/enrich/lastfm")
def post_lastfm_enrich(payload: LastFmEnrichRequest) -> dict[str, Any]:
  return lastfm_enrich_track(payload.model_dump())


@app.post("/api/search/youtube")
def post_youtube_search(payload: YouTubeSearchRequest) -> dict[str, Any]:
  data = payload.model_dump()
  artist = data.get("artist", "")
  title = data.get("title", "")
  query = data.get("query", "")
  return search_youtube_top_result(artist, title, query)


def jsonp_response(callback: str, payload: dict[str, Any]) -> Response:
  if not re.match(r"^CueJsonp_[a-zA-Z0-9_]+$", callback):
    return Response(
      "throw new Error('Invalid callback');",
      status_code=400,
      media_type="application/javascript; charset=utf-8",
    )
  return Response(
    f"{callback}({json.dumps(payload)});",
    media_type="application/javascript; charset=utf-8",
  )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
  LOGGER.exception("unhandled_exception error=%s message=%s", type(exc).__name__, str(exc)[:240])
  return JSONResponse(status_code=500, content={"error": type(exc).__name__, "message": str(exc)})


app.mount("/", StaticFiles(directory=str(ROOT), html=True), name="static")


def main() -> None:
  port = int(os.environ.get("PORT", "4173"))
  LOGGER.info("backend_starting url=http://127.0.0.1:%s docs=http://127.0.0.1:%s/docs log_file=%s", port, port, LOG_FILE)
  uvicorn.run(app, host="127.0.0.1", port=port, reload=False, log_level="info")


if __name__ == "__main__":
  main()
