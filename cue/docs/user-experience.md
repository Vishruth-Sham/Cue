# User Experience

## Primary Flow

1. User opens Cue.
2. User sees one main prompt: "What are we soundtracking?"
3. User types plain-language context only:
   - context
   - location
   - group notes
   - vibe
   - constraints
4. User adds Spotify playlists in the separate Sources area.
5. User starts the DJ.
6. App feeds a continuous queue.
7. User and group steer from one feedback panel.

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

- one shared feedback panel
- host controls playback
- structured feedback types can only be submitted once per song
- reranking is triggered at playback checkpoints rather than on every click
- no live free-text feedback input in the current UI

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

The quick controls live beside group text feedback in one panel. They are shortcuts for common natural-language steering:

- More energy
- Less energy
- More familiar
- Weirder
- Save vibe
- Kill direction

Each structured feedback type should only be submitted once per song. After submission, the control becomes disabled until the next track lands so the event log does not get spammed with repeated copies of the same signal.
Each track is only eligible to play once in the current session. When the set is exhausted, the session should close cleanly instead of looping old tracks.
