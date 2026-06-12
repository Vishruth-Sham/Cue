# MVP Scope

## MVP Goal

Create a working web app that can:

1. Accept a free-text session brief.
2. Accept playlist links, pasted artists, song references, group notes, and vetoes in the same input model.
3. Extract structured DJ intent.
4. Generate an initial set plan.
5. Maintain a rolling queue.
6. Let the user steer the session with natural controls.
7. Log feedback for later recommendation improvements.

## Build First

- Spotify login.
- Free-text session prompt.
- Spotify playlist link ingestion.
- Group notes and veto input.
- Session intent extraction using an LLM.
- Candidate selection from Spotify playlist tracks, user top tracks, saved tracks, and search.
- Queue control using Spotify playback APIs.
- Live controls:
  - more energy
  - less energy
  - more familiar
  - weirder
  - save the vibe
  - kill this direction
- Session event log.

## Do Not Build First

- Multi-service playback.
- Full mobile app.
- Complex ML model.
- Public social features.
- Perfect music intelligence.
- Every possible connector.
- A rigid genre/theme selector.

## MVP Success Criteria

- A user can start a road-trip DJ session from plain English.
- The system respects at least obvious hard vetoes.
- The queue changes in response to live steering.
- The product feels meaningfully different from a generated playlist.
- The user never has to pick a scenario or genre from a dropdown.
