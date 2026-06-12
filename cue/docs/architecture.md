# Architecture

## System Overview

```text
Free text + playlist links + group notes
  -> intent extraction
  -> session state
  -> candidate retrieval
  -> DJ policy
  -> Spotify queue/playback
  -> feedback/event log
  -> updated session state
```

## Frontend

- Web app first.
- Start with a responsive desktop/mobile layout.
- Primary screens:
  - session brief
  - DJ console
  - queue
  - group notes
  - event history

## Backend

Responsibilities:

- OAuth token handling.
- Spotify API calls.
- LLM prompt orchestration.
- Session state persistence.
- Event logging.
- Candidate ranking.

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
- user's top tracks
- user's saved tracks
- current user's playlists
- Spotify search
- artist top tracks

Later:

- Apple Music playlist imports
- YouTube playlist imports
- SoundCloud references
- Last.fm history
- uploaded CSV/listening export
