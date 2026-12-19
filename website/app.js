(() => {
  const { SAMPLES, protect, restore } = window.ZeroLeakDemo;

  // Mobile nav toggle
  const menuBtn = document.getElementById("menuBtn");
  const navLinks = document.getElementById("navLinks");
  if (menuBtn && navLinks) {
    menuBtn.addEventListener("click", () => {
      const open = navLinks.classList.toggle("open");
      menuBtn.setAttribute("aria-expanded", String(open));
    });
    navLinks.querySelectorAll("a").forEach((a) => {
      a.addEventListener("click", () => {
        navLinks.classList.remove("open");
        menuBtn.setAttribute("aria-expanded", "false");
      });
    });
  }

  // Interactive playground
  const inputEl = document.getElementById("demoInput");
  const outputEl = document.getElementById("demoOutput");
  const statsEl = document.getElementById("demoStats");
  const restoreEl = document.getElementById("restorePreview");
  const copyBtn = document.getElementById("copyMaskedBtn");
  const modeButtons = document.querySelectorAll(".mode-btn");
  const sampleButtons = document.querySelectorAll(".sample-btn");

  let mode = "BALANCED";
  let lastResult = null;

  function render() {
    if (!inputEl || !outputEl) return;
    lastResult = protect(inputEl.value, mode);
    outputEl.textContent = "";
    for (const part of lastResult.parts) {
      if (part.kind === "text") {
        outputEl.appendChild(document.createTextNode(part.value));
      } else {
        const span = document.createElement("span");
        span.className = "tok" + (part.risk === "CRITICAL" ? " tok-crit" : "");
        span.textContent = part.value;
        span.title = `${part.type} (${part.risk})`;
        outputEl.appendChild(span);
      }
    }
    const summary = Object.entries(lastResult.counts)
      .map(([k, v]) => `${k}: ${v}`)
      .join(" · ");
    statsEl.textContent = lastResult.total
      ? `Masked ${lastResult.total} span(s) in ${mode} mode — ${summary}`
      : `0 spans matched in ${mode} mode.`;

    if (restoreEl) {
      const restored = restore(lastResult.masked, lastResult.vault);
      restoreEl.textContent = restored.slice(0, 180) + (restored.length > 180 ? "..." : "");
    }
  }

  modeButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      mode = btn.dataset.mode;
      modeButtons.forEach((b) => {
        b.classList.toggle("active", b === btn);
        b.setAttribute("aria-pressed", String(b === btn));
      });
      render();
    });
  });

  sampleButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      inputEl.value = SAMPLES[btn.dataset.sample] || "";
      render();
    });
  });

  if (inputEl) {
    inputEl.value = SAMPLES.email;
    inputEl.addEventListener("input", render);
    render();
  }

  if (copyBtn) {
    copyBtn.addEventListener("click", async () => {
      if (!lastResult || !lastResult.masked) return;
      try {
        await navigator.clipboard.writeText(lastResult.masked);
        copyBtn.textContent = "Copied";
        setTimeout(() => { copyBtn.textContent = "Copy masked"; }, 1600);
      } catch {
        copyBtn.textContent = "Select & copy";
      }
    });
  }

  // Workflow scroll storytelling
  const stageData = [
    {
      badge: "Stage 0 · Chunker",
      badgeClass: "badge-blue",
      title: "Input stays on your laptop",
      desc: "Long logs, contracts, and chats are split on line boundaries into 3,000-char chunks with 400-char overlap so no name or ID is sliced in half.",
      code: "chunk_text(text, size=3000, overlap=400)\n// Runs locally inside zeroleak.service (127.0.0.1)\n// Zero external network calls"
    },
    {
      badge: "Stage 1 + 2 · Parallel Scan",
      badgeClass: "badge-green",
      title: "Rules and local AI work independently",
      desc: "Deterministic regex + checksums (PAN, Verhoeff Aadhaar, Luhn cards, API keys, DB URIs) run alongside Qwen3.5-2B + LoRA (names, orgs, medical PHI, indirect details). Neither sees hints from the other.",
      code: "Stage 1 (scanner.py):  < 1 ms · injection-proof\nStage 2 (model.py):    Qwen3.5-2B (Q4_K_M / IQ3_M)\n                       NO PRE_DETECTED hints"
    },
    {
      badge: "Stage 3 · Policy & Filter",
      badgeClass: "badge-yellow",
      title: "Verified offsets, Python-enforced policy",
      desc: "Dummy placeholders, env-var names, and loopback addresses are dropped. Every model span is checked against real character offsets. STRICT, BALANCED, or DEVELOPER lives in Python — never in the model.",
      code: "POLICY = {\n  STRICT:    all 15 types,\n  BALANCED:  CRITICAL + HIGH (default),\n  DEVELOPER: CRITICAL + NET, PERSON, EMAIL, PHONE, USER\n}"
    },
    {
      badge: "Stage 4 · Vault & Restore",
      badgeClass: "badge-blue",
      title: "Reversible placeholders, restored in RAM",
      desc: "Each session holds an isolated in-RAM Vault with a 30-minute TTL. Cloud AI only ever sees «PERSON_1» tokens. When the reply comes back, fuzzy token matching swaps real values back locally.",
      code: "mask()    → \"Hi «PERSON_1», send «GOV_ID_1»\"\nrestore() → \"Hi Gautam Varma, send AVCFR9560H\"\nshred()   → clears in-RAM session immediately"
    }
  ];

  const stepCards = document.querySelectorAll(".step-card");
  const panelBadge = document.getElementById("stageBadge");
  const panelTitle = document.getElementById("stageTitle");
  const panelDesc = document.getElementById("stageDesc");
  const panelCode = document.getElementById("stageCode");

  function setStage(idx) {
    const s = stageData[idx];
    if (!s || !panelTitle) return;
    stepCards.forEach((c, i) => c.classList.toggle("active", i === idx));
    panelBadge.className = "badge " + s.badgeClass;
    panelBadge.textContent = s.badge;
    panelTitle.textContent = s.title;
    panelDesc.textContent = s.desc;
    panelCode.textContent = s.code;
  }

  stepCards.forEach((card, i) => {
    card.addEventListener("click", () => setStage(i));
  });

  if ("IntersectionObserver" in window) {
    const stepObs = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            setStage(Number(entry.target.dataset.step));
          }
        });
      },
      { rootMargin: "-35% 0px -45% 0px", threshold: 0.1 }
    );
    stepCards.forEach((c) => stepObs.observe(c));

    const revealObs = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("in-view");
            revealObs.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.08 }
    );
    document.querySelectorAll(".reveal").forEach((el) => revealObs.observe(el));
  } else {
    document.querySelectorAll(".reveal").forEach((el) => el.classList.add("in-view"));
  }

  // FAQ accordion
  document.querySelectorAll(".faq-item").forEach((item) => {
    const btn = item.querySelector(".faq-q");
    const icon = item.querySelector(".faq-icon");
    btn.addEventListener("click", () => {
      const open = item.classList.toggle("open");
      btn.setAttribute("aria-expanded", String(open));
      icon.textContent = open ? "−" : "+";
    });
  });
})();
