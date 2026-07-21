# Hosting Plan

## Goal

Make Cue easy to discover on the public internet while keeping local secrets, model weights, and FastAPI state secure.

The first phase is now implemented as a Vercel-hosted showcase.

## Recommendation

Use a **static public project site** first, not a full live deployment.

That site should be:

- free to host
- easy to keep updated
- linked from GitHub and later from a personal portfolio
- clear enough to understand the product in under 60 seconds

## Recommended Stack

### Primary choice: Vercel

Why:

- it deploys static HTML, CSS, and JavaScript directly from the GitHub repository
- every push to `main` can update the production site automatically
- the showcase repository can remain private
- the Hobby plan costs `$0` for personal projects

Why it fits Cue right now:

- the current real app still depends on backend runtime, API keys, and local state
- the product page does not need to expose secrets or run local models
- static hosting is more reliable than trying to keep a free backend alive

### Strong alternative: Cloudflare Pages

Why:

- also free for static hosting
- supports Git-based deploys
- later gives us an easier path to server-side logic with Pages Functions if we want a lightweight public backend

Why it is second for now:

- Vercel is already connected to the repository and serving the production site

## What The Public Site Should Contain

This should be a **project landing page**, not the full app.

Minimal content:

1. Project name and one-line hook:
   - "Cue is a continuous DJ that re-ranks the next song as the room reacts."
2. One hero screenshot of the app.
3. Very short explanation of the product idea.
4. Architecture highlights:
   - bounded setlist pool
   - session vector
   - checkpoint reranking at 30% and 60%
   - no-repeat queue logic
5. Links:
   - GitHub repo
   - architecture showcase doc
   - optional short demo video or GIF
6. Small note:
   - "Full backend demo currently runs locally."

That gives the project public discoverability without pretending it is production hosted.

## What We Should Not Do First

Do **not** start by deploying the full current stack publicly.

Reasons:

- backend uses local `.env` secrets
- local embeddings and reranker models are heavier than a simple static demo
- SQLite plus local cache is fine for local iteration, but not the cleanest public-first deployment story
- free backend platforms can sleep, cold start, or fail during a first product visit

For a portfolio project, reliability matters more than completeness.

## Minimal Rollout Plan

### Phase 1: Static public presence

Host the product page on Vercel.

Contents:

- polished product summary
- screenshots
- architecture showcase
- repo link
- "run locally" instructions

This is the recommended first release.

### Phase 2: Optional demo media

Add one of:

- a 45-90 second walkthrough video
- a silent GIF of the main flow
- 3-4 annotated screenshots

This is the highest-leverage improvement for quickly understanding the experience.

### Phase 3: Optional lightweight live demo

Only after the static page exists, evaluate a public interactive demo.

Most likely paths:

1. **Cloudflare Pages + Functions**
   - best if we simplify the backend into lightweight HTTP handlers
2. **Vercel Functions**
   - natural extension of the current hosting setup if a lightweight public backend is added
3. **Render free web service**
   - possible for a small Python app, but free services are not the most confidence-inspiring demo path

For Cue's current architecture, this should be considered later, not first.

## Why Vercel Is The Best First Move

The current objective is not "ship a production SaaS."

The current objective is:

- make the project public
- make it easy to understand
- make it easy to click
- make the technical depth obvious
- avoid flaky demo infrastructure

Vercel is the cleanest path for that while allowing the source repository to stay private.

## Saved Decision

If we revisit this later, default to:

**Step 1:** publish the static project page on Vercel — implemented in `cue/site/`
**Step 2:** add short demo media
**Step 3:** only then consider public interactive hosting

## Current Deployment

- Public URL: <https://cue-showcase.vercel.app/>
- Source repository: <https://github.com/Vishruth-Sham/Cue-showcase> (private)
- Source directory: `cue/site/`
- Deployment source: the `main` branch root of the showcase repository through Vercel
- Privacy boundary: the full Cue development repository remains private

## References

- Cloudflare Pages overview: <https://developers.cloudflare.com/pages/>
- Vercel deployments: <https://vercel.com/docs/deployments>
- Vercel Hobby plan: <https://vercel.com/docs/plans/hobby>
- Render pricing: <https://render.com/pricing>
