# User Experience

## Primary Flow

1. User connects Spotify.
2. User sees one main prompt: "What are we soundtracking?"
3. User types or pastes anything:
   - context
   - playlist link
   - artists
   - songs
   - location
   - group notes
   - vetoes
4. App summarizes what it understood.
5. User starts the DJ.
6. App feeds a continuous queue.
7. User and group steer through text or quick controls.

## Free-Text Rule

The product must never require users to choose a genre, theme, or scenario. The system may infer those internally, but the visible input should remain natural language.

## Playlist DNA

A playlist link is a reference sample, not the final playlist.

User phrasing examples:

- "Use this playlist as the base, but make it sunnier."
- "This playlist, but dinner party."
- "This playlist, but less sad and more road trip."
- "Use these songs as DNA, but don't repeat them too much."

## Group Mode

Group members can contribute:

- taste notes
- hard vetoes
- soft vetoes
- one-off steering requests
- "give me one song" requests

MVP version:

- one shared group notes box
- host controls playback

Later version:

- join link
- per-person taste cards
- host approval for disruptive changes

## Veto Types

- Hard veto: never play this.
- Soft veto: reduce this unless the context strongly calls for it.
- Moment veto: stop this direction now.
- Person veto: attribute a constraint to a group member.

Examples:

- "Maya hates country."
- "No sad acoustic songs."
- "Not too much EDM."
- "Kill this vibe."
- "No more male vocals for a bit."

## Live Controls

The quick controls are shortcuts for common natural-language steering:

- More energy
- Less energy
- More familiar
- Weirder
- Save vibe
- Kill direction

The user should also be able to type live updates in later builds.
