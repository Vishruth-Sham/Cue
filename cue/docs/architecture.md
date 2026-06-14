# Architecture

## System Overview

```text
Free text + playlist links + group notes
  -> intent extraction
  -> session state
  -> provider playlist imports
  -> session setlist pool
  -> per-round DJ selection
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

The current prototype uses a small Python backend for the first real DJ-brain loop. Gemini can extract intent when a key is configured, and local heuristics/sample data remain as a fallback so the app still runs without provider credentials.

The real product should not depend on a hand-built global graph as the main recommender. The better first architecture is a session-specific setlist pool built from playlists and user-provided sources.

```text
Free-text brief
  -> LLM extracts structured session intent
  -> provider adapters fetch playlist tracks/videos
  -> Cue builds a session setlist pool
  -> LLM/ranker chooses the next song from that pool
  -> playback adapter loads the next chosen track
  -> skips, vetoes, owner overrides, and saves update the session state
```

### LLM Responsibilities

- Turn free text into structured intent.
- Preserve the user's language instead of forcing genre/theme dropdowns.
- Extract scenario, group notes, vibe, energy arc, constraints, vetoes, language preferences, and reference sources.
- Convert messy prompts like "late night but not sleepy" into usable DJ targets.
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

The LLM should choose only from provided candidates. It should not invent songs during playback unless the setlist pool is too small.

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
- static fallback sample data only when no provider source is available

Later:

- user's top tracks
- user's saved tracks
- current user's playlists
- Apple Music playlist imports
- SoundCloud references
- Last.fm history
- uploaded CSV/listening export
