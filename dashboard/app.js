(() => {
  const state = {
    overview: null,
    samples: [],
    comparison: null,
    explainability: null,
    dataset: null,
    selectedExplorerId: "ACAD_21",
    selectedPredictId: "ACAD_21",
    selectedCompModel: "RandomForestClassifier",
    selectedExpModel: "RandomForestClassifier",
    datasetFilter: "",
  };

  async function apiGet(url) {
    const res = await fetch(url);
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
    return data;
  }

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  const MODULE_TITLES = {
    overview: "Overview",
    explorer: "Satellite Explorer",
    inference: "Intensity Classification",
    comparison: "Model Comparison",
    explainability: "Explainability",
    dataset: "Dataset Explorer",
    limitations: "Research Limitations",
  };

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
      t.classList.toggle("active", t.dataset.jump === modKey);
    });
    const nav = document.getElementById("navList");
    const toggle = document.getElementById("navToggle");
    if (nav && nav.classList.contains("open")) {
      nav.classList.remove("open");
      if (toggle) toggle.setAttribute("aria-expanded", "false");
    }
  }

  function handleJump(target) {
    if (target === "inference-acad") {
      switchModule("inference");
      document.getElementById("predictSampleSelect")?.focus();
    } else if (target === "inference-upload") {
      switchModule("inference");
      document.getElementById("npzUploadInput")?.focus();
    } else if (MODULE_TITLES[target]) {
      switchModule(target);
    }
  }

  document.getElementById("navList").addEventListener("click", (ev) => {
    const btn = ev.target.closest(".nav-btn");
    if (btn && btn.dataset.module) switchModule(btn.dataset.module);
  });

  document.querySelectorAll("[data-jump]").forEach((el) => {
    el.addEventListener("click", () => handleJump(el.dataset.jump));
  });

  const btnQuickAcad = document.getElementById("btnQuickAcademic");
  if (btnQuickAcad) btnQuickAcad.addEventListener("click", () => handleJump("inference-acad"));
  const btnQuickUpload = document.getElementById("btnQuickUpload");
  if (btnQuickUpload) btnQuickUpload.addEventListener("click", () => handleJump("inference-upload"));

  const sidebarCollapseBtn = document.getElementById("sidebarCollapseBtn");
  if (sidebarCollapseBtn) {
    sidebarCollapseBtn.addEventListener("click", () => {
      document.getElementById("appShell")?.classList.toggle("sidebar-collapsed");
    });
  }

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

  const navToggle = document.getElementById("navToggle");
  if (navToggle) {
    navToggle.addEventListener("click", () => {
      const nav = document.getElementById("navList");
      const open = nav.classList.toggle("open");
      navToggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  // Helper: Vento smooth SVG spline path through points
  function buildSmoothPath(pts) {
    if (!pts.length) return "";
    let d = `M ${pts[0].x.toFixed(1)} ${pts[0].y.toFixed(1)}`;
    for (let i = 0; i < pts.length - 1; i++) {
      const p0 = pts[i];
      const p1 = pts[i + 1];
      const cx = ((p0.x + p1.x) / 2).toFixed(1);
      d += ` C ${cx} ${p0.y.toFixed(1)}, ${cx} ${p1.y.toFixed(1)}, ${p1.x.toFixed(1)} ${p1.y.toFixed(1)}`;
    }
    return d;
  }

  // Module 1: Overview (Vento-inspired clean minimalist SaaS bento analytics grid)
  function renderOverview() {
    const ov = state.overview;
    const ds = ov.dataset_summary;
    const bm = ov.approved_benchmarks;
    const compModels = state.comparison.primary_6class.models;
    const classDist = state.dataset.class_distribution;
    const basins = state.dataset.basins;
    const platforms = state.dataset.platforms;
    const radials = state.explainability.class_radial_and_kelvin_medians || [];

    document.getElementById("modelVersionPill").textContent = ov.model_version;
    document.getElementById("datasetCountPill").textContent = `n=${ds.n_observations} | ${ds.n_cyclones} Cyc`;

    // 1. Vento Vertical Pill Histogram SVG for Intensity Class Support
    const maxClsCount = Math.max(1, ...classDist.map((c) => Number(c.n_observations)));
    const barSlotW = 46;
    const barChartW = classDist.length * barSlotW + 16;
    const barSvgCols = classDist
      .map((c, idx) => {
        const val = Number(c.n_observations);
        const barH = Math.max(14, Math.round((val / maxClsCount) * 84));
        const x = 14 + idx * barSlotW;
        const y = 94 - barH;
        const fill = c.class_label === "ESCS+" ? "#F59E0B" : "#3B82F6";
        return `
          <g>
            <rect x="${x}" y="10" width="22" height="84" rx="11" fill="#F3F4F6"></rect>
            <rect x="${x}" y="${y}" width="22" height="${barH}" rx="11" fill="${fill}"></rect>
            <text x="${x + 11}" y="110" text-anchor="middle" font-size="10.5" font-weight="600" fill="#6B7280">${esc(c.class_label)}</text>
            <text x="${x + 11}" y="${Math.max(9, y - 4)}" text-anchor="middle" font-size="10" font-weight="700" fill="#111827">${val}</text>
          </g>`;
      })
      .join("");

    const bobPct = Math.round((basins.BOB.n_observations / ds.n_observations) * 100);
    const insat3dPct = Math.round((platforms["INSAT-3D"].n_observations / ds.n_observations) * 100);

    // 2. Vento Smooth Spline SVG for Radial Kelvin Gradients (real Protocol A class medians)
    const radialTargets = [
      { label: "D", color: "#F59E0B" },
      { label: "SCS", color: "#10B981" },
      { label: "ESCS+", color: "#2563EB" },
    ];
    const xCoords = [46, 175, 304];
    const yMinK = 195;
    const yMaxK = 285;
    const mapY = (k) => 112 - ((k - yMinK) / (yMaxK - yMinK)) * 96;

    const splinePaths = radialTargets
      .map((t) => {
        const row = radials.find((r) => r.class_label === t.label);
        if (!row) return "";
        const pts = [
          { x: xCoords[0], y: mapY(row.tir1_core_r2_mean_k), val: row.tir1_core_r2_mean_k },
          { x: xCoords[1], y: mapY(row.tir1_collar_r2_5_mean_k), val: row.tir1_collar_r2_5_mean_k },
          { x: xCoords[2], y: mapY(row.tir1_outer_r5_10_mean_k), val: row.tir1_outer_r5_10_mean_k },
        ];
        return `
          <path d="${buildSmoothPath(pts)}" fill="none" stroke="${t.color}" stroke-width="2.6" stroke-linecap="round"></path>
          ${pts.map((p) => `<circle cx="${p.x}" cy="${p.y.toFixed(1)}" r="3.6" fill="#FFFFFF" stroke="${t.color}" stroke-width="2"></circle>`).join("")}
        `;
      })
      .join("");

    const escsRow = radials.find((r) => r.class_label === "ESCS+");
    const escsCoreVal = escsRow ? escsRow.tir1_core_r2_mean_k.toFixed(1) : "203.1";

    // 3. Vento Benchmark List Table rows (Spending card pattern)
    const modelRowsMeta = [
      { key: "RandomForestClassifier", role: "Primary Demo", dot: "#10B981", badgeBg: "#EFF6FF", badgeFg: "#2563EB", abbr: "RF" },
      { key: "LogisticRegression", role: "Secondary", dot: "#2563EB", badgeBg: "#ECFDF5", badgeFg: "#047857", abbr: "LR" },
      { key: "SVC", role: "Evaluated", dot: "#0EA5E9", badgeBg: "#F0F9FF", badgeFg: "#0369A1", abbr: "SV" },
      { key: "SmallCycloneCNN", role: "Excluded CNN", dot: "#EF4444", badgeBg: "#FEF2F2", badgeFg: "#B91C1C", abbr: "CN" },
      { key: "DummyClassifier", role: "Baseline", dot: "#9CA3AF", badgeBg: "#F3F4F6", badgeFg: "#4B5563", abbr: "DM" },
    ];
    const benchTableRows = modelRowsMeta
      .map((m) => {
        const pm = compModels[m.key].pooled;
        return `
          <tr>
            <td>
              <div style="display:flex;align-items:center;gap:9px;white-space:nowrap;">
                <span style="width:24px;height:24px;border-radius:7px;background:${m.badgeBg};color:${m.badgeFg};display:grid;place-items:center;font-size:10px;font-weight:800;flex-shrink:0;">${m.abbr}</span>
                <strong>${esc(m.key)}</strong>
              </div>
            </td>
            <td class="num"><strong>${pm.macro_f1.toFixed(4)}</strong></td>
            <td><span class="status-dot-txt"><span class="kpi-dot" style="background:${m.dot};"></span>${esc(m.role)}</span></td>
          </tr>`;
      })
      .join("");

    // 4. Vento Semi-Circle Arc Gauge (BOB 30 / AS 12 across n=42)
    // Semi-circle circumference of radius 76 = pi * 76 ≈ 238.76
    const semiLen = 238.76;
    const bobArc = ((basins.BOB.n_observations / ds.n_observations) * semiLen - 6).toFixed(1);
    const asArc = ((basins.AS.n_observations / ds.n_observations) * semiLen - 6).toFixed(1);
    const asOffset = (-(parseFloat(bobArc) + 8)).toFixed(1);

    const root = document.getElementById("mod-overview");
    root.innerHTML = `
      <div class="mod-header">
        <div>
          <h1>CycloneSense Research Analytics Overview</h1>
          <p>${esc(ov.subtitle)} — ${esc(ds.cv_scheme)}</p>
        </div>
        <div class="controls-row">
          <span class="chip cyan">GROUPED CROSS-VALIDATION</span>
          <span class="chip orange">IN-SAMPLE DEMO</span>
          <span class="chip">EXTERNAL INPUT</span>
        </div>
      </div>

      <div class="vento-overview-grid">
        <div class="vento-left-col">
          <!-- Row 1: Top 3 Minimalist Vento KPI Cards -->
          <div class="grid-3">
            <div class="card interactive">
              <div class="kpi-dot-label"><span class="kpi-dot rose"></span>Protocol A Observations</div>
              <div class="kpi-split-val">${ds.n_observations}<span class="muted-num"> / 43</span></div>
              <span class="delta-pill">Validated INSAT · ACAD_05 excluded</span>
            </div>

            <div class="card interactive">
              <div class="kpi-dot-label"><span class="kpi-dot blue"></span>Independent Cyclones</div>
              <div class="kpi-split-val">${ds.n_cyclones}<span class="muted-num"> systems</span></div>
              <span class="delta-pill up">3-fold grouped · ${ds.n_classes} classes</span>
            </div>

            <div class="card interactive">
              <div class="kpi-dot-label"><span class="kpi-dot emerald"></span>RF Grouped Macro-F1</div>
              <div class="kpi-split-val">0<span class="muted-num">.${bm.random_forest_macro_f1.toFixed(4).slice(2)}</span></div>
              <span class="delta-pill">RF 21.43% · LogReg ${bm.logistic_regression_macro_f1.toFixed(4)}</span>
            </div>
          </div>

          <!-- Row 2: Two Chart Cards (Class Support Vertical Bars + Radial Kelvin Curve) -->
          <div class="grid-2">
            <div class="card interactive">
              <div class="card-head">
                <div>
                  <h2>Class Support Distribution</h2>
                  <div class="kpi-sub">Obs across 6 IMD classes (<code>ESCS+</code>: 5 obs / 3 cyc)</div>
                </div>
                <button class="card-arrow-btn" id="btnOverviewDataset" title="Open Dataset Explorer" aria-label="Open Dataset Explorer">
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17L17 7M7 7h10v10"/></svg>
                </button>
              </div>
              <svg class="svg-chart" viewBox="0 0 ${barChartW} 118" role="img" aria-label="Intensity class observation counts bar chart">
                ${barSvgCols}
              </svg>
              <div class="seg-bar" aria-label="Basin and platform split proportions">
                <div style="width:${bobPct}%;background:#2563EB;"></div>
                <div style="width:${100 - bobPct}%;background:#10B981;"></div>
              </div>
              <div class="seg-legend">
                <span class="legend-item"><span class="kpi-dot blue"></span>BOB ${basins.BOB.n_observations} (${basins.BOB.n_independent_cyclones}c)</span>
                <span class="legend-item"><span class="kpi-dot emerald"></span>AS ${basins.AS.n_observations} (${basins.AS.n_independent_cyclones}c)</span>
                <span class="legend-item"><span class="kpi-dot amber"></span>3D ${insat3dPct}% / 3DR ${100 - insat3dPct}%</span>
              </div>
            </div>

            <div class="card interactive">
              <div class="card-head">
                <div>
                  <h2>Radial Brightness Temperature</h2>
                  <div class="kpi-sub">Median TIR1 (K) across concentric storm rings</div>
                </div>
                <button class="card-arrow-btn" id="btnOverviewExplain" title="Open Explainability" aria-label="Open Explainability">
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17L17 7M7 7h10v10"/></svg>
                </button>
              </div>
              <svg class="svg-chart" viewBox="0 0 350 132" role="img" aria-label="Class-level radial Kelvin brightness temperature curves">
                <line x1="34" y1="20" x2="320" y2="20" stroke="#F3F4F6" stroke-width="1"></line>
                <line x1="34" y1="65" x2="320" y2="65" stroke="#F3F4F6" stroke-width="1"></line>
                <line x1="34" y1="112" x2="320" y2="112" stroke="#F3F4F6" stroke-width="1"></line>
                <line x1="175" y1="14" x2="175" y2="112" stroke="#D1D5DB" stroke-dasharray="3 3" stroke-width="1.2"></line>
                <text x="6" y="24" font-size="9.5" fill="#9CA3AF">280K</text>
                <text x="6" y="69" font-size="9.5" fill="#9CA3AF">240K</text>
                <text x="6" y="114" font-size="9.5" fill="#9CA3AF">195K</text>
                ${splinePaths}
                <rect x="184" y="14" width="128" height="24" rx="8" fill="#FFFFFF" stroke="#EAECEF"></rect>
                <text x="248" y="30" text-anchor="middle" font-size="10" font-weight="700" fill="#111827">ESCS+ Core: ${esc(escsCoreVal)} K</text>
                <text x="46" y="128" text-anchor="middle" font-size="10" fill="#6B7280">Core ≤2°</text>
                <text x="175" y="128" text-anchor="middle" font-size="10" fill="#6B7280">Collar 2–5°</text>
                <text x="304" y="128" text-anchor="middle" font-size="10" fill="#6B7280">Outer 5–10°</text>
              </svg>
              <div class="seg-legend">
                <span class="legend-item"><span class="kpi-dot blue"></span>ESCS+ (69.1 K contrast)</span>
                <span class="legend-item"><span class="kpi-dot emerald"></span>SCS</span>
                <span class="legend-item"><span class="kpi-dot amber"></span>D (Depression)</span>
              </div>
            </div>
          </div>

          <!-- Row 3: Bottom Vento 3-Card Showcase (Satellite Frame / Benchmark Table / Split Arc Gauge) -->
          <div class="vento-bottom-row">
            <div class="card interactive">
              <div class="card-head">
                <div>
                  <h2>Real Crop — <code>ACAD_21</code></h2>
                  <div class="kpi-sub">2019_07 KYAAR (INSAT-3D)</div>
                </div>
                <button class="card-arrow-btn" id="btnOverviewExplorer" title="Open Satellite Explorer" aria-label="Open Satellite Explorer">
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17L17 7M7 7h10v10"/></svg>
                </button>
              </div>
              <div class="sat-frame-wrap">
                <img class="img-frame" src="/api/sample/ACAD_21/imagery.png" alt="Real calibrated 3-channel INSAT-3D crop for Cyclone KYAAR ACAD_21" />
              </div>
            </div>

            <div class="card interactive vento-bench-card">
              <div class="card-head">
                <div>
                  <h2>Primary Six-Class Benchmark</h2>
                  <div class="kpi-sub"><code>GROUPED CROSS-VALIDATION</code> · n=42</div>
                </div>
                <button class="card-arrow-btn" id="btnOverviewCompare" title="Full Model Comparison" aria-label="Open Model Comparison">
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17L17 7M7 7h10v10"/></svg>
                </button>
              </div>
              <div class="table-wrap">
                <table>
                  <thead><tr><th>Model</th><th class="num">Macro-F1</th><th>Role</th></tr></thead>
                  <tbody>${benchTableRows}</tbody>
                </table>
              </div>
            </div>

            <div class="card interactive">
              <div class="card-head">
                <div>
                  <h2>Dataset Basin Share</h2>
                  <div class="kpi-sub">Strict storm isolation</div>
                </div>
                <span class="chip">${ds.n_cyclones} Cyc</span>
              </div>
              <svg class="svg-chart" viewBox="0 0 200 118" role="img" aria-label="Protocol A Bay of Bengal and Arabian Sea sample share gauge">
                <path d="M 24 100 A 76 76 0 0 1 176 100" fill="none" stroke="#F3F4F6" stroke-width="14" stroke-linecap="round"></path>
                <path d="M 24 100 A 76 76 0 0 1 176 100" fill="none" stroke="#2563EB" stroke-width="14" stroke-linecap="round" stroke-dasharray="${bobArc} ${semiLen}"></path>
                <path d="M 24 100 A 76 76 0 0 1 176 100" fill="none" stroke="#10B981" stroke-width="14" stroke-linecap="round" stroke-dasharray="${asArc} ${semiLen}" stroke-dashoffset="${asOffset}"></path>
                <text x="100" y="84" text-anchor="middle" font-size="25" font-weight="800" fill="#111827">n=${ds.n_observations}</text>
                <text x="100" y="102" text-anchor="middle" font-size="11" font-weight="500" fill="#6B7280">Protocol A Crops</text>
              </svg>
              <div class="seg-legend">
                <span class="legend-item"><span class="kpi-dot blue"></span>BOB ${basins.BOB.n_observations}</span>
                <span class="legend-item"><span class="kpi-dot emerald"></span>AS ${basins.AS.n_observations}</span>
                <span class="legend-item"><span class="kpi-dot amber"></span>3DR ${platforms["INSAT-3DR"].n_observations}</span>
              </div>
            </div>
          </div>
        </div>

        <!-- Right Column: Evaluation Scope & Responsible Warnings (Vento "Ask me anything" stack) -->
        <div class="card" style="justify-content:space-between;">
          <div style="display:flex;flex-direction:column;gap:14px;">
            <div class="card-head">
              <div style="display:flex;align-items:center;gap:8px;">
                <span class="chip cyan">Evaluation Guide</span>
              </div>
              <button class="btn ghost" id="btnOverviewLimits" style="padding:5px 12px;font-size:12px;">Limitations</button>
            </div>

            <div>
              <h2 style="font-size:17px;margin-bottom:4px;">Responsible Scope</h2>
              <p class="kpi-sub" style="margin:0;">Distinguish held-out evaluation from demonstration predictions.</p>
            </div>

            <div class="insight-stack">
              <div class="insight-tile blue">
                <div class="insight-tile-title"><span class="kpi-dot blue"></span>GROUPED CROSS-VALIDATION</div>
                <div class="insight-tile-body">
                  Held-out 3-fold cyclone-grouped benchmark: Random Forest <strong>0.2108</strong> Macro-F1 (<strong>21.43%</strong>) and Logistic Regression <strong>0.1967</strong> (<strong>21.43%</strong>).
                </div>
              </div>

              <div class="insight-tile emerald">
                <div class="insight-tile-title"><span class="kpi-dot emerald"></span>IN-SAMPLE DEMONSTRATION</div>
                <div class="insight-tile-body">
                  Persisted demo models are fit on all 42 Protocol A samples using verified IMD Best-Track centres. Predictions on these 42 samples are never held-out validation.
                </div>
              </div>

              <div class="insight-tile amber">
                <div class="insight-tile-title"><span class="kpi-dot amber"></span>EXTERNAL INPUT &amp; PROVENANCE</div>
                <div class="insight-tile-body">
                  Uploaded <code>.npz</code> crops require coordinates inside bounds plus documented source provenance. Midpoint fallback is disabled; user centres are not independently verified.
                </div>
              </div>
            </div>

            <div class="notice orange" style="font-size:12px;">${esc(ov.warning)}</div>
          </div>

          <div style="display:flex;gap:8px;flex-wrap:wrap;padding-top:6px;border-top:1px solid var(--border);">
            <button class="btn" id="btnOverviewRunDemo" style="flex:1;min-width:120px;">Test ACAD_21 Demo</button>
            <button class="btn orange" id="btnOverviewRunUpload" style="flex:1;min-width:120px;">Upload .NPZ Crop</button>
          </div>
        </div>
      </div>
    `;

    document.getElementById("btnOverviewExplorer").addEventListener("click", () => switchModule("explorer"));
    document.getElementById("btnOverviewCompare").addEventListener("click", () => switchModule("comparison"));
    document.getElementById("btnOverviewLimits").addEventListener("click", () => switchModule("limitations"));
    document.getElementById("btnOverviewDataset").addEventListener("click", () => switchModule("dataset"));
    document.getElementById("btnOverviewExplain").addEventListener("click", () => switchModule("explainability"));
    document.getElementById("btnOverviewRunDemo").addEventListener("click", () => handleJump("inference-acad"));
    document.getElementById("btnOverviewRunUpload").addEventListener("click", () => handleJump("inference-upload"));
  }

  // Module 2: Satellite Explorer
  function renderExplorer() {
    const root = document.getElementById("mod-explorer");
    const sample = state.samples.find((s) => s.academic_sample_id === state.selectedExplorerId) || state.samples[0];
    if (!sample) return;

    const opts = state.samples
      .map(
        (s) =>
          `<option value="${esc(s.academic_sample_id)}" ${s.academic_sample_id === sample.academic_sample_id ? "selected" : ""}>
            ${esc(s.academic_sample_id)} — ${esc(s.cyclone_id)} ${esc(s.cyclone_name)} (${esc(s.classification_label)}, ${esc(s.satellite_platform)})
          </option>`
      )
      .join("");

    root.innerHTML = `
      <div class="mod-header">
        <div>
          <h1>Satellite Explorer</h1>
          <p>Inspect genuine calibrated 3-channel Kelvin crops (<code>TIR1_BT</code>, <code>TIR2_BT</code>, <code>WV_BT</code>) centred at verified IMD coordinates.</p>
        </div>
        <div class="controls-row">
          <span class="chip cyan">Platform: ${esc(sample.satellite_platform)}</span>
          <span class="chip orange">True IMD Class: ${esc(sample.classification_label)}</span>
          <span class="chip dark">CV Fold: ${sample.assigned_test_fold}</span>
        </div>
      </div>

      <div class="card">
        <div class="controls-row">
          <div class="field" style="flex:1;">
            <label for="explorerSelect">Select Academic Observation (n = ${state.samples.length})</label>
            <select id="explorerSelect">${opts}</select>
          </div>
        </div>

        <div class="sat-frame-wrap" id="explorerImgWrap">
          <img class="img-frame" src="/api/sample/${esc(sample.academic_sample_id)}/imagery.png" alt="Calibrated 3-channel Kelvin visualization for ${esc(sample.academic_sample_id)}" />
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <h2>Observation & Geolocation Metadata</h2>
          <div class="table-wrap">
            <table>
              <tbody>
                <tr><th>Sample / Cyclone</th><td><code>${esc(sample.academic_sample_id)}</code> — ${esc(sample.cyclone_id)} (${esc(sample.cyclone_name)})</td></tr>
                <tr><th>Basin / Year</th><td>${esc(sample.basin)} / ${sample.year}</td></tr>
                <tr><th>Native Crop Grid</th><td>${sample.crop_height_px} × ${sample.crop_width_px} px (${sample.overall_valid_pct.toFixed(1)}% valid)</td></tr>
                <tr><th>Known Storm Centre (IMD)</th><td>${sample.centre_latitude.toFixed(2)}°N, ${sample.centre_longitude.toFixed(2)}°E</td></tr>
                <tr><th>Crop Geographic Bounds</th><td>Lat [${sample.geo_bounds.lat_min.toFixed(2)}, ${sample.geo_bounds.lat_max.toFixed(2)}], Lon [${sample.geo_bounds.lon_min.toFixed(2)}, ${sample.geo_bounds.lon_max.toFixed(2)}]</td></tr>
                <tr><th>IMD / HDF5 UTC</th><td>${esc(sample.imd_source_timestamp_utc)} | Offset: ${sample.offset_minutes_recomputed} min</td></tr>
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <h2>Channel Brightness Temperature Summary (Kelvin)</h2>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Channel</th><th class="num">Min (K)</th><th class="num">Mean (K)</th><th class="num">Max (K)</th></tr></thead>
              <tbody>
                <tr><td><code>TIR1_BT</code> (10.8 um)</td><td class="num">${sample.channel_kelvin_summary.TIR1_BT.min.toFixed(2)}</td><td class="num">${sample.channel_kelvin_summary.TIR1_BT.mean.toFixed(2)}</td><td class="num">${sample.channel_kelvin_summary.TIR1_BT.max.toFixed(2)}</td></tr>
                <tr><td><code>TIR2_BT</code> (12.0 um)</td><td class="num">${sample.channel_kelvin_summary.TIR2_BT.min.toFixed(2)}</td><td class="num">${sample.channel_kelvin_summary.TIR2_BT.mean.toFixed(2)}</td><td class="num">${sample.channel_kelvin_summary.TIR2_BT.max.toFixed(2)}</td></tr>
                <tr><td><code>WV_BT</code> (6.5 um)</td><td class="num">${sample.channel_kelvin_summary.WV_BT.min.toFixed(2)}</td><td class="num">${sample.channel_kelvin_summary.WV_BT.mean.toFixed(2)}</td><td class="num">${sample.channel_kelvin_summary.WV_BT.max.toFixed(2)}</td></tr>
              </tbody>
            </table>
          </div>
          <div class="notice cyan">
            Concentric rings mark the inner convective core (<code>r <= 2°</code>) and collar (<code>r <= 5°</code>) centred at documented IMD coordinates.
          </div>
        </div>
      </div>
    `;

    document.getElementById("explorerSelect").addEventListener("change", (ev) => {
      state.selectedExplorerId = ev.target.value;
      renderExplorer();
    });
  }

  // Module 3: Intensity Classification
  function renderInferenceShell() {
    const root = document.getElementById("mod-inference");
    const opts = state.samples
      .map(
        (s) =>
          `<option value="${esc(s.academic_sample_id)}" ${s.academic_sample_id === state.selectedPredictId ? "selected" : ""}>
            ${esc(s.academic_sample_id)} — ${esc(s.cyclone_id)} ${esc(s.cyclone_name)} (${esc(s.classification_label)})
          </option>`
      )
      .join("");

    root.innerHTML = `
      <div class="mod-header">
        <div>
          <h1>Intensity Classification (Phase 4A / 4D Inference Pipeline)</h1>
          <p>Run the persisted <code>RandomForestClassifier</code> demonstration model alongside <code>LogisticRegression</code> secondary comparison.</p>
        </div>
        <span class="chip dark">CNN Excluded from Inference</span>
      </div>

      <div class="notice cyan">
        <strong>Centre Provenance & Score Semantics:</strong> Classification requires storm-centre coordinates with documented source provenance within crop bounds (automatic crop-midpoint fallback is disabled; external user-supplied coordinates are not independently verified). Random Forest outputs <strong>raw averaged tree-vote proportions</strong>. Logistic Regression outputs <strong>uncalibrated model probability estimates</strong>. Neither has undergone probability calibration, and neither should be interpreted as calibrated confidence.
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-head">
            <h2>Option A — Academic Sample</h2>
            <span class="chip orange">IN-SAMPLE DEMONSTRATION</span>
          </div>
          <div class="notice orange" style="font-size:12.5px;">
            Demonstration prediction only. All 42 Protocol A samples were included in full-dataset model fitting and use verified IMD Best-Track metadata; this is not a held-out test result.
          </div>
          <div class="field">
            <label for="predictSampleSelect">Processed Academic Sample</label>
            <select id="predictSampleSelect">${opts}</select>
          </div>
          <div>
            <button class="btn" id="btnRunSample">Run In-Sample Demonstration</button>
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <h2>Option B — External NPZ Upload</h2>
            <span class="chip cyan">EXTERNAL INPUT</span>
          </div>
          <p class="kpi-sub" style="margin:0;">
            Requires calibrated Kelvin <code>.npz</code> arrays (<code>TIR1_BT</code>, <code>TIR2_BT</code>, <code>WV_BT</code>, <code>lat_1d</code>, <code>lon_1d</code>, <code>valid_mask</code>), centre coordinates inside crop bounds, and documented provenance.
          </p>
          <div class="field">
            <label for="npzUploadInput">Processed Satellite Crop (<code>.npz</code>)</label>
            <input type="file" id="npzUploadInput" accept=".npz" />
          </div>
          <div class="controls-row">
            <div class="field">
              <label for="uploadLat">Centre Lat (°N, required)</label>
              <input type="number" step="0.01" id="uploadLat" placeholder="e.g. 18.50" required />
            </div>
            <div class="field">
              <label for="uploadLon">Centre Lon (°E, required)</label>
              <input type="number" step="0.01" id="uploadLon" placeholder="e.g. 71.50" required />
            </div>
          </div>
          <div class="controls-row">
            <div class="field">
              <label for="uploadSourceCategory">Source Category (required)</label>
              <select id="uploadSourceCategory" required>
                <option value="">Select source category...</option>
                <option value="IMD_BEST_TRACK">IMD_BEST_TRACK</option>
                <option value="VERIFIED_SATELLITE_ANALYSIS">VERIFIED_SATELLITE_ANALYSIS</option>
                <option value="OTHER_DOCUMENTED_SOURCE">OTHER_DOCUMENTED_SOURCE</option>
              </select>
            </div>
            <div class="field">
              <label for="uploadSourceRef">Documented Source Reference (required)</label>
              <input type="text" id="uploadSourceRef" placeholder="e.g. IMD Best Track bt_row_5808" required />
            </div>
          </div>
          <div>
            <button class="btn orange" id="btnRunUpload">Validate & Classify External Input</button>
          </div>
        </div>
      </div>

      <div id="inferenceOutput"><div class="loading-box">Select an academic sample (Option A) or upload a processed <code>.npz</code> satellite crop with documented centre provenance (Option B) to run inference.</div></div>
    `;

    document.getElementById("predictSampleSelect").addEventListener("change", (ev) => {
      state.selectedPredictId = ev.target.value;
    });

    document.getElementById("btnRunSample").addEventListener("click", async () => {
      const out = document.getElementById("inferenceOutput");
      out.innerHTML = `<div class="loading-box">Validating channels, extracting 37 Kelvin features, and running persisted Random Forest + Logistic Regression models...</div>`;
      try {
        const res = await fetch("/api/predict/sample", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ academic_sample_id: state.selectedPredictId }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
        renderPredictionResult(data);
      } catch (err) {
        out.innerHTML = `<div class="notice danger"><strong>Input Validation / Inference Error:</strong> ${esc(err.message)}</div>`;
      }
    });

    document.getElementById("btnRunUpload").addEventListener("click", async () => {
      const out = document.getElementById("inferenceOutput");
      const fileInput = document.getElementById("npzUploadInput");
      const file = fileInput.files && fileInput.files[0];
      if (!file) {
        out.innerHTML = `<div class="notice danger"><strong>Input Validation Rejected:</strong> Please select a processed <code>.npz</code> file before uploading.</div>`;
        return;
      }
      const clat = document.getElementById("uploadLat").value.trim();
      const clon = document.getElementById("uploadLon").value.trim();
      const srcCat = document.getElementById("uploadSourceCategory").value.trim();
      const srcRef = document.getElementById("uploadSourceRef").value.trim();
      if (!clat || !clon) {
        out.innerHTML = `<div class="notice danger"><strong>Input Validation Rejected:</strong> Storm centre latitude and longitude are required for uploaded crop classification. Automatic crop-midpoint fallback is disabled.</div>`;
        return;
      }
      if (!srcCat || !srcRef) {
        out.innerHTML = `<div class="notice danger"><strong>Input Validation Rejected:</strong> Documented storm centre source category and source reference/description are required for uploaded crop classification.</div>`;
        return;
      }
      out.innerHTML = `<div class="loading-box">Uploading <code>${esc(file.name)}</code>, validating physical Kelvin completeness, and checking centre provenance...</div>`;
      try {
        const buf = await file.arrayBuffer();
        const res = await fetch("/api/predict/upload", {
          method: "POST",
          headers: {
            "Content-Type": "application/octet-stream",
            "X-Filename": file.name,
            "X-Centre-Lat": clat,
            "X-Centre-Lon": clon,
            "X-Centre-Source-Category": srcCat,
            "X-Centre-Source-Ref": srcRef,
          },
          body: buf,
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
        renderPredictionResult(data);
      } catch (err) {
        out.innerHTML = `<div class="notice danger"><strong>Input Validation Rejected:</strong> ${esc(err.message)}</div>`;
      }
    });
  }

  function renderPredictionResult(data) {
    const out = document.getElementById("inferenceOutput");
    const scores = data.raw_class_scores || {};
    const lr = data.secondary_comparison || {};
    const lrScores = lr.uncalibrated_probability_estimates || {};
    const featSum = data.feature_extraction_summary || {};
    const kpi = featSum.key_physical_indicators || {};
    const smeta = data.sample_metadata || null;
    const centre = data.storm_centre_assumption || {};
    const cvRef = data.grouped_cv_reference || {};
    const imgSrc = data.imagery_url || data.imagery_data_uri || "";
    const isInSample = Boolean(data.is_in_sample);

    const scoreBars = Object.entries(scores)
      .map(([cls, val]) => {
        const pct = Math.round(val * 1000) / 10;
        const isPred = cls === data.predicted_class;
        return `
          <div class="bar-row compact">
            <strong>${esc(cls)}</strong>
            <div class="bar-track"><div class="bar-fill ${isPred ? "orange" : ""}" style="width:${Math.min(100, pct)}%"></div></div>
            <span class="num">${val.toFixed(4)}</span>
          </div>`;
      })
      .join("");

    const lrBars = Object.entries(lrScores)
      .map(([cls, val]) => {
        const pct = Math.round(val * 1000) / 10;
        const isPred = cls === lr.predicted_class;
        return `
          <div class="bar-row compact">
            <strong>${esc(cls)}</strong>
            <div class="bar-track"><div class="bar-fill ${isPred ? "dark" : ""}" style="width:${Math.min(100, pct)}%"></div></div>
            <span class="num">${val.toFixed(4)}</span>
          </div>`;
      })
      .join("");

    const expRows = (featSum.top_feature_explanations || [])
      .map(
        (f) => `
        <tr>
          <td><code>${esc(f.feature)}</code></td>
          <td class="num">${Number(f.value).toFixed(4)}</td>
          <td class="num">${f.predicted_class_median !== null && f.predicted_class_median !== undefined ? Number(f.predicted_class_median).toFixed(4) : "—"}</td>
          <td class="num">${Number(f.rf_fullfit_gini_weight).toFixed(4)}</td>
        </tr>`
      )
      .join("");

    out.innerHTML = `
      <div class="notice ${isInSample ? "orange" : "cyan"}">
        <span class="chip ${isInSample ? "orange" : "cyan"}">${esc(data.evaluation_scope || (isInSample ? "IN-SAMPLE DEMONSTRATION" : "EXTERNAL INPUT"))}</span>
        <strong style="margin-left:8px;">${esc(data.scope_notice)}</strong>
      </div>

      <div class="notice orange"><strong>Research Prototype Warning:</strong> ${esc(data.research_prototype_warning)}</div>

      <div class="grid-4 dense-cards">
        <div class="card dark-panel">
          <div class="kpi-label">Predicted IMD Class (RF Demo)</div>
          <div class="kpi-val" style="color:var(--orange);">${esc(data.predicted_class)}</div>
          <div class="kpi-sub">
            ${smeta ? `True IMD Label: <strong>${esc(smeta.true_imd_class_reference)}</strong> (${esc(smeta.academic_sample_id)})` : "External Upload"}
            <br/>Model: <code>${esc(data.model_version)}</code>
          </div>
        </div>

        <div class="card">
          <div class="kpi-label">Secondary Comparison (LogReg)</div>
          <div class="kpi-val cyan">${esc(lr.predicted_class || "—")}</div>
          <div class="kpi-sub">
            Scope: <strong>${esc(data.evaluation_scope)}</strong><br/>
            Validation: <strong style="color:var(--ok);">${esc(data.input_validation_status)}</strong>
          </div>
        </div>

        <div class="card">
          <div class="kpi-label">Storm Centre & Provenance</div>
          <div class="kpi-val" style="font-size:20px;">${Number(centre.centre_latitude).toFixed(2)}°N, ${Number(centre.centre_longitude).toFixed(2)}°E</div>
          <div class="kpi-sub">
            Category: <code>${esc(centre.centre_source_category || "—")}</code><br/>
            Status: <strong>${esc(centre.centre_verification_status || "—")}</strong><br/>
            Provenance: ${esc(centre.centre_provenance || "—")}<br/>
            Grid: ${data.validation_details.crop_height_px}×${data.validation_details.crop_width_px} px (${data.validation_details.valid_pixel_pct}% valid)
          </div>
        </div>

        <div class="card">
          <div class="kpi-label">${esc(cvRef.label || "GROUPED CROSS-VALIDATION")}</div>
          <div class="kpi-val" style="font-size:20px;">RF ${(cvRef.random_forest_macro_f1 ?? 0.2108).toFixed(4)} Macro-F1</div>
          <div class="kpi-sub">
            RF Acc: ${(cvRef.random_forest_accuracy_pct ?? 21.43).toFixed(2)}% | Macro-F1: ${(cvRef.random_forest_macro_f1 ?? 0.2108).toFixed(4)}<br/>
            LogReg Acc: ${(cvRef.logistic_regression_accuracy_pct ?? 21.43).toFixed(2)}% | Macro-F1: ${(cvRef.logistic_regression_macro_f1 ?? 0.1967).toFixed(4)}
          </div>
        </div>
      </div>

      ${imgSrc ? `<div class="card"><h2>Validated Input Satellite Crop (${esc(data.evaluation_scope)})</h2><div class="sat-frame-wrap"><img class="img-frame" src="${esc(imgSrc)}" alt="Input satellite crop preview" /></div></div>` : ""}

      <div class="grid-2">
        <div class="card">
          <h2>Raw Averaged Tree-Vote Proportions (Random Forest)</h2>
          <p class="kpi-sub" style="margin:0;">${esc(data.raw_score_note)}</p>
          <div style="display:flex;flex-direction:column;gap:8px;margin-top:4px;">${scoreBars}</div>
        </div>

        <div class="card">
          <h2>Uncalibrated Model Probability Estimates (Logistic Regression)</h2>
          <p class="kpi-sub" style="margin:0;">${esc(lr.score_note || "Uncalibrated model probability estimates. Neither model has undergone probability calibration, and neither should be interpreted as calibrated confidence.")}</p>
          <div style="display:flex;flex-direction:column;gap:8px;margin-top:4px;">${lrBars}</div>
        </div>
      </div>

      <div class="card">
        <h2>Key Storm Physical Indicators (Kelvin & Structure)</h2>
        <div class="table-wrap">
          <table>
            <tbody>
              <tr><th>Core TIR1 Mean (<code>r <= 2°</code>)</th><td class="num">${kpi.tir1_core_r2_mean_k} K</td><th>Core TIR1 Min (<code>r <= 2°</code>)</th><td class="num">${kpi.tir1_core_r2_min_k} K</td></tr>
              <tr><th>Outer Annulus TIR1 Mean (<code>5° < r <= 10°</code>)</th><td class="num">${kpi.tir1_outer_r5_10_mean_k} K</td><th>Radial Contrast (Outer - Core)</th><td class="num">${kpi.tir1_radial_contrast_outer_minus_core_k} K</td></tr>
              <tr><th>Core WV Mean (<code>r <= 2°</code>)</th><td class="num">${kpi.wv_core_r2_mean_k} K</td><th>Core Split-Window Diff (<code>TIR1 - TIR2</code>)</th><td class="num">${kpi.diff_tir1_minus_tir2_core_r2_mean_k} K</td></tr>
              <tr><th>Core Upper-Trop Diff (<code>TIR1 - WV</code>)</th><td class="num">${kpi.diff_tir1_minus_wv_core_r2_mean_k} K</td><th>Inner <code>r <= 5°</code> Cold Fraction (<=220 K / <=200 K)</th><td class="num">${(kpi.tir1_inner5_cold_fraction_220k * 100).toFixed(1)}% / ${(kpi.tir1_inner5_deep_cold_fraction_200k * 100).toFixed(1)}%</td></tr>
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <h2>Physical Feature Explanation (Top Ranked Features vs Predicted Class Median)</h2>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Feature</th><th class="num">Observed Value</th><th class="num">${esc(data.predicted_class)} Class Median</th><th class="num">Full-Fit RF Gini Weight</th></tr></thead>
            <tbody>${expRows}</tbody>
          </table>
        </div>
      </div>
    `;
  }

  // Module 4: Model Comparison
  function renderComparison() {
    const root = document.getElementById("mod-comparison");
    const p6 = state.comparison.primary_6class;
    const s5 = state.comparison.secondary_5class_diagnostic;

    const modelOrder = ["RandomForestClassifier", "LogisticRegression", "SVC", "SmallCycloneCNN", "DummyClassifier"];
    const maxF1 = Math.max(0.25, ...modelOrder.map((m) => Number(p6.models[m].pooled.macro_f1)));
    const f1Bars = modelOrder
      .map((m) => {
        const pm = p6.models[m].pooled;
        const pct = Math.round((pm.macro_f1 / maxF1) * 100);
        const clsFill = m === "RandomForestClassifier" ? "" : m === "LogisticRegression" ? "dark" : "orange";
        return `
          <div class="bar-row">
            <strong>${esc(m)}</strong>
            <div class="bar-track"><div class="bar-fill ${clsFill}" style="width:${pct}%"></div></div>
            <span class="num">${pm.macro_f1.toFixed(4)}</span>
          </div>`;
      })
      .join("");

    const rows6 = modelOrder
      .map((m) => {
        const pm = p6.models[m].pooled;
        return `
          <tr>
            <td><strong>${esc(m)}</strong></td>
            <td class="num">${pm.overall_accuracy.toFixed(4)}</td>
            <td class="num">${pm.balanced_accuracy.toFixed(4)}</td>
            <td class="num"><strong>${pm.macro_f1.toFixed(4)}</strong></td>
            <td class="num">${pm.weighted_f1.toFixed(4)}</td>
          </tr>`;
      })
      .join("");

    const sel = p6.models[state.selectedCompModel];
    const cm = sel.pooled.confusion_matrix;
    const labels = p6.labels_order;
    const maxCm = Math.max(1, ...cm.flat());

    let cmHtml = `<div class="table-wrap"><div class="cm-grid" style="grid-template-columns: minmax(56px, 68px) repeat(${labels.length}, minmax(38px, 1fr));">`;
    cmHtml += `<div class="cm-hdr">True\\Pred</div>`;
    labels.forEach((l) => { cmHtml += `<div class="cm-hdr">${esc(l)}</div>`; });
    cm.forEach((rowArr, i) => {
      cmHtml += `<div class="cm-hdr">${esc(labels[i])}</div>`;
      rowArr.forEach((val, j) => {
        const intensity = val / maxCm;
        const bg = i === j
          ? `rgba(37, 99, 235, ${(0.10 + 0.45 * intensity).toFixed(2)})`
          : `rgba(245, 158, 11, ${(0.04 + 0.35 * intensity).toFixed(2)})`;
        cmHtml += `<div class="cm-cell" style="background:${bg};font-weight:${i === j ? 700 : 500}">${val}</div>`;
      });
    });
    cmHtml += `</div></div>`;

    const perClassRows = labels
      .map((c) => {
        const pc = sel.pooled.per_class[c];
        return `
          <tr>
            <td><code>${esc(c)}</code></td>
            <td class="num">${pc.support}</td>
            <td class="num">${pc.precision.toFixed(4)}</td>
            <td class="num">${pc.recall.toFixed(4)}</td>
            <td class="num">${pc.f1_score.toFixed(4)}</td>
          </tr>`;
      })
      .join("");

    const rows5 = ["LogisticRegression", "SVC", "RandomForestClassifier", "DummyClassifier"]
      .map((m) => {
        const pm = s5.models[m].pooled;
        return `
          <tr>
            <td><strong>${esc(m)}</strong></td>
            <td class="num">${pm.overall_accuracy.toFixed(4)}</td>
            <td class="num">${pm.balanced_accuracy.toFixed(4)}</td>
            <td class="num"><strong>${pm.macro_f1.toFixed(4)}</strong></td>
            <td class="num">${pm.per_class["VSCS+"].f1_score.toFixed(4)}</td>
          </tr>`;
      })
      .join("");

    root.innerHTML = `
      <div class="mod-header">
        <div>
          <h1>Protocol A Model Comparison (n = 42, 30 Cyclones)</h1>
          <p>Frozen 3-fold cyclone-grouped OOF evaluation. Random Forest: <strong>21.43% accuracy / 0.2108 Macro-F1</strong>; Logistic Regression: <strong>21.43% accuracy / 0.1967 Macro-F1</strong>.</p>
        </div>
        <span class="chip cyan">GROUPED CROSS-VALIDATION</span>
      </div>

      <div class="card">
        <div class="card-head">
          <h2>Primary Six-Class Benchmark (D, DD, CS, SCS, VSCS, ESCS+)</h2>
          <span class="chip dark">Primary Evaluation</span>
        </div>
        <div style="display:flex;flex-direction:column;gap:9px;">${f1Bars}</div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Model</th><th class="num">Accuracy</th><th class="num">Balanced Acc</th><th class="num">Macro-F1</th><th class="num">Weighted-F1</th></tr></thead>
            <tbody>${rows6}</tbody>
          </table>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-head">
            <h2>Pooled OOF Confusion Matrix</h2>
            <select id="compModelSelect" style="width:auto;min-width:190px;">
              ${modelOrder.map((m) => `<option value="${esc(m)}" ${m === state.selectedCompModel ? "selected" : ""}>${esc(m)}</option>`).join("")}
            </select>
          </div>
          ${cmHtml}
        </div>

        <div class="card">
          <h2>Per-Class Metrics — ${esc(state.selectedCompModel)}</h2>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Class</th><th class="num">Support</th><th class="num">Precision</th><th class="num">Recall</th><th class="num">F1-Score</th></tr></thead>
              <tbody>${perClassRows}</tbody>
            </table>
          </div>
        </div>
      </div>

      <div class="card" style="border-left:4px solid var(--orange);">
        <div class="card-head">
          <h2>Secondary Five-Class Diagnostic (VSCS + ESCS+ -> VSCS+)</h2>
          <span class="chip orange">Separate Diagnostic Arm</span>
        </div>
        <div class="notice orange">${esc(s5.separation_note)}</div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Model</th><th class="num">Accuracy</th><th class="num">Balanced Acc</th><th class="num">Macro-F1</th><th class="num">VSCS+ F1 (n=12)</th></tr></thead>
            <tbody>${rows5}</tbody>
          </table>
        </div>
      </div>
    `;

    document.getElementById("compModelSelect").addEventListener("change", (ev) => {
      state.selectedCompModel = ev.target.value;
      renderComparison();
    });
  }

  // Module 5: Explainability
  function renderExplainability() {
    const root = document.getElementById("mod-explainability");
    const ex = state.explainability;
    const mKey = state.selectedExpModel;
    const feats = ex.feature_stability[mKey] || [];
    const maxImp = Math.max(1e-6, ...feats.map((f) => Number(f.mean_importance)));

    const featRows = feats
      .map((f) => {
        const w = Math.round((Number(f.mean_importance) / maxImp) * 100);
        const badge = f.stability_classification === "HIGHLY_STABLE" ? "cyan" : "orange";
        return `
          <tr>
            <td><code>${esc(f.feature_name)}</code></td>
            <td style="min-width:90px;width:140px;"><div class="bar-track"><div class="bar-fill" style="width:${w}%"></div></div></td>
            <td class="num">${Number(f.mean_importance).toFixed(4)}</td>
            <td class="num">${Number(f.mean_rank).toFixed(1)}</td>
            <td><span class="chip ${badge}">${esc(f.stability_classification)}</span></td>
          </tr>`;
      })
      .join("");

    const radialRows = ex.class_radial_and_kelvin_medians
      .map(
        (r) => `
        <tr>
          <td><strong>${esc(r.class_label)}</strong></td>
          <td class="num">${r.n_observations} (${r.n_cyclones})</td>
          <td class="num">${r.tir1_core_r2_mean_k.toFixed(1)}</td>
          <td class="num">${r.tir1_collar_r2_5_mean_k.toFixed(1)}</td>
          <td class="num">${r.tir1_outer_r5_10_mean_k.toFixed(1)}</td>
          <td class="num">${r.tir1_radial_contrast_outer_minus_core_k.toFixed(1)}</td>
          <td class="num">${(r.tir1_inner5_cold_fraction_220k * 100).toFixed(1)}%</td>
        </tr>`
      )
      .join("");

    const errCards = ["RandomForestClassifier", "LogisticRegression", "SVC"]
      .map((m) => {
        const ep = ex.error_patterns[m];
        const sc = ep.stage_error_counts;
        const pairs = ep.top_confused_pairs
          .slice(0, 4)
          .map((p) => `${esc(p.y_true)}→${esc(p.y_pred)} (${p.count})`)
          .join(", ");
        return `
          <tr>
            <td><strong>${esc(m)}</strong></td>
            <td class="num">${sc.exact_0}</td>
            <td class="num">${sc.adjacent_1}</td>
            <td class="num">${sc.moderate_2}</td>
            <td class="num">${sc.severe_ge3}</td>
            <td class="num">${sc.mean_abs_stage_error.toFixed(2)}</td>
            <td>${pairs}</td>
          </tr>`;
      })
      .join("");

    root.innerHTML = `
      <div class="mod-header">
        <div>
          <h1>Explainability & Error Analysis (Training-Fold-Only)</h1>
          <p>Physical Kelvin feature importance, cross-fold rank stability, radial temperature gradients, and confusion patterns.</p>
        </div>
        <span class="chip cyan">RF Spearman 0.6434 | LogReg 0.5689</span>
      </div>

      <div class="notice orange"><strong>Non-Causality Caveat:</strong> ${esc(ex.causality_disclaimer)}</div>

      <div class="card">
        <div class="card-head">
          <h2>Top-15 Training-Fold Feature Importances & Cross-Fold Stability</h2>
          <select id="expModelSelect" style="width:auto;min-width:220px;">
            <option value="RandomForestClassifier" ${mKey === "RandomForestClassifier" ? "selected" : ""}>RandomForestClassifier (Gini)</option>
            <option value="LogisticRegression" ${mKey === "LogisticRegression" ? "selected" : ""}>LogisticRegression (Mean |Coef|)</option>
          </select>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Feature</th><th>Relative Weight</th><th class="num">Mean Score</th><th class="num">Mean Rank</th><th>Cross-Fold Stability</th></tr></thead>
            <tbody>${featRows}</tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <h2>Class-Level Radial & Kelvin Temperature Medians (Protocol A)</h2>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Class</th><th class="num">Obs (Cyc)</th><th class="num">Core <=2° (K)</th><th class="num">Collar 2–5° (K)</th><th class="num">Outer 5–10° (K)</th><th class="num">Contrast (K)</th><th class="num">Inner <=220K</th></tr></thead>
            <tbody>${radialRows}</tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <h2>Ordinal Error Severity & Frequently Confused Class Pairs (6-Class OOF)</h2>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Model</th><th class="num">Exact</th><th class="num">±1 Stage</th><th class="num">±2 Stage</th><th class="num">>=3 Stage</th><th class="num">Mean |Δ|</th><th>Top Confused Pairs</th></tr></thead>
            <tbody>${errCards}</tbody>
          </table>
        </div>
      </div>
    `;

    document.getElementById("expModelSelect").addEventListener("change", (ev) => {
      state.selectedExpModel = ev.target.value;
      renderExplainability();
    });
  }

  // Module 6: Dataset Explorer
  function renderDataset() {
    const root = document.getElementById("mod-dataset");
    const ds = state.dataset;
    const ac = ds.acad_05_exclusion;
    const q = state.datasetFilter.toLowerCase();

    const filteredCyclones = ds.cyclones.filter(
      (c) =>
        !q ||
        c.cyclone_id.toLowerCase().includes(q) ||
        c.cyclone_name.toLowerCase().includes(q) ||
        c.basin.toLowerCase().includes(q) ||
        c.satellite_platform.toLowerCase().includes(q)
    );

    root.innerHTML = `
      <div class="mod-header">
        <div>
          <h1>Dataset Explorer (Protocol A: 42 Obs / 30 Independent Cyclones)</h1>
          <p>Basin, satellite platform, IMD class distributions, temporal offsets, and controlled exclusion of <code>ACAD_05</code>.</p>
        </div>
        <span class="chip dark">30 Independent Cyclones</span>
      </div>

      <div class="grid-3">
        <div class="card">
          <h2>Intensity Class Support</h2>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Class</th><th class="num">Obs</th><th class="num">Cyclones</th></tr></thead>
              <tbody>
                ${ds.class_distribution.map((r) => `<tr><td><code>${esc(r.class_label)}</code></td><td class="num">${r.n_observations}</td><td class="num">${r.n_cyclones}</td></tr>`).join("")}
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <h2>Basin & Platform Breakdown</h2>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Subgroup</th><th class="num">Obs</th><th class="num">Cyclones</th><th>Notes</th></tr></thead>
              <tbody>
                <tr><td>Bay of Bengal (BOB)</td><td class="num">${ds.basins.BOB.n_observations}</td><td class="num">${ds.basins.BOB.n_independent_cyclones}</td><td>6/6 classes</td></tr>
                <tr><td>Arabian Sea (AS)</td><td class="num">${ds.basins.AS.n_observations}</td><td class="num">${ds.basins.AS.n_independent_cyclones}</td><td>6/6 classes</td></tr>
                <tr><td>INSAT-3D (2016–2023)</td><td class="num">${ds.platforms["INSAT-3D"].n_observations}</td><td class="num">${ds.platforms["INSAT-3D"].n_independent_cyclones}</td><td>6/6 classes</td></tr>
                <tr><td>INSAT-3DR (2024–2025)</td><td class="num">${ds.platforms["INSAT-3DR"].n_observations}</td><td class="num">${ds.platforms["INSAT-3DR"].n_independent_cyclones}</td><td>No VSCS/ESCS+</td></tr>
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <h2>Temporal Offset Distribution</h2>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Offset (Sat - IMD)</th><th class="num">Count</th><th>Role</th></tr></thead>
              <tbody>
                ${Object.entries(ds.temporal_offsets_minutes).map(([k, v]) => `<tr><td class="num">${esc(k)} min</td><td class="num">${v}</td><td>${Number(k) === 0 ? "EXACT" : "BRACKETS_TARGET"}</td></tr>`).join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div class="card" style="border-left:4px solid var(--orange);">
        <div class="card-head">
          <h2>Temporal Leakage Safeguard: Why <code>${esc(ac.academic_sample_id)}</code> Is Excluded from Protocol A</h2>
          <span class="chip orange">POST_TARGET +30 min</span>
        </div>
        <div class="notice orange">
          <strong>${esc(ac.academic_sample_id)} (${esc(ac.cyclone_id)} ${esc(ac.cyclone_name)}, ${esc(ac.classification_label)}):</strong> ${esc(ac.reason)}
          <div style="margin-top:6px;font-family:var(--mono);font-size:12px;">
            IMD Target: ${esc(ac.imd_source_timestamp_utc)} | HDF5 Nominal: ${esc(ac.hdf5_nominal_timestamp_utc)} (Scan: ${esc(ac.hdf5_scan_start_utc)} → ${esc(ac.hdf5_scan_end_utc)}, Offset: +${ac.offset_minutes_recomputed} min ${esc(ac.physical_temporal_role_recomputed)})
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-head">
          <h2>30 Independent Cyclone Systems (${filteredCyclones.length} shown)</h2>
          <input type="text" id="cycloneFilterInput" style="max-width:300px;" placeholder="Filter ID, name, basin, satellite..." value="${esc(state.datasetFilter)}" />
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Cyclone ID</th><th>Name</th><th>Year</th><th>Basin</th><th>Platform</th><th class="num">Obs</th><th>IMD Classes</th><th class="num">CV Fold</th></tr></thead>
            <tbody>
              ${filteredCyclones
                .map(
                  (c) => `
                  <tr>
                    <td><code>${esc(c.cyclone_id)}</code></td>
                    <td>${esc(c.cyclone_name)}</td>
                    <td class="num">${c.year}</td>
                    <td>${esc(c.basin)}</td>
                    <td>${esc(c.satellite_platform)}</td>
                    <td class="num">${c.n_observations}</td>
                    <td>${esc(c.classes)}</td>
                    <td class="num">${c.assigned_test_fold}</td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;

    document.getElementById("cycloneFilterInput").addEventListener("input", (ev) => {
      state.datasetFilter = ev.target.value;
      const pos = ev.target.selectionStart;
      renderDataset();
      const inp = document.getElementById("cycloneFilterInput");
      inp.focus();
      if (pos !== null) inp.setSelectionRange(pos, pos);
    });
  }

  // Module 7: Research Limitations
  function renderLimitations() {
    const limits = [
      ["1. Small Sample Size (n = 42 across 30 Cyclones)", "Only 27–29 observations are available per training fold across 6 classes. Performance estimates carry high finite-sample variance and cross-fold rank instability (RF Spearman 0.6434; LogReg 0.5689).", false],
      ["2. Limited ESCS+ Support (5 Observations / 3 Cyclones)", "All 5 ESCS+ samples originate from just 3 cyclones (Fani, KYAAR, AMPHAN), leaving only 2 training cyclones and 1 held-out cyclone per fold.", true],
      ["3. Cyclone-Grouped Cross-Validation Constraints", "Observations from the same cyclone share background cloud shield and track trajectory. Grouping strictly by cyclone_id prevents storm-identity leakage but limits effective degrees of freedom to 30 systems.", false],
      ["4. CNN Overfitting & Instability (Macro-F1 = 0.1376)", "Phase 3E demonstrated that even a compact 1,960-parameter 2D CNN diverges between training loss (1.19–1.27) and validation loss (1.93–2.05) across folds and yields unstable multi-seed predictions (agreement 0.2302). CNNs are excluded from inference.", true],
      ["5. Lack of Independent External Validation", "The persisted Phase 4A Random Forest and Logistic Regression models are fit on all 42 Protocol A samples for interface demonstration only. No unseen post-2025 or out-of-sample test set has been evaluated.", true],
      ["6. No Automatic Cyclone-Centre Detection", "Feature extraction and inference require accurate prior knowledge of storm-centre latitude/longitude. External uploads must provide coordinates within crop bounds and documented source provenance. Automatic crop-midpoint fallback is disabled. User-supplied coordinates are documented but are not independently verified.", false],
      ["7. Probability Calibration Limitations", "Random Forest outputs raw averaged tree-vote proportions. Logistic Regression outputs uncalibrated model probability estimates. Neither has undergone probability calibration, and neither should be interpreted as calibrated confidence.", true],
      ["8. Research-Only Scope (No Future Forecasting or Warning)", "Models classify concurrent synoptic IR/WV snapshots only and provide no lead-time forecasting or operational cyclone warning capability. Strictly unsuited for disaster management or public advisories.", true],
    ];

    document.getElementById("mod-limitations").innerHTML = `
      <div class="mod-header">
        <div>
          <h1>Research Limitations & Responsible Scope</h1>
          <p>Explicit scientific constraints governing interpretation of CycloneSense results.</p>
        </div>
        <span class="chip orange">Academic Research Prototype</span>
      </div>
      <div class="grid-2">
        ${limits
          .map(
            ([t, body, isWarn]) => `
            <div class="card limitation-card ${isWarn ? "warn" : ""}">
              <h3>${esc(t)}</h3>
              <p class="kpi-sub" style="margin:0;font-size:13.5px;color:var(--text-secondary);">${esc(body)}</p>
            </div>`
          )
          .join("")}
      </div>
    `;
  }

  async function init() {
    try {
      const [ov, samp, comp, exp, ds] = await Promise.all([
        apiGet("/api/overview"),
        apiGet("/api/samples"),
        apiGet("/api/model-comparison"),
        apiGet("/api/explainability"),
        apiGet("/api/dataset-explorer"),
      ]);
      state.overview = ov;
      state.samples = samp.samples || [];
      state.comparison = comp;
      state.explainability = exp;
      state.dataset = ds;

      renderOverview();
      renderExplorer();
      renderInferenceShell();
      renderComparison();
      renderExplainability();
      renderDataset();
      renderLimitations();
    } catch (err) {
      document.getElementById("contentRoot").innerHTML = `<div class="notice danger">Failed to initialize dashboard data: ${esc(err.message)}</div>`;
    }
  }

  init();
})();
