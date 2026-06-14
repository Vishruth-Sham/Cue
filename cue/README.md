# Cue

Cue is an MVP prototype for a free-text, context-aware continuous music DJ.

The product idea: users brief the DJ in plain English, paste playlist links as reference DNA, add group preferences and vetoes, then let the system continuously manage the queue.

## Open The Prototype

Run the local backend:

```bash
cd cue
python3 backend/server.py
```

Then open `http://127.0.0.1:4173/`.

No frontend build step is required. The current version is a local HTML/CSS/JS app served by a tiny Python backend. It supports backend session start/feedback, config status, Gemini embeddings, Last.fm enrichment, and fallback sample data.

Optional local secrets live in `cue/.env`, which is ignored by Git. Use `cue/.env.example` as the template.

## Folder Structure

```text
cue/
  index.html
  styles.css
  app.js
  assets/
    cue-logo.svg
  backend/
    server.py
  data/
    music_graph.json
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
- Playlist links are reference DNA, not static queues.
- Group mode and vetoes are core product concepts.
- Spotify/YouTube/Apple Music should be treated as provider infrastructure, not the recommendation brain.
- The session brain belongs in this app.

## Next Build Step

Turn the backend prototype into a real setlist-pool recommender with:

- Spotify/YouTube playlist ingestion
- LLM-based intent extraction
- Last.fm/open metadata enrichment
- 256-dimension semantic filtering
- session state persistence
- rolling queue control
- feedback and veto event logging

Before coding a new feature, read `docs/ai-coding-checklist.md`.
