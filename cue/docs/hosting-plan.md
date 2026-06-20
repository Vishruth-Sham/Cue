# Hosting Plan

## Goal

Make Cue discoverable on the public internet for free, in a way that is stable enough for recruiters and safe enough for a project that still relies on local secrets, local models, and a FastAPI backend.

The first phase is now implemented as a GitHub Pages showcase.

## Recommendation

Use a **static public project site** first, not a full live deployment.

That site should be:

- free to host
- easy to keep updated
- linked from GitHub and later from a personal portfolio
- good enough for a recruiter to understand the product in under 60 seconds

## Recommended Stack

### Primary choice: GitHub Pages

Why:

- the repo already lives on GitHub
- GitHub Pages can host static HTML, CSS, and JavaScript straight from a repository
- project sites can live at `https://<owner>.github.io/<repo>`
- it costs `$0`

Why it fits Cue right now:

- the current real app still depends on backend runtime, API keys, and local state
- a recruiter-facing site does not need to expose secrets or run local models
- static hosting is more reliable than trying to keep a free backend alive

### Strong alternative: Cloudflare Pages

Why:

- also free for static hosting
- supports Git-based deploys
- later gives us an easier path to server-side logic with Pages Functions if we want a lightweight public backend

Why it is second for now:

- GitHub Pages is the shortest path because the repo is already public there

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
- free backend platforms can sleep, cold start, or fail at the worst possible moment during a recruiter click

For a portfolio project, reliability matters more than completeness.

## Minimal Rollout Plan

### Phase 1: Static public presence

Host a recruiter-facing project page on GitHub Pages.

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

This is the highest-leverage improvement for recruiter scanning.

### Phase 3: Optional lightweight live demo

Only after the static page exists, evaluate a public interactive demo.

Most likely paths:

1. **Cloudflare Pages + Functions**
   - best if we simplify the backend into lightweight HTTP handlers
2. **Vercel Hobby**
   - good for personal projects, but usage is on the free Hobby tier and intended for non-commercial personal use
3. **Render free web service**
   - possible for a small Python app, but free services are not the most confidence-inspiring demo path

For Cue's current architecture, this should be considered later, not first.

## Why GitHub Pages Is The Best First Move

The current objective is not "ship a production SaaS."

The current objective is:

- make the project public
- make it easy to understand
- make it easy to click
- make the technical depth obvious
- avoid flaky demo infrastructure

GitHub Pages is the cleanest path for that.

## Saved Decision

If we revisit this later, default to:

**Step 1:** publish static project page on GitHub Pages — implemented in `cue/site/`  
**Step 2:** add short demo media  
**Step 3:** only then consider public interactive hosting

## Current Deployment

- Public URL: <https://vishruth-sham.github.io/Cue-showcase/>
- Public repository: <https://github.com/Vishruth-Sham/Cue-showcase>
- Source directory: `cue/site/`
- Deployment source: the `main` branch root of the public showcase repository
- Privacy boundary: the full Cue development repository remains private

## References

- GitHub Pages overview: <https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages>
- GitHub Pages limits: <https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits>
- Cloudflare Pages overview: <https://developers.cloudflare.com/pages/>
- Vercel Hobby plan: <https://vercel.com/docs/plans/hobby>
- Render pricing: <https://render.com/pricing>
