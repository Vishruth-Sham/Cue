# Backend MVP

Cue now has a tiny Python backend for the first real DJ-brain loop.

## Run

```bash
cd cue
uv run python backend/server.py
```

Open:

- App: `http://127.0.0.1:4173/`
- API docs: `http://127.0.0.1:4173/docs`

The backend is a FastAPI app served by Uvicorn. Each request is logged with method, path, status, and elapsed time.

Runtime logs are written to:

```text
cue/logs/cue.log
cue/logs/cue.error.log
```

Log files are ignored by Git. Use `CUE_LOG_LEVEL=DEBUG` to make the app logger more verbose.

Install local dependencies with `uv`:

```bash
cd cue
uv sync
```

Run with:

```bash
uv run python backend/server.py
```

VS Code can start the same server through `.vscode/launch.json` using the `Cue: FastAPI backend` launch configuration after `uv sync` creates `cue/.venv`.

## Optional Gemini

Create or edit `cue/.env`:

```bash
GEMINI_API_KEY="..."
LASTFM_API_KEY="..."
SPOTIFY_CLIENT_ID="..."
SPOTIFY_CLIENT_SECRET="..."
YOUTUBE_API_KEY="..."
CUE_YOUTUBE_SEARCH_ENABLED=true
GEMINI_EMBEDDING_MODEL=gemini-embedding-2
CUE_EMBEDDING_PROVIDER=local
CUE_EMBEDDING_FALLBACK_PROVIDER=gemini
CUE_LOCAL_EMBEDDINGS_ENABLED=true
CUE_LOCAL_EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
CUE_EMBEDDING_DIMENSIONS=384
CUE_SEMANTIC_RERANK_ENABLED=true
CUE_SEMANTIC_RERANK_WEIGHT=0.82
CUE_SEMANTIC_EXCLUDE_PLAYED=true
```

The backend loads `cue/.env` automatically on startup.

You can also set `GEMINI_API_KEY` directly in the shell:

```bash
export GEMINI_API_KEY="..."
python3 backend/server.py
```

The current recommender path does not call Gemini for text understanding. Session memory is built as a weighted embedding state over the brief, playlist pool, and decayed feedback events, then used for semantic filtering and optional BGE reranking.

## Embeddings

Cue uses local Sentence Transformers embeddings by default for the first semantic filter. This keeps track enrichment and recommender prep independent from Gemini quota limits.

Defaults:

```bash
CUE_EMBEDDING_PROVIDER=local
CUE_EMBEDDING_FALLBACK_PROVIDER=gemini
CUE_LOCAL_EMBEDDINGS_ENABLED=true
CUE_LOCAL_EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
CUE_EMBEDDING_DIMENSIONS=384
```

Installed package:

```bash
uv add sentence-transformers
```

The first local embedding request may download the configured Hugging Face model. After that, the model is cached locally by the Hugging Face/Sentence Transformers stack.

Set `CUE_EMBEDDING_PROVIDER=gemini` to use Gemini embeddings instead. Set `CUE_EMBEDDING_FALLBACK_PROVIDER=none` if you want failures to stay failures instead of falling back to another provider.

If your `.env` still says `CUE_EMBEDDING_DIMENSIONS=256`, local `all-MiniLM-L6-v2` will still return 384 dimensions. `/api/config/status` reports both the actual active dimensions and the configured value so this mismatch is visible.

The backend has a development endpoint:

```text
POST /api/embed
```

Request:

```json
{
  "text": "title: Midnight City | text: cinematic nostalgic synth pop night drive"
}
```

Response:

- `model`
- `dimensions`
- `values`
- `error` when embedding fails

## Local Track Memory

Cue stores reusable track metadata in a local SQLite cache:

```text
cue/data/cue_memory.sqlite3
```

This file is ignored by Git.

When a session starts with pasted `artist - title` set tracks, Cue now:

1. Normalizes the track identity.
2. Checks the local cache by `artist + title`.
3. Fetches Last.fm tags/summary when no cached profile exists.
4. Generates a local Sentence Transformers embedding when no cached vector exists.
5. Reuses cached profile/vector data on future sessions.

Spotify playlist URLs are imported with the Spotify Web API when `SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET` are configured. Non-Spotify playlist URLs are still tracked as pending imports only.

For easier debugging, inspect the readable SQLite view instead of the raw table:

```sql
SELECT artist, title, tag_names, embedding_count, embedding_preview
FROM track_memory_summary;
```

The raw vector still lives in `embedding_json`; `embedding_count` and `embedding_preview` are convenience columns so SQLite viewers make it obvious that embeddings exist.

This is the MVP bridge before Postgres plus pgvector. Postgres should become the long-term store once the product needs multi-user persistence, playlist sync jobs, durable feedback events, vector search, and analytics.

## Feedback Policy

Cue reads feedback weighting from:

```text
cue/data/feedback_policy.json
```

The policy controls event weights, exponential half-lives, and small energy/familiarity/discovery/direction adjustments.

Current behavior:

- Explicit feedback is strongest.
- `kill-direction`, skips, and owner overrides push harder than silence.
- 30% and 60% playback checks count as weak positive signals if nobody complains.
- All signals decay over time, so old nudges fade unless reinforced.

## Semantic DJ Reranking

Cue can rerank the active setlist pool with offline embeddings during the session.

Config:

```bash
CUE_SEMANTIC_RERANK_ENABLED=true
CUE_SEMANTIC_RERANK_WEIGHT=0.82
CUE_SEMANTIC_EXCLUDE_PLAYED=true
CUE_BGE_RERANK_ENABLED=false
CUE_BGE_RERANK_MODEL=BAAI/bge-reranker-v2-m3
CUE_BGE_RERANK_TOP_K=30
CUE_BGE_RERANK_WEIGHT=1.0
CUE_BGE_RERANK_MAX_LENGTH=512
```

Flow:

```text
Spotify playlist pool
  -> track enrichment + cached embeddings
  -> dedupe by Spotify track ID (fallback: artist + title)
  -> pool centroid embedding
session brief + feedback events
  -> weighted session vector with decay
  -> cosine similarity against cached track embeddings
  -> blend semantic score with base source score
  -> exclude played/current track IDs when configured
  -> optional BGE cross-encoder rerank over top 30
  -> return next queue candidates
```

The frontend sends `playedTrackIds`, `currentTrackId`, and queued feedback events on automatic 30%/60% playback checkpoint calls. The backend skips played tracks before ranking when `CUE_SEMANTIC_EXCLUDE_PLAYED=true`, and checkpoint or direction events can also borrow the current track embedding directly for continuity.

The frontend now treats the ranked list as a bounded session queue: the current track stays at the head, played tracks are appended to a local ledger, re-ranked results are deduped against that ledger, and the UI ends the session when no unplayed candidates remain. Feedback responses can return `sessionComplete=true` to make that stop explicit.

The API response includes a `semantic` object with provider, model, dimensions, candidates, skipped incompatible vectors, excluded played count, and weight.

When `CUE_BGE_RERANK_ENABLED=true`, Cue loads `BAAI/bge-reranker-v2-m3` through Transformers and scores `(context, track text)` pairs after the semantic top-30 cut. The response includes a `reranker` object with model, candidates, scored count, duration, and weight. Tracks scored by BGE include `rerankScore` and `rerankLogit`.

## Endpoints

### `GET /api/config/status`

Returns whether local provider keys and model configuration are available without exposing secret values.

Response:

- `geminiApiKey`
- `lastfmApiKey`
- `spotifyClientId`
- `spotifyClientSecret`
- `youtubeApiKey`
- `youtubeSearchEnabled`
- `semanticRerankEnabled`
- `semanticRerankWeight`
- `semanticExcludePlayed`
- `bgeRerankEnabled`
- `bgeRerankModel`
- `bgeRerankTopK`
- `bgeRerankWeight`
- `geminiModel`
- `embeddingProvider`
- `embeddingFallbackProvider`
- `localEmbeddingsEnabled`
- `localIntentEnabled`
- `localEmbeddingModel`
- `geminiEmbeddingModel`
- `embeddingModel`
- `embeddingDimensions`
- `configuredEmbeddingDimensions`
- `memory`
- `feedbackPolicy`
- `providers`
- `logs`
- `envFileLoaded`

The `providers` section is an in-process health snapshot for external calls. It records successes, failures, last status, and last message for operations like:

- `gemini:embed`
- `lastfm:track.getInfo`
- `lastfm:track.getTopTags`

Important provider failures are also written to `cue/logs/cue.log` as `provider_failed ...` lines. Google rate limits should show up with status `429` and the quota message.

### `GET /api/logs/status`

Returns log file paths, existence, sizes, and active logger level.

### `GET /api/memory/status`

Returns the local track-memory cache status.

Response:

- `database`
- `tracks`
- `enrichedTracks`
- `embeddedTracks`
- `embeddingModel`
- `embeddingDimensions`

### `GET /api/memory/tracks`

Returns recent cached tracks from the `track_memory_summary` SQLite view.

Response per track:

- `artist`
- `title`
- `tag_names`
- `has_profile`
- `has_embedding`
- `embedding_count`
- `embedding_preview`
- `embedding_model`
- `embedding_dimensions`

### `GET /api/policy/feedback`

Returns the active feedback weighting policy loaded from `cue/data/feedback_policy.json`.

Edit that JSON file to tune event weights, half-lives, and score adjustments without changing backend code.

### `POST /api/session/start`

Request:

```json
{
  "brief": "Road trip, sunny, nostalgic indie dance...",
  "groupFeedback": "Maya hates country. Arjun wants Hindi hooks."
}
```

Response:

- `sessionId`
- `context`
- `queue`
- `graph`
- `eventLog`
- `feedbackPolicy`

### `POST /api/feedback`

Accepts a feedback event and returns a re-ranked queue.

### `GET /api/graph`

Returns the static music graph.

### `POST /api/embed`

Returns a 256-dimension Gemini embedding for development/testing.

### `POST /api/enrich/lastfm`

Uses the official Last.fm API to enrich a track with tags, wiki summary, listeners/playcount, and embedding text.

Requires:

```bash
LASTFM_API_KEY="..."
```

Request:

```json
{
  "artist": "M83",
  "track": "Midnight City"
}
```

Response includes:

- normalized artist/track
- Last.fm URL
- duration
- listeners/playcount
- album info
- top tags
- wiki summary
- `embeddingText`
- provenance

## Spotify To YouTube Pipeline

Current MVP pipeline:

```text
Spotify playlist URL
  -> Spotify Web API playlist tracks
  -> normalized artist/title/album/duration/ISRC
  -> Last.fm tags and summaries
  -> local Sentence Transformers embeddings
  -> SQLite track memory
  -> lazy YouTube search for playback IDs
  -> bounded session queue
```

YouTube search is lazy and cached. Cue searches YouTube when a track is first hydrated, stores the top match in SQLite, and reuses it next time. This requires `YOUTUBE_API_KEY`; missing keys are logged as provider failures.

Development endpoint:

```text
POST /api/search/youtube
```

Request:

```json
{
  "artist": "Daft Punk",
  "title": "Digital Love"
}
```

## Session Setlist Pool

The static graph in `data/music_graph.json` is only a fallback toy dataset. It should not be used when the user has supplied a session setlist pool.

Current MVP behavior:

- Pasted `artist - title` lines become bounded session tracks.
- Spotify playlist URLs become bounded session tracks when Spotify credentials are configured.
- Non-Spotify playlist URLs are detected but not imported yet.
- If only unsupported playlist URLs are supplied, Cue marks playlist import as pending and returns an empty queue until import exists.
- The fallback graph is not used for recommendations.

The intended backend should build a session-specific setlist pool from imported provider sources:

- Spotify playlist items.
- YouTube playlist items.
- pasted YouTube videos.
- manually pasted track/artist lists.
- later: user saved/recent/top tracks and group member seed playlists.

The pool becomes the bounded universe that Cue chooses from during the session.

## Current Recommendation Loop

```text
free text
  -> provider playlist items become the bounded queue
  -> local embeddings reduce the candidate pool
  -> optional BGE reranks the shortlist
  -> return queue from the session setlist pool
  -> target: enrich tracks with Last.fm/open metadata
  -> target: create 256-dim embeddings
  -> target: shortlist candidates
  -> target: Gemini chooses next song from shortlist
  -> frontend YouTube playback if provider IDs are available
  -> feedback events update the next ranking request
```

## Why This Shape

- Gemini Flash can do the cheap messy-language extraction.
- Cue owns the session state, setlist pool, and ranking policy.
- Provider APIs supply real playlist/catalog data.
- The LLM chooses from bounded candidates instead of searching the whole internet.
- The graph becomes a derived session graph, not a manually maintained global database.

## Planned Endpoints

### `POST /api/sources/import`

Fetch playlist/video data from source URLs and normalize it into a session setlist pool.

### `POST /api/next`

Choose the next song from the current session pool using:

- current song
- recent history
- feedback log
- active vetoes
- phase/energy target
- candidate shortlist

### `POST /api/events`

Log skips, saves, owner overrides, vetoes, playback errors, and group feedback.
