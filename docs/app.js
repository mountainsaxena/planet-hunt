/* Planet Hunt dashboard: renders docs/data.json (rewritten by the
   pipeline after every run). No build step, no backend, relative paths
   only, so it works served from GitHub Pages. */
(function () {
  "use strict";

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  }

  function fmtNum(v, digits) {
    if (v === null || v === undefined) return "—";
    return Number(v).toFixed(digits === undefined ? 0 : digits);
  }

  function fmtDate(iso) {
    if (!iso) return "—";
    try { return new Date(iso).toLocaleString(); } catch (e) { return iso; }
  }

  var VERDICT_LABELS = { pass: "Pass", watch: "Watch", suspect: "Suspect", noise: "Noise", likely_eb: "Likely Eclipsing Binary", POTENTIAL: "Potential Exoplanet Identified" };
  var VERDICT_DEFINITIONS = {
    pass: "Passes vetting checks.",
    watch: "Plausible transit shape, passes basic checks, not yet vetted.",
    suspect: "Signal present but depth/shape/odd-even inconsistent - likely false positive.",
    likely_eb: "Two stars eclipsing each other - too deep, V-shaped, or odd/even transits differ.",
    noise: "No credible signal.",
    KEEP: "Survived full vetting - ping-worthy candidate.",
    UNCERTAIN: "Vetting inconclusive - needs more data or follow-up.",
    REJECT: "Failed vetting - false positive.",
    POTENTIAL: "FPP < 0.05, NFPP < 0.01, depth > 800 ppm, radius 1-4.5 Rearth, shape gate pass, centroid on-target."
  };
  var VERDICT_NEXT_STEPS = {
    pass: "Section-5 vetting, then centroid + TRICERATOPS FPP and TOI/CTOI/SPOC catalog check; flag Sonam only if FPP < 0.05, NFPP < 0.01, depth > 800 ppm, radius 1-4.5 Rearth.",
    watch: "Held; re-vetted if the signal strengthens or new sectors arrive. No action now.",
    suspect: "No follow-up unless new data arrives.",
    likely_eb: "Rejected; no follow-up.",
    noise: "Discarded.",
    KEEP: "Centroid + TRICERATOPS FPP and TOI/CTOI/SPOC catalog check; flag Sonam only if FPP < 0.05, NFPP < 0.01, depth > 800 ppm, radius 1-4.5 Rearth.",
    UNCERTAIN: "Centroid + TRICERATOPS FPP and TOI/CTOI/SPOC catalog check; flag Sonam only if FPP < 0.05, NFPP < 0.01, depth > 800 ppm, radius 1-4.5 Rearth.",
    REJECT: "No follow-up.",
    POTENTIAL: "Automatic deep check runs immediately (free/local/catalog); spend or submission only with Sonam."
  };

  function pill(text, cls) {
    var label = VERDICT_LABELS[text] || text;
    var s = el("span", "pill " + (cls || text.toLowerCase().replace(/[^a-z_]/g, "")), label);
    return s;
  }

  function candidateCard(c) {
    var card = el("div", "cand");
    var h = el("h3");
    var a = document.createElement("a");
    a.href = "https://exofop.ipac.caltech.edu/tess/target.php?id=" + c.tic;
    a.textContent = "TIC " + c.tic;
    a.target = "_blank";
    a.rel = "noopener";
    h.appendChild(a);
    card.appendChild(h);
    var verdict = c.vetting_verdict || c.verdict || "";
    if (verdict) card.appendChild(pill(verdict));
    var nums = el("div", "nums",
      "P " + fmtNum(c.period_days, 4) + " d · depth " + fmtNum(c.depth_ppm) + " ppm · " +
      "dur " + fmtNum(c.duration_hours, 2) + " h · SNR " + fmtNum(c.combined_snr, 1) +
      " · " + (c.n_sectors || "?") + " sectors");
    card.appendChild(nums);
    if (c.odd_even_ratio !== undefined && c.odd_even_ratio !== null ||
        c.per_sector_depth_ratio !== undefined && c.per_sector_depth_ratio !== null) {
      card.appendChild(el("div", "nums",
        "odd/even " + fmtNum(c.odd_even_ratio, 2) +
        " · depth ratio " + fmtNum(c.per_sector_depth_ratio, 2)));
    }
    if (c.fold_plot) {
      var img = document.createElement("img");
      img.src = c.fold_plot;
      img.alt = "Phase-fold plot for TIC " + c.tic;
      img.loading = "lazy";
      card.appendChild(img);
    }
    if (c.vetting_reasons && c.vetting_reasons.length) {
      card.appendChild(el("div", "note", c.vetting_reasons.join("; ")));
    }
    if (c.note) card.appendChild(el("div", "note", c.note));
    if (c.why_ping_worthy) card.appendChild(el("div", "note", c.why_ping_worthy));
    return card;
  }

  function render(data) {
    ["status-cards", "alerts", "latest-batch", "recent", "potential"].forEach(function (id) {
      document.getElementById(id).innerHTML = "";
    });
    document.getElementById("loading").style.display = "none";
    document.getElementById("content").style.display = "";
    document.getElementById("generated").textContent =
      "Data as of " + fmtDate(data.generated) + ".";

    var status = data.status || {};
    var cards = document.getElementById("status-cards");
    var pipelineValue = status.current_state || "—";
    var pipelineSub = "";
    if (status.current_state === "running" && status.progress_total) {
      pipelineValue += " — " + fmtNum(status.progress_done || 0) + "/" +
        fmtNum(status.progress_total) + " stars";
      if (status.run_id) pipelineSub = "run " + status.run_id;
    }
    var defs = [
      ["Pipeline", pipelineValue, pipelineSub],
      ["Queue depth", fmtNum(data.queue_depth), "stars waiting"],
      ["Stars searched", fmtNum(data.stars_searched_total), "total"],
      ["Runs completed", fmtNum(data.runs_completed), "batches"],
      ["Potential Exoplanet Identified", fmtNum((data.potential_exoplanets || {}).count || 0), "FPP<0.05, NFPP<0.01, >800ppm, 1-4.5 Rearth, shape+centroid pass"],
      ["Ping-worthy", fmtNum((data.alerts || []).length), "candidates"],
      ["Last run", fmtDate(status.last_run_finished), "finished"],
    ];
    defs.forEach(function (d) {
      var card = el("div", "card");
      card.appendChild(el("div", "label", d[0]));
      card.appendChild(el("div", "value", d[1]));
      if (d[2]) card.appendChild(el("div", "sub", d[2]));
      cards.appendChild(card);
    });
    if (status.last_error) {
      var err = el("div", "empty", "Last error: " + status.last_error);
      err.style.borderColor = "var(--red)";
      cards.appendChild(err);
    }

    var potBox = document.getElementById("potential");
    var pot = data.potential_exoplanets || {count: 0, candidates: []};
    if (!pot.count) {
      potBox.appendChild(el("div", "empty",
        "0 so far. Entry needs FPP < 0.05, NFPP < 0.01, depth > 800 ppm, radius 1-4.5 Rearth, " +
        "harmonic shape gate pass (a1-a12 + negative-secondary, " +
        "added Dec 20 after pulsator-alias kills), and centroid " +
        "on-target. When one qualifies, " +
        "automatic deep testing runs immediately; spend or submission " +
        "still needs Sonam."));
    } else {
      var pgrid = el("div", "grid");
      (pot.candidates || []).forEach(function (c) {
        pgrid.appendChild(candidateCard({tic: c.tic,
          period_days: c.period_days, depth_ppm: c.depth_ppm,
          vetting_verdict: "POTENTIAL",
          note: "FPP " + fmtNum(c.fpp, 3) + " - centroid " +
            c.centroid_verdict + " - auto deep check: " +
            ((c.auto_deep_check || {}).status || "pending")}));
      });
      potBox.appendChild(pgrid);
    }
    var alertsBox = document.getElementById("alerts");
    var alerts = data.alerts || [];
    if (!alerts.length) {
      alertsBox.appendChild(el("div", "empty",
        "No ping-worthy candidates yet. That is the normal outcome — a clean run is a pass, " +
        "not a failure. When vetting survives every check (or an UNCERTAIN candidate has " +
        "strong numbers), it will appear here."));
    } else {
      var grid = el("div", "grid");
      alerts.forEach(function (a) { grid.appendChild(candidateCard(a)); });
      alertsBox.appendChild(grid);
    }

    var lb = document.getElementById("latest-batch");
    var batch = data.latest_batch;
    if (!data.cumulative_verdict_counts && !batch) {
      lb.appendChild(el("div", "empty", "No batch has run yet."));
    } else {
      var counts = data.cumulative_verdict_counts || {};
      var table = document.createElement("table");
      var thead = document.createElement("thead");
      var tr = document.createElement("tr");
      ["Verdict", "All-time", "Definition", "Next step"].forEach(function (h) { tr.appendChild(el("th", null, h)); });
      thead.appendChild(tr);
      table.appendChild(thead);
      var tbody = document.createElement("tbody");
      ["pass","watch","suspect","likely_eb","noise"].concat(Object.keys(counts).filter(function(k){return ["pass","watch","suspect","likely_eb","noise"].indexOf(k)===-1;}).sort()).forEach(function (k) {
        var row = document.createElement("tr");
        var td1 = document.createElement("td");
        td1.appendChild(pill(k));
        row.appendChild(td1);
        row.appendChild(el("td", null, fmtNum(counts[k] || 0)));
        row.appendChild(el("td", null, VERDICT_DEFINITIONS[k] || ""));
        row.appendChild(el("td", null, VERDICT_NEXT_STEPS[k] || ""));
        tbody.appendChild(row);
      });
      table.appendChild(tbody);
      lb.appendChild(table);
      var vetting = data.cumulative_vetting_verdict_counts || {};
      if (Object.keys(vetting).length) {
        var vtable = document.createElement("table");
        var vthead = document.createElement("thead");
        var vtr = document.createElement("tr");
        ["Vetting verdict", "All-time", "Definition", "Next step"].forEach(function (h) { vtr.appendChild(el("th", null, h)); });
        vthead.appendChild(vtr); vtable.appendChild(vthead);
        var vtbody = document.createElement("tbody");
        ["POTENTIAL","KEEP","UNCERTAIN","REJECT"].forEach(function (k) {
          var vrow = document.createElement("tr");
          var vtd = document.createElement("td"); vtd.appendChild(pill(k)); vrow.appendChild(vtd);
          var vcount = k === "POTENTIAL" ? ((data.potential_exoplanets || {}).count || 0) : (vetting[k] || 0);
          vrow.appendChild(el("td", null, fmtNum(vcount)));
          vrow.appendChild(el("td", null, VERDICT_DEFINITIONS[k] || ""));
          vrow.appendChild(el("td", null, VERDICT_NEXT_STEPS[k] || ""));
          vtbody.appendChild(vrow);
        });
        vtable.appendChild(vtbody); lb.appendChild(vtable);
      }
      var meta = el("p", null, "All-time: " + fmtNum(data.stars_searched_total) + " stars searched, " + fmtNum(data.cumulative_n_vetted) + " vetted" + (data.cumulative_fetch_failed ? ", " + fmtNum(data.cumulative_fetch_failed) + " fetch failures excluded (never searched)" : "") + ".");
      meta.style.color = "var(--muted)";
      meta.style.fontSize = "13px";
      lb.appendChild(meta);
    }

    var recent = document.getElementById("recent");
    var cands = data.recent_candidates || [];
    if (!cands.length) {
      recent.appendChild(el("div", "empty", "No candidates from the latest run."));
    } else {
      cands.forEach(function (c) { recent.appendChild(candidateCard(c)); });
    }
  }

  var lastGenerated = null;
  function load() {
    fetch("data.json", { cache: "no-store" })
      .then(function (r) {
        if (!r.ok) throw new Error("data.json not found (HTTP " + r.status + ")");
        return r.json();
      })
      .then(function (data) {
        if (data.generated !== lastGenerated) {
          lastGenerated = data.generated;
          render(data);
        }
      })
      .catch(function (err) {
        if (!lastGenerated) {
          document.getElementById("loading").textContent =
            "Could not load data.json: " + err.message +
            " — the site updates after the pipeline's next run.";
        }
      });
  }
  load();
  setInterval(load, 60000);
})();
