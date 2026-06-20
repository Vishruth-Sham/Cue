# Demo Video

## Goal

Create a short, silent product walkthrough that lets a recruiter understand Cue without running the local backend.

## Format

- Length: approximately 55 seconds
- Aspect ratio: 16:9
- Resolution: 1280 x 720 final export
- Audio: none
- Source: local Cue product with the real Spotify playlist
- Captions: embedded into the recording

## Storyboard

| Time | Visual | Message |
| --- | --- | --- |
| 0-4s | Branded Cue reveal | A continuous DJ that listens to the room |
| 4-12s | Type the road-trip brief | Start with natural-language context |
| 12-18s | Add the supplied Spotify playlist | Bound the session to the group's chosen music |
| 18-28s | Start the real session and reveal playback | Import, enrich, embed, and rank 34 tracks |
| 28-36s | Submit one feedback signal | Feedback is captured once for the current song |
| 36-42s | Apply a playback checkpoint and click Next YouTube video | The following track inherits the updated session state |
| 42-49s | Highlight the live embedding map | The current track sits inside a reusable candidate space |
| 49-55s | Return to playback and Cue lockup | Keep the music moving |

## Recording

The browser automation lives in `cue/scripts/record_showcase_demo.mjs`. The complete macOS recording pipeline lives in `cue/scripts/render_demo_video.sh`.

It connects to a dedicated Chrome session through the local DevTools port, injects temporary launch-video overlays, types the real brief and Spotify source, starts the local Cue session, performs a feedback interaction, and moves through playback and the embedding map. It does not modify the product UI.

The generated video should be reviewed before it is added to the public showcase.

## Outputs

- `outputs/cue-demo-1280x720.m4v`: high-quality 720p master
- `outputs/cue-demo-web.m4v`: compressed 720p web export
- `outputs/cue-demo-raw.mov`: Retina-resolution screen-capture source
