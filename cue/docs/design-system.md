# Design System

## Brand Direction

Cue's current brand anchor is `assets/cue-logo.svg`: a glossy black crossfade/infinity mark with a quiet lowercase wordmark.

The interface should feel like a premium DJ console:

- restrained
- dark graphite
- glassy black surfaces
- crisp information density
- album/player content first
- saturated colors used as state signals, not decoration

The black logo should sit on a light satin label plate or other high-contrast surface. Do not invert or redraw the logo unless a future brand system explicitly allows it.

## Palette

Cue uses a graphite foundation with restrained metallic warmth and saturated functional accents.

- Background: `#0B0B0E`
- Elevated surfaces: `#151519`
- Raised cards: `#1B1B21`
- Primary text: `#F5F5F7`
- Secondary text: `#A2A2AA`
- Quiet text: `#73737C`
- Brand metal accent: satin gold `#D6C6A1`
- Source/connection accent: cyan `#22D3EE`
- Feedback/active accent: magenta `#EC4899`
- Violet `#8B5CF6` remains available but should be used sparingly.

## Rationale

The interface should stay visually quiet enough for album artwork and music context to remain dominant. The logo introduces a more premium black/gloss identity, so violet should no longer dominate the screen. Gold handles primary action and brand warmth; cyan marks connected sources; magenta marks urgent feedback or blocked playback.

## Accessibility Rules

- Ordinary text should meet at least `4.5:1` contrast.
- Large text and meaningful interface elements should meet at least `3:1` contrast.
- Do not use color alone to communicate selected, paused, disabled, or vetoed states.
- Avoid pure black as the primary background.
- Avoid excessive neon effects.
- Do not make the whole UI dynamically match album art; album-derived colors should be limited to ambient player backgrounds or gradients.
