# Spotify API Notes

## Useful Endpoints

- `GET /me/player/recently-played`
  - recently played tracks
  - scope: `user-read-recently-played`
  - max 50 items per request

- `GET /me/top/{type}`
  - user's top artists or tracks
  - scope: `user-top-read`
  - time ranges: short, medium, long

- `GET /me/player`
  - playback state and device information
  - scope: `user-read-playback-state`

- `GET /me/player/currently-playing`
  - currently playing item
  - scope: `user-read-currently-playing`

- `POST /me/player/queue`
  - add item to playback queue
  - scope: `user-modify-playback-state`

- `PUT /me/player/play`
  - start or resume playback
  - scope: `user-modify-playback-state`

- Playlist APIs
  - read, create, update, add, remove playlist items
  - scopes depend on private/public behavior

- Search APIs
  - find tracks, albums, artists, playlists, shows, episodes, audiobooks

## Important Limits

- Spotify does not provide full lifetime listening analytics.
- Recently played is limited and should be polled into your own event log.
- No reliable public webhook model for live listening events.
- Recommendations endpoint is deprecated.
- Audio features and audio analysis endpoints are deprecated.
- Spotify content may not be used to train ML or AI models.
- Development mode supports only a small allowlisted group.
- Wider quota requires Spotify approval and may require an organization.

## Product Implication

Use Spotify as:

- identity
- catalog
- playback
- queue control
- playlist import

Do not depend on Spotify as:

- a full analytics provider
- a long-term history provider
- a model-training dataset
- the core intelligence layer
