(() => {
  const { SAMPLES, protect, restore } = window.ZeroLeakDemo;
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ================= SCROLL PROGRESS + HERO PARALLAX =================
  const progressBar = document.getElementById("scrollProgressBar");
  const heroVisual = document.getElementById("heroVisual");
  let rafPending = false;

  function onScroll() {
    if (rafPending) return;
    rafPending = true;
    requestAnimationFrame(() => {
      const y = window.scrollY || 0;
      const max = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      if (progressBar) {
        progressBar.style.transform = `scaleX(${Math.min(1, Math.max(0, y / max))})`;
      }
      if (heroVisual && !reducedMotion && y < 900) {
        heroVisual.style.transform = `translate3d(0, ${y * 0.045}px, 0)`;
      }
      rafPending = false;
    });
  }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  // ================= LOCK SCREEN (HOLD TO UNLOCK) =================
  const lockScreen = document.getElementById("lockScreen");
  const lockBtn = document.getElementById("lockRingBtn");
  const lockProgress = document.getElementById("lockRingProgress");
  const lockSub = document.getElementById("lockSub");
  const lockSkip = document.getElementById("lockSkip");
  const replayLockBtn = document.getElementById("replayLockBtn");
  const RING_LEN = 427.25;
  const HOLD_MS = 850;
  let holdRAF = 0;
  let holdStart = 0;
  let holdPct = 0;
  let isHoldingLock = false;
  let isUnlocked = false;

  function setRing(pct) {
    holdPct = Math.max(0, Math.min(1, pct));
    if (lockProgress) {
      lockProgress.style.strokeDashoffset = String(RING_LEN * (1 - holdPct));
    }
  }

  function unlockVault() {
    if (isUnlocked || !lockScreen) return;
    isUnlocked = true;
    cancelAnimationFrame(holdRAF);
    setRing(1);
    lockScreen.classList.add("shackle-open");
    if (lockSub) lockSub.textContent = "Vault unsealed — entering local workspace.";
    sessionStorage.setItem("zl_unlocked", "1");
    setTimeout(() => {
      lockScreen.classList.add("unlocked");
      document.body.classList.remove("locked");
    }, reducedMotion ? 0 : 420);
  }

  function showLockScreen() {
    if (!lockScreen) return;
    isUnlocked = false;
    setRing(0);
    lockScreen.classList.remove("shackle-open", "unlocked");
    if (lockSub) lockSub.textContent = "Hold the seal to unlock (or press Enter)";
    document.body.classList.add("locked");
  }

  function tickHold(now) {
    if (!isHoldingLock) return;
    const elapsed = now - holdStart;
    const pct = elapsed / HOLD_MS;
    setRing(pct);
    if (lockSub) {
      lockSub.textContent = pct < 1
        ? `Verifying local seal… ${Math.round(Math.min(100, pct * 100))}%`
        : "Unlocked.";
    }
    if (pct >= 1) {
      isHoldingLock = false;
      if (lockBtn) lockBtn.classList.remove("holding");
      unlockVault();
      return;
    }
    holdRAF = requestAnimationFrame(tickHold);
  }

  function tickRelease() {
    if (isHoldingLock || isUnlocked) return;
    if (holdPct <= 0.01) {
      setRing(0);
      return;
    }
    setRing(holdPct - 0.075);
    holdRAF = requestAnimationFrame(tickRelease);
  }

  if (lockScreen && lockBtn) {
    if (sessionStorage.getItem("zl_unlocked") === "1" || reducedMotion) {
      isUnlocked = true;
      lockScreen.classList.add("unlocked");
    } else {
      document.body.classList.add("locked");
    }

    const startHold = (e) => {
      if (e.type === "keydown" && e.key !== " " && e.key !== "Enter") return;
      if (e.type === "keydown" && e.repeat) return;
      if (isUnlocked) return;
      e.preventDefault();
      isHoldingLock = true;
      lockBtn.classList.add("holding");
      cancelAnimationFrame(holdRAF);
      holdStart = performance.now() - holdPct * HOLD_MS;
      holdRAF = requestAnimationFrame(tickHold);
    };

    const endHold = () => {
      if (!isHoldingLock || isUnlocked) return;
      isHoldingLock = false;
      lockBtn.classList.remove("holding");
      if (lockSub) lockSub.textContent = "Released early — hold to complete unlock.";
      cancelAnimationFrame(holdRAF);
      holdRAF = requestAnimationFrame(tickRelease);
    };

    lockBtn.addEventListener("pointerdown", startHold);
    window.addEventListener("pointerup", endHold);
    window.addEventListener("pointercancel", endHold);
    lockBtn.addEventListener("keydown", startHold);
    lockBtn.addEventListener("keyup", endHold);
    if (lockSkip) lockSkip.addEventListener("click", unlockVault);
    if (replayLockBtn) replayLockBtn.addEventListener("click", showLockScreen);
  }

  // ================= MOBILE NAV =================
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

  // ================= INTERACTIVE PLAYGROUND + HOLD TO REVEAL / SHRED =================
  const inputEl = document.getElementById("demoInput");
  const outputEl = document.getElementById("demoOutput");
  const statsEl = document.getElementById("demoStats");
  const restoreEl = document.getElementById("restorePreview");
  const copyBtn = document.getElementById("copyMaskedBtn");
  const holdRevealBtn = document.getElementById("holdRevealBtn");
  const holdShredBtn = document.getElementById("holdShredBtn");
  const playgroundWin = document.getElementById("playgroundWindow");
  const modeButtons = document.querySelectorAll(".mode-btn");
  const sampleButtons = document.querySelectorAll(".sample-btn");

  let mode = "BALANCED";
  let lastResult = null;
  let revealActive = false;

  function render() {
    if (!inputEl || !outputEl) return;
    lastResult = protect(inputEl.value, mode);
    outputEl.textContent = "";
    for (const part of lastResult.parts) {
      if (part.kind === "text") {
        outputEl.appendChild(document.createTextNode(part.value));
      } else {
        const span = document.createElement("span");
        const orig = lastResult.vault.get(part.value) || part.value;
        span.className = "tok" + (revealActive ? " tok-revealed" : (part.risk === "CRITICAL" ? " tok-crit" : ""));
        span.textContent = revealActive ? orig : part.value;
        span.title = `${part.type} (${part.risk})`;
        outputEl.appendChild(span);
      }
    }
    const summary = Object.entries(lastResult.counts)
      .map(([k, v]) => `${k}: ${v}`)
      .join(" · ");
    statsEl.textContent = revealActive
      ? `Revealing ${lastResult.total} original value(s) — release to re-mask.`
      : (lastResult.total
        ? `Masked ${lastResult.total} span(s) in ${mode} mode — ${summary}`
        : `0 spans matched in ${mode} mode.`);

    if (restoreEl) {
      const restored = restore(lastResult.masked, lastResult.vault);
      restoreEl.textContent = restored.slice(0, 180) + (restored.length > 180 ? "..." : "");
    }
  }

  // Generic hold-and-release bar helper
  function bindHoldFill(btn, durationMs, onComplete, onStateChange) {
    if (!btn) return;
    const fill = btn.querySelector(".hold-fill");
    let raf = 0;
    let start = 0;
    let pct = 0;
    let active = false;

    const draw = (p) => {
      pct = Math.max(0, Math.min(1, p));
      if (fill) fill.style.transform = `scaleX(${pct})`;
    };

    const tick = (now) => {
      if (!active) return;
      const p = (now - start) / durationMs;
      draw(p);
      if (p >= 1) {
        active = false;
        btn.classList.remove("holding");
        onComplete();
        return;
      }
      raf = requestAnimationFrame(tick);
    };

    const unwind = () => {
      if (active || pct <= 0.01) { draw(0); return; }
      draw(pct - 0.09);
      raf = requestAnimationFrame(unwind);
    };

    const down = (e) => {
      e.preventDefault();
      active = true;
      btn.classList.add("holding");
      cancelAnimationFrame(raf);
      start = performance.now();
      if (onStateChange) onStateChange(true);
      raf = requestAnimationFrame(tick);
    };

    const up = () => {
      if (!active && pct === 0) return;
      active = false;
      btn.classList.remove("holding");
      if (onStateChange) onStateChange(false);
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(unwind);
    };

    btn.addEventListener("pointerdown", down);
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", up);
  }

  if (holdRevealBtn) {
    bindHoldFill(
      holdRevealBtn,
      500,
      () => {},
      (pressed) => {
        revealActive = pressed;
        render();
      }
    );
  }

  if (holdShredBtn) {
    bindHoldFill(
      holdShredBtn,
      700,
      () => {
        inputEl.value = "";
        revealActive = false;
        if (playgroundWin) {
          playgroundWin.classList.remove("shred-flash");
          void playgroundWin.offsetWidth;
          playgroundWin.classList.add("shred-flash");
        }
        render();
        statsEl.textContent = "Demo vault shredded — memory cleared.";
        const fill = holdShredBtn.querySelector(".hold-fill");
        if (fill) fill.style.transform = "scaleX(0)";
      }
    );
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

  // ================= WORKFLOW SCROLL STORYTELLING =================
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

  // ================= STAGGERED SCROLL REVEALS =================
  document.querySelectorAll(".bento .reveal, .arch-grid .reveal, .pricing-grid .reveal").forEach((el, idx) => {
    el.style.setProperty("--delay", `${(idx % 4) * 70}ms`);
  });

  if ("IntersectionObserver" in window) {
    const stepObs = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) setStage(Number(entry.target.dataset.step));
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

  // ================= FAQ ACCORDION =================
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
