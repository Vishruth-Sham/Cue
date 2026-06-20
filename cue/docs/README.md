# Cue MVP Docs

This folder is the searchable product memory for the continuous DJ MVP.

## Start Here

- [Product Brief](./product-brief.md): what the product is and why it exists.
- [MVP Scope](./mvp-scope.md): what to build first and what to avoid.
- [User Experience](./user-experience.md): free-text flow, group mode, vetoes, and live controls.
- [Architecture](./architecture.md): frontend, backend, provider adapters, recommendation loop, and data model.
- [Architecture Showcase](./architecture-showcase.md): polished, recruiter-friendly system story with diagrams.
- [Hosting Plan](./hosting-plan.md): minimal free hosting strategy for public discoverability.
- [Demo Video](./demo-video.md): 45-second recruiter walkthrough storyboard and recording notes.
- [Backend MVP](./backend.md): local API, Gemini hook, Last.fm enrichment, embeddings, feedback policy, and setlist pool.
- [Setlist Pool](./setlist-pool.md): playlist-derived candidate pool and per-round LLM selection.
- [Design System](./design-system.md): palette, contrast, and visual rules.
- [Backlog](./backlog.md): canonical open product, data, engineering, and research items.
- [Ideas / What's Next](./ideas.md): rough backlog before items become specs or tickets.
- [Spotify API Notes](./spotify-api-notes.md): what Spotify can and cannot support.
- [AI Coding Checklist](./ai-coding-checklist.md): guardrails for building with AI without losing details.
- [Decision Log](./decision-log.md): product decisions made so far.

## Prototype

Run the local backend from the project root:

```bash
cd cue
uv sync
uv run python backend/server.py
```

Then open `http://127.0.0.1:4173/`.

Open `http://127.0.0.1:4173/docs` for FastAPI's live API docs and request tester.

The backend loads `cue/.env` automatically when present. The current development path uses the FastAPI backend for session start, checkpoint feedback, config status, local or Gemini embeddings, Last.fm enrichment, reranking, and the session embedding map.

## Search Tags

Use these terms when searching the docs:

- `free-text`
- `playlist-dna`
- `group-mode`
- `veto`
- `continuous-queue`
- `ideas`
- `backlog`
- `whats-next`
- `data-collection`
- `setlist-pool`
- `spotify-api`
- `session-brain`
- `dj-policy`
- `backend`
- `env`
- `gemini`
- `embeddings`
- `lastfm`
- `config-status`
- `set-tracks`
- `fastapi`
- `uvicorn`
- `docs`
