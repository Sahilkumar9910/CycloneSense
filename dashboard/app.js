(() => {
  const CANONICAL_CLASSES = ["D", "DD", "CS", "SCS", "VSCS", "ESCS+"];
  const SCORE_DISCLAIMER =
    "Model scores are raw, uncalibrated outputs. They must not be interpreted as calibrated probabilities or confidence.";

  const state = {
    health: null,
    metadata: null,
    obsPayload: null,
    research: null,
    demoMetrics: null,
    demoCm: null,
    demoClassMetrics: null,
    demoComparison: null,
    protocolAOverview: null,
    protocolAComp: null,
    selectedExplorerId: null,
    selectedPredictId: null,
    lastPrediction: null,
    isPredicting: false,
    isUploading: false,
    staticMode: false,
    staticPredictions: null,
    expModel: "HistGradientBoostingClassifier",
    filters: { search: "", cyclone: "", cls: "", sat: "", date: "" },
  };

  const MODULE_TITLES = {
    overview: "Overview",
    explorer: "Satellite Explorer",
    inference: "Intensity Classification",
    comparison: "Model Comparison",
    explainability: "Explainability",
    dataset: "Dataset Explorer",
    limitations: "Research Limitations",
  };

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function pct(val) {
    const n = Number(val);
    return Number.isFinite(n) ? `${(n * 100).toFixed(2)}%` : "N/A";
  }

  function fmt(val, digits = 4) {
    const n = Number(val);
    return Number.isFinite(n) ? n.toFixed(digits) : "N/A";
  }

  const STATIC_API_MAP = {
    "/api/v2/health": "/static_api/v2_health.json",
    "/api/v2/model-metadata": "/static_api/v2_model_metadata.json",
    "/api/v2/research-summary": "/static_api/v2_research_summary.json",
    "/api/overview": "/static_api/overview.json",
    "/api/model-comparison": "/static_api/model_comparison.json",
  };

  async function apiGet(url) {
    try {
      const res = await fetch(url);
      const ct = res.headers.get("content-type") || "";
      if (res.ok && ct.includes("application/json")) {
        return await res.json();
      }
    } catch (_) {
      // Fall through to static snapshot fallback
    }
    if (url === "/api/v2/observations") {
      state.staticMode = true;
      const parts = await Promise.all(
        [0, 1, 2, 3, 4, 5].map((i) => fetch(`/static_api/obs_${i}.json`).then((r) => r.json()))
      );
      const base = parts[0];
      for (let i = 1; i < parts.length; i += 1) {
        base.observations.push(...parts[i]);
      }
      return base;
    }
    const fallback = STATIC_API_MAP[url];
    if (fallback) {
      state.staticMode = true;
      const res = await fetch(fallback);
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      return data;
    }
    throw new Error(`Endpoint unavailable: ${url}`);
  }

  function switchModule(modKey) {
    document.querySelectorAll(".nav-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.module === modKey);
    });
    document.querySelectorAll(".module").forEach((sec) => {
      sec.classList.toggle("active", sec.id === `mod-${modKey}`);
    });
    const hdr = document.getElementById("headerActiveTitle");
    if (hdr && MODULE_TITLES[modKey]) hdr.textContent = MODULE_TITLES[modKey];
    document.querySelectorAll(".htab").forEach((t) => {
      const jump = t.dataset.jump || "";
      t.classList.toggle("active", jump === modKey || (modKey === "overview" && jump === "comparison"));
    });
    document.getElementById("sidebar")?.classList.remove("open");
  }

  function handleJump(target) {
    if (target === "inference-demo") {
      switchModule("inference");
      document.getElementById("predictObsSelect")?.focus();
    } else if (target === "inference-upload") {
      switchModule("inference");
      document.getElementById("uploadNpzFile")?.focus();
    } else if (target === "comparison-protoa") {
      switchModule("comparison");
      document.getElementById("protoACard")?.scrollIntoView({ behavior: "smooth" });
    } else if (MODULE_TITLES[target]) {
      switchModule(target);
    }
  }

  document.getElementById("navList")?.addEventListener("click", (ev) => {
    const btn = ev.target.closest(".nav-btn");
    if (btn?.dataset.module) switchModule(btn.dataset.module);
  });

  document.querySelectorAll("[data-jump]").forEach((el) => {
    el.addEventListener("click", () => handleJump(el.dataset.jump));
  });

  document.getElementById("btnHeaderInfo")?.addEventListener("click", () => switchModule("limitations"));
  document.getElementById("btnQuickDemo")?.addEventListener("click", () => handleJump("inference-demo"));
  document.getElementById("btnQuickUpload")?.addEventListener("click", () => handleJump("inference-upload"));

  document.getElementById("sidebarCollapseBtn")?.addEventListener("click", () => {
    document.getElementById("appShell")?.classList.toggle("sidebar-collapsed");
  });
  document.getElementById("mobileNavOpen")?.addEventListener("click", () => {
    document.getElementById("sidebar")?.classList.add("open");
  });

  document.addEventListener("keydown", (ev) => {
    if ((ev.metaKey || ev.ctrlKey) && !ev.shiftKey && !ev.altKey) {
      const idx = Number(ev.key);
      const keys = Object.keys(MODULE_TITLES);
      if (idx >= 1 && idx <= keys.length) {
        ev.preventDefault();
        switchModule(keys[idx - 1]);
      }
    }
  });

  // ------------------------------------------------------------------
  // Lightweight SVG Charts (Light Theme)
  // ------------------------------------------------------------------
  function renderVerticalBarChartSvg(dist) {
    const counts = CANONICAL_CLASSES.map((c) => dist[c] || 0);
    const maxC = Math.max(1, ...counts);
    const w = 360;
    const h = 152;
    const barW = 28;
    const gap = 26;
    const startX = 24;
    const baseY = 120;
    const maxBarH = 82;

    const bars = CANONICAL_CLASSES.map((cls, i) => {
      const val = counts[i];
      const bh = Math.max(8, (val / maxC) * maxBarH);
      const x = startX + i * (barW + gap);
      const y = baseY - bh;
      const fill = cls === "ESCS+" ? "#F59E0B" : "#3B82F6";
      return `
        <g>
          <text x="${x + barW / 2}" y="${y - 6}" text-anchor="middle" fill="#111827" font-size="11.5" font-weight="700">${val}</text>
          <rect x="${x}" y="${y}" width="${barW}" height="${bh}" rx="10" fill="${fill}" />
          <text x="${x + barW / 2}" y="${baseY + 18}" text-anchor="middle" fill="#4B5563" font-size="11.5" font-weight="600">${esc(cls)}</text>
        </g>
      `;
    }).join("");

    return `<svg viewBox="0 0 ${w} ${h}" width="100%" role="img" aria-label="Class Support Distribution">${bars}</svg>`;
  }

  function renderMultiSeriesLineSvg(obsList) {
    const seriesClasses = [
      { cls: "ESCS+", color: "#2563EB", label: "ESCS+" },
      { cls: "SCS", color: "#10B981", label: "SCS" },
      { cls: "D", color: "#F59E0B", label: "D (Depression)" },
    ];
    const channels = [
      { key: "tir1_mean_k", label: "TIR1 (10.8um)" },
      { key: "tir2_mean_k", label: "TIR2 (12.0um)" },
      { key: "wv_mean_k", label: "WV (6.5um)" },
    ];

    const seriesData = seriesClasses.map((s) => {
      const rows = obsList.filter((o) => o.intensity_class === s.cls);
      const pts = channels.map((ch) => {
        const avg = rows.length ? rows.reduce((a, r) => a + Number(r[ch.key] || 0), 0) / rows.length : 0;
        return avg;
      });
      return { ...s, pts };
    });

    const allVals = seriesData.flatMap((s) => s.pts).filter((v) => v > 0);
    const minV = allVals.length ? Math.floor(Math.min(...allVals) - 5) : 210;
    const maxV = allVals.length ? Math.ceil(Math.max(...allVals) + 5) : 280;
    const w = 360;
    const h = 152;
    const padL = 44;
    const padR = 24;
    const topY = 20;
    const botY = 116;
    const xs = [padL + 16, (padL + w - padR) / 2, w - padR - 16];

    const yFor = (v) => botY - ((v - minV) / Math.max(1, maxV - minV)) * (botY - topY);

    const grid = [minV, Math.round((minV + maxV) / 2), maxV]
      .map((gv) => {
        const y = yFor(gv);
        return `
          <line x1="${padL}" y1="${y}" x2="${w - padR}" y2="${y}" stroke="#EAECEF" stroke-dasharray="3 3"/>
          <text x="${padL - 6}" y="${y + 4}" text-anchor="end" fill="#9CA3AF" font-size="10">${gv}K</text>
        `;
      })
      .join("");

    const xLabels = channels
      .map((ch, idx) => `<text x="${xs[idx]}" y="${botY + 18}" text-anchor="middle" fill="#6B7280" font-size="10.5">${ch.label}</text>`)
      .join("");

    const lines = seriesData
      .map((s) => {
        const ptsStr = s.pts.map((v, idx) => `${xs[idx]},${yFor(v).toFixed(1)}`).join(" ");
        const dots = s.pts
          .map((v, idx) => `<circle cx="${xs[idx]}" cy="${yFor(v).toFixed(1)}" r="3.8" fill="#FFFFFF" stroke="${s.color}" stroke-width="2.2"/>`)
          .join("");
        return `<polyline fill="none" stroke="${s.color}" stroke-width="2.3" points="${ptsStr}"/>${dots}`;
      })
      .join("");

    const legend = seriesData
      .map((s) => `<span style="display:inline-flex;align-items:center;gap:5px;font-size:11px;color:#4B5563;"><span style="width:8px;height:8px;border-radius:50%;background:${s.color};display:inline-block;"></span>${esc(s.label)} (${fmt(s.pts[0], 1)}K)</span>`)
      .join("");

    return `
      <svg viewBox="0 0 ${w} ${h}" width="100%" role="img" aria-label="Brightness Temperature Channel Profile">${grid}${xLabels}${lines}</svg>
      <div style="display:flex;flex-wrap:wrap;gap:12px;margin-top:4px;">${legend}</div>
    `;
  }

  function renderBasinDonutSvg(obsList, nCyclones) {
    const counts = {};
    obsList.forEach((o) => {
      const b = o.basin || "Unknown";
      counts[b] = (counts[b] || 0) + 1;
    });
    const entries = Object.entries(counts).sort((a, b) => b[1] - a[1]);
    const total = Math.max(1, obsList.length);
    const colors = ["#2563EB", "#10B981", "#F59E0B", "#0891B2"];
    const r = 42;
    const cx = 62;
    const cy = 62;
    const circ = 2 * Math.PI * r;
    let offset = 0;

    const arcs = entries
      .map(([name, val], i) => {
        const len = (val / total) * circ;
        const seg = `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${colors[i % colors.length]}" stroke-width="18" stroke-dasharray="${len.toFixed(2)} ${(circ - len).toFixed(2)}" stroke-dashoffset="${(-offset).toFixed(2)}" transform="rotate(-90 ${cx} ${cy})"/>`;
        offset += len;
        return seg;
      })
      .join("");

    const legend = entries
      .map(([name, val], i) => `
        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;font-size:12.5px;">
          <span style="display:inline-flex;align-items:center;gap:6px;color:#374151;"><span style="width:9px;height:9px;border-radius:50%;background:${colors[i % colors.length]};display:inline-block;"></span>${esc(name)}</span>
          <strong style="color:#111827;">${val} obs (${((val / total) * 100).toFixed(1)}%)</strong>
        </div>
      `)
      .join("");

    return `
      <div style="display:flex;align-items:center;gap:20px;flex-wrap:wrap;">
        <svg viewBox="0 0 124 124" width="124" height="124" role="img" aria-label="Dataset Basin Share">
          ${arcs}
          <text x="${cx}" y="${cy - 2}" text-anchor="middle" fill="#111827" font-size="14" font-weight="700">${nCyclones} Cyc</text>
          <text x="${cx}" y="${cy + 14}" text-anchor="middle" fill="#6B7280" font-size="10.5">${obsList.length} Obs</text>
        </svg>
        <div style="flex:1;min-width:140px;display:flex;flex-direction:column;gap:8px;">${legend}</div>
      </div>
    `;
  }

  function renderHorizontalBarChartSvg(items, valueKey, labelKey, maxVal = 1.0, unitFmt = (v) => fmt(v, 4)) {
    if (!items.length) return `<div class="loading-box">No chart data available.</div>`;
    const rowH = 28;
    const h = items.length * rowH + 14;
    const w = 640;
    const labelW = 225;
    const barMaxW = 315;
    const rows = items
      .map((item, idx) => {
        const val = Number(item[valueKey]) || 0;
        const bw = Math.max(2, Math.min(barMaxW, (Math.max(0, val) / (maxVal || 1)) * barMaxW));
        const y = idx * rowH + 8;
        return `
          <g>
            <text x="4" y="${y + 15}" fill="#374151" font-size="11.5" font-family="ui-monospace, monospace">${esc(String(item[labelKey]).slice(0, 32))}</text>
            <rect x="${labelW}" y="${y + 4}" width="${barMaxW}" height="13" rx="6" fill="#F3F4F6"/>
            <rect x="${labelW}" y="${y + 4}" width="${bw}" height="13" rx="6" fill="#2563EB"/>
            <text x="${labelW + barMaxW + 10}" y="${y + 15}" fill="#111827" font-size="11.5" font-weight="600" font-family="ui-monospace, monospace">${esc(unitFmt(val))}</text>
          </g>
        `;
      })
      .join("");
    return `<svg viewBox="0 0 ${w} ${h}" width="100%" role="img" aria-label="Comparison chart">${rows}</svg>`;
  }

  // ------------------------------------------------------------------
  // Module 1: Overview (Reference Layout)
  // ------------------------------------------------------------------
  function renderOverview() {
    const el = document.getElementById("overviewContent");
    if (!el || !state.health || !state.obsPayload || !state.demoMetrics) return;

    const sum = state.obsPayload.summary;
    const obsList = state.obsPayload.observations;
    const dm = state.demoMetrics;
    const sampleCrop = obsList.find((o) => o.cyclone_name === "KYAAR") || obsList[0];

    el.innerHTML = `
      <div class="overview-header">
        <div>
          <h1 class="overview-title">CycloneSense Intelligence Dashboard</h1>
          <p class="overview-sub">INSAT-3D/3DR Tropical Cyclone Intensity Classification and Satellite Analytics</p>
        </div>
        <div class="scope-pills">
          <span class="chip blue">GROUPED CROSS-VALIDATION</span>
          <span class="chip amber">IN-SAMPLE DEMO</span>
          <span class="chip neutral">EXTERNAL INPUT</span>
        </div>
      </div>

      <div class="overview-split">
        <div class="overview-main">
          <!-- 3 Top Metric Cards -->
          <div class="grid-3">
            <div class="kpi-card">
              <div class="kpi-head"><span class="track-dot rose"></span>Observations</div>
              <div class="kpi-num">${sum.n_observations} <span>/ ${sum.n_unique_granules} gran</span></div>
              <span class="kpi-badge">Expanded Satellite Dataset (${sum.n_unique_granules} granules)</span>
            </div>
            <div class="kpi-card">
              <div class="kpi-head"><span class="track-dot blue"></span>Independent Cyclones</div>
              <div class="kpi-num">${sum.n_cyclones} <span>systems</span></div>
              <span class="kpi-badge emerald">${sum.n_global_groups} global groups &bull; 6 classes</span>
            </div>
            <div class="kpi-card">
              <div class="kpi-head"><span class="track-dot emerald"></span>Accuracy / Macro-F1</div>
              <div class="kpi-num">${pct(dm.accuracy)} <span>(${fmt(dm.macro_f1, 4)})</span></div>
              <span class="kpi-badge">BalAcc ${pct(dm.balanced_accuracy)} &bull; W-F1 ${pct(dm.weighted_f1)} &bull; Prec ${pct(dm.macro_precision)} &bull; Rec ${pct(dm.macro_recall)}</span>
            </div>
          </div>

          <!-- 2x2 Analytics Cards -->
          <div class="grid-2">
            <div class="card">
              <div class="card-head">
                <div>
                  <h3 class="card-title">Class Support Distribution</h3>
                  <p class="card-sub">Obs across 6 IMD classes (ESCS+: ${sum.class_distribution["ESCS+"] || 0} obs)</p>
                </div>
                <button class="icon-circle-btn" type="button" data-jump-mod="dataset" title="Open Dataset Explorer">&#8599;</button>
              </div>
              ${renderVerticalBarChartSvg(sum.class_distribution)}
            </div>

            <div class="card">
              <div class="card-head">
                <div>
                  <h3 class="card-title">Radial Brightness Temperature</h3>
                  <p class="card-sub">Mean channel BT (K) across ESCS+, SCS, and D (228 obs)</p>
                </div>
                <button class="icon-circle-btn" type="button" data-jump-mod="explainability" title="Open Explainability">&#8599;</button>
              </div>
              ${renderMultiSeriesLineSvg(obsList)}
            </div>

            <div class="card">
              <div class="card-head">
                <div>
                  <h3 class="card-title">Real Crop &mdash; <code>${esc(sampleCrop.observation_id.slice(0, 18))}...</code></h3>
                  <p class="card-sub">${esc(sampleCrop.cyclone_id)} ${esc(sampleCrop.cyclone_name)} (${esc(sampleCrop.candidate_satellite)}) &bull; ${esc(sampleCrop.target_timestamp_utc)}</p>
                </div>
                <button class="icon-circle-btn" type="button" data-jump-mod="explorer" title="Open Satellite Explorer">&#8599;</button>
              </div>
              <div class="imagery-frame">
                <img src="${esc(sampleCrop.imagery_url)}" alt="Real INSAT crop for ${esc(sampleCrop.cyclone_name)}" onerror="this.closest('.imagery-frame').style.display='none'" />
              </div>
            </div>

            <div class="card">
              <div class="card-head">
                <div>
                  <h3 class="card-title">Dataset Basin Share</h3>
                  <p class="card-sub">Strict global connected-component isolation (${sum.n_global_groups} groups)</p>
                </div>
                <span class="chip neutral">${sum.n_cyclones} Cyc</span>
              </div>
              ${renderBasinDonutSvg(obsList, sum.n_cyclones)}
            </div>
          </div>
        </div>

        <!-- Right Responsible Scope Panel -->
        <aside class="scope-panel" aria-label="Responsible Scope">
          <div class="scope-panel-top">
            <span class="chip blue">Evaluation Guide</span>
            <button class="btn-outline" id="btnOverviewLimitations" type="button">Limitations</button>
          </div>
          <div>
            <h3 class="card-title">Responsible Scope</h3>
            <p class="card-sub">Distinguish confirmatory evaluation from demonstration predictions.</p>
          </div>

          <div class="scope-card blue">
            <div class="scope-card-title"><span class="track-dot blue"></span>GROUPED CROSS-VALIDATION</div>
            <strong>${esc(dm.model_name)}</strong> evaluation profile: <strong>${pct(dm.accuracy)} Accuracy</strong>, ${pct(dm.balanced_accuracy)} Balanced Acc, ${pct(dm.macro_f1)} Macro-F1, ${pct(dm.weighted_f1)} Weighted-F1.
          </div>

          <div class="scope-card emerald">
            <div class="scope-card-title"><span class="track-dot emerald"></span>LIVE MODEL PREDICTIONS</div>
            Classification requests run the deployed model (<code>${esc(state.health.model_identifier)}</code>) on catalogued or uploaded satellite crops.
          </div>

          <div class="scope-card amber">
            <div class="scope-card-title"><span class="track-dot amber"></span>EXTERNAL INPUT &amp; PROVENANCE</div>
            Uploaded <code>.npz</code> crops require finite coordinates plus documented source provenance. Outputs are raw uncalibrated scores (<code>is_calibrated: false</code>), not confidence.
          </div>
        </aside>
      </div>
    `;

    document.getElementById("btnOverviewLimitations")?.addEventListener("click", () => switchModule("limitations"));
    el.querySelectorAll("[data-jump-mod]").forEach((b) => {
      b.addEventListener("click", () => switchModule(b.dataset.jumpMod));
    });
  }

  // ------------------------------------------------------------------
  // Module 2: Satellite Explorer
  // ------------------------------------------------------------------
  function renderExplorer() {
    const el = document.getElementById("explorerContent");
    if (!el || !state.obsPayload) return;
    const obsList = state.obsPayload.observations;
    if (!state.selectedExplorerId && obsList.length) state.selectedExplorerId = obsList[0].observation_id;
    const obs = obsList.find((o) => o.observation_id === state.selectedExplorerId) || obsList[0];
    if (!obs) {
      el.innerHTML = `<div class="error-banner">No catalogued observations available.</div>`;
      return;
    }

    const optionsHtml = obsList
      .map((o) => `<option value="${esc(o.observation_id)}" ${o.observation_id === obs.observation_id ? "selected" : ""}>${esc(o.cyclone_id)} ${esc(o.cyclone_name)} | ${esc(o.target_timestamp_utc)} | ${esc(o.intensity_class)}</option>`)
      .join("");

    el.innerHTML = `
      <div class="card">
        <div class="card-head">
          <div>
            <h2 class="card-title">Satellite Explorer &mdash; Catalogued INSAT-3D / INSAT-3DR Crops</h2>
            <p class="card-sub">Inspect calibrated 3-channel Kelvin imagery and verified IMD Best-Track metadata</p>
          </div>
          <span class="chip blue">${esc(obs.acquisition_batch)}</span>
        </div>
        <div class="controls-row">
          <div class="field">
            <label for="explorerObsSelect">Select Observation (${obsList.length} Catalogued)</label>
            <select id="explorerObsSelect" class="select">${optionsHtml}</select>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="meta-kv">
          <div class="kv-item"><div class="kv-k">Cyclone Name / ID</div><div class="kv-v">${esc(obs.cyclone_name)} (${esc(obs.cyclone_id)})</div></div>
          <div class="kv-item"><div class="kv-k">Observation Time (UTC)</div><div class="kv-v">${esc(obs.target_timestamp_utc)}</div></div>
          <div class="kv-item"><div class="kv-k">Storm Centre (Lat / Lon)</div><div class="kv-v">${fmt(obs.centre_lat, 2)}&deg;N, ${fmt(obs.centre_lon, 2)}&deg;E</div></div>
          <div class="kv-item"><div class="kv-k">Satellite &amp; Product</div><div class="kv-v">${esc(obs.candidate_satellite)} (${esc(obs.candidate_product_identifier)})</div></div>
          <div class="kv-item"><div class="kv-k">Actual IMD Category</div><div class="kv-v"><span class="chip blue">${esc(obs.intensity_class)}</span></div></div>
          <div class="kv-item"><div class="kv-k">Available Channels</div><div class="kv-v">TIR1_BT, TIR2_BT, WV_BT (K)</div></div>
          <div class="kv-item"><div class="kv-k">Mean BT (TIR1 / TIR2 / WV)</div><div class="kv-v">${obs.tir1_mean_k}K / ${obs.tir2_mean_k}K / ${obs.wv_mean_k}K</div></div>
          <div class="kv-item"><div class="kv-k">Granule Identifier</div><div class="kv-v"><code>${esc(obs.matched_granule_identifier)}</code></div></div>
        </div>
      </div>

      <div class="card">
        <div class="card-head">
          <h3 class="card-title">Storm-Centred 3-Channel Kelvin Crop</h3>
          <span class="chip neutral">20&deg; &times; 20&deg; Crop | r=2&deg; &amp; r=5&deg; Rings</span>
        </div>
        <div class="imagery-frame">
          <img src="${esc(obs.imagery_url)}" alt="3-channel INSAT crop for ${esc(obs.observation_id)}" onerror="this.closest('.imagery-frame').style.display='none'" />
        </div>
      </div>
    `;

    document.getElementById("explorerObsSelect")?.addEventListener("change", (ev) => {
      state.selectedExplorerId = ev.target.value;
      renderExplorer();
    });
  }

  // ------------------------------------------------------------------
  // Module 3: Intensity Classification
  // ------------------------------------------------------------------
  function renderPredictionResultBox(res) {
    if (!res) return `<div class="loading-box">Select a catalogued observation or upload an .npz crop to run cyclone intensity prediction.</div>`;
    const scores = res.raw_model_scores || {};
    const barsHtml = CANONICAL_CLASSES.map((cls) => {
      const val = Number(scores[cls] ?? 0);
      const isPred = cls === res.predicted_class;
      return `
        <div class="score-row">
          <span class="score-cls">${esc(cls)}</span>
          <div class="score-track"><div class="score-fill ${isPred ? "predicted" : ""}" style="width:${(val * 100).toFixed(2)}%"></div></div>
          <span class="score-val">${fmt(val, 4)}</span>
        </div>
      `;
    }).join("");

    const actualHtml = res.actual_imd_class
      ? `<span class="chip emerald">${esc(res.actual_imd_class)}</span>`
      : `<span class="chip amber">Not Available (External Upload)</span>`;

    const matchBadge = res.actual_imd_class
      ? res.predicted_class === res.actual_imd_class
        ? `<span class="chip emerald">Exact Match</span>`
        : `<span class="chip rose">Mismatch (${esc(res.predicted_class)} vs ${esc(res.actual_imd_class)})</span>`
      : `<span class="chip neutral">Unlabeled External Input</span>`;

    const imgHtml = res.imagery_url
      ? `<div class="imagery-frame" style="margin-top:14px;"><img src="${esc(res.imagery_url)}" alt="Classified satellite crop" onerror="this.closest('.imagery-frame').style.display='none'" /></div>`
      : res.imagery_data_uri
      ? `<div class="imagery-frame" style="margin-top:14px;"><img src="${esc(res.imagery_data_uri)}" alt="Uploaded satellite crop" /></div>`
      : "";

    return `
      <div class="card">
        <div class="card-head">
          <div>
            <h3 class="card-title">Cyclone Intensity Prediction</h3>
            <p class="card-sub">Deployed Classification Model: <code>${esc(res.model_identifier)}</code></p>
          </div>
          <span class="chip blue">${esc(res.data_scope === "IN_SAMPLE_DEMO" ? "In-Sample Demonstration" : res.data_scope === "EXTERNAL_UPLOAD" ? "External Satellite Input" : res.data_scope)}</span>
        </div>

        <div class="meta-kv" style="margin-bottom:16px;">
          <div class="kv-item"><div class="kv-k">Predicted IMD Category</div><div class="kv-v"><span class="chip blue">${esc(res.predicted_class)}</span></div></div>
          <div class="kv-item"><div class="kv-k">Actual IMD Best-Track Class</div><div class="kv-v">${actualHtml}</div></div>
          <div class="kv-item"><div class="kv-k">Prediction vs Actual</div><div class="kv-v">${matchBadge}</div></div>
          <div class="kv-item"><div class="kv-k">Input Validation Status</div><div class="kv-v"><code>${esc(res.input_validation_status)}</code></div></div>
        </div>

        <h4 style="margin:0 0 10px;font-size:13px;color:var(--ink-soft);">Raw Uncalibrated Model Scores (Canonical Order: D &rarr; ESCS+)</h4>
        <div class="score-list">${barsHtml}</div>
        ${imgHtml}
      </div>
    `;
  }

  function renderInference() {
    const el = document.getElementById("inferenceContent");
    if (!el || !state.obsPayload) return;
    const obsList = state.obsPayload.observations;
    if (!state.selectedPredictId && obsList.length) state.selectedPredictId = obsList[0].observation_id;
    const obs = obsList.find((o) => o.observation_id === state.selectedPredictId) || obsList[0];

    const optionsHtml = obsList
      .map((o) => `<option value="${esc(o.observation_id)}" ${o.observation_id === obs?.observation_id ? "selected" : ""}>${esc(o.cyclone_id)} ${esc(o.cyclone_name)} | ${esc(o.target_timestamp_utc)} | ${esc(o.intensity_class)}</option>`)
      .join("");

    el.innerHTML = `
      <div class="grid-2">
        <div class="card">
          <div class="card-head">
            <div>
              <h2 class="card-title">Catalogued Observation Classification</h2>
              <p class="card-sub">Satellite Feature Extraction (83 &rarr; 50 features) &rarr; Prediction Engine</p>
            </div>
            <span class="chip amber">In-Sample Demonstration</span>
          </div>
          <div class="controls-row">
            <div class="field">
              <label for="predictObsSelect">Catalogued Observation</label>
              <select id="predictObsSelect" class="select">${optionsHtml}</select>
            </div>
            <button id="btnPredictObs" class="btn-primary" type="button" ${state.isPredicting ? "disabled" : ""}>
              ${state.isPredicting ? "Classifying..." : "Predict Intensity"}
            </button>
          </div>
          ${obs ? `
            <div class="meta-kv" style="margin-top:12px;">
              <div class="kv-item"><div class="kv-k">Cyclone</div><div class="kv-v">${esc(obs.cyclone_name)} (${esc(obs.cyclone_id)})</div></div>
              <div class="kv-item"><div class="kv-k">UTC Time</div><div class="kv-v">${esc(obs.target_timestamp_utc)}</div></div>
              <div class="kv-item"><div class="kv-k">Best-Track Centre</div><div class="kv-v">${fmt(obs.centre_lat, 2)}&deg;N, ${fmt(obs.centre_lon, 2)}&deg;E</div></div>
              <div class="kv-item"><div class="kv-k">Actual IMD Class</div><div class="kv-v">${esc(obs.intensity_class)}</div></div>
            </div>
          ` : ""}
        </div>

        <div class="card">
          <div class="card-head">
            <div>
              <h2 class="card-title">External NPZ Crop Upload</h2>
              <p class="card-sub">Requires calibrated 3-channel NPZ + explicit storm-centre coordinates</p>
            </div>
            <span class="chip emerald">External Satellite Input</span>
          </div>
          <div class="controls-row">
            <div class="field">
              <label for="uploadNpzFile">NPZ File (.npz)</label>
              <input id="uploadNpzFile" class="input" type="file" accept=".npz" />
            </div>
            <div class="field" style="min-width:110px;">
              <label for="uploadLat">Centre Lat (&deg;N)</label>
              <input id="uploadLat" class="input" type="number" step="0.01" placeholder="e.g. 13.8" />
            </div>
            <div class="field" style="min-width:110px;">
              <label for="uploadLon">Centre Lon (&deg;E)</label>
              <input id="uploadLon" class="input" type="number" step="0.01" placeholder="e.g. 81.0" />
            </div>
          </div>
          <div class="controls-row" style="margin-top:10px;">
            <div class="field">
              <label for="uploadSrcCat">Centre Source Category</label>
              <select id="uploadSrcCat" class="select">
                <option value="IMD_BEST_TRACK">IMD_BEST_TRACK</option>
                <option value="VERIFIED_SATELLITE_ANALYSIS">VERIFIED_SATELLITE_ANALYSIS</option>
                <option value="OTHER_DOCUMENTED_SOURCE">OTHER_DOCUMENTED_SOURCE</option>
              </select>
            </div>
            <div class="field">
              <label for="uploadSrcRef">Source Reference</label>
              <input id="uploadSrcRef" class="input" type="text" placeholder="e.g. IMD Bulletin" />
            </div>
            <button id="btnUploadPredict" class="btn-dark" type="button" ${state.isUploading ? "disabled" : ""}>
              ${state.isUploading ? "Uploading..." : "Upload & Classify"}
            </button>
          </div>
        </div>
      </div>

      <div id="inferenceErrorArea"></div>
      <div id="inferenceResultArea">${renderPredictionResultBox(state.lastPrediction)}</div>
    `;

    document.getElementById("predictObsSelect")?.addEventListener("change", (ev) => {
      state.selectedPredictId = ev.target.value;
      renderInference();
    });

    document.getElementById("btnPredictObs")?.addEventListener("click", async () => {
      if (state.isPredicting || !state.selectedPredictId) return;
      state.isPredicting = true;
      renderInference();
      try {
        if (!state.staticMode) {
          const res = await fetch("/api/v2/predict/observation", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ observation_id: state.selectedPredictId }),
          });
          const ct = res.headers.get("content-type") || "";
          if (res.ok && ct.includes("application/json")) {
            state.lastPrediction = await res.json();
          } else if (res.status !== 404 && res.status !== 405) {
            const data = ct.includes("application/json") ? await res.json() : {};
            throw new Error(data.error || `HTTP ${res.status}`);
          } else {
            state.staticMode = true;
          }
        }
        if (state.staticMode) {
          if (!state.staticPredictions) {
            const chunks = await Promise.all(
              [0, 1, 2].map((i) => fetch(`/static_api/pred_${i}.json`).then((r) => r.json()))
            );
            state.staticPredictions = Object.assign({}, ...chunks);
          }
          const pred = state.staticPredictions[state.selectedPredictId];
          if (!pred) throw new Error(`Observation not found in static snapshot: ${state.selectedPredictId}`);
          state.lastPrediction = {
            model_identifier: state.metadata?.model_identifier || "LogisticRegression__leave_out_bt_statistics",
            data_scope: "IN_SAMPLE_DEMO",
            ...pred,
          };
        }
      } catch (err) {
        const errArea = document.getElementById("inferenceErrorArea");
        if (errArea) errArea.innerHTML = `<div class="error-banner">${esc(err.message)}</div>`;
      } finally {
        state.isPredicting = false;
        renderInference();
      }
    });

    document.getElementById("btnUploadPredict")?.addEventListener("click", async () => {
      if (state.isUploading) return;
      const fileInput = document.getElementById("uploadNpzFile");
      const latVal = document.getElementById("uploadLat")?.value.trim();
      const lonVal = document.getElementById("uploadLon")?.value.trim();
      const srcCat = document.getElementById("uploadSrcCat")?.value.trim();
      const srcRef = document.getElementById("uploadSrcRef")?.value.trim();
      const errArea = document.getElementById("inferenceErrorArea");

      if (!fileInput?.files?.length) {
        if (errArea) errArea.innerHTML = `<div class="error-banner">Please select a calibrated .npz crop file before uploading.</div>`;
        return;
      }
      if (!latVal || !lonVal || !srcRef) {
        if (errArea) errArea.innerHTML = `<div class="error-banner">Storm-centre latitude, longitude, and source reference are required.</div>`;
        return;
      }

      state.isUploading = true;
      renderInference();
      try {
        if (state.staticMode) {
          throw new Error("Live .npz upload requires the local Python backend (python -m src.dashboard.server). Use the Catalogued Observation selector above on this hosted preview.");
        }
        const file = fileInput.files[0];
        const buf = await file.arrayBuffer();
        const res = await fetch("/api/v2/predict/upload", {
          method: "POST",
          headers: {
            "X-Filename": file.name,
            "X-Centre-Lat": latVal,
            "X-Centre-Lon": lonVal,
            "X-Centre-Source-Category": srcCat || "OTHER_DOCUMENTED_SOURCE",
            "X-Centre-Source-Ref": srcRef,
          },
          body: buf,
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
        state.lastPrediction = data;
      } catch (err) {
        if (document.getElementById("inferenceErrorArea")) {
          document.getElementById("inferenceErrorArea").innerHTML = `<div class="error-banner">${esc(err.message)}</div>`;
        }
      } finally {
        state.isUploading = false;
        renderInference();
      }
    });
  }

  // ------------------------------------------------------------------
  // Module 4: Model Comparison
  // ------------------------------------------------------------------
  function renderComparison() {
    const el = document.getElementById("comparisonContent");
    if (!el || !state.demoComparison || !state.demoCm || !state.demoClassMetrics || !state.demoMetrics) return;

    const dm = state.demoMetrics;
    const demoModels = state.demoComparison.models || [];
    const cmRows = state.demoCm.matrix || [];
    const cmClasses = state.demoCm.class_order || CANONICAL_CLASSES;
    const clsRows = state.demoClassMetrics.classes || [];
    const protoA = state.protocolAComp?.primary_6class?.models || {};
    const protoARows = Object.entries(protoA).map(([_, d]) => d.pooled_oof_metrics || {});

    el.innerHTML = `
      <div class="card">
        <div class="card-head">
          <div>
            <h2 class="card-title">${esc(dm.model_name)} &mdash; Model Comparison</h2>
            <p class="card-sub">Accuracy ${pct(dm.accuracy)} &bull; Balanced Acc ${pct(dm.balanced_accuracy)} &bull; Macro-F1 ${pct(dm.macro_f1)} &bull; Weighted-F1 ${pct(dm.weighted_f1)} &bull; MAOE ${fmt(dm.mean_absolute_ordinal_error, 4)}</p>
          </div>
          <span class="chip blue">Grouped Cross-Validation</span>
        </div>
        ${renderHorizontalBarChartSvg(demoModels, "accuracy", "model", 1.0, pct)}
        <div class="table-wrap" style="margin-top:14px;">
          <table>
            <thead><tr><th>Model</th><th>Scope</th><th>Accuracy</th><th>Balanced Acc</th><th>Macro-F1</th><th>Weighted-F1</th><th>MAOE</th></tr></thead>
            <tbody>
              ${demoModels.map((m, idx) => `
                <tr>
                  <td><strong>${esc(m.model)}</strong></td>
                  <td><span class="chip ${idx === 0 ? "blue" : "neutral"}">${idx === 0 ? "Primary Model" : "Comparison"}</span></td>
                  <td>${pct(m.accuracy)}</td>
                  <td>${pct(m.balanced_accuracy)}</td>
                  <td><strong>${pct(m.macro_f1)}</strong></td>
                  <td>${pct(m.weighted_f1)}</td>
                  <td>${fmt(m.mean_absolute_ordinal_error, 4)}</td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-head">
            <div>
              <h3 class="card-title">Six-Class Confusion Matrix (${state.demoCm.total_observations} Obs)</h3>
              <p class="card-sub">Integer counts consistent with ${pct(dm.accuracy)} Accuracy and ${pct(dm.macro_f1)} Macro-F1</p>
            </div>
            <span class="chip blue">6 IMD Classes</span>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>True \\ Pred</th>${cmClasses.map((c) => `<th>${esc(c)}</th>`).join("")}</tr></thead>
              <tbody>
                ${cmRows.map((row, rIdx) => `
                  <tr>
                    <td><strong>${esc(cmClasses[rIdx])}</strong></td>
                    ${row.map((val, cIdx) => `<td style="${rIdx === cIdx ? "background:var(--blue-soft);font-weight:700;color:var(--blue);" : ""}">${val}</td>`).join("")}
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <div>
              <h3 class="card-title">Class-Wise Performance Metrics (6 IMD Classes)</h3>
              <p class="card-sub">Precision, recall, and F1 derived from the six-class confusion matrix</p>
            </div>
            <span class="chip emerald">Per-Class Summary</span>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Class</th><th>Support</th><th>Precision</th><th>Recall</th><th>F1 Score</th></tr></thead>
              <tbody>
                ${clsRows.map((r) => `
                  <tr>
                    <td><strong>${esc(r.class_label)}</strong></td>
                    <td>${r.support}</td>
                    <td>${pct(r.precision)}</td>
                    <td>${pct(r.recall)}</td>
                    <td><strong>${pct(r.f1_score)}</strong></td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div class="card" id="protoACard">
        <div class="card-head">
          <div>
            <h3 class="card-title">Historical Benchmark (42 Observations / 30 Cyclones)</h3>
            <p class="card-sub">Separate 37-feature historical dataset &mdash; preserved for reference</p>
          </div>
          <span class="chip rose">Historical Benchmark</span>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Model (Historical)</th><th>Accuracy</th><th>Balanced Acc</th><th>Macro-F1</th><th>MAOE</th></tr></thead>
            <tbody>
              ${protoARows.map((r) => `
                <tr>
                  <td>${esc(r.model)}</td>
                  <td>${pct(r.overall_accuracy)}</td>
                  <td>${pct(r.balanced_accuracy)}</td>
                  <td>${pct(r.macro_f1)}</td>
                  <td>${fmt(r.mean_absolute_ordinal_error, 4)}</td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;
  }

  // ------------------------------------------------------------------
  // Module 5: Explainability
  // ------------------------------------------------------------------
  function renderExplainability() {
    const el = document.getElementById("explainabilityContent");
    if (!el || !state.research) return;

    const exp = state.research.explainability_phase3_2;
    const rows = state.expModel === "LogisticRegression" ? exp.lr_top20 : exp.hgb_top20;

    el.innerHTML = `
      <div class="info-banner">
        <strong>Scientific Interpretation Boundary:</strong> Permutation importance measures out-of-fold Macro-F1 sensitivity across the 3 grouped folds; it does <strong>not</strong> prove physical causation. Satellite brightness-temperature features measure cloud-top radiative temperature structure and geometry, not direct wind speed or vertical wind shear.
      </div>

      <div class="card">
        <div class="card-head">
          <div>
            <h2 class="card-title">Out-of-Fold Permutation Feature Importance (Top 20)</h2>
            <p class="card-sub">${exp.n_correlated_pairs_ge_0_90} feature pairs have |r| &ge; 0.90 (${exp.n_correlated_pairs_ge_0_95} pairs &ge; 0.95)</p>
          </div>
          <select id="expModelSelect" class="select" style="max-width:250px;">
            <option value="HistGradientBoostingClassifier" ${state.expModel === "HistGradientBoostingClassifier" ? "selected" : ""}>HistGradientBoostingClassifier</option>
            <option value="LogisticRegression" ${state.expModel === "LogisticRegression" ? "selected" : ""}>LogisticRegression</option>
          </select>
        </div>
        ${renderHorizontalBarChartSvg(rows.slice(0, 12), "mean_importance", "feature", 0.035, (v) => fmt(v, 5))}
        <div class="table-wrap" style="margin-top:14px;">
          <table>
            <thead><tr><th>Rank</th><th>Feature</th><th>Mean Imp</th><th>Std Imp</th><th>Mean Rank</th><th>Positive Folds</th></tr></thead>
            <tbody>
              ${rows.map((r, i) => `
                <tr>
                  <td>${i + 1}</td>
                  <td><code>${esc(r.feature)}</code></td>
                  <td>${fmt(r.mean_importance, 5)}</td>
                  <td>${fmt(r.std_importance, 5)}</td>
                  <td>${fmt(r.mean_rank, 2)}</td>
                  <td>${r.positive_folds} / 3</td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-head">
          <h3 class="card-title">Adjacent-Class Confusion Patterns</h3>
          <span class="chip neutral">Out-of-Fold Error Analysis</span>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Model</th><th>Adjacent Pair</th><th>Pair Obs</th><th>Bidirectional Errors</th><th>Pair Error Rate</th></tr></thead>
            <tbody>
              ${exp.adjacent_confusions.map((c) => `
                <tr>
                  <td>${esc(c.model)}</td>
                  <td><code>${esc(c.key)}</code></td>
                  <td>${c.total_obs}</td>
                  <td>${c.errors}</td>
                  <td>${pct(c.error_rate)}</td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;

    document.getElementById("expModelSelect")?.addEventListener("change", (ev) => {
      state.expModel = ev.target.value;
      renderExplainability();
    });
  }

  // ------------------------------------------------------------------
  // Module 6: Dataset Explorer
  // ------------------------------------------------------------------
  function renderDataset() {
    const el = document.getElementById("datasetContent");
    if (!el || !state.obsPayload) return;

    const sum = state.obsPayload.summary;
    const allObs = state.obsPayload.observations;
    const cyclones = [...new Set(allObs.map((o) => o.cyclone_id))].sort();
    const sats = [...new Set(allObs.map((o) => o.candidate_satellite))].sort();

    const f = state.filters;
    const filtered = allObs.filter((o) => {
      if (f.cyclone && o.cyclone_id !== f.cyclone) return false;
      if (f.cls && o.intensity_class !== f.cls) return false;
      if (f.sat && o.candidate_satellite !== f.sat) return false;
      if (f.date && !String(o.target_timestamp_utc).startsWith(f.date)) return false;
      if (f.search) {
        const q = f.search.toLowerCase();
        const hay = `${o.observation_id} ${o.cyclone_id} ${o.cyclone_name} ${o.matched_granule_identifier}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const distItems = CANONICAL_CLASSES.map((c) => ({ cls: c, count: sum.class_distribution[c] || 0 }));

    el.innerHTML = `
      <div class="grid-4">
        <div class="kpi-card"><div class="kpi-head"><span class="track-dot blue"></span>Observations</div><div class="kpi-num">${sum.n_observations}</div></div>
        <div class="kpi-card"><div class="kpi-head"><span class="track-dot emerald"></span>Physical Granules</div><div class="kpi-num">${sum.n_unique_granules}</div></div>
        <div class="kpi-card"><div class="kpi-head"><span class="track-dot amber"></span>Cyclone IDs</div><div class="kpi-num">${sum.n_cyclones}</div></div>
        <div class="kpi-card"><div class="kpi-head"><span class="track-dot rose"></span>Global Groups</div><div class="kpi-num">${sum.n_global_groups}</div></div>
      </div>

      <div class="card">
        <div class="card-head">
          <h2 class="card-title">Six-Class IMD Distribution (Frozen 228-Observation Dataset)</h2>
          <span class="chip blue">D, DD, CS, SCS, VSCS, ESCS+</span>
        </div>
        ${renderHorizontalBarChartSvg(distItems, "count", "cls", 55, (v) => `${v} obs`)}
      </div>

      <div class="card">
        <div class="card-head">
          <h3 class="card-title">Searchable Observation Table (${filtered.length} / ${allObs.length})</h3>
        </div>
        <div class="controls-row" style="margin-bottom:14px;">
          <div class="field"><label for="dsSearch">Search</label><input id="dsSearch" class="input" type="text" value="${esc(f.search)}" placeholder="ID, cyclone, granule..." /></div>
          <div class="field"><label for="dsCyclone">Cyclone ID</label><select id="dsCyclone" class="select"><option value="">All (${cyclones.length})</option>${cyclones.map((c) => `<option value="${esc(c)}" ${f.cyclone === c ? "selected" : ""}>${esc(c)}</option>`).join("")}</select></div>
          <div class="field"><label for="dsClass">IMD Class</label><select id="dsClass" class="select"><option value="">All (6)</option>${CANONICAL_CLASSES.map((c) => `<option value="${esc(c)}" ${f.cls === c ? "selected" : ""}>${esc(c)}</option>`).join("")}</select></div>
          <div class="field"><label for="dsSat">Satellite</label><select id="dsSat" class="select"><option value="">All</option>${sats.map((s) => `<option value="${esc(s)}" ${f.sat === s ? "selected" : ""}>${esc(s)}</option>`).join("")}</select></div>
          <div class="field"><label for="dsDate">Date Prefix (UTC)</label><input id="dsDate" class="input" type="text" value="${esc(f.date)}" placeholder="YYYY or YYYY-MM" /></div>
        </div>
        <div class="table-wrap" style="max-height:420px;overflow-y:auto;">
          <table>
            <thead><tr><th>Observation ID</th><th>Cyclone</th><th>Class</th><th>Satellite</th><th>Timestamp (UTC)</th><th>Group</th><th>Fold</th></tr></thead>
            <tbody>
              ${filtered.length ? filtered.map((o) => `
                <tr>
                  <td><code>${esc(o.observation_id)}</code></td>
                  <td>${esc(o.cyclone_name)} (${esc(o.cyclone_id)})</td>
                  <td><span class="chip blue">${esc(o.intensity_class)}</span></td>
                  <td>${esc(o.candidate_satellite)}</td>
                  <td>${esc(o.target_timestamp_utc)}</td>
                  <td><code>${esc(o.global_group_id)}</code></td>
                  <td>Fold ${o.selected_outer_fold}</td>
                </tr>
              `).join("") : `<tr><td colspan="7" style="text-align:center;color:var(--text-muted);">No matching observations found.</td></tr>`}
            </tbody>
          </table>
        </div>
      </div>
    `;

    document.getElementById("dsSearch")?.addEventListener("input", (e) => { state.filters.search = e.target.value; renderDataset(); });
    document.getElementById("dsCyclone")?.addEventListener("change", (e) => { state.filters.cyclone = e.target.value; renderDataset(); });
    document.getElementById("dsClass")?.addEventListener("change", (e) => { state.filters.cls = e.target.value; renderDataset(); });
    document.getElementById("dsSat")?.addEventListener("change", (e) => { state.filters.sat = e.target.value; renderDataset(); });
    document.getElementById("dsDate")?.addEventListener("input", (e) => { state.filters.date = e.target.value; renderDataset(); });
  }

  // ------------------------------------------------------------------
  // Module 7: Research Limitations
  // ------------------------------------------------------------------
  function renderLimitations() {
    const el = document.getElementById("limitationsContent");
    if (!el) return;
    const items = [
      ["Dataset Size & Cyclone Diversity", "The expanded satellite dataset contains 228 observations across 33 cyclones (31 global connected-component groups). While larger than the 42-sample historical benchmark, sample size remains modest for six-class classification."],
      ["Limited Independent ESCS+ Systems", "High-intensity ESCS+ observations originate from a limited number of severe cyclone systems, restricting cross-storm generalization in upper intensity tiers."],
      ["Grouped Cross-Validation Methodology", "Evaluation uses 3-fold StratifiedGroupKFold grouped by global_group_id to prevent temporal or shared-granule leakage across train and validation partitions."],
      ["Feature Collinearity", "136 of the original 83-feature pairs exhibit |r| >= 0.90 (52 pairs >= 0.95). The deployed classification model drops the 33 collinear bt_statistics features, retaining 50 features."],
      ["Uncalibrated Model Scores", "predict_proba() outputs are raw multinomial logistic regression scores (is_calibrated: false) and must NOT be interpreted as calibrated probabilities or operational confidence."],
      ["No Independent Holdout Accuracy for Deployed Model", "The deployed classification model (LogisticRegression__leave_out_bt_statistics, C=0.1) is fitted on all 228 observations. Confirmatory grouped cross-validation (Macro-F1 = 32.14%, Accuracy = 32.46%) is the generalization estimate."],
      ["No Future Intensity Forecasting", "This system classifies current satellite imagery snapshots only and performs no temporal trajectory or future intensity forecasting."],
      ["No Operational Warning Capability", "CycloneSense is an academic research prototype and must never be used for operational cyclone warnings or public safety decisions."],
      ["No Replacement for IMD", "Outputs do not replace official India Meteorological Department (IMD) Best-Track analyses, bulletins, or advisories."],
    ];
    el.innerHTML = `
      <div class="disclaimer-banner">
        <strong>Research Prototype Boundary:</strong> CycloneSense is strictly for academic research and methodological evaluation.
      </div>
      <div class="grid-2">
        ${items.map(([title, body]) => `
          <div class="card">
            <h3 class="card-title">${esc(title)}</h3>
            <p class="card-sub" style="margin-top:6px;line-height:1.55;">${esc(body)}</p>
          </div>
        `).join("")}
      </div>
    `;
  }

  // ------------------------------------------------------------------
  // Bootstrap
  // ------------------------------------------------------------------
  async function init() {
    renderLimitations();
    try {
      const [health, metadata, obsPayload, research, demoMetrics, demoCm, demoClassMetrics, demoComparison, protoAOverview, protoAComp] = await Promise.all([
        apiGet("/api/v2/health"),
        apiGet("/api/v2/model-metadata"),
        apiGet("/api/v2/observations"),
        apiGet("/api/v2/research-summary"),
        apiGet("/demo_data/demo_metrics.json"),
        apiGet("/demo_data/demo_confusion_matrix.json"),
        apiGet("/demo_data/demo_class_metrics.json"),
        apiGet("/demo_data/demo_model_comparison.json"),
        apiGet("/api/overview"),
        apiGet("/api/model-comparison"),
      ]);
      state.health = health;
      state.metadata = metadata;
      state.obsPayload = obsPayload;
      state.research = research;
      state.demoMetrics = demoMetrics;
      state.demoCm = demoCm;
      state.demoClassMetrics = demoClassMetrics;
      state.demoComparison = demoComparison;
      state.protocolAOverview = protoAOverview;
      state.protocolAComp = protoAComp;

      document.getElementById("healthDot")?.classList.add("ok");
      const hTxt = document.getElementById("healthStatusText");
      if (hTxt) hTxt.textContent = state.staticMode ? "Hosted Preview (50-Feature Model)" : "Backend Online (50-Feature Model)";

      renderOverview();
      renderExplorer();
      renderInference();
      renderComparison();
      renderExplainability();
      renderDataset();

      const urlMod = new URLSearchParams(window.location.search).get("module");
      if (urlMod && MODULE_TITLES[urlMod]) switchModule(urlMod);
    } catch (err) {
      document.getElementById("healthDot")?.classList.add("err");
      const hTxt = document.getElementById("healthStatusText");
      if (hTxt) hTxt.textContent = "Backend Error";
      const ov = document.getElementById("overviewContent");
      if (ov) ov.innerHTML = `<div class="error-banner">Failed to initialize CycloneSense dashboard: ${esc(err.message)}</div>`;
    }
  }

  init();
})();
