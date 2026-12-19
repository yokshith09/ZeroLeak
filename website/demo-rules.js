// Client-side browser preview mirroring ZeroLeak's deterministic scanner + taxonomy.
// Runs strictly in-browser with zero network calls.
// Note: contextual names/orgs/medical spans in the real desktop app are detected by local Qwen3.5-2B;
// this preview marks only fixed-format regex rules plus sample-known contextual spans for demonstration.

window.ZeroLeakDemo = (() => {
  const RISK = {
    GOV_ID: "CRITICAL",
    FINANCIAL_ID: "CRITICAL",
    CREDENTIAL: "CRITICAL",
    API_SECRET: "CRITICAL",
    PERSON: "HIGH",
    INDIRECT_PII: "HIGH",
    EMAIL: "HIGH",
    PHONE: "HIGH",
    ADDRESS: "HIGH",
    MEDICAL_PHI: "HIGH",
    INTERNAL_NET: "HIGH",
    ORG_PRIVATE: "MEDIUM",
    FINANCIAL_AMT: "MEDIUM",
    USERNAME: "MEDIUM",
    PRIVATE_DATE: "MEDIUM"
  };

  const RISK_RANK = { CRITICAL: 3, HIGH: 2, MEDIUM: 1 };

  const POLICY = {
    STRICT: new Set(Object.keys(RISK)),
    BALANCED: new Set(Object.keys(RISK).filter((t) => RISK[t] !== "MEDIUM")),
    DEVELOPER: new Set(["GOV_ID", "FINANCIAL_ID", "CREDENTIAL", "API_SECRET", "INTERNAL_NET", "PERSON", "EMAIL", "PHONE", "USERNAME"])
  };

  const RULES = [
    ["API_SECRET", /\bAKIA[0-9A-Z]{16}\b/g],
    ["API_SECRET", /\bgh[pousr]_[A-Za-z0-9]{20,}\b/g],
    ["API_SECRET", /\b(?:sk|rk)_live_[0-9A-Za-z]{16,}\b/g],
    ["API_SECRET", /\bwhsec_[0-9A-Za-z]{16,}\b/g],
    ["API_SECRET", /\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}\b/g],
    ["GOV_ID", /\b\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]\b/g],
    ["GOV_ID", /\b[A-Z]{3}[PCHFATBLJG][A-Z]\d{4}[A-Z]\b/g],
    ["GOV_ID", /\b[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}\b/g],
    ["FINANCIAL_ID", /\b[A-Z]{4}0[A-Z0-9]{6}\b/g],
    ["FINANCIAL_ID", /\b[A-Za-z0-9._-]{2,}@(?:okaxis|oksbi|okhdfcbank|okicici|ybl|ibl|axl|paytm|upi)\b/gi],
    ["EMAIL", /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/g],
    ["PHONE", /(?<![\w+])(?:\+91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?!\d)/g],
    ["INTERNAL_NET", /(?<![\d.])(?:10(?:\.\d{1,3}){3}|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}|192\.168(?:\.\d{1,3}){2})(?!\.?\d)/g],
    ["INTERNAL_NET", /\b(?:[a-z0-9-]+\.)+(?:internal|local|lan|corp|intranet)\b/gi],
    ["FINANCIAL_AMT", /₹\s?\d[\d,]*(?:\.\d{1,2})?/g],
    ["PRIVATE_DATE", /\b\d{2}\/\d{2}\/\d{4}\b/g],
    ["CREDENTIAL", /\b(?:\w*_)?(?:pass(?:word|wd)?|pwd|secret|token)\s*[:=]\s*([^\s"',;]+)/gi, 1],
    ["USERNAME", /\b(?:\w*_)?(?:user(?:name)?)\s*[:=]\s*([^\s"',;]+)/gi, 1]
  ];

  // Contextual phrases only present in the built-in samples, standing in for Stage 2 Qwen3.5-2B locally.
  const SAMPLE_CONTEXT_HINTS = [
    ["PERSON", "Gautam Varma"],
    ["PERSON", "Priya Nair"],
    ["PERSON", "Vikram Pillai"],
    ["ORG_PRIVATE", "Tungabhadra Textiles"],
    ["ADDRESS", "3rd Cross, Jayanagar 4th Block, Mysuru"]
  ];

  const SAMPLES = {
    email: "Hi Gautam Varma,\nYour offer from Tungabhadra Textiles is ready. Send PAN AVCFR9560H, email gautam.varma@aravallibuild.co.in, mobile +91 72907 30503, and salary ₹6,76,000 confirmation. Joining date: 02/03/2027.",
    env: "prod.env\nDB_USER=manoj_385\nDB_PASS=Tiger$6011?\nDB_HOST=10.11.53.176\nAWS_ACCESS_KEY_ID=AKIA3TM4L6NUYIX04CPG\nSTRIPE_WEBHOOK=whsec_8a9b7c6d5e4f3a2b1c0d9e8f",
    finance: "Customer: Vikram Pillai\nDOB: 02/03/1988\nAddress: 3rd Cross, Jayanagar 4th Block, Mysuru\nIFSC: MHNB0014639\nUPI: suresh82@ybl\nRefund: ₹23,69,000"
  };

  function isDummy(val) {
    const v = val.toLowerCase();
    return ["example", "placeholder", "fake", "your_", "sample", "xxxx", "dummy"].some((m) => v.includes(m));
  }

  function scan(text, mode) {
    const allowed = POLICY[mode] || POLICY.BALANCED;
    const raw = [];
    for (const rule of RULES) {
      const [type, regex, groupIdx] = rule;
      regex.lastIndex = 0;
      let m;
      while ((m = regex.exec(text)) !== null) {
        const val = groupIdx ? m[groupIdx] : m[0];
        if (!val || isDummy(val)) continue;
        const start = groupIdx ? m.index + m[0].lastIndexOf(val) : m.index;
        raw.push({ start, end: start + val.length, type, src: "regex" });
      }
    }
    for (const [type, phrase] of SAMPLE_CONTEXT_HINTS) {
      let idx = text.indexOf(phrase);
      while (idx !== -1) {
        raw.push({ start: idx, end: idx + phrase.length, type, src: "sample_ai" });
        idx = text.indexOf(phrase, idx + phrase.length);
      }
    }
    const filtered = raw.filter((s) => allowed.has(s.type));
    filtered.sort((a, b) => (b.end - b.start) - (a.end - a.start) || RISK_RANK[RISK[b.type]] - RISK_RANK[RISK[a.type]] || (a.src === "regex" ? -1 : 1));
    const kept = [];
    for (const s of filtered) {
      if (kept.every((k) => s.end <= k.start || s.start >= k.end)) kept.push(s);
    }
    kept.sort((a, b) => a.start - b.start);
    return kept;
  }

  function protect(text, mode) {
    const spans = scan(text, mode);
    const counters = {};
    const keyToToken = new Map();
    const vault = new Map();
    const counts = {};
    const parts = [];
    let pos = 0;

    for (const s of spans) {
      const val = text.slice(s.start, s.end);
      const key = `${s.type}:${val.toLowerCase()}`;
      let tok = keyToToken.get(key);
      if (!tok) {
        counters[s.type] = (counters[s.type] || 0) + 1;
        tok = `«${s.type}_${counters[s.type]}»`;
        keyToToken.set(key, tok);
        vault.set(tok, val);
      }
      counts[s.type] = (counts[s.type] || 0) + 1;
      parts.push({ kind: "text", value: text.slice(pos, s.start) });
      parts.push({ kind: "token", value: tok, type: s.type, risk: RISK[s.type] });
      pos = s.end;
    }
    parts.push({ kind: "text", value: text.slice(pos) });
    return {
      parts,
      masked: parts.map((p) => p.value).join(""),
      vault,
      counts,
      total: spans.length
    };
  }

  function restore(maskedText, vault) {
    return maskedText.replace(/«[A-Z_]+_\d+»/g, (tok) => vault.get(tok) || tok);
  }

  return { SAMPLES, protect, restore };
})();
