# Decision Log

## 2026-06-12

### Product Framing

Decision: The product is a continuous DJ, not a static playlist generator.

Reason: The differentiator is managing time, group context, transitions, and changing mood.

### Input Model

Decision: Use free text as the primary interface.

Reason: The user explicitly does not want constrained genre/theme/scenario selection.

### Playlist DNA

Decision: A playlist link should be treated as a reference sample, not the output queue.

Reason: Users often mean "like this, but adapted to my current context."

### Group Mode

Decision: Group mode and vetoes are core MVP concepts.

Reason: Social music moments fail when one person's strong dislikes are ignored.

### Spotify Role

Decision: Spotify should be used for playback, queue control, profile, library, and catalog.

Reason: Spotify does not provide enough analytics or stable recommendation primitives to be the whole product brain.

### MVP Website

Decision: Start with a static experience in plain HTML, CSS, and JavaScript.

Reason: It is easier to validate the UX and product logic before committing to a full stack.
