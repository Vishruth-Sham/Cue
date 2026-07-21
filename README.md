<div align="center">
  <img src="cue/assets/cue-logo.svg" alt="Cue" width="96">
  <h1>Cue</h1>
  <p><strong>A context-aware, continuous DJ for the moments a static playlist cannot anticipate.</strong></p>
  <p>
    <a href="https://vishruth-sham.github.io/Cue-showcase/"><strong>View the live showcase</strong></a>
    ·
    <a href="cue/README.md">Explore the prototype</a>
    ·
    <a href="cue/docs/README.md">Read the docs</a>
  </p>
</div>

## What is Cue?

Cue turns a natural-language brief and a set of playlist references into a live music session that adapts as the moment changes. Instead of asking people to configure genres, moods, and scenarios, Cue lets them describe what is happening in their own words.

> Road trip to Big Sur with four friends. Breezy indie dance, nostalgic but not cheesy. Start conversational, build energy after the first hour, and make the arrival feel cinematic. No country or sad acoustic songs.

Playlist links define the session's musical DNA. Group preferences, vetoes, skips, and live feedback steer what plays next.

## How it works

```text
Free-text brief + playlist sources
                ↓
       bounded setlist pool
                ↓
  enrichment + semantic retrieval
                ↓
      optional BGE reranking
                ↓
       next-track selection
                ↓
 playback feedback updates the session
```

The current prototype combines a browser-based DJ console with a FastAPI backend. It imports Spotify playlists, enriches track metadata through Last.fm, builds local Sentence Transformers embeddings, optionally reranks candidates with BGE, excludes played tracks, and maintains a time-decayed session state from live feedback.

## Highlights

- Free-text session briefs instead of rigid genre or mood forms
- Spotify playlists used as reference DNA, not static queues
- Local semantic retrieval with reusable SQLite track memory
- Optional BGE cross-encoder reranking over the best candidates
- Feedback checkpoints during playback so the next track is ready in time
- Group-aware controls for energy, familiarity, discovery, and direction
- Inspectable embedding map, event flow, and FastAPI request surface
- Played-track exclusion and clean session completion

## Run locally

Requirements: Python 3.11+ and [`uv`](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/Vishruth-Sham/Cue.git
cd Cue/cue
uv sync
uv run python backend/server.py
```

Open [http://127.0.0.1:4173](http://127.0.0.1:4173) for the app or [http://127.0.0.1:4173/docs](http://127.0.0.1:4173/docs) for the API explorer.

Provider credentials are optional and belong in `cue/.env`. See [`cue/README.md`](cue/README.md) for configuration details and the full prototype guide. The first local embedding request may download the configured Sentence Transformers model.

## Repository guide

```text
cue/
├── index.html, styles.css, app.js   # Local product interface
├── backend/                         # FastAPI application and DJ logic
├── data/                            # Feedback policy and sample music graph
├── artifacts/                       # Embedding-map reducer and clusterer
├── site/                            # Static public showcase
├── scripts/                         # Demo capture tooling
└── docs/                            # Product, UX, architecture, and build notes
```

Start with the [product brief](cue/docs/product-brief.md), then explore the [architecture](cue/docs/architecture.md), [backend design](cue/docs/backend.md), and [decision log](cue/docs/decision-log.md).

---

Cue is an early-stage product prototype exploring a simple thesis: a great DJ does more than recommend songs—it manages context, timing, transitions, constraints, and the room.
