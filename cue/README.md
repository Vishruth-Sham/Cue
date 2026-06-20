# Cue

Cue is an MVP prototype for a free-text, context-aware continuous music DJ.

The product idea: users brief the DJ in plain English, add Spotify playlists as reference DNA, add group preferences and vetoes, then let the system continuously manage the queue.

## Public Showcase

The recruiter-facing GitHub Pages source lives in `cue/site/` and is published to the separate public showcase repository:

<https://vishruth-sham.github.io/Cue-showcase/>

The public page demonstrates the product concept in-browser. The full recommender remains local-first because it uses provider credentials, local model weights, and a SQLite cache.

## Open The Prototype

Run the local backend:

```bash
cd cue
uv sync
uv run python backend/server.py
```

Then open `http://127.0.0.1:4173/`.

API docs and a live request tester are available at `http://127.0.0.1:4173/docs`.

No frontend build step is required. The current version is a local HTML/CSS/JS app served by a FastAPI/Uvicorn backend. It supports backend session start/feedback, config status, local Sentence Transformers embeddings, Last.fm enrichment, BGE reranking, embedding-map visualization, bounded setlist-pool recommendations, played-track exclusion, and clean session completion when the set is exhausted.

Backend logs are written to `cue/logs/cue.log` and `cue/logs/cue.error.log`.

Optional local secrets live in `cue/.env`, which is ignored by Git. Use `cue/.env.example` as the template.

Python dependencies are managed with `uv`:

```bash
cd cue
uv sync
uv run python backend/server.py
```

## Folder Structure

```text
cue/
  index.html
  styles.css
  app.js
  assets/
    cue-logo.svg
  backend/
    __init__.py
    server.py
    main.py
    api/
    core/
    dal/
    models/
    services/
    utils/
  data/
    feedback_policy.json
    music_graph.json
  pyproject.toml
  docs/
    README.md
    product-brief.md
    mvp-scope.md
    user-experience.md
    architecture.md
    backend.md
    backlog.md
    ideas.md
    setlist-pool.md
    design-system.md
    spotify-api-notes.md
    ai-coding-checklist.md
    decision-log.md
```

## Product Rules

- Free text is the primary interface.
- Do not force users into genre, theme, or scenario dropdowns.
- The brief input is text only.
- Playlist links are reference DNA, not static queues.
- Spotify playlists are managed separately from the brief text.
- Group mode and vetoes are core product concepts.
- Spotify/YouTube/Apple Music should be treated as provider infrastructure, not the recommendation brain.
- The session brain belongs in this app.

## Next Build Step

Turn the backend prototype into a real setlist-pool recommender with:

- Spotify/YouTube playlist ingestion
- raw session-context ranking
- Last.fm/open metadata enrichment
- 256-dimension semantic filtering
- session state persistence
- rolling queue control without repeats
- feedback and veto event logging

Before coding a new feature, read `docs/ai-coding-checklist.md`.
