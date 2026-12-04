/**
 * Preflight college Synergy tip generation UI.
 * Cascading school → pitcher dropdowns (KNCT Trackman college list pattern).
 */
(function () {
  "use strict";

  var API = "";
  var schoolEl = document.getElementById("college-school");
  var playerEl = document.getElementById("college-player");
  var playerCustomEl = document.getElementById("college-player-custom");
  var runBtn = document.getElementById("college-run");
  var statusEl = document.getElementById("college-status");
  var tipsEl = document.getElementById("college-tips");
  var metaEl = document.getElementById("college-meta");
  var pollTimer = null;

  function selectedPitcher() {
    var typed = playerCustomEl && String(playerCustomEl.value || "").trim();
    if (typed) return typed;
    return playerEl ? String(playerEl.value || "").trim() : "";
  }

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function setStatus(html, cls) {
    if (!statusEl) return;
    statusEl.className = "college-status" + (cls ? " " + cls : "");
    statusEl.innerHTML = html;
  }

  function fillSelect(el, items, placeholder, valueKey, labelKey) {
    el.innerHTML = "";
    var opt0 = document.createElement("option");
    opt0.value = "";
    opt0.textContent = placeholder;
    el.appendChild(opt0);
    (items || []).forEach(function (item) {
      var opt = document.createElement("option");
      if (typeof item === "string") {
        opt.value = item;
        opt.textContent = item;
      } else {
        opt.value = item[valueKey] || item.name || "";
        opt.textContent = item[labelKey] || item.name || opt.value;
      }
      el.appendChild(opt);
    });
  }

  function loadSchools() {
    return fetch(API + "/api/college/schools")
      .then(function (r) {
        return r.json();
      })
      .then(function (data) {
        fillSelect(schoolEl, data.schools || [], "Select school…");
        if (metaEl) {
          metaEl.textContent =
            (data.schools || []).length + " D1 schools · " + (data.source || "college_schools.json");
        }
      })
      .catch(function (err) {
        setStatus(
          "Could not load schools. Start the local server: <code>python3 scripts/college_job_server.py</code>",
          "err"
        );
        console.error(err);
      });
  }

  function loadPlayers(school) {
    playerEl.disabled = true;
    fillSelect(playerEl, [], "Loading pitchers…");
    if (!school) {
      fillSelect(playerEl, [], "Select school first…");
      return;
    }
    return fetch(API + "/api/college/players?school=" + encodeURIComponent(school))
      .then(function (r) {
        return r.json();
      })
      .then(function (data) {
        var players = data.players || [];
        fillSelect(playerEl, players, players.length ? "Select pitcher…" : "No pitchers on file", "name", "name");
        playerEl.disabled = !players.length;
        if (!players.length) {
          setStatus(
            "No roster pitchers matched for <strong>" +
              esc(school) +
              "</strong>. You can still type a name after enabling custom entry, or check KNCT roster path.",
            "warn"
          );
        } else {
          setStatus(players.length + " pitchers loaded for " + esc(school) + ".", "ok");
        }
      })
      .catch(function () {
        fillSelect(playerEl, [], "Failed to load");
        setStatus("Player lookup failed.", "err");
      });
  }

  function renderTips(report) {
    if (!tipsEl) return;
    var tips = (report && report.tips) || [];
    if (!tips.length) {
      var mix = report.pitch_mix
        ? Object.keys(report.pitch_mix)
            .map(function (k) {
              return k + "×" + report.pitch_mix[k];
            })
            .join(", ")
        : "";
      var trackHint =
        report.n_tracked != null && report.n_clips != null && Number(report.n_tracked) < 12
          ? " Synergy film downloaded, but most clips had no detectable delivery (often high/wide CF). Retry pulls more events automatically."
          : " Need ~12+ tracked clips across 2+ pitch types to clear the tip floor.";
      tipsEl.innerHTML =
        '<div class="college-empty">' +
        "<p>No tip cards cleared the confidence floor yet.</p>" +
        "<p class=\"muted\">Tracked <strong>" +
        esc(report.n_tracked) +
        "</strong> of <strong>" +
        esc(report.n_clips) +
        "</strong> clips" +
        (report.n_typed != null ? " (" + esc(report.n_typed) + " with pitch type)" : "") +
        (mix ? "; mix " + esc(mix) : "") +
        "." +
        trackHint +
        "</p>" +
        (report.notes
          ? "<ul>" +
            report.notes
              .map(function (n) {
                return "<li>" + esc(n) + "</li>";
              })
              .join("") +
            "</ul>"
          : "") +
        "</div>";
      return;
    }
    var html = '<div class="college-tip-grid">';
    tips.forEach(function (tip) {
      var body =
        tip.lookFor ||
        tip.phrase ||
        tip.summary ||
        tip.cue ||
        tip.note ||
        tip.instruction ||
        (tip.feature ? "Feature: " + tip.feature : "") ||
        JSON.stringify(tip).slice(0, 220);
      html +=
        '<article class="college-tip-card">' +
        "<header><span class=\"badge\">" +
        esc(tip.pitchType || tip.pitch_type || tip.predicts || tip.type || "TIP") +
        "</span> " +
        esc(tip.title || tip.label || tip.situationLabel || tip.situation || tip.id || "Tip") +
        "</header>" +
        "<p>" +
        esc(body) +
        "</p>" +
        (tip.confidence != null
          ? '<div class="muted">confidence ' + esc(Math.round(Number(tip.confidence) * 1000) / 10) + "%</div>"
          : tip.accuracy != null
            ? '<div class="muted">accuracy ' + esc(Math.round(Number(tip.accuracy) * 1000) / 10) + "%</div>"
            : "") +
        "</article>";
    });
    html += "</div>";
    tipsEl.innerHTML = html;
  }

  function pollJob(id) {
    if (pollTimer) clearInterval(pollTimer);
    pollTimer = setInterval(function () {
      fetch(API + "/api/college/jobs/" + encodeURIComponent(id))
        .then(function (r) {
          return r.json();
        })
        .then(function (job) {
          var prog = job.progress || {};
          var pct = prog.pct != null ? prog.pct : job.status === "done" ? 100 : 20;
          setStatus(
            "<strong>" +
              esc(job.status) +
              "</strong> · " +
              esc(prog.phase || "…") +
              (prog.tracked != null ? " · tracked " + prog.tracked + "/" + (prog.of || "?") : "") +
              '<div class="college-bar"><i style="width:' +
              pct +
              '%"></i></div>' +
              "<p class=\"muted\">This usually takes a few minutes while Synergy clips are tracked.</p>",
            job.status === "error" ? "err" : "busy"
          );
          if (job.status === "done" || job.status === "error") {
            clearInterval(pollTimer);
            pollTimer = null;
            runBtn.disabled = false;
            if (job.report) {
              renderTips(job.report);
              if (job.status === "done") {
                setStatus(
                  "Done — " +
                    esc(job.report.n_tracked) +
                    " tracked · " +
                    esc(job.report.n_tips || 0) +
                    " tips. Ingest: " +
                    esc((job.report.diag && job.report.diag.ingest_source) || "?"),
                  "ok"
                );
              } else {
                setStatus(esc(job.error || job.report.message || "Job failed"), "err");
              }
            } else if (job.error) {
              setStatus(esc(job.error), "err");
            }
          }
        })
        .catch(function () {});
    }, 2000);
  }

  function startJob() {
    var school = schoolEl.value;
    var pitcher = selectedPitcher();
    if (!school || !pitcher) {
      setStatus("Select a school and pitcher (dropdown or typed name).", "warn");
      return;
    }
    runBtn.disabled = true;
    tipsEl.innerHTML = "";
    setStatus("Queued — loading Synergy film across pitch-type / situation filters…", "busy");
    fetch(API + "/api/college/jobs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ school: school, pitcher: pitcher, max_clips: 40 }),
    })
      .then(function (r) {
        return r.json().then(function (j) {
          return { ok: r.ok, j: j };
        });
      })
      .then(function (res) {
        if (!res.ok) {
          runBtn.disabled = false;
          setStatus(esc(res.j.error || "Failed to start job"), "err");
          return;
        }
        pollJob(res.j.id);
      })
      .catch(function () {
        runBtn.disabled = false;
        setStatus("Could not reach job server.", "err");
      });
  }

  if (schoolEl) {
    schoolEl.addEventListener("change", function () {
      loadPlayers(schoolEl.value);
    });
  }
  if (runBtn) runBtn.addEventListener("click", startJob);

  fetch(API + "/api/college/status")
    .then(function (r) {
      return r.json();
    })
    .then(function (st) {
      var api = st.api || {};
      var line =
        "Synergy auth: " +
        (st.credentials && st.credentials.password_set ? "credentials loaded" : "missing .env.synergy") +
        " · cache assets: " +
        (api.video_cache_assets != null ? api.video_cache_assets : "?") +
        " · live API: " +
        (api.password_login_api || "unknown");
      setStatus(esc(line), "ok");
    })
    .catch(function () {
      setStatus(
        "Start local server from <code>pitch-tips</code>: <code>python3 scripts/college_job_server.py</code> then open this page on port 8787.",
        "warn"
      );
    });

  loadSchools();
})();
