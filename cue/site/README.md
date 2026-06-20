# Cue Showcase

Public project page for **Cue**, a local-first continuous DJ and music recommendation prototype.

Live site: <https://vishruth-sham.github.io/Cue-showcase/>

## Product Idea

Cue starts from a free-text brief and a bounded pool of Spotify tracks. During playback it combines the current track, the pool, and time-decayed group feedback into a live session state, then retrieves and reranks the next candidates before the song ends.

## System Highlights

- Spotify playlist ingestion and track deduplication
- Last.fm metadata enrichment and reusable local caching
- local sentence embeddings for semantic retrieval
- optional BGE cross-encoder reranking
- feedback checkpoints at 30% and 60% of playback
- played-track exclusion and clean session completion
- FastAPI backend with an inspectable SQLite memory layer

This repository contains only the static public showcase. The full development repository remains private because the working prototype uses local provider credentials, model weights, logs, and session state.
