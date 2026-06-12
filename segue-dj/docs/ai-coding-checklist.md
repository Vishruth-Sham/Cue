# AI Coding Checklist

Use this before asking an AI agent to code a feature.

## Feature Prompt Template

```text
Build [feature].

Product constraints:
- Free text first.
- Do not add genre/theme/scenario dropdowns.
- Playlist links are reference DNA, not static queues.
- Vetoes must be preserved and enforced.
- Group mode must attribute preferences when possible.
- Spotify is playback/catalog only. The session brain lives in our app.

Relevant docs:
- docs/product-brief.md
- docs/mvp-scope.md
- docs/user-experience.md
- docs/architecture.md
- docs/spotify-api-notes.md

Acceptance criteria:
- [write testable outcomes]
```

## Before Coding

- Identify which doc owns the decision.
- Add or update types before wiring UI.
- Decide whether a preference is hard veto, soft veto, or live nudge.
- Keep raw user text and extracted structure.
- Add event logging for user-visible decisions.

## During Coding

- Do not replace free text with rigid inputs.
- Do not silently discard vetoes.
- Do not assume a Spotify playlist equals the exact queue.
- Do not build around deprecated Spotify recommendations or audio features.
- Keep mocked candidate data separate from real Spotify data.

## After Coding

- Test a trip prompt with playlist DNA.
- Test a hard veto.
- Test a soft veto.
- Test a live nudge.
- Test no playlist link.
- Test multiple group members.
- Update the decision log if behavior changed.
