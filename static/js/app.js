const state = {
  user: {
    role: "Petugas",
    name: "MA Regu 03",
    email: "regu03.manggala@kehutanan.go.id",
  },
  isOnline: true,
  patrolActive: true,
  patrolSeconds: 5058,
  patrolDistance: 4.7,
  gpsPoints: 47,
  regions: [],
  activeRegionId: "KAB-001",
  currentPeat: 1,
  lastRequest: null,
  lastPrediction: null,
  auditLogs: [],
  auditFilter: "ALL",
  patrolLogs: [],
  offlineQueue: JSON.parse(localStorage.getItem("sipp_offline_queue") || "[]"),
  selectedVerifyType: "VERIFIKASI_RAWAN",
  optimalThreshold: 0.34,
  map: null,
  polygonLayers: {},
  labelMarkers: {},
  timerHandle: null,
  autoSyncHandle: null,
  debounceHandle: null,
};

function showToast(message, variant = "default") {
  const stack = document.getElementById("toastStack");
  const item = document.createElement("div");
  item.className = "toast-item" + (variant !== "default" ? " " + variant : "");
  item.textContent = message;
  stack.appendChild(item);
  setTimeout(() => {
    item.style.opacity = "0";
    item.style.transform = "translateY(8px)";
    item.style.transition = "all 0.25s ease";
    setTimeout(() => item.remove(), 260);
  }, 3400);
}

function formatDuration(totalSec) {
  const hrs = String(Math.floor(totalSec / 3600)).padStart(2, "0");
  const mins = String(Math.floor((totalSec % 3600) / 60)).padStart(2, "0");
  const secs = String(totalSec % 60).padStart(2, "0");
  return `${hrs}:${mins}:${secs}`;
}

function getRiskVisuals(level) {
  if (level === "Tinggi") {
    return {
      key: "tinggi",
      color: "#dc2626",
      fillColor: "#ef4444",
      headline: "Indikasi Risiko Kebakaran Tinggi",
      pill: "● TERDETEKSI RISIKO",
    };
  }
  if (level === "Sedang") {
    return {
      key: "sedang",
      color: "#d97706",
      fillColor: "#f59e0b",
      headline: "Indikasi Risiko Kebakaran Sedang",
      pill: "● PERLU PEMANTAUAN",
    };
  }
  return {
    key: "rendah",
    color: "#0c7a52",
    fillColor: "#10b981",
    headline: "Kondisi Sektor Relatif Aman",
    pill: "● RISIKO RENDAH",
  };
}

function getAlertClass(status) {
  if (status === "Siaga Tinggi") return "siaga";
  if (status === "Waspada") return "waspada";
  return "normal";
}

function openModal(id) {
  document.getElementById(id).classList.remove("hidden");
}

function closeModal(id) {
  document.getElementById(id).classList.add("hidden");
}

function initLogin() {
  const roleBtns = document.querySelectorAll("#roleSelector .role-btn");
  const emailInput = document.getElementById("loginEmail");

  roleBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      roleBtns.forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.user.role = btn.dataset.role;
      state.user.name = btn.dataset.name;
      state.user.email = btn.dataset.email;
      emailInput.value = btn.dataset.email;
    });
  });

  document.getElementById("forgotBtn").addEventListener("click", () => {
    showToast("Hubungi administrator Daops KLHK untuk reset sandi instansi.", "warn");
  });

  document.getElementById("loginForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    state.user.email = emailInput.value.trim() || state.user.email;
    document.getElementById("userDisplay").textContent = `${state.user.name} · ${state.user.role}`;
    document.getElementById("userAvatar").textContent = state.user.role.charAt(0).toUpperCase();
    document.getElementById("routeStatusText").textContent = `Rute sedang direkam · ${state.user.name}`;
    document.getElementById("loginView").classList.add("hidden");
    document.getElementById("appShell").classList.remove("hidden");
    await bootDashboard();
    showToast(`Selamat datang, ${state.user.name} (${state.user.role}).`);
  });

  document.getElementById("logoutBtn").addEventListener("click", () => {
    document.getElementById("appShell").classList.add("hidden");
    document.getElementById("loginView").classList.remove("hidden");
    showToast("Sesi patroli telah ditutup.");
  });
}

function initTabs() {
  const tabs = document.querySelectorAll("#mainNav .nav-tab");
  const panels = document.querySelectorAll(".tab-panel");
  tabs.forEach((tab) => {
    tab.addEventListener("click", async () => {
      tabs.forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      const target = tab.dataset.tab;
      panels.forEach((p) => p.classList.toggle("hidden", p.id !== target));
      if (target === "mapTab" && state.map) {
        setTimeout(() => state.map.invalidateSize(), 120);
      }
      if (target === "modelTab") {
        await Promise.all([loadModelHealth(), loadPredictionHistory()]);
      }
    });
  });
}

function initNetworkToggle() {
  const btn = document.getElementById("networkToggleBtn");
  const banner = document.getElementById("offlineBanner");
  const statusText = document.getElementById("networkStatusText");

  const applyNetworkState = () => {
    btn.className = "status-toggle-pill " + (state.isOnline ? "online" : "offline");
    statusText.textContent = state.isOnline ? "ONLINE" : "OFFLINE";
    banner.classList.toggle("hidden", state.isOnline);
    document.getElementById("gpsAccuracy").textContent = state.isOnline ? "Akurat" : "GPS Lokal";
  };

  btn.addEventListener("click", () => {
    state.isOnline = !state.isOnline;
    applyNetworkState();
    showToast(
      state.isOnline
        ? "Koneksi pulih. Sistem kembali ONLINE."
        : "Simulasi area blank spot: Mode OFFLINE aktif.",
      state.isOnline ? "default" : "warn"
    );
  });

  document.getElementById("bannerGoOnlineBtn").addEventListener("click", () => {
    state.isOnline = true;
    applyNetworkState();
    showToast("Koneksi kembali ONLINE. Anda dapat menyinkronkan antrean patroli.");
  });
}

function startPatrolTimer() {
  if (state.timerHandle) clearInterval(state.timerHandle);
  state.timerHandle = setInterval(() => {
    if (!state.patrolActive) return;
    state.patrolSeconds += 1;
    if (state.patrolSeconds % 25 === 0) {
      state.patrolDistance = Number((state.patrolDistance + 0.1).toFixed(1));
      state.gpsPoints += 1;
    }
    document.getElementById("patrolTimer").textContent = formatDuration(state.patrolSeconds);
    document.getElementById("patrolDistance").textContent = `${state.patrolDistance.toFixed(1)} km`;
    document.getElementById("gpsPointsCounter").textContent = `${state.gpsPoints} titik GPS tersimpan`;
  }, 1000);
}

function startAutoSyncTimer() {
  if (state.autoSyncHandle) clearInterval(state.autoSyncHandle);
  state.autoSyncHandle = setInterval(() => {
    const enabled = document.getElementById("autoSyncToggle").checked;
    if (enabled && state.isOnline && !document.getElementById("appShell").classList.contains("hidden")) {
      triggerRealtimeSync(false);
    }
  }, 300000);
}

function initMapControls() {
  const toggleBtn = document.getElementById("togglePatrolBtn");
  toggleBtn.addEventListener("click", () => {
    state.patrolActive = !state.patrolActive;
    toggleBtn.textContent = state.patrolActive ? "AKHIRI PATROLI" : "MULAI PATROLI";
    document.getElementById("patrolStateText").textContent = state.patrolActive ? "PATROLI AKTIF" : "PATROLI JEDA";
    document.getElementById("routeStatusText").textContent = state.patrolActive
      ? `Rute sedang direkam · ${state.user.name}`
      : `Perekaman rute dijeda · ${state.user.name}`;
    showToast(state.patrolActive ? "Perekaman rute patroli dilanjutkan." : "Patroli dijeda sementara.");
  });

  document.getElementById("recenterMapBtn").addEventListener("click", () => {
    if (state.map) {
      state.map.setView([1.115, 102.145], 10);
    }
  });

  document.getElementById("syncRealtimeBtn").addEventListener("click", () => {
    if (!state.isOnline) {
      showToast("Mode OFFLINE aktif. Pulihkan koneksi ONLINE untuk menarik data realtime.", "warn");
      return;
    }
    triggerRealtimeSync(true);
  });

  document.getElementById("refreshDbHistoryBtn").addEventListener("click", async () => {
    await Promise.all([loadModelHealth(), loadPredictionHistory()]);
    showToast("Statistik dan riwayat database diperbarui.");
  });
}

function initLeafletMap() {
  if (state.map) {
    state.map.invalidateSize();
    return;
  }

  state.map = L.map("map", { zoomControl: true }).setView([1.115, 102.145], 10);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "&copy; OpenStreetMap contributors",
    maxZoom: 18,
  }).addTo(state.map);

  const patrolRoute = [
    [1.042, 102.062],
    [1.064, 102.092],
    [1.084, 102.118],
    [1.102, 102.138],
    [1.118, 102.155],
  ];

  L.polyline(patrolRoute, {
    color: "#0c7a52",
    weight: 4,
    opacity: 0.9,
    dashArray: "8, 8",
  }).addTo(state.map);

  const beaconIcon = L.divIcon({
    className: "",
    html: '<div class="gps-beacon"></div>',
    iconSize: [20, 20],
    iconAnchor: [10, 10],
  });
  L.marker([1.118, 102.155], { icon: beaconIcon })
    .addTo(state.map)
    .bindPopup("<strong>Posisi Aktif MA Regu 03</strong><br/>GPS Akurat · Kec. Sungai Apit");

  const teamPin1 = L.divIcon({
    className: "",
    html: '<div class="team-pin">R1</div>',
    iconSize: [30, 30],
    iconAnchor: [15, 15],
  });
  L.marker([1.215, 102.172], { icon: teamPin1 })
    .addTo(state.map)
    .bindPopup("<strong>MA Regu 01</strong><br/>Siaga Sektor Siak Kecil");

  const teamPin2 = L.divIcon({
    className: "",
    html: '<div class="team-pin">R2</div>',
    iconSize: [30, 30],
    iconAnchor: [15, 15],
  });
  L.marker([1.055, 102.075], { icon: teamPin2 })
    .addTo(state.map)
    .bindPopup("<strong>MA Regu 02</strong><br/>Patroli Sektor Bunga Raya");
}

function renderRegionsOnMap() {
  Object.values(state.polygonLayers).forEach((layer) => state.map.removeLayer(layer));
  Object.values(state.labelMarkers).forEach((marker) => state.map.removeLayer(marker));
  state.polygonLayers = {};
  state.labelMarkers = {};

  const chipsWrap = document.getElementById("sectorChips");
  chipsWrap.innerHTML = "";
  let highCount = 0;

  state.regions.forEach((reg) => {
    const pred = reg.prediction;
    const vis = getRiskVisuals(pred.risk_level);
    const pct = Math.round(pred.risk_probability * 100);
    if (pred.risk_level === "Tinggi") highCount += 1;

    const poly = L.polygon(reg.polygon, {
      color: vis.color,
      weight: reg.id === state.activeRegionId ? 3 : 1.8,
      fillColor: vis.fillColor,
      fillOpacity: reg.id === state.activeRegionId ? 0.40 : 0.26,
    }).addTo(state.map);

    poly.on("click", () => selectRegion(reg.id, true));
    state.polygonLayers[reg.id] = poly;

    const labelIcon = L.divIcon({
      className: "poly-label",
      html: `<div class="poly-label-inner ${vis.key}">
        <span class="poly-label-lvl">${pred.risk_level}</span>
        <span class="poly-label-pct tabular-nums">${pct}%</span>
        <span class="poly-label-name">${reg.short_name}</span>
      </div>`,
      iconSize: [110, 52],
      iconAnchor: [55, 26],
    });
    const marker = L.marker(reg.center, { icon: labelIcon, interactive: false }).addTo(state.map);
    state.labelMarkers[reg.id] = marker;

    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "sector-chip" + (reg.id === state.activeRegionId ? " active" : "");
    chip.innerHTML = `<span class="chip-dot ${vis.key}"></span><span>${reg.short_name}</span><span class="tabular-nums">${pct}%</span>`;
    chip.addEventListener("click", () => selectRegion(reg.id, true));
    chipsWrap.appendChild(chip);
  });

  document.getElementById("kpiHighCount").textContent = `${highCount} / ${state.regions.length}`;
}

function syncSlidersFromRegion(reg) {
  document.getElementById("simRegionId").value = reg.region_id;
  document.getElementById("simDays").value = reg.days_without_rain;
  document.getElementById("simHotspots").value = reg.hotspots_7d;
  document.getElementById("simTemp").value = reg.temp_c;
  document.getElementById("simHumidity").value = reg.humidity_pct;
  document.getElementById("simRain").value = reg.rain_mm;
  state.currentPeat = Number(reg.peat);
  updateSliderLabels();
  updatePeatButtons();
}

function updateSliderLabels() {
  document.getElementById("valDays").textContent = `${document.getElementById("simDays").value} hari`;
  document.getElementById("valHotspots").textContent = `${document.getElementById("simHotspots").value} titik`;
  document.getElementById("valTemp").textContent = `${Number(document.getElementById("simTemp").value).toFixed(1)} °C`;
  document.getElementById("valHumidity").textContent = `${document.getElementById("simHumidity").value}%`;
  document.getElementById("valRain").textContent = `${Number(document.getElementById("simRain").value).toFixed(1)} mm`;
}

function updatePeatButtons() {
  document.querySelectorAll("#peatToggle .peat-opt").forEach((btn) => {
    btn.classList.toggle("active", Number(btn.dataset.peat) === state.currentPeat);
  });
}

async function selectRegion(regionKey, panTo = false) {
  const reg = state.regions.find((r) => r.id === regionKey);
  if (!reg) return;
  state.activeRegionId = reg.id;
  syncSlidersFromRegion(reg);
  document.getElementById("verifyFeedbackBanner").classList.add("hidden");
  if (panTo && state.map) {
    state.map.flyTo(reg.center, 11, { duration: 0.65 });
  }
  const srcLabel = reg.is_live
    ? `${reg.weather_source} + ${reg.hotspot_source}`
    : "Database Cache";
  state.lastRequest = {
    region_id: reg.region_id,
    days_without_rain: reg.days_without_rain,
    peat: reg.peat,
    hotspots_7d: reg.hotspots_7d,
    temp_c: reg.temp_c,
    humidity_pct: reg.humidity_pct,
    rain_mm: reg.rain_mm,
  };
  state.lastPrediction = { ...reg.prediction, data_source: srcLabel };
  renderRegionsOnMap();
  renderPredictionPanel(state.lastPrediction);
  updateLiveInspector();
}

function getCurrentSimulatorPayload(dataSource = "Manual Simulator", saveLog = true) {
  return {
    region_id: document.getElementById("simRegionId").value.trim() || "KAB-001 (Kec. Sungai Apit)",
    days_without_rain: parseInt(document.getElementById("simDays").value, 10),
    peat: state.currentPeat,
    hotspots_7d: parseInt(document.getElementById("simHotspots").value, 10),
    temp_c: parseFloat(document.getElementById("simTemp").value),
    humidity_pct: parseFloat(document.getElementById("simHumidity").value),
    rain_mm: parseFloat(document.getElementById("simRain").value),
    data_source: dataSource,
    save_log: saveLog,
  };
}

async function runPrediction(notify = false, dataSource = "Manual Simulator", saveLog = true) {
  const payload = getCurrentSimulatorPayload(dataSource, saveLog);
  state.lastRequest = {
    region_id: payload.region_id,
    days_without_rain: payload.days_without_rain,
    peat: payload.peat,
    hotspots_7d: payload.hotspots_7d,
    temp_c: payload.temp_c,
    humidity_pct: payload.humidity_pct,
    rain_mm: payload.rain_mm,
  };

  const res = await fetch("/api/v1/risk/predict", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    showToast("Parameter input tidak valid. Periksa rentang angka cuaca.", "danger");
    return;
  }

  const data = await res.json();
  state.lastPrediction = data;

  const activeReg = state.regions.find((r) => r.id === state.activeRegionId);
  if (activeReg) {
    activeReg.days_without_rain = payload.days_without_rain;
    activeReg.peat = payload.peat;
    activeReg.hotspots_7d = payload.hotspots_7d;
    activeReg.temp_c = payload.temp_c;
    activeReg.humidity_pct = payload.humidity_pct;
    activeReg.rain_mm = payload.rain_mm;
    activeReg.prediction = data;
    renderRegionsOnMap();
  }

  renderPredictionPanel(data);
  updateLiveInspector();
  if (saveLog) {
    await Promise.all([loadDbStatsOnly(), loadPredictionHistory()]);
  }
  if (notify) {
    showToast(`Prediksi AI tersimpan ke DB (${Math.round(data.risk_probability * 100)}% · ${data.alert_status}).`);
  }
}

function renderPredictionPanel(data) {
  const vis = getRiskVisuals(data.risk_level);
  const pct = Math.round(data.risk_probability * 100);
  const alertCls = getAlertClass(data.alert_status);

  const statusPill = document.getElementById("resultStatusPill");
  statusPill.className = `status-pill ${vis.key}`;
  statusPill.textContent = vis.pill;

  const alertBadge = document.getElementById("alertBadge");
  alertBadge.className = `alert-badge ${alertCls}`;
  alertBadge.textContent = data.alert_status;

  document.getElementById("resultDataSource").textContent = data.data_source || "Manual Simulator";
  document.getElementById("scoreIconBox").className = `score-icon-box ${vis.key}`;
  document.getElementById("scoreHeadline").textContent = vis.headline;

  const probEl = document.getElementById("probValue");
  probEl.className = `score-percent-inline ${vis.key} tabular-nums`;
  probEl.textContent = `${pct}%`;

  document.getElementById("riskLevelText").textContent = data.risk_level;
  document.getElementById("latencyBadge").textContent = `${data.latency_ms} ms`;

  const meter = document.getElementById("riskMeterFill");
  meter.className = `risk-meter-fill ${vis.key}`;
  meter.style.width = `${Math.max(4, pct)}%`;

  document.getElementById("metaLocation").textContent = data.region_id;
  document.getElementById("metaUpdatedAt").textContent = data.updated_at;
  document.getElementById("kpiSelectedProb").textContent = `${pct}% (${data.risk_level})`;
  document.getElementById("kpiSelectedName").textContent = data.region_id;

  const factorsWrap = document.getElementById("factorsList");
  factorsWrap.innerHTML = "";
  (data.top_factors_detail || []).forEach((f, idx) => {
    const row = document.createElement("div");
    row.className = "factor-row";
    row.innerHTML = `
      <div class="factor-row-top">
        <div class="factor-left">
          <span class="factor-rank">#${idx + 1}</span>
          <span class="factor-name">${f.label}</span>
          <span class="factor-tag mono">${f.key}</span>
        </div>
        <span class="factor-val-badge tabular-nums">${f.value_display}</span>
      </div>
      <div class="factor-reason">${f.reason}</div>
      <div class="factor-bar-bg">
        <div class="factor-bar-fill" style="width:${f.impact_pct}%;"></div>
      </div>
    `;
    factorsWrap.appendChild(row);
  });
}

function updateLiveInspector() {
  document.getElementById("liveReqJson").textContent = JSON.stringify(state.lastRequest || {}, null, 2);
  document.getElementById("liveResJson").textContent = JSON.stringify(state.lastPrediction || {}, null, 2);
}

async function triggerRealtimeSync(notify = true) {
  const btn = document.getElementById("syncRealtimeBtn");
  btn.disabled = true;
  btn.textContent = "Menarik Data Live...";
  try {
    const res = await fetch("/api/v1/realtime/sync", { method: "POST" });
    if (!res.ok) throw new Error("Sync failed");
    const data = await res.json();
    state.regions = data.regions || [];
    updateRealtimeBar({
      is_live: data.live_regions > 0,
      weather_source: data.weather_source,
      hotspot_source: data.hotspot_source,
      last_synced_at: data.synced_at,
    });
    renderRegionsOnMap();
    await selectRegion(state.activeRegionId, false);
    await Promise.all([loadDbStatsOnly(), loadPredictionHistory()]);
    if (notify) {
      showToast(
        data.live_regions > 0
          ? `Berhasil tarik data realtime ${data.live_regions}/5 sektor (${data.weather_source}) & tersimpan ke database.`
          : "API realtime tidak terjangkau. Menggunakan data terakhir dari database.",
        data.live_regions > 0 ? "default" : "warn"
      );
    }
  } catch (err) {
    if (notify) showToast("Gagal menarik data realtime. Cek koneksi internet Anda.", "warn");
  } finally {
    btn.disabled = false;
    btn.textContent = "Sinkron Data Realtime";
  }
}

function updateRealtimeBar(rt) {
  const badge = document.getElementById("realtimeLiveBadge");
  const badgeText = document.getElementById("realtimeBadgeText");
  const isLive = Boolean(rt && rt.is_live);
  badge.className = "live-badge " + (isLive ? "live" : "cache");
  badgeText.textContent = isLive ? "LIVE · REALTIME API" : "DATABASE CACHE";
  document.getElementById("realtimeLastSync").textContent = (rt && rt.last_synced_at) || "-";
  document.getElementById("realtimeSourceSummary").textContent = rt
    ? `${rt.weather_source} · ${rt.hotspot_source}`
    : "Database Lokal";
}

function initSimulator() {
  const sliderIds = ["simDays", "simHotspots", "simTemp", "simHumidity", "simRain"];
  sliderIds.forEach((id) => {
    document.getElementById(id).addEventListener("input", () => {
      updateSliderLabels();
      clearTimeout(state.debounceHandle);
      state.debounceHandle = setTimeout(() => runPrediction(false, "Manual Simulator", false), 180);
    });
  });

  document.querySelectorAll("#peatToggle .peat-opt").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.currentPeat = Number(btn.dataset.peat);
      updatePeatButtons();
      runPrediction(false, "Manual Simulator", false);
    });
  });

  document.getElementById("runPredictBtn").addEventListener("click", () => {
    runPrediction(true, "Manual Simulator", true);
  });

  const presets = {
    ekstrem: { days: 19, peat: 1, hotspots: 6, temp: 35.6, hum: 46, rain: 0.0, label: "Simulasi Kemarau Ekstrem" },
    waspada: { days: 11, peat: 1, hotspots: 3, temp: 33.1, hum: 58.5, rain: 1.0, label: "Simulasi Gambut Waspada" },
    hujan: { days: 0, peat: 0, hotspots: 0, temp: 27.8, hum: 86, rain: 24.0, label: "Simulasi Hujan Deras" },
  };

  document.querySelectorAll("[data-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const p = presets[btn.dataset.preset];
      document.getElementById("simDays").value = p.days;
      document.getElementById("simHotspots").value = p.hotspots;
      document.getElementById("simTemp").value = p.temp;
      document.getElementById("simHumidity").value = p.hum;
      document.getElementById("simRain").value = p.rain;
      state.currentPeat = p.peat;
      updateSliderLabels();
      updatePeatButtons();
      runPrediction(true, p.label, true);
    });
  });

  document.getElementById("restoreLivePresetBtn").addEventListener("click", async () => {
    const res = await fetch("/api/v1/regions");
    const data = await res.json();
    state.regions = data.regions || [];
    renderRegionsOnMap();
    await selectRegion(state.activeRegionId, false);
    showToast("Parameter dikembalikan ke observasi realtime terbaru di database.");
  });
}

function initVerificationAndModals() {
  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
  });

  document.getElementById("openVerifyModalBtn").addEventListener("click", () => {
    if (!state.lastPrediction) return;
    document.getElementById("verifyModalRegion").textContent =
      `${state.lastPrediction.region_id} · Skor AI ${Math.round(state.lastPrediction.risk_probability * 100)}%`;
    document.getElementById("verifyNoteInput").value = "";
    openModal("verifyModal");
  });

  document.getElementById("openAlertModalBtn").addEventListener("click", () => {
    if (!state.lastPrediction) return;
    document.getElementById("alertModalRegion").textContent =
      `${state.lastPrediction.region_id} · Status ${state.lastPrediction.alert_status}`;
    document.getElementById("alertNoteInput").value = "";
    openModal("alertModal");
  });

  document.getElementById("openFindingModalBtn").addEventListener("click", () => {
    document.getElementById("quickNote").value = "";
    openModal("findingModal");
  });

  const choiceRawan = document.getElementById("choiceRawan");
  const choiceAman = document.getElementById("choiceAman");
  choiceRawan.addEventListener("click", () => {
    state.selectedVerifyType = "VERIFIKASI_RAWAN";
    choiceRawan.classList.add("active-rawan");
    choiceAman.classList.remove("active-aman");
  });
  choiceAman.addEventListener("click", () => {
    state.selectedVerifyType = "VERIFIKASI_AMAN";
    choiceAman.classList.add("active-aman");
    choiceRawan.classList.remove("active-rawan");
  });

  document.getElementById("submitVerifyBtn").addEventListener("click", async () => {
    if (!state.lastPrediction) return;
    const notes = document.getElementById("verifyNoteInput").value.trim();
    await submitAuditAction(state.selectedVerifyType, notes);
    closeModal("verifyModal");
  });

  document.getElementById("submitAlertBtn").addEventListener("click", async () => {
    if (!state.lastPrediction) return;
    const notes = document.getElementById("alertNoteInput").value.trim();
    await submitAuditAction("KIRIM_PERINGATAN", notes || "Eskalasi peringatan dini ke Posko BPBD & Dinas.");
    closeModal("alertModal");
  });

  document.getElementById("submitQuickFindingBtn").addEventListener("click", async () => {
    const activeReg = state.regions.find((r) => r.id === state.activeRegionId) || state.regions[0];
    const entry = {
      patrol_id: state.user.name.toUpperCase().replace(/\s+/g, "-"),
      region_id: activeReg ? activeReg.region_id : "KAB-001 (Kec. Sungai Apit)",
      latitude: activeReg ? activeReg.center[0] : 1.1182,
      longitude: activeReg ? activeReg.center[1] : 102.1548,
      duration_sec: state.patrolSeconds,
      distance_km: state.patrolDistance,
      condition: document.getElementById("quickCondition").value,
      notes: document.getElementById("quickNote").value.trim() || "Temuan lapangan dicatat cepat dari peta aktif.",
      timestamp_local: new Date().toLocaleString("id-ID"),
      sync_mode: state.isOnline ? "Online" : "Offline Queue",
    };
    await savePatrolEntry(entry);
    closeModal("findingModal");
  });
}

async function submitAuditAction(actionType, notes) {
  const pred = state.lastPrediction;
  const res = await fetch("/api/v1/verify", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      region_id: pred.region_id,
      risk_probability: pred.risk_probability,
      risk_level: pred.risk_level,
      alert_status: pred.alert_status,
      action_type: actionType,
      operator_name: state.user.name,
      operator_role: state.user.role,
      notes: notes,
    }),
  });
  const data = await res.json();
  await Promise.all([loadAuditLogs(), loadDbStatsOnly()]);

  const fb = document.getElementById("verifyFeedbackBanner");
  fb.classList.remove("hidden");
  fb.textContent = `✓ ${data.entry.action_label} oleh ${state.user.name} (${data.entry.timestamp}) tersimpan ke tabel audit_logs.`;

  showToast(
    actionType === "KIRIM_PERINGATAN"
      ? `Peringatan Siaga untuk ${pred.region_id} telah dikirim ke BPBD.`
      : `Verifikasi lapangan oleh ${state.user.name} tersimpan ke database.`,
    actionType === "KIRIM_PERINGATAN" ? "danger" : "default"
  );
}

async function loadAuditLogs() {
  const res = await fetch("/api/v1/audit-logs");
  const data = await res.json();
  state.auditLogs = data.logs || [];
  document.getElementById("auditBadge").textContent = state.auditLogs.length;
  document.getElementById("kpiAuditCount").textContent = state.auditLogs.length;
  renderAuditTable();
}

function renderAuditTable() {
  const tbody = document.getElementById("auditLogsBody");
  tbody.innerHTML = "";
  const filtered =
    state.auditFilter === "ALL"
      ? state.auditLogs
      : state.auditLogs.filter((l) => l.action_type === state.auditFilter);

  filtered.forEach((log) => {
    const pct = Math.round(log.risk_probability * 100);
    const vis = getRiskVisuals(log.risk_level);
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td><div class="mono" style="font-weight:700; font-size:12px;">${log.id}</div><div style="font-size:11.5px; color:var(--text-muted);">${log.timestamp}</div></td>
      <td style="font-weight:700;">${log.region_id}</td>
      <td><span class="status-pill ${vis.key} tabular-nums">${pct}% · ${log.risk_level}</span></td>
      <td><span class="alert-badge ${getAlertClass(log.alert_status)}">${log.alert_status}</span></td>
      <td style="font-weight:700;">${log.action_label}</td>
      <td><div>${log.operator_name}</div><div style="font-size:11.5px; color:var(--text-muted);">${log.operator_role}</div></td>
      <td style="max-width:260px; color:var(--text-secondary);">${log.notes}</td>
    `;
    tbody.appendChild(tr);
  });
}

function initAuditFilters() {
  const btns = document.querySelectorAll("#auditFilterRow .preset-btn");
  btns.forEach((btn) => {
    btn.addEventListener("click", () => {
      btns.forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.auditFilter = btn.dataset.filter;
      renderAuditTable();
    });
  });
}

function persistOfflineQueue() {
  localStorage.setItem("sipp_offline_queue", JSON.stringify(state.offlineQueue));
  renderOfflineQueue();
}

function renderOfflineQueue() {
  const count = state.offlineQueue.length;
  const badge = document.getElementById("offlineBadge");
  const box = document.getElementById("offlineQueueBox");
  const list = document.getElementById("offlineQueueList");

  badge.textContent = count;
  badge.classList.toggle("hidden", count === 0);
  box.classList.toggle("hidden", count === 0);
  document.getElementById("offlineQueueTitle").textContent = `${count} catatan patroli menunggu sinkronisasi ke database`;

  list.innerHTML = "";
  state.offlineQueue.forEach((item) => {
    const row = document.createElement("div");
    row.style.cssText = "background:#ffffff; border:1px solid #f3d082; border-radius:9px; padding:8px 10px;";
    row.innerHTML = `<strong>${item.region_id}</strong> · ${item.condition}<div style="color:var(--text-secondary); font-size:11.5px;">${item.notes}</div>`;
    list.appendChild(row);
  });
}

async function savePatrolEntry(entry) {
  if (!state.isOnline) {
    state.offlineQueue.unshift(entry);
    persistOfflineQueue();
    showToast("Mode Offline: Temuan disimpan di antrean lokal perangkat.", "warn");
    return;
  }

  const res = await fetch("/api/v1/patrol/sync", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify([entry]),
  });
  const data = await res.json();
  await Promise.all([loadPatrolLogs(), loadDbStatsOnly()]);
  showToast(data.message);
}

async function loadPatrolLogs() {
  const res = await fetch("/api/v1/patrol/logs");
  const data = await res.json();
  state.patrolLogs = data.logs || [];
  const tbody = document.getElementById("patrolLogsBody");
  tbody.innerHTML = "";
  state.patrolLogs.forEach((log) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td class="tabular-nums" style="white-space:nowrap; font-size:12px;">${log.timestamp_local || "-"}</td>
      <td><div style="font-weight:700;">${log.region_id}</div><div class="mono" style="font-size:11px; color:var(--text-muted);">${log.patrol_id} · (${Number(log.latitude).toFixed(4)}, ${Number(log.longitude).toFixed(4)})</div></td>
      <td style="font-weight:700; color:var(--emerald-700);">${log.condition}</td>
      <td style="color:var(--text-secondary);">${log.notes}</td>
      <td><span class="factor-tag">${log.sync_mode}</span></td>
    `;
    tbody.appendChild(tr);
  });
}

function initPatrolForm() {
  document.getElementById("patrolForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const entry = {
      patrol_id: state.user.name.toUpperCase().replace(/\s+/g, "-"),
      region_id: document.getElementById("patrolRegion").value,
      latitude: parseFloat(document.getElementById("patrolLat").value),
      longitude: parseFloat(document.getElementById("patrolLng").value),
      duration_sec: state.patrolSeconds,
      distance_km: state.patrolDistance,
      condition: document.getElementById("patrolCondition").value,
      notes: document.getElementById("patrolNotes").value.trim(),
      timestamp_local: new Date().toLocaleString("id-ID"),
      sync_mode: state.isOnline ? "Online" : "Offline Queue",
    };
    await savePatrolEntry(entry);
    document.getElementById("patrolNotes").value = "";
  });

  document.getElementById("syncOfflineBtn").addEventListener("click", async () => {
    if (state.offlineQueue.length === 0) {
      showToast("Tidak ada antrean offline yang perlu disinkronkan.");
      return;
    }
    if (!state.isOnline) {
      showToast("Koneksi masih OFFLINE. Aktifkan ONLINE di pojok kanan atas untuk sinkronisasi.", "warn");
      return;
    }
    const payload = state.offlineQueue.map((item) => ({ ...item, sync_mode: "Synced (Batch Offline)" }));
    const res = await fetch("/api/v1/patrol/sync", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    state.offlineQueue = [];
    persistOfflineQueue();
    await Promise.all([loadPatrolLogs(), loadDbStatsOnly()]);
    showToast(data.message);
  });
}

function applyDbStatsUI(dbInfo) {
  if (!dbInfo) return;
  const tables = dbInfo.tables || {};
  const totalObsPred = (tables.realtime_observations || 0) + (tables.prediction_logs || 0);
  document.getElementById("dbEnginePill").textContent = `DB: ${dbInfo.engine} Connected`;
  document.getElementById("kpiDbRecords").textContent = `${totalObsPred} baris`;
  document.getElementById("kpiDbSub").textContent = `${tables.realtime_observations || 0} observasi · ${tables.prediction_logs || 0} prediksi (${dbInfo.engine})`;
  document.getElementById("dbDetailHeader").textContent = `Engine: ${dbInfo.engine} (${dbInfo.target}) · Status: ${dbInfo.status.toUpperCase()}`;

  document.getElementById("dbCountRegions").textContent = tables.regions || 0;
  document.getElementById("dbCountObs").textContent = tables.realtime_observations || 0;
  document.getElementById("dbCountPred").textContent = tables.prediction_logs || 0;
  document.getElementById("dbCountAudit").textContent = tables.audit_logs || 0;
  document.getElementById("dbCountPatrol").textContent = tables.patrol_logs || 0;
}

async function loadDbStatsOnly() {
  const res = await fetch("/api/v1/db/stats");
  const data = await res.json();
  applyDbStatsUI(data);
}

async function loadPredictionHistory() {
  const res = await fetch("/api/v1/predictions/history?limit=15");
  const data = await res.json();
  const tbody = document.getElementById("predictionHistoryBody");
  tbody.innerHTML = "";
  (data.predictions || []).forEach((item) => {
    const pct = Math.round(item.risk_probability * 100);
    const vis = getRiskVisuals(item.risk_level);
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td class="tabular-nums" style="white-space:nowrap; font-size:12px;">${item.created_at}</td>
      <td style="font-weight:700;">${item.region_id}</td>
      <td class="tabular-nums" style="font-size:12px; color:var(--text-secondary);">${item.temp_c}°C · RH ${item.humidity_pct}% · ${item.days_without_rain}h kering · ${item.hotspots_7d} hotspot</td>
      <td><span class="status-pill ${vis.key} tabular-nums">${pct}% · ${item.risk_level}</span></td>
      <td><span class="alert-badge ${getAlertClass(item.alert_status)}">${item.alert_status}</span></td>
      <td style="font-size:12px; color:var(--text-secondary);">${item.data_source}</td>
    `;
    tbody.appendChild(tr);
  });
}

async function loadModelHealth() {
  const res = await fetch("/api/v1/health");
  const data = await res.json();
  const m = data.metrics || {};
  state.optimalThreshold = data.optimal_threshold || 0.34;
  const thPct = Math.round(state.optimalThreshold * 100);

  document.getElementById("thresholdMarker").style.left = `${thPct}%`;
  document.getElementById("thresholdLabelText").textContent = `Ambang deteksi ${thPct}%`;

  document.getElementById("mRecall").textContent = `${(m.recall * 100).toFixed(2)}%`;
  document.getElementById("mFnr").textContent = `FNR: ${(m.fnr * 100).toFixed(2)}% (Target < 10%)`;
  document.getElementById("mPrecision").textContent = `${(m.precision * 100).toFixed(2)}%`;
  document.getElementById("mF1").textContent = `F1-Score: ${(m.f1 * 100).toFixed(2)}%`;
  document.getElementById("mFpr").textContent = `${(m.fpr * 100).toFixed(2)}%`;
  document.getElementById("mAcc").textContent = `Accuracy: ${(m.accuracy * 100).toFixed(2)}%`;
  document.getElementById("mAuc").textContent = `${m.roc_auc.toFixed(4)}`;
  document.getElementById("mDataset").textContent = `${data.dataset_size.toLocaleString("id-ID")} observasi · Th ${state.optimalThreshold}`;

  applyDbStatsUI(data.database);
  updateRealtimeBar(data.realtime);

  const cmp = data.comparison || {};
  const rows = [
    { name: "PoC Awal LKP 6 (RF 1.500 Sintetis)", th: 0.26, recall: 0.8571, precision: 0.4034, fpr: 0.2226, f1: 0.5486, highlight: false },
    { name: "Random Forest (6.000 Data Berpola Kaggle)", ...cmp.random_forest, highlight: false },
    { name: "Gradient Boosting / GBM (250 Trees)", ...cmp.gradient_boosting, highlight: false },
    { name: "Calibrated Ensemble (45% RF + 55% GBM · Aktif)", ...cmp.calibrated_ensemble, highlight: true },
  ];

  const tbody = document.getElementById("modelComparisonBody");
  tbody.innerHTML = "";
  rows.forEach((r) => {
    const tr = document.createElement("tr");
    if (r.highlight) tr.style.background = "#effaf5";
    const thVal = r.threshold ?? r.th;
    tr.innerHTML = `
      <td style="font-weight:${r.highlight ? 800 : 600}; color:${r.highlight ? "var(--emerald-700)" : "var(--text-primary)"};">${r.name}</td>
      <td class="tabular-nums">${thVal}</td>
      <td class="tabular-nums" style="font-weight:700;">${(r.recall * 100).toFixed(2)}%</td>
      <td class="tabular-nums">${(r.precision * 100).toFixed(2)}%</td>
      <td class="tabular-nums">${(r.fpr * 100).toFixed(2)}%</td>
      <td class="tabular-nums">${(r.f1 * 100).toFixed(2)}%</td>
    `;
    tbody.appendChild(tr);
  });
}

async function bootDashboard() {
  initLeafletMap();
  const [regRes] = await Promise.all([
    fetch("/api/v1/regions"),
    loadModelHealth(),
    loadAuditLogs(),
    loadPatrolLogs(),
    loadPredictionHistory(),
  ]);
  const regData = await regRes.json();
  state.regions = regData.regions || [];
  renderRegionsOnMap();
  renderOfflineQueue();
  await selectRegion(state.activeRegionId, false);
  startPatrolTimer();
  startAutoSyncTimer();
}

document.addEventListener("DOMContentLoaded", () => {
  initLogin();
  initTabs();
  initNetworkToggle();
  initMapControls();
  initSimulator();
  initVerificationAndModals();
  initAuditFilters();
  initPatrolForm();
});
