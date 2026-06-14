# Ideas / What's Next

Rough ideation for Cue. Move durable open items into [Backlog](./backlog.md) so they are easy to track.

## Product Ideas

- Group mode where each listener can add free-text preferences, dislikes, and vetoes.
- Veto input should stay natural language, not a fixed genre or mood selector.
- Personal memory: create a private info store for people who use Cue so future sessions can remember taste, recurring dislikes, favorite contexts, group dynamics, and prior feedback.
- Use remembered listener info in future sessions, but keep it explainable and controllable so Cue does not feel like a black box.
- Owner controls: the session owner can override the next song or direction, even when group feedback points elsewhere.
- Persist owner overrides as feedback too; the override should be logged as a deliberate choice, not treated as if the group never objected.
- Playlist DNA input: paste a Spotify, Apple Music, or other playlist link as a sample of songs that represents the starting vibe.
- Build each session around a bounded setlist pool from Spotify/YouTube playlists instead of a hand-authored global graph.
- Use 1-2 LLM calls per round to evaluate the current setlist pool and choose the next song.
- Continuous DJ for trips: user enters trip context, group, timing, destination, energy, and vibe, then Cue keeps steering the queue.
- Support mid-session corrections like "less sleepy", "no more throwbacks", "more songs everyone knows", or "skip this direction".
- Treat every interaction as feedback for the session brain, not just the current song.

## Technical Ideas

- Start with Spotify OAuth and playback control for the first integration.
- Add YouTube embedded playback as the first no-premium playback test, while keeping the Cue interface audio-first.
- Treat YouTube as a playback/resolution layer, not the recommender itself.
- Fetch playlist items from Spotify/YouTube first, then let Cue choose from that bounded set.
- Keep graphs derived from imported playlists and events: co-occurrence, source playlist membership, transitions, vetoes, and user/group preference edges.
- Backlog true audio-only playback exploration separately. The current YouTube embed should stay a visible playback surface because the official embed needs a visible player.
- Store our own session analytics because Spotify does not provide rich listening analytics APIs.
- Poll playback/current track state instead of relying on webhooks.
- Build an event log for prompts, vetoes, skips, saves, steering actions, and generated queue decisions.
- Log owner overrides separately from skips, vetoes, and steering actions.
- Explore a personal-memory retrieval layer that is not assumed to be generic RAG by default. Possible directions: structured preference graph, lightweight knowledge graph, embeddings only for fuzzy recall, or a hybrid.
- Model memory as consented user-owned data, not invisible personalization.
- Keep connector design flexible so Apple Music, YouTube Music, or manual playlist uploads can be added later.

## Design Ideas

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
