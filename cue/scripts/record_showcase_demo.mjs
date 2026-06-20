const cdpPort = Number(process.env.CUE_DEMO_CDP_PORT || 9223);
const targetUrl = process.env.CUE_DEMO_URL || "http://127.0.0.1:4173/";
const spotifyUrl = "https://open.spotify.com/playlist/7qC4SAdiOIpdznrHD7wDOn";
const brief = "Road trip with friends. Start warm and conversational, then build energy. Keep it upbeat and never break the flow.";

const wait = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds));

async function getPageTarget() {
  for (let attempt = 0; attempt < 80; attempt += 1) {
    try {
      const response = await fetch(`http://127.0.0.1:${cdpPort}/json`);
      const targets = await response.json();
      const page = targets.find(
        (target) => target.type === "page" && target.url.includes("127.0.0.1:4173")
      ) || targets.find((target) => target.type === "page");
      if (page?.webSocketDebuggerUrl) return page;
    } catch {
      // Chrome may still be starting.
    }
    await wait(250);
  }
  throw new Error("Chrome DevTools target did not become available.");
}

async function run() {
  const target = await getPageTarget();
  const socket = new WebSocket(target.webSocketDebuggerUrl);
  const pending = new Map();
  let requestId = 0;

  socket.addEventListener("message", (event) => {
    const message = JSON.parse(event.data);
    if (!message.id || !pending.has(message.id)) return;
    pending.get(message.id)(message);
    pending.delete(message.id);
  });

  await new Promise((resolve, reject) => {
    socket.addEventListener("open", resolve, { once: true });
    socket.addEventListener("error", reject, { once: true });
  });

  const send = (method, params = {}) => new Promise((resolve) => {
    requestId += 1;
    pending.set(requestId, resolve);
    socket.send(JSON.stringify({ id: requestId, method, params }));
  });

  const evaluate = async (expression) => {
    const response = await send("Runtime.evaluate", {
      expression,
      awaitPromise: true,
      returnByValue: true
    });
    if (response.result?.exceptionDetails) {
      const description = response.result.exceptionDetails.exception?.description;
      throw new Error(description || response.result.exceptionDetails.text || "Browser evaluation failed.");
    }
    return response.result?.result?.value;
  };

  const caption = (kicker, title, detail = "") => evaluate(`
    (() => {
      const overlay = document.querySelector("#cueDemoCaption");
      overlay.querySelector("[data-caption-kicker]").textContent = ${JSON.stringify(kicker)};
      overlay.querySelector("[data-caption-title]").textContent = ${JSON.stringify(title)};
      overlay.querySelector("[data-caption-detail]").textContent = ${JSON.stringify(detail)};
      overlay.classList.add("is-visible");
    })()
  `);

  const hideCaption = () => evaluate(`
    document.querySelector("#cueDemoCaption")?.classList.remove("is-visible")
  `);

  const moveCursor = (selector, click = false) => evaluate(`
    (async () => {
      const target = document.querySelector(${JSON.stringify(selector)});
      if (!target) return;
      const cursor = document.querySelector("#cueDemoCursor");
      const bounds = target.getBoundingClientRect();
      cursor.style.transform = \`translate3d(\${bounds.left + bounds.width * 0.68}px, \${bounds.top + bounds.height * 0.55}px, 0)\`;
      cursor.classList.add("is-visible");
      await new Promise((resolve) => setTimeout(resolve, 620));
      if (${click}) {
        cursor.classList.add("is-clicking");
        const ring = document.createElement("i");
        ring.className = "cue-demo-click-ring";
        ring.style.left = \`\${bounds.left + bounds.width * 0.68}px\`;
        ring.style.top = \`\${bounds.top + bounds.height * 0.55}px\`;
        document.body.appendChild(ring);
        setTimeout(() => ring.remove(), 720);
        setTimeout(() => cursor.classList.remove("is-clicking"), 180);
      }
    })()
  `);

  const focus = (selector) => evaluate(`
    (() => {
      document.querySelectorAll(".cue-demo-focus").forEach((node) => node.classList.remove("cue-demo-focus"));
      document.querySelector(${JSON.stringify(selector)})?.classList.add("cue-demo-focus");
    })()
  `);

  const typeInto = (selector, text, interval = 22) => evaluate(`
    (async () => {
      const input = document.querySelector(${JSON.stringify(selector)});
      input.focus();
      input.value = "";
      input.dispatchEvent(new Event("input", { bubbles: true }));
      for (const character of ${JSON.stringify(text)}) {
        input.value += character;
        input.dispatchEvent(new Event("input", { bubbles: true }));
        await new Promise((resolve) => setTimeout(resolve, ${interval}));
      }
      input.dispatchEvent(new Event("change", { bubbles: true }));
    })()
  `);

  const scrollTo = (selector, block = "center") => evaluate(`
    document.querySelector(${JSON.stringify(selector)})?.scrollIntoView({
      behavior: "smooth",
      block: ${JSON.stringify(block)}
    })
  `);

  const waitForSession = async () => {
    for (let attempt = 0; attempt < 90; attempt += 1) {
      const ready = await evaluate(`
        Boolean(
          document.querySelector("#nowPlayingCard strong") &&
          !["Waiting", "Session complete"].includes(document.querySelector("#nowPlayingCard strong").textContent.trim()) &&
          !document.querySelector("#sessionProgress:not([hidden])")
        )
      `);
      if (ready) return;
      await wait(500);
    }
    throw new Error("Cue session did not become ready in time.");
  };

  const waitForSelector = async (selector) => {
    for (let attempt = 0; attempt < 60; attempt += 1) {
      const present = await evaluate(`
        Boolean(document.querySelector(${JSON.stringify(selector)}))
      `);
      if (present) return;
      await wait(250);
    }
    throw new Error(`Selector did not become ready: ${selector}`);
  };

  await send("Page.enable");
  await send("Runtime.enable");
  await send("Page.navigate", { url: targetUrl });
  await waitForSelector("#sessionBrief");
  await wait(900);

  await evaluate(`
    (() => {
      document.documentElement.style.scrollBehavior = "smooth";
      document.body.classList.add("cue-demo-mode");
      const style = document.createElement("style");
      style.textContent = \`
        .cue-demo-mode {
          overflow-x: hidden;
        }
        .cue-demo-mode::after {
          content: "";
          position: fixed;
          z-index: 99980;
          inset: 0;
          pointer-events: none;
          background:
            linear-gradient(180deg, rgba(0,0,0,.16), transparent 16%, transparent 78%, rgba(0,0,0,.24)),
            radial-gradient(circle at 50% 46%, transparent 52%, rgba(0,0,0,.23) 100%);
        }
        #cueDemoIntro {
          position: fixed;
          z-index: 100010;
          inset: 0;
          display: grid;
          place-items: center;
          overflow: hidden;
          background: #0d0d12;
          transition: opacity 700ms cubic-bezier(.2,.8,.2,1), visibility 700ms;
        }
        #cueDemoIntro::before {
          content: "";
          position: absolute;
          width: min(940px, 78vw);
          aspect-ratio: 1;
          border: 1px solid rgba(139,92,246,.22);
          border-radius: 50%;
          box-shadow:
            0 0 0 90px rgba(139,92,246,.025),
            0 0 0 190px rgba(34,211,238,.018);
          animation: cueDemoOrbit 8s linear infinite;
        }
        #cueDemoIntro.is-hidden {
          opacity: 0;
          visibility: hidden;
        }
        .cue-demo-intro-copy {
          position: relative;
          display: grid;
          justify-items: center;
          text-align: center;
        }
        .cue-demo-intro-copy img {
          width: 86px;
          height: 86px;
          margin-bottom: 22px;
          border-radius: 8px;
          box-shadow: 0 24px 68px rgba(0,0,0,.48);
          animation: cueDemoLogoIn 900ms cubic-bezier(.16,1,.3,1) both;
        }
        .cue-demo-intro-copy h1 {
          margin: 0;
          color: #f5f5f7;
          font: 760 66px/.94 Inter, system-ui, sans-serif;
          letter-spacing: 0;
          animation: cueDemoCopyIn 900ms 120ms cubic-bezier(.16,1,.3,1) both;
        }
        .cue-demo-intro-copy p {
          margin: 15px 0 0;
          color: #a7a7b2;
          font: 500 22px/1.35 Inter, system-ui, sans-serif;
          animation: cueDemoCopyIn 900ms 230ms cubic-bezier(.16,1,.3,1) both;
        }
        #cueDemoCaption {
          position: fixed;
          z-index: 100000;
          left: 50%;
          bottom: 30px;
          display: grid;
          width: min(760px, calc(100vw - 100px));
          padding: 15px 19px 17px 22px;
          border: 1px solid rgba(255,255,255,.16);
          border-radius: 8px;
          background: rgba(13,13,18,.9);
          box-shadow: 0 22px 70px rgba(0,0,0,.52);
          backdrop-filter: blur(18px);
          opacity: 0;
          transform: translate(-50%, 22px) scale(.985);
          transition: opacity 340ms ease, transform 440ms cubic-bezier(.16,1,.3,1);
          pointer-events: none;
        }
        #cueDemoCaption::before {
          content: "";
          position: absolute;
          top: 14px;
          bottom: 14px;
          left: 0;
          width: 3px;
          background: linear-gradient(180deg, #22d3ee, #8b5cf6, #ec4899);
        }
        #cueDemoCaption.is-visible {
          opacity: 1;
          transform: translate(-50%, 0) scale(1);
        }
        #cueDemoCaption [data-caption-kicker] {
          color: #22d3ee;
          font: 800 10px/1.4 Inter, system-ui, sans-serif;
          letter-spacing: .11em;
          text-transform: uppercase;
        }
        #cueDemoCaption [data-caption-title] {
          margin-top: 3px;
          color: #f5f5f7;
          font: 750 21px/1.25 Inter, system-ui, sans-serif;
          letter-spacing: 0;
        }
        #cueDemoCaption [data-caption-detail] {
          margin-top: 5px;
          color: #a7a7b2;
          font: 500 13px/1.42 Inter, system-ui, sans-serif;
        }
        #cueDemoCursor {
          position: fixed;
          z-index: 100020;
          top: -8px;
          left: -6px;
          width: 17px;
          height: 23px;
          opacity: 0;
          transform: translate3d(50vw, 50vh, 0);
          transition:
            transform 620ms cubic-bezier(.22,.8,.2,1),
            opacity 180ms ease;
          filter: drop-shadow(0 3px 5px rgba(0,0,0,.55));
          pointer-events: none;
        }
        #cueDemoCursor::before {
          content: "";
          position: absolute;
          inset: 0;
          clip-path: polygon(0 0, 0 100%, 28% 72%, 45% 100%, 59% 92%, 43% 64%, 79% 63%);
          background: #fff;
        }
        #cueDemoCursor.is-visible { opacity: 1; }
        #cueDemoCursor.is-clicking { transform: scale(.84); }
        .cue-demo-click-ring {
          position: fixed;
          z-index: 100015;
          width: 18px;
          height: 18px;
          border: 2px solid #22d3ee;
          border-radius: 50%;
          transform: translate(-50%, -50%);
          pointer-events: none;
          animation: cueDemoClick 700ms ease-out forwards;
        }
        .cue-demo-focus {
          position: relative;
          z-index: 99985 !important;
          border-color: rgba(34,211,238,.58) !important;
          box-shadow:
            0 0 0 1px rgba(34,211,238,.2),
            0 22px 70px rgba(0,0,0,.46),
            0 0 44px rgba(139,92,246,.19) !important;
          transform: translateY(-2px) scale(1.008);
          transition:
            transform 520ms cubic-bezier(.16,1,.3,1),
            border-color 320ms,
            box-shadow 420ms !important;
        }
        .cue-demo-mode .app-shell {
          transition: transform 650ms cubic-bezier(.16,1,.3,1);
        }
        .cue-demo-mode #loadYoutube,
        .cue-demo-mode .actions-row a {
          display: none !important;
        }
        .cue-demo-mode .player-actions {
          justify-content: flex-end;
        }
        .cue-demo-mode #nextYoutube {
          min-width: 190px;
          border-color: rgba(139,92,246,.45);
          background: rgba(139,92,246,.12);
          font-weight: 800;
        }
        @keyframes cueDemoLogoIn {
          from { opacity: 0; transform: translateY(18px) scale(.9); }
          to { opacity: 1; transform: translateY(0) scale(1); }
        }
        @keyframes cueDemoCopyIn {
          from { opacity: 0; transform: translateY(18px); }
          to { opacity: 1; transform: translateY(0); }
        }
        @keyframes cueDemoOrbit {
          to { transform: rotate(360deg); }
        }
        @keyframes cueDemoClick {
          from { opacity: .95; transform: translate(-50%, -50%) scale(.45); }
          to { opacity: 0; transform: translate(-50%, -50%) scale(2.6); }
        }
      \`;
      document.head.appendChild(style);

      const intro = document.createElement("div");
      intro.id = "cueDemoIntro";
      intro.innerHTML = \`
        <div class="cue-demo-intro-copy">
          <img src="./assets/cue-logo.svg" alt="">
          <h1>Cue</h1>
          <p>A continuous DJ that listens to the room.</p>
        </div>
      \`;
      document.body.appendChild(intro);

      const caption = document.createElement("div");
      caption.id = "cueDemoCaption";
      caption.innerHTML = \`
        <span data-caption-kicker></span>
        <strong data-caption-title></strong>
        <span data-caption-detail></span>
      \`;
      document.body.appendChild(caption);

      const cursor = document.createElement("div");
      cursor.id = "cueDemoCursor";
      document.body.appendChild(cursor);
      window.scrollTo({ top: 0, behavior: "instant" });
    })()
  `);

  await wait(2900);
  await evaluate(`document.querySelector("#cueDemoIntro")?.classList.add("is-hidden")`);
  await wait(900);

  await caption(
    "Start with the moment",
    "Describe the trip in plain English.",
    "No genre menus. No scenario presets. Just the context that matters."
  );
  await focus(".brief-panel");
  await moveCursor("#sessionBrief", true);
  await typeInto("#sessionBrief", brief, 16);
  await wait(1100);

  await caption(
    "Bring your own set",
    "The playlist is the bounded song universe.",
    "Cue adapts within the music your group already chose."
  );
  await moveCursor("#spotifySourceInput", true);
  await typeInto("#spotifySourceInput", spotifyUrl, 8);
  await moveCursor("#addSpotifySource", true);
  await evaluate(`document.querySelector("#addSpotifySource")?.click()`);
  await wait(1300);

  await caption(
    "Prepare the session",
    "34 tracks become one live recommendation space.",
    "Cached enrichment, local embeddings, and BGE reranking build the first queue."
  );
  await moveCursor("#startSession", true);
  await evaluate(`document.querySelector("#startSession")?.click()`);
  await focus("#sessionProgress");
  await waitForSession();
  await wait(900);

  await hideCaption();
  await focus(".youtube-panel");
  await scrollTo(".youtube-panel", "start");
  await wait(1300);
  await caption(
    "Now playing",
    "The first track is selected from the real Spotify set.",
    "Cue keeps the current song anchored while it prepares what should happen next."
  );
  await wait(3600);

  await caption(
    "One signal per song",
    "A friend asks for something more familiar.",
    "Feedback is captured now and applied at the next playback checkpoint."
  );
  await scrollTo(".feedback-panel", "center");
  await wait(900);
  await focus(".feedback-panel");
  await moveCursor('[data-feedback-type="familiarity-up"]', true);
  await evaluate(`document.querySelector('[data-feedback-type="familiarity-up"]')?.click()`);
  await wait(2300);

  await caption(
    "Continuous, not reactive",
    "Cue re-evaluates around 30% and 60% of playback.",
    "The group can react naturally while the transition is prepared ahead of time."
  );
  await evaluate(`
    (async () => {
      if (typeof rerankFromFeedback === "function") {
        await rerankFromFeedback(
          "checkpoint-30",
          "Automatic 30% playback check. Apply queued group feedback and refresh the next candidates."
        );
      }
    })()
  `);
  await wait(900);

  await caption(
    "Move forward",
    "The next track inherits the updated session state.",
    "No repeat, no queue takeover, and no new prompt."
  );
  await scrollTo("#nextYoutube", "center");
  await wait(900);
  await focus("#nextYoutube");
  await moveCursor("#nextYoutube", true);
  await evaluate(`document.querySelector("#nextYoutube")?.click()`);
  await wait(1500);
  await scrollTo(".youtube-panel", "start");
  await wait(1200);

  await focus(".map-panel");
  await scrollTo(".map-panel", "center");
  await wait(1500);
  await caption(
    "A map of the set",
    "34 songs cluster into a navigable recommendation space.",
    "The current track stays visible while unplayed candidates remain available."
  );
  await wait(3400);

  await hideCaption();
  await evaluate(`window.scrollTo({ top: 0, behavior: "smooth" })`);
  await wait(1800);
  await focus(".youtube-panel");
  await caption(
    "Cue",
    "Keep the music moving.",
    "A continuous DJ that adapts as the room reacts."
  );
  await wait(4700);

  await evaluate(`
    (() => {
      document.querySelector("#cueDemoCaption")?.classList.remove("is-visible");
      document.querySelector("#cueDemoCursor")?.classList.remove("is-visible");
      document.querySelectorAll(".cue-demo-focus").forEach((node) => node.classList.remove("cue-demo-focus"));
    })()
  `);
  await wait(600);
  socket.close();
}

run().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
