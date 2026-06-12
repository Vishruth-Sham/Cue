# Segue DJ

Segue DJ is an MVP prototype for a free-text, context-aware continuous music DJ.

The product idea: users brief the DJ in plain English, paste playlist links as reference DNA, add group preferences and vetoes, then let the system continuously manage the queue.

## Open The Prototype

Open `index.html` in a browser.

No build step is required. The current version is a static HTML/CSS/JS prototype with mocked tracks.

## Folder Structure

```text
segue-dj/
  index.html
  styles.css
  app.js
  docs/
    README.md
    product-brief.md
    mvp-scope.md
    user-experience.md
    architecture.md
    spotify-api-notes.md
    ai-coding-checklist.md
    decision-log.md
```

## Product Rules

- Free text is the primary interface.
- Do not force users into genre, theme, or scenario dropdowns.
- Playlist links are reference DNA, not static queues.
- Group mode and vetoes are core product concepts.
- Spotify should be treated as playback, catalog, queue, and profile infrastructure.
- The session brain belongs in this app.

## Next Build Step

Turn the static prototype into a real app with:

- Spotify OAuth
- playlist link ingestion
- LLM-based intent extraction
- session state persistence
- rolling queue control
- feedback and veto event logging

Before coding a new feature, read `docs/ai-coding-checklist.md`.
