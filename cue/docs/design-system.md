# Design System

## Brand Direction

Cue's current brand anchor is `assets/cue-logo.svg`: a dark tile carrying a white crossfade/infinity mark with a quiet lowercase wordmark.

The interface should feel like a premium DJ console:

- restrained
- dark charcoal
- violet-lit surfaces
- crisp information density
- album/player content first
- saturated colors used as state signals, not decoration

The logo already contains its own dark tile background. UI surfaces around it should stay quiet and let the mark read as a compact branded plate.

## Palette

Cue uses a near-black foundation with violet, cyan, and magenta functional accents.

- Background: `#0D0D12`
- Elevated surfaces: `#181820`
- Raised cards: `#1D1D28`
- Primary text: `#F5F5F7`
- Secondary text: `#A7A7B2`
- Quiet text: `#767684`
- Primary accent: violet `#8B5CF6`
- Source/connection accent: cyan `#22D3EE`
- Feedback/active accent: magenta `#EC4899`

## Rationale

The interface should stay visually quiet enough for album artwork and music context to remain dominant. Violet is the permanent brand accent, cyan marks connected sources and data states, and magenta marks playback/feedback urgency. Album-derived color can tint player ambience, but should not replace the base system.

## Accessibility Rules

- Ordinary text should meet at least `4.5:1` contrast.
- Large text and meaningful interface elements should meet at least `3:1` contrast.
- Do not use color alone to communicate selected, paused, disabled, or vetoed states.
- Avoid pure black as the primary background.
- Avoid excessive neon effects.
- Do not make the whole UI dynamically match album art; album-derived colors should be limited to ambient player backgrounds or gradients.
