# Backend MVP

Cue now has a tiny Python backend for the first real DJ-brain loop.

## Run

```bash
cd cue
python3 backend/server.py
```

Open `http://127.0.0.1:4173/`.

## Optional Gemini

Create or edit `cue/.env`:

```bash
GEMINI_API_KEY="..."
LASTFM_API_KEY="..."
GEMINI_MODEL=gemini-flash-latest
GEMINI_EMBEDDING_MODEL=gemini-embedding-2
CUE_EMBEDDING_DIMENSIONS=256
```

The backend loads `cue/.env` automatically on startup.

You can also set `GEMINI_API_KEY` directly in the shell:

```bash
export GEMINI_API_KEY="..."
python3 backend/server.py
```

If no Gemini key is present, the backend falls back to local heuristics so the prototype still works.

The default model is `gemini-flash-latest`. Override it with `GEMINI_MODEL` if needed.

## Embeddings

Cue should use Gemini embeddings for the first semantic filter.

Defaults:

```bash
GEMINI_EMBEDDING_MODEL=gemini-embedding-2
CUE_EMBEDDING_DIMENSIONS=256
```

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

## Endpoints

### `GET /api/config/status`

Returns whether local provider keys and model configuration are available without exposing secret values.

Response:

- `geminiApiKey`
- `lastfmApiKey`
- `geminiModel`
- `embeddingModel`
- `embeddingDimensions`
- `envFileLoaded`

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
- `intent`
- `queue`
- `graph`
- `llm`
- `eventLog`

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

## Session Setlist Pool

The static graph in `data/music_graph.json` is only a fallback toy dataset. It should not be the core recommender.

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
  -> Gemini or local heuristic intent extraction
  -> sample/fallback queue today
  -> target: fetch provider playlist items
  -> target: build session setlist pool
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
