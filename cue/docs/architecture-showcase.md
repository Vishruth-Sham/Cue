# Cue Architecture Showcase

Cue is a continuous-DJ system: instead of generating a static playlist once, it keeps a bounded song universe alive during playback and re-decides what should happen next as the room reacts.

This document is the polished architecture companion for demos, applications, and portfolio links. For implementation detail, see [Architecture](./architecture.md) and [Backend MVP](./backend.md).

## What Makes Cue Interesting

Most music recommendation products solve a retrieval problem:

- find songs similar to a prompt
- sort them once
- hand back a list

Cue treats the problem as a live control system:

- the user provides a free-text brief
- playlists become reference DNA rather than fixed output
- the app builds a bounded candidate pool
- playback creates a real-time decision loop
- group feedback updates the session state
- the next track is re-ranked before the current one ends

That shift, from one-shot generation to continuous steering, is the core product and technical idea.

## End-to-End System

```mermaid
flowchart LR
    A["Free-text brief"] --> E["Session state"]
    B["Spotify playlists"] --> C["Playlist importer"]
    C --> D["Bounded setlist pool"]
    D --> F["Track enrichment + embeddings cache"]
    F --> G["Semantic shortlist"]
    E --> G
    G --> H["Optional BGE reranker"]
    H --> I["Now playing + next queue"]
    I --> J["YouTube playback surface"]
    J --> K["30% and 60% checkpoints"]
    L["Structured group feedback"] --> E
    K --> E
    E --> H
```

## Product Architecture In One Sentence

Cue separates *what the room wants right now* from *what songs are allowed to be considered*, then continuously ranks the allowed set against a changing session memory.

## Core Components

### 1. Session Brief Layer

The main prompt is text only. Users describe the moment in natural language:

- who is there
- what kind of trip or room this is
- what should be avoided
- how energy should evolve

Cue preserves that raw language instead of forcing users through genre or scenario pickers.

### 2. Setlist Pool Layer

Spotify playlists are imported as source material, not final output. Cue extracts the tracks, dedupes them, enriches them, and treats them as the bounded universe for the session.

Why this matters:

- recommendations stay grounded
- the system cannot invent random off-pool songs during playback
- debugging becomes tractable because the candidate universe is known

### 3. Memory And Enrichment Layer

Each track can be enriched with public metadata such as:

- Last.fm tags
- listener/playcount signals
- summaries or descriptions
- embedding vectors

This metadata is cached locally so repeated sessions do not repeatedly pay the enrichment cost.

### 4. Session-Vector Recommender

Instead of converting the brief into rigid labels, Cue builds a weighted embedding state from:

- the initial brief
- the pool centroid
- the current track
- recent feedback events
- decayed past feedback

That session vector is compared against cached track embeddings to produce a semantic shortlist.

### 5. Cross-Encoder Reranking

After semantic filtering reduces the pool, Cue can run an offline reranker over the top candidates. This gives the system a stronger final pass without paying that cost across the entire pool.

Current MVP path:

- embeddings narrow the pool
- BGE reranker scores top candidates against the live session context
- the queue is refreshed from those candidates

### 6. Playback-Time Decision Loop

Cue does not wait for a song to finish before thinking again.

It schedules checkpoint passes around:

- `30%` of track duration
- `60%` of track duration

This gives the system time to:

- absorb group feedback
- refresh the queue
- prepare the next decision before the current track ends

## Recommendation Loop

```mermaid
sequenceDiagram
    participant U as User / Group
    participant UI as Cue UI
    participant API as FastAPI backend
    participant MEM as Track memory cache
    participant R as Ranker

    U->>UI: Start session with brief + Spotify playlists
    UI->>API: POST /api/session/start
    API->>MEM: Import tracks, reuse cached metadata and embeddings
    API->>R: Build pool + session vector
    R-->>API: Ranked queue
    API-->>UI: Current track + next candidates

    UI->>UI: Play track
    UI->>API: POST /api/feedback at 30% checkpoint
    API->>R: Rebuild session vector with fresh feedback
    R-->>API: Updated ranked queue
    API-->>UI: Queue refresh

    UI->>API: POST /api/feedback at 60% checkpoint
    API->>R: Final refresh before transition
    R-->>API: Updated queue
    API-->>UI: Prepared next track
```

## Why The Queue Does Not Repeat

Cue now treats the queue as a bounded session structure rather than a rotating carousel.

Rules:

- current track stays at the head of the queue
- played track IDs are persisted in session state
- reranked candidates are filtered against played tracks
- the frontend will not wrap around the queue
- if no unplayed candidates remain, the session ends cleanly

This sounds small, but it is important product discipline: repeated playback instantly breaks the illusion of a smart DJ.

## Data Model At MVP Stage

```mermaid
flowchart TD
    A["Spotify playlist"] --> B["Imported track"]
    B --> C["Canonical identity<br/>artist + title or provider ID"]
    C --> D["Track memory cache"]
    D --> E["Last.fm tags / summary"]
    D --> F["Embedding vector"]
    G["Session"] --> H["Feedback events"]
    G --> I["Played track ledger"]
    H --> J["Session vector"]
    I --> J
    F --> K["Candidate ranking"]
    J --> K
```

## Technical Choices That Matter

### FastAPI + local HTML/CSS/JS

This is intentionally lightweight:

- easy local debugging
- automatic OpenAPI docs
- fast iteration
- clean upgrade path to richer clients later

### Local-first embeddings

Using local embeddings by default keeps the recommender usable even when external model quotas are unavailable. Gemini can still act as a fallback or future online provider.

### Cached enrichment

SQLite-backed memory keeps:

- track metadata
- tags
- embedding vectors
- readable debug summaries

That makes the system much easier to inspect than a hidden in-memory prototype.

### Configurable ranking policy

Feedback weighting is moved into configuration rather than buried in code. That makes experimentation safer and gives the recommendation loop a clear control surface.

## What This Signals To Recruiters

Cue is not just a styled frontend or an LLM wrapper. It demonstrates:

- product thinking about human-in-the-loop recommendation
- stateful systems design
- ranking architecture beyond simple prompt-in, answer-out patterns
- practical ML engineering with embeddings, caching, and reranking
- local debuggability and explicit operational logs
- a clean path from MVP to a production-grade multi-user system

## From MVP To Production

The obvious next upgrades are:

1. Durable Postgres storage for sessions, feedback events, users, and pools.
2. `pgvector` or equivalent vector search once pools become larger.
3. Real provider playback control instead of iframe-led MVP playback.
4. Background import/enrichment jobs.
5. Shared group sessions with per-user identity and taste memory.
6. Learned transition quality from historical event data.

## Short Version

Cue is a continuous recommendation engine disguised as a DJ product:

- free-text brief in
- playlist-bounded song pool
- enriched metadata and embeddings
- live session memory
- checkpoint reranking during playback
- no-repeat queue discipline
- clean session completion

That combination is the architecture story worth showing.
