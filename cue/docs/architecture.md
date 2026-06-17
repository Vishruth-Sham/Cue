# Architecture

## System Overview

```text
Free text + playlist links + group notes
  -> provider playlist imports
  -> session setlist pool
  -> raw session context + feedback state
  -> semantic shortlist + BGE rerank
  -> provider playback adapter
  -> feedback/event log
  -> updated session state
```

## Frontend

- Web app first.
- Start with a responsive desktop/mobile layout.
- Primary screens:
  - session brief
  - set tracks / source input
  - DJ console
  - queue
  - grouped feedback panel
  - backend status
  - event history

## Backend

Responsibilities:

- Serve the frontend during local development.
- Provide FastAPI docs and typed request models for local debugging.
- Load local `.env` configuration without exposing secrets.
- OAuth token handling.
- Provider API calls.
- LLM prompt orchestration.
- Last.fm enrichment.
- Gemini embedding generation.
- Session state persistence.
- Event logging.
- Candidate ranking.

Current MVP endpoints:

- `GET /api/config/status`
- `POST /api/session/start`
- `POST /api/feedback`
- `POST /api/embed`
- `POST /api/enrich/lastfm`
- `GET /api/graph`

Run locally with:

```bash
cd cue
python3 backend/server.py
```

Debug at `http://127.0.0.1:4173/docs`.

## Playback Providers

### YouTube MVP

The first real playback path can use the official YouTube IFrame Player API.

- User pastes YouTube video links or IDs.
- Cue detects YouTube video links or IDs from the main free-text session brief and group notes.
- Cue extracts video IDs and loads them into an embedded player.
- Cue keeps its own queue, phase, veto, owner override, and feedback state.
- When a video ends, Cue advances to the next item.
- The experience should feel audio-first, but the YouTube player must remain visible because the official embed is not an audio-only API.

This does not yet connect to the user's YouTube Music account, history, liked songs, or subscriptions.

### YouTube Account Connection Later

Requires:

- Google Cloud project.
- OAuth consent screen.
- YouTube Data API scopes.
- Backend token storage and refresh.
- Clear privacy language for what Cue reads and remembers.

Use this for library/history/playlist access later, not for the first embedded playback test.

### Spotify Later

Spotify is still useful for controlling a user's real playback device through Spotify Connect, but it usually requires Premium for playback control.

## Recommendation Brain

The current prototype uses a small Python backend for the first real DJ-brain loop. It turns the brief, playlist pool, and decayed session feedback into a weighted session vector, then uses local embeddings plus optional BGE reranking to rank tracks from the imported setlist pool.

The real product should not depend on a hand-built global graph as the main recommender. The better first architecture is a session-specific setlist pool built from playlists and user-provided sources.

```text
Free-text brief
  -> Cue keeps raw session context
  -> provider adapters fetch playlist tracks/videos
  -> Cue builds a session setlist pool
  -> embeddings shortlist tracks from that pool
  -> BGE reranker chooses the next queue from that shortlist
  -> playback adapter loads the next chosen track
  -> skips, vetoes, owner overrides, and saves update the session state
```

### Context And Ranking Responsibilities

- Preserve the user's raw language instead of forcing genre/theme dropdowns.
- Combine the initial brief, source text, group notes, and checkpoint feedback.
- Use embeddings to reduce the candidate pool.
- Use BGE reranking to compare the raw context against candidate song metadata.
- Explain why a song was chosen in human terms.

### Provider Responsibilities

- Resolve pasted playlists, videos, and tracks.
- Fetch playlist items when the user has connected the relevant account.
- Normalize provider data into Cue tracks.
- Search exact artist/title pairs only when a provider ID is missing.
- Check whether videos are embeddable before playback.
- Return provider IDs that Cue can play later.

### Session Setlist Pool

Cue should build a bounded song universe for the session instead of searching all of YouTube or relying on a static global graph.

Inputs:

- Spotify playlist items.
- YouTube playlist items.
- Pasted YouTube videos.
- User liked/saved/recent tracks later.
- Group member seed playlists later.
- Manually pasted artist/song lists.

The pool should store:

- canonical title
- artist
- album/channel
- provider IDs
- source playlist
- duration
- artwork/thumbnail
- availability/embeddability
- inferred tags from the LLM
- session score history
- skip/veto/save events

### Per-Round Selection

Each round should use 1-2 LLM/ranking calls:

1. **Shortlist call or deterministic filter**: reduce the pool to 10-30 plausible candidates using cheap rules: vetoes, already played, duration, provider availability, phase, and repetition limits.
2. **DJ choice call**: ask the LLM to choose the next track from the shortlist and return structured JSON with the chosen track ID, backup IDs, and reason.

The LLM should choose only from provided candidates. It should not invent songs during playback.

Current MVP rule: if the user supplies pasted set tracks, every visible recommendation should come from those set tracks. If the user supplies only playlist URLs before playlist import exists, Cue should show an import-pending empty queue rather than using fallback graph songs.

### Mid-Session Timing

Cue should not wait until a song ends before deciding what comes next. For every playing track, schedule two recommendation checks:

- First check at roughly `30%` of the current song duration: collect fresh feedback, playback errors, skips, and group vetoes; refresh the candidate shortlist if the session state changed.
- Second check at roughly `60%` of the current song duration: lock the next-track decision, pick backups, and prepare provider playback IDs.

The exact timestamps should use real provider duration when available, falling back to Cue's known `durationMs`. Short tracks should clamp these checks so they do not happen too close together.

This gives the system enough time to respond to live feedback while keeping the next song ready before the current one ends. Later, Cue can add a final emergency check near `85%` only for playback failures or owner overrides.

### Feedback Weighting Policy

Feedback weighting should be data-configured, not hardcoded. The current MVP reads:

```text
cue/data/feedback_policy.json
```

The policy uses exponential decay:

```text
effective_weight = base_weight * 0.5 ** (age_seconds / half_life_seconds)
```

This lets explicit feedback matter immediately while older signals fade. Silence checkpoints are intentionally weak; they nudge Cue to continue the current direction only when there are no stronger skip, veto, or override signals.

### Ranking Signals

Candidates should be scored against:

- current session phase
- vibe and energy target
- current track
- recent skips
- vetoes
- owner overrides
- group preferences
- familiarity versus discovery target
- transition quality
- provider availability

### Enrichment And Embeddings

For imported or manually provided tracks, Cue should build compact derived metadata before asking the LLM to choose.

Current direction:

- Use Last.fm `track.getInfo` and `track.getTopTags` for public tags, wiki summary, listener/playcount stats, and provenance.
- Build track embedding text from canonical title, artist, source playlist context, provider metadata, and derived tags.
- Use Gemini `gemini-embedding-2` at 256 dimensions for semantic filtering.
- Retrieve a semantic top set first, then apply rules and scoring before sending 10-30 candidates to Gemini.

Current MVP storage:

- Local SQLite cache at `cue/data/cue_memory.sqlite3`.
- Cache key is normalized `artist + title`.
- Cached data includes Last.fm profile JSON and Gemini embedding values when available.
- This avoids repeated enrichment/embedding calls across local sessions.

Target storage:

- PostgreSQL for canonical tracks, playlists, sessions, feedback events, and user/group memory.
- `pgvector` for semantic retrieval once the track pool is larger than a few manual lines.
- Background jobs for playlist import, enrichment, re-embedding, and provider sync.

### Role Of Graphs

Graphs still matter, but as a session/local structure:

- playlist co-occurrence
- same artist / related artist
- source playlist membership
- "works after" transitions learned from events
- group/user preference edges
- veto edges

This graph should be built from imported playlists and Cue events, not manually authored as the primary database.

### Feedback Loop

Every action becomes data:

- start session
- detected source
- generated candidate
- selected next track
- skipped track
- vetoed direction
- owner override
- saved vibe
- playback error

This event log is what lets Cue improve during the session and remember useful personal/group patterns later.

## Key Objects

```ts
type DJSession = {
  id: string;
  ownerUserId: string;
  rawBrief: string;
  extractedIntent: DJIntent;
  groupProfiles: GroupMemberProfile[];
  currentPhase: DJPhase;
  activeVetoes: Veto[];
  queue: QueueItem[];
  eventLog: SessionEvent[];
};
```

```ts
type DJIntent = {
  scenario?: string;
  durationMinutes?: number;
  locationContext?: string;
  moodStart?: string[];
  moodTarget?: string[];
  energyArc?: string;
  familiarityTarget?: "low" | "medium" | "high";
  discoveryTarget?: "low" | "medium" | "high";
  referencePlaylists: string[];
  likedArtists: string[];
  dislikedArtists: string[];
  languages: string[];
  explicitPolicy?: "allow" | "avoid" | "clean";
};
```

```ts
type Veto = {
  id: string;
  text: string;
  strength: "hard" | "soft" | "moment";
  source?: string;
  createdAt: string;
};
```

## DJ Policy

The DJ policy decides:

- current phase
- target energy
- familiarity versus discovery
- artist repetition limits
- veto enforcement
- transition smoothness
- when to use playlist DNA
- when to use user history
- when to search wider catalog

## Candidate Sources

MVP:

- tracks from pasted Spotify playlist
- videos from pasted YouTube playlist
- pasted YouTube video links or IDs
- manually pasted song/artist lists

Later:

- user's top tracks
- user's saved tracks
- current user's playlists
- Apple Music playlist imports
- SoundCloud references
- Last.fm history
- uploaded CSV/listening export
