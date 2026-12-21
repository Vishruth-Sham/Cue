<div align="center">
  <img src="cue/assets/cue-logo.svg" alt="Cue" width="96">
  <h1>Cue</h1>
  <p><strong>Tell Cue what the moment needs. It handles what plays next.</strong></p>
  <p>
    <a href="https://cue-showcase.vercel.app/"><strong>Experience Cue</strong></a>
    ·
    <a href="#run-cue">Run Cue</a>
    ·
    <a href="cue/docs/architecture-showcase.md">See how it works</a>
  </p>
</div>

## The playlist is only the beginning

A playlist knows which songs belong together. It does not know who is in the car, how the room feels, what everyone is tired of, or where the night should go next.

Cue does.

Describe the moment in plain English, add the playlists that define your taste, and press play. Cue builds a set for the session, reads live feedback, and keeps choosing the right next track as the energy changes.

> Road trip to Big Sur with four friends. Breezy indie dance, nostalgic but not cheesy. Start conversational, build energy after the first hour, and make the arrival feel cinematic. No country or sad acoustic songs.

## Built for a living room, not a listening profile

- **Speak naturally.** Brief Cue like a person—no genre grids or mood menus.
- **Bring your music.** Spotify playlists become creative source material, not a fixed queue.
- **Make space for everyone.** Preferences and vetoes shape the session without flattening it into an average.
- **Steer in the moment.** Ask for more lift, more discovery, something familiar, or a complete change of direction.
- **Keep moving forward.** Cue prepares the next choice during playback and never falls back into songs already played.

## One session, continuously remixed

```text
Your brief + your playlists
            ↓
     a bounded setlist
            ↓
  semantic track selection
            ↓
      the next song
            ↓
live feedback reshapes the session
```

Cue separates two questions that music apps usually collapse: **what does this moment need?** and **which songs are allowed to answer it?**

That makes every recommendation grounded in music the group chose, while the order stays responsive to context, timing, and feedback.

## Under the hood

Cue pairs a browser-based DJ console with a FastAPI recommendation engine. Spotify playlist ingestion creates a bounded setlist; Last.fm enrichment and local Sentence Transformers embeddings make it searchable; optional BGE reranking sharpens the final choice. A time-decayed session memory carries the brief, the current track, and recent feedback into every decision.

The result is a recommendation loop, not a one-time playlist generator.

## Run Cue

Requires Python 3.11+ and [`uv`](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/Vishruth-Sham/Cue.git
cd Cue/cue
uv sync
uv run python backend/server.py
```

Open [http://127.0.0.1:4173](http://127.0.0.1:4173). The API explorer is available at [http://127.0.0.1:4173/docs](http://127.0.0.1:4173/docs).

Provider credentials are optional and belong in `cue/.env`. See the [configuration guide](cue/README.md) for the available integrations.

## Explore the system

- [Product vision](cue/docs/product-brief.md)
- [Recommendation architecture](cue/docs/architecture-showcase.md)
- [Experience principles](cue/docs/user-experience.md)
- [Backend and ranking engine](cue/docs/backend.md)

---

**A great DJ does more than recommend songs. It manages context, timing, transitions, constraints, and the room.**

Built by [Vishruth Shambhat](https://vshamb.dev). More about this one [on my site](https://vshamb.dev/projects/cue).
