/**
 * Preflight CPBL portal gate — dedicated credentials (bypasses main site login).
 * Username: CPBL
 * Password: CPBL
 */
(function () {
  const CPBL_AUTH_KEY = "preflight_cpbl_session";
  const REQUIRED_USER = "CPBL";
  const REQUIRED_PASS = "CPBL";
  const CPBL_PLAYER_IDS = new Set([
    "gu_lin_ruei_yang",
    "gulin",
    "gu_lin",
    "chih_wei_hu",
    "chihwei_hu",
    "hu_chih_wei",
    "kai_wei_lin",
    "kaiwei_lin",
    "lin_kai_wei",
  ]);

  function isCpblAuthenticated() {
    try {
      return (
        sessionStorage.getItem(CPBL_AUTH_KEY) === "true" ||
        localStorage.getItem(CPBL_AUTH_KEY) === "true"
      );
    } catch (e) {
      return false;
    }
  }

  function setCpblAuthenticated() {
    try {
      sessionStorage.setItem(CPBL_AUTH_KEY, "true");
      localStorage.setItem(CPBL_AUTH_KEY, "true");
    } catch (e) {}
  }

  function clearCpblAuthenticated() {
    try {
      sessionStorage.removeItem(CPBL_AUTH_KEY);
      localStorage.removeItem(CPBL_AUTH_KEY);
    } catch (e) {}
  }

  function isCpblPlayerId(id) {
    return CPBL_PLAYER_IDS.has(String(id || "").trim());
  }

  function injectStyles() {
    if (document.getElementById("preflight-cpbl-auth-styles")) return;
    const style = document.createElement("style");
    style.id = "preflight-cpbl-auth-styles";
    style.textContent = `
      body.pf-cpbl-locked > :not(#preflight-cpbl-auth-overlay) {
        filter: blur(12px) brightness(0.2) !important;
        pointer-events: none !important;
        user-select: none !important;
      }
      body.pf-cpbl-locked { overflow: hidden !important; height: 100vh !important; }
      #preflight-cpbl-auth-overlay {
        position: fixed; inset: 0; z-index: 999999;
        display: flex; align-items: center; justify-content: center;
        background: radial-gradient(circle at center, rgba(13,22,36,0.96) 0%, rgba(6,10,16,0.99) 100%);
        backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px);
        padding: 1.25rem;
        font-family: 'Manrope', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        color: #e2e8f0;
      }
      .pf-cpbl-card {
        width: 100%; max-width: 440px; background: #0f1722;
        border: 1px solid rgba(34,197,94,0.4); border-radius: 12px;
        box-shadow: 0 25px 50px -12px rgba(0,0,0,0.85), 0 0 35px rgba(34,197,94,0.12);
        padding: 2.25rem; position: relative; overflow: hidden;
        animation: pfCpblPop 0.25s cubic-bezier(0.16, 1, 0.3, 1);
      }
      .pf-cpbl-card::before {
        content: ''; position: absolute; top: 0; left: 0; right: 0; height: 3px;
        background: linear-gradient(90deg, #22c55e, #4ade80, #86efac);
      }
      @keyframes pfCpblPop {
        from { opacity: 0; transform: scale(0.95) translateY(10px); }
        to { opacity: 1; transform: scale(1) translateY(0); }
      }
      .pf-cpbl-badge {
        display: inline-flex; align-items: center; gap: 0.35rem;
        background: rgba(34,197,94,0.15); border: 1px solid rgba(34,197,94,0.35);
        color: #4ade80; font-size: 0.72rem; font-weight: 700;
        font-family: 'IBM Plex Mono', monospace; letter-spacing: 0.08em;
        text-transform: uppercase; padding: 0.25rem 0.65rem; border-radius: 9999px;
        margin-bottom: 0.75rem;
      }
      .pf-cpbl-title { font-size: 1.35rem; font-weight: 700; color: #fff; margin: 0 0 0.35rem; }
      .pf-cpbl-subtitle { font-size: 0.85rem; color: #94a3b8; margin: 0 0 1.25rem; line-height: 1.45; }
      .pf-cpbl-form { display: flex; flex-direction: column; gap: 1.1rem; }
      .pf-cpbl-field { display: flex; flex-direction: column; gap: 0.35rem; }
      .pf-cpbl-label { font-size: 0.78rem; font-weight: 600; color: #cbd5e1; }
      .pf-cpbl-input {
        background: #080d14; border: 1px solid #1e293b; border-radius: 6px;
        padding: 0.65rem 0.85rem; color: #f8fafc; font-size: 0.92rem;
        font-family: 'IBM Plex Mono', monospace; outline: none;
      }
      .pf-cpbl-input:focus { border-color: #22c55e; box-shadow: 0 0 0 3px rgba(34,197,94,0.25); }
      .pf-cpbl-btn {
        background: #16a34a; color: #fff; border: none; border-radius: 6px;
        padding: 0.75rem 1rem; font-size: 0.92rem; font-weight: 700; cursor: pointer;
        margin-top: 0.35rem; box-shadow: 0 4px 12px rgba(22,163,74,0.35);
      }
      .pf-cpbl-btn:hover { background: #15803d; }
      .pf-cpbl-error {
        display: none; background: rgba(239,68,68,0.15); border: 1px solid rgba(239,68,68,0.35);
        color: #fca5a5; font-size: 0.82rem; padding: 0.6rem 0.75rem; border-radius: 6px;
      }
      .pf-cpbl-footer {
        margin-top: 1.35rem; padding-top: 1rem; border-top: 1px solid #1e293b;
        text-align: center; font-size: 0.76rem; color: #64748b;
      }
    `;
    document.head.appendChild(style);
  }

  function renderOverlay() {
    if (document.getElementById("preflight-cpbl-auth-overlay")) return;
    document.body.classList.add("pf-cpbl-locked");
    const overlay = document.createElement("div");
    overlay.id = "preflight-cpbl-auth-overlay";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.innerHTML = `
      <div class="pf-cpbl-card">
        <div class="pf-cpbl-badge">🇹🇼 CPBL Portal Access</div>
        <h2 class="pf-cpbl-title">中華職棒 · CPBL Gate</h2>
        <p class="pf-cpbl-subtitle">Dedicated one-time CPBL credentials unlock this portal only — separate from the main Preflight site login.</p>
        <div id="pf-cpbl-error" class="pf-cpbl-error">⚠️ Invalid username or password.</div>
        <form id="pf-cpbl-form" class="pf-cpbl-form" onsubmit="return false;">
          <div class="pf-cpbl-field">
            <label class="pf-cpbl-label" for="pf-cpbl-user">Username</label>
            <input type="text" id="pf-cpbl-user" class="pf-cpbl-input" autocomplete="username" required />
          </div>
          <div class="pf-cpbl-field">
            <label class="pf-cpbl-label" for="pf-cpbl-pass">Password</label>
            <input type="password" id="pf-cpbl-pass" class="pf-cpbl-input" autocomplete="current-password" required />
          </div>
          <button type="submit" class="pf-cpbl-btn" id="pf-cpbl-submit">Unlock CPBL Portal →</button>
        </form>
        <div class="pf-cpbl-footer">Preflight Computer Vision · CPBL Advance Scouting</div>
      </div>
    `;
    document.body.appendChild(overlay);

    const userInput = document.getElementById("pf-cpbl-user");
    const passInput = document.getElementById("pf-cpbl-pass");
    const errorBox = document.getElementById("pf-cpbl-error");
    setTimeout(() => userInput?.focus(), 80);

    function handleSubmit(e) {
      if (e) e.preventDefault();
      const u = (userInput?.value || "").trim();
      const p = passInput?.value || "";
      if (u === REQUIRED_USER && p === REQUIRED_PASS) {
        setCpblAuthenticated();
        document.body.classList.remove("pf-cpbl-locked");
        overlay.style.transition = "opacity 0.2s ease";
        overlay.style.opacity = "0";
        setTimeout(() => {
          overlay.remove();
          document.dispatchEvent(new CustomEvent("preflight-cpbl-unlocked"));
        }, 180);
      } else if (errorBox) {
        errorBox.style.display = "block";
        if (passInput) {
          passInput.value = "";
          passInput.focus();
        }
      }
    }
    document.getElementById("pf-cpbl-form")?.addEventListener("submit", handleSubmit);
    document.getElementById("pf-cpbl-submit")?.addEventListener("click", handleSubmit);
  }

  function isMainSiteAuthenticated() {
    try {
      return (
        localStorage.getItem("preflight_auth_session") === "true" ||
        sessionStorage.getItem("preflight_auth_session") === "true"
      );
    } catch (e) {
      return false;
    }
  }

  function shouldGateThisPage() {
    const page = document.body && document.body.getAttribute("data-page");
    if (page === "cpbl") return true;
    const id = new URLSearchParams(location.search).get("id") || "";
    if (page === "player" && isCpblPlayerId(id)) return true;
    if (page === "team" && id === "uni_president") return true;
    return false;
  }

  function init() {
    if (!shouldGateThisPage()) return;
    const host = location.hostname;
    if (host === "127.0.0.1" || host === "localhost") {
      document.body.classList.remove("pf-cpbl-locked");
      setCpblAuthenticated();
      return;
    }
    injectStyles();
    // Main-site login OR CPBL portal credentials both unlock CPBL dossiers.
    if (isCpblAuthenticated() || isMainSiteAuthenticated()) {
      document.body.classList.remove("pf-cpbl-locked");
    } else {
      renderOverlay();
    }
  }

  window.preflightCpblAuth = {
    isAuthenticated: isCpblAuthenticated,
    clear: clearCpblAuthenticated,
    isCpblPlayerId,
    playerIds: CPBL_PLAYER_IDS,
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
