# Setlist Pool Recommender

Cue should choose from a bounded session pool, not a hand-authored global graph.

## Core Idea

The user gives free-text context plus playlist/song sources.

Cue imports those sources into a session setlist pool:

```text
Spotify playlist(s)
YouTube playlist(s)
pasted YouTube videos
manual song/artist lists
later: saved/recent/top tracks
  -> normalized setlist pool
  -> enrichment + embeddings
  -> shortlist
  -> LLM chooses next song
  -> playback
  -> feedback updates the pool
```

## MVP Screen Flow

The app should separate two kinds of user input:

- `Session brief`: free-text context about the trip, room, group, arc, constraints, and vibe.
- `Set tracks`: playlists, song links, YouTube links, pasted track lists, artist seeds, or other raw music sources.

The MVP can combine both fields before sending the request to the backend, but the product model should keep them distinct. The brief explains what the DJ is trying to do. The set tracks define the bounded music universe Cue is allowed to choose from.

Feedback should only be accepted after a session starts. Before that, group text can be edited as initial context, but it should not be logged as live feedback because there is no active queue to rerank.

## Why This Is Better Than A Static Graph

- The pool is grounded in music the user actually supplied.
- The LLM does not need to know or invent the whole music universe.
- Provider APIs give real playable IDs and metadata.
- Cue can still use graph ideas, but the graph is derived from playlists and events.
- The recommendation problem becomes smaller and more controllable.

## Pool Track Shape

```ts
type PoolTrack = {
  id: string;
  canonicalTitle: string;
  canonicalArtist: string;
  providerIds: {
    spotify?: string;
    youtube?: string;
    appleMusic?: string;
  };
  sourceIds: string[];
  durationMs?: number;
  artworkUrl?: string;
  playable: boolean;
  embeddable?: boolean;
  inferredTags: string[];
  enrichment?: {
    moodTags: string[];
    energyTags: string[];
    contextTags: string[];
    eraTags: string[];
    sourceUrls: string[];
    confidence: number;
  };
  embedding?: {
    model: string;
    vectorRef: string;
    textHash: string;
  };
  playedAt?: string;
  skippedCount: number;
  savedCount: number;
  vetoedBy: string[];
};
```

## Provider Mapping

Cue needs a canonical song record plus provider-specific playback IDs.

For example, `M83 - Midnight City` should become:

```json
{
  "canonicalTitle": "Midnight City",
  "canonicalArtist": "M83",
  "providerIds": {
    "spotify": "spotify_track_id_if_imported",
    "youtube": "youtube_video_id_if_resolved"
  },
  "playable": true,
  "embeddable": true
}
```

Mapping strategy:

1. If the user gives a YouTube URL, store the video ID directly.
2. If the user gives a Spotify playlist, import tracks and store Spotify IDs.
3. For each canonical track, search/resolve a YouTube candidate for playback only if the session playback provider is YouTube.
4. Prefer official artist/channel videos, topic videos, or licensed music uploads.
5. Check embeddability before adding a YouTube video to the playable queue.
6. Keep multiple candidates when uncertain, but mark confidence and provenance.

The LLM should not invent playable IDs. It can choose from known candidates, but provider ID resolution should be done by API/search code.

## Song Enrichment

When Cue imports playlist tracks, it can optionally enrich them before the session starts.

The goal is not to copy reviews into Cue. The goal is to turn open descriptions/reviews into small, useful filtering features.

Example:

```text
Review/description text
  -> Gemini extraction
  -> tags: ["dreamy", "nostalgic", "synth pop", "night drive"]
  -> confidence + source URL
```

Use enrichment for:

- initial filtering
- vibe match
- phase fit
- explaining recommendations
- cold-start when provider metadata is thin

Guardrails:

- Prefer official/open metadata APIs before scraping web pages.
- Respect source terms, robots.txt, and rate limits.
- Store derived tags and source URLs, not copied review bodies.
- Track provenance for every tag.
- Do not use Spotify-restricted content to train a model or violate provider terms.

## Embedding Filter

Embeddings are a good first filter because they let Cue match messy vibe language against song descriptions without asking Gemini to read the whole pool every round.

Use:

- model: `gemini-embedding-2`
- dimensions: `256`

Gemini Embedding 2 supports flexible output dimensions, and the docs list 128-3072 as supported. Cue should store the model name and dimension with every vector.

### Track Embedding Text

For each pool track, build a compact text blob:

```text
Title: Midnight City
Artist: M83
Source playlists: night drive, indie road trip
Provider metadata: synth pop, indie electronic
Derived tags: cinematic, nostalgic, night drive, uplifting
Description: Big neon synth-pop track that works for cinematic late-night motion.
```

Embed that text once when the track enters the pool.

### Query Embedding Text

For each recommendation round, embed:

```text
Session: road trip with friends, sunny morning, nostalgic indie dance.
Current phase: cruise.
Feedback: more energy, no country, include Hindi hooks sometimes.
Current track: Sweet Disposition by The Temper Trap.
```

### Retrieval

Use vector similarity to get the top 50-100 semantically close tracks.

Then apply hard rules and deterministic scoring:

```text
full pool
  -> vector top 50-100
  -> hard exclusions
  -> scoring + diversity slots
  -> final 10-30 candidates
  -> Gemini chooses next
```

This keeps Gemini cheap and focused.

## Initial Tag Sources

Provider metadata can help, but it is not enough on its own.

### Spotify

Useful fields from playlist/track/album/artist APIs:

- track title
- artist names
- album name
- release date
- duration
- explicit flag
- popularity
- ISRC/external IDs
- artwork
- artist genres when available

Limitations:

- Spotify track objects do not provide rich mood tags.
- Spotify audio features/audio analysis/recommendations have been deprecated or restricted for newer apps.
- Spotify content has policy restrictions, including limits around using Spotify content for ML/AI training.

### YouTube

Useful fields from Data API video/playlist APIs:

- video title
- channel title
- description
- playlist title/description
- tags when available
- category ID
- duration
- thumbnails
- embeddability/player status

Limitations:

- YouTube video tags are not guaranteed to exist or be high quality.
- Topic IDs are deprecated/limited.
- Video titles may represent music videos, lyric videos, covers, remixes, or unofficial uploads.

### Open Web Enrichment

Use carefully for first-pass song features:

- Last.fm official API track info and top tags
- public artist/album/song descriptions
- reviews and writeups
- open metadata sources
- playlist descriptions

Store derived tags and source URLs, not copied text.

### Last.fm

Use the official Last.fm API before scraping:

- `track.getInfo`: metadata, top tags, listener/playcount stats, album info, wiki summary.
- `track.getTopTags`: community tags ordered by count.
- `track.getSimilar`: possible later source for expansion, not the first setlist pool.

Last.fm requires an API key but these read methods do not require user authentication.

## Per-Round Flow

1. Update session state from playback and feedback.
2. Resolve any new source tracks into canonical track records.
3. Attach provider playback IDs when needed.
4. Use embedding similarity to retrieve the top 50-100 semantically relevant tracks.
5. Filter out impossible tracks:
   - already played recently
   - active vetoes
   - not playable
   - too long/short for the moment
   - repeated artist too soon
   - unresolved playback ID for the current provider
6. Shortlist 10-30 candidates using deterministic scoring.
7. Ask the reranker to score the next-track shortlist.
8. Return:
   - chosen track ID
   - backup track IDs
   - short reason
   - confidence
   - any missing-data warning

## How The 10-30 Candidate Filter Works

The shortlist is not random. It is a deterministic pre-filter that keeps Gemini focused.

### Step 1: Hard Exclusions

Remove tracks that should not be considered:

- already played in the last N songs
- blocked by active vetoes
- unavailable on the current playback provider
- non-embeddable YouTube video
- explicit when the session is clean
- too long for the current context
- same artist repeated too recently
- previously skipped hard in this session

### Step 2: Score Remaining Tracks

Score each remaining pool track with cheap rules:

```text
score =
  vibe_match
  + energy_fit
  + phase_fit
  + familiarity_fit
  + source_playlist_weight
  + group_preference_bonus
  + transition_fit
  + enrichment_tag_fit
  + freshness_bonus
  - repetition_penalty
  - soft_veto_penalty
```

Example signals:

- `vibe_match`: semantic similarity between raw session context and track metadata.
- `energy_fit`: close to current target energy.
- `phase_fit`: warmup, cruise, lift, peak, arrival.
- `familiarity_fit`: known songs when the group wants recognizable tracks.
- `source_playlist_weight`: tracks from the most relevant source playlist get a boost.
- `group_preference_bonus`: matches a listener's stated likes.
- `transition_fit`: not too jarring after the current song.
- `enrichment_tag_fit`: derived review/description tags overlap with the session brief.
- `freshness_bonus`: has not been played or overused recently.
- `soft_veto_penalty`: allowed but discouraged.

### Step 3: Keep Diversity

Do not simply take the top 30 scores if they are all the same type.

Build the shortlist with slots:

- 8-12 best overall matches
- 4-6 safe/familiar options
- 4-6 discovery options
- 2-4 language/accent options when requested
- 2-4 energy-shift options
- 1-2 wildcard options only if allowed

For a tiny pool, pass fewer candidates. For a large pool, cap the reranker shortlist so local latency stays usable.

### Step 4: Rerank The Shortlist

BGE receives the raw session context and shortlist, not the whole pool. Its job is pairwise relevance scoring:

- score candidate fit against the current context
- keep already-played tracks excluded
- preserve metadata needed to explain the fit
- return the queue in ranked order

## Reranker Input Contract

The reranker should receive:

- session brief
- current phase
- current/previous tracks
- active feedback and vetoes
- shortlist candidates

The LLM must return JSON only:

```json
{
  "chosenTrackId": "track_123",
  "backupTrackIds": ["track_456", "track_789"],
  "reason": "Keeps the sunny road-trip feel while lifting energy.",
  "confidence": 0.82
}
```

## Provider Import

Spotify:

- Use `GET /playlists/{playlist_id}/tracks`.
- Page through results with `limit` and `offset`.
- Store Spotify IDs for playback/control later.

YouTube:

- Use `playlistItems.list`.
- Store video IDs for embedded playback.
- Later check embeddability before attempting playback.

## Role Of Graphs

Graphs are still useful after import:

- tracks from the same playlist share an edge
- tracks from multiple seed playlists get stronger edges
- skipped-after-current creates a weak negative transition edge
- saved-after-current creates a positive transition edge
- group vetoes create negative preference edges

This graph is session/user-derived, not manually authored as the main catalog.
