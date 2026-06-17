# Backlog

Canonical backlog for Cue. Use this for open product, data, engineering, design, and research items that are not yet committed specs.

## Product

- Group mode where each listener can add free-text preferences, dislikes, and vetoes.
- Veto input should stay natural language, not a fixed genre or mood selector.
- Owner controls: the session owner can override the next song or direction, even when group feedback points elsewhere.
- Persist owner overrides as feedback too; the override should be logged as a deliberate choice, not treated as if the group never objected.
- Continuous DJ for trips: user enters trip context, group, timing, destination, energy, and vibe, then Cue keeps steering the queue.
- Support mid-session corrections like "less sleepy", "no more throwbacks", "more songs everyone knows", or "skip this direction".
- Treat every interaction as feedback for the session brain, not just the current song.
- Keep setup free-text first. Do not force genre, theme, or scenario dropdowns.

## Setlist Pool

- Build each session around a bounded setlist pool from Spotify/YouTube playlists instead of a hand-authored global graph.
- Fetch playlist items from Spotify/YouTube first, then let Cue choose from that bounded set.
- Enrich imported songs with open web descriptions/reviews where legally and technically allowed, then convert that text into derived tags for filtering.
- Generate embeddings for each imported song from title, artist, source playlist context, provider metadata, enrichment tags, and derived descriptions.
- Use semantic retrieval as the first candidate filter before deterministic scoring and Gemini choice.
- Use 1-2 LLM calls per round to evaluate the current setlist pool and choose the next song.
- Add `POST /api/sources/import` to fetch and normalize playlist/song sources.
- Add `POST /api/next` to choose the next song from a candidate shortlist.
- Add `POST /api/events` to log skips, saves, vetoes, owner overrides, playback errors, and group feedback.
- Keep graphs derived from imported playlists and events: co-occurrence, source playlist membership, transitions, vetoes, and user/group preference edges.

## Continuous Data Collection

- Design Cue so every session produces a durable event log.
- Collect enough data over time to build a future Cue dataset for recommendation research.
- Log prompts, playlist sources, imported pool tracks, shortlists, selected tracks, backup tracks, reasons, confidence, skips, saves, vetoes, owner overrides, playback errors, and session phase changes.
- Store raw user text, feedback events, and ranking metadata with clear user consent.
- Track whether a recommendation was accepted, skipped quickly, vetoed, saved, replayed, or overridden.
- Preserve the candidate set shown to the reranker for each decision so future analysis can compare chosen versus rejected options.
- Add privacy controls: export my data, delete my data, inspect/edit memory.
- Separate personal memory from aggregate product analytics.
- Avoid using provider-restricted data in ways that violate Spotify/YouTube terms.
- Track provenance for every derived tag: provider metadata, user text, LLM inference, review/description source, or session behavior.

## Song Enrichment

- Build an enrichment pipeline for imported songs before recommendation.
- Prefer official/open metadata APIs before scraping pages.
- Use Last.fm official API for first enrichment pass instead of scraping Last.fm pages.
- Candidate enrichment sources:
  - Last.fm track info and top tags
  - artist/track descriptions
  - public reviews
  - album writeups
  - playlist descriptions
  - MusicBrainz/Wikidata-style open metadata later
- Convert enrichment text into compact derived features:
  - mood tags
  - energy tags
  - era/decade
  - scene/context
  - vocal/instrumental
  - acoustic/electronic
  - mainstream/cult/underground
  - lyrical themes when available
- Store derived tags and source URLs, not copied review bodies.
- Respect robots.txt, source terms, copyright, and rate limits.
- Add confidence scores and provenance to each derived tag.
- Allow tags to be corrected by user/session feedback.
- Add `POST /api/enrich/lastfm` to enrich a single track by artist/title or MBID.

## Embeddings

- Build a local/session vector index for the setlist pool.
- Embed each `PoolTrack` using a compact text representation:
  - title
  - artist
  - playlist/source names
  - provider metadata
  - enrichment tags
  - derived one-sentence description
- Embed the session brief and current feedback state.
- Use vector similarity to retrieve the top 50-100 semantically relevant tracks.
- Then apply deterministic rules to narrow to 10-30 candidates for Gemini.
- Re-embed or update the query vector after major feedback like "less sleepy", "more familiar", or "no more breakup songs".
- Store embedding model name/version with every vector.
- Keep embeddings scoped to user/session consent and provider terms.

## Memory

- Personal memory: create a private info store for people who use Cue so future sessions can remember taste, recurring dislikes, favorite contexts, group dynamics, and prior feedback.
- Use remembered listener info in future sessions, but keep it explainable and controllable so Cue does not feel like a black box.
- Explore a personal-memory retrieval layer that is not assumed to be generic RAG by default.
- Possible directions: structured preference graph, lightweight knowledge graph, embeddings only for fuzzy recall, or hybrid memory.
- Model memory as consented user-owned data, not invisible personalization.

## Providers

- Add YouTube playlist import through YouTube Data API `playlistItems.list`.
- Add Spotify playlist import through Spotify Web API `GET /playlists/{playlist_id}/tracks`.
- Start with Spotify OAuth and playback control when moving toward car/speaker playback.
- Add YouTube embedded playback as the first no-premium playback test, while keeping the Cue interface audio-first.
- Treat YouTube as a playback/resolution layer, not the recommender itself.
- Backlog true audio-only playback exploration separately. The current YouTube embed should stay a visible playback surface because the official embed needs a visible player.
- Poll playback/current track state instead of relying on webhooks.
- Keep connector design flexible so Apple Music, YouTube Music, SoundCloud, Last.fm, or manual CSV imports can be added later.

## Analytics

- Store our own session analytics because Spotify does not provide rich listening analytics APIs.
- Build aggregate dashboards later:
  - skip rate by phase
  - veto rate by source
  - accepted recommendation rate
  - override frequency
  - cold-start quality
  - playlist-source usefulness
  - group disagreement moments

## Design

- Permanent brand system: dark charcoal, violet, cyan, and magenta.
- Let album artwork dominate; use album-derived color only for ambient player backgrounds or gradients.
- Make the live DJ console feel more like a control room than a marketing page.
- Avoid constraining first-time users with dropdown-heavy setup.

## Open Questions

- What is the smallest useful version without Spotify playback control?
- Should group members join through a link, QR code, or shared room code?
- How should Cue explain why a track was chosen without feeling too mechanical?
- How much history should be remembered across sessions versus kept trip-specific?
- What personal facts are useful for music decisions versus creepy or irrelevant?
- Should users be able to inspect and edit what Cue remembers about them?
- How should owner authority balance against group vetoes in social settings?
- What data can Cue legally store from each provider?
- How should the product ask for consent without ruining the flow?
- Which web enrichment sources are reliable enough for MVP?
- What is the minimum useful tag schema for first-pass filtering?
