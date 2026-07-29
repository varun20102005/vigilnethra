/* VigilNetra Production Dashboard v2
 * Features: SSE real-time updates, API error recovery, loading states,
 * toast notifications, camera reconnect, skeleton loader, chart with 4 datasets
 */

"use strict";

// ── State ──────────────────────────────────────────────────────────────────
let map = null;
let vehicleMarker = null;
let gpsTrail = null;
let telemetryChart = null;
let sseSource = null;
let pollInterval = null;
let consecutiveErrors = 0;
let cameraRetryTimer = null;

const MAX_CHART_POINTS = 40;
const POLL_INTERVAL_MS  = 1500;
const SSE_RETRY_MS      = 5000;
const CAM_RETRY_MS      = 4000;

const chartData = {
    labels: [],
    datasets: [
        {
            label: "Speed (km/h)",
            data: [], yAxisID: "yLeft",
            borderColor: "#00f2fe", backgroundColor: "rgba(0,242,254,0.08)",
            fill: true, tension: 0.4, pointRadius: 0, borderWidth: 2
        },
        {
            label: "G-Force (G)",
            data: [], yAxisID: "yLeft",
            borderColor: "#ff2d78", backgroundColor: "rgba(255,45,120,0.07)",
            fill: true, tension: 0.4, pointRadius: 0, borderWidth: 2
        },
        {
            label: "RPM (x100)",
            data: [], yAxisID: "yLeft",
            borderColor: "#ffd740", backgroundColor: "rgba(255,215,64,0.05)",
            fill: false, tension: 0.4, pointRadius: 0, borderWidth: 1.5
        },
        {
            label: "Coolant °C",
            data: [], yAxisID: "yRight",
            borderColor: "#00e676", backgroundColor: "transparent",
            fill: false, tension: 0.4, pointRadius: 0, borderWidth: 1.5,
            borderDash: [4, 3]
        }
    ]
};

// ── Init ───────────────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
    initLeafletMap();
    initChart();
    renderSkeletonTable();
    startTelemetry();
    fetchIncidentsLog();
    setupCameraFeed();
});

// ── Toast System ───────────────────────────────────────────────────────────
function showToast(message, type = "info", duration = 4000) {
    const icons = { success: "fa-check-circle", error: "fa-circle-exclamation",
                    warning: "fa-triangle-exclamation", info: "fa-circle-info" };
    const container = document.getElementById("toast-container");
    const el = document.createElement("div");
    el.className = `vn-toast toast-${type}`;
    el.innerHTML = `
        <i class="fa-solid ${icons[type] || icons.info}"></i>
        <span>${message}</span>
        <button class="toast-dismiss" onclick="this.closest('.vn-toast').remove()">
            <i class="fa-solid fa-xmark"></i>
        </button>`;
    container.appendChild(el);
    setTimeout(() => el && el.remove(), duration);
}

// ── API Error Banner ───────────────────────────────────────────────────────
function setApiBanner(visible, message = "") {
    const banner = document.getElementById("api-error-banner");
    if (visible) {
        banner.innerHTML = `<i class="fa-solid fa-wifi me-2"></i>${message}`;
        banner.style.display = "block";
    } else {
        banner.style.display = "none";
    }
}

// ── System Status Badge ────────────────────────────────────────────────────
function setSystemStatus(state) {
    const badge = document.getElementById("system-status-badge");
    badge.className = "system-status-badge";
    if (state === "online") {
        badge.classList.add("status-online");
        badge.innerHTML = `<i class="fa-solid fa-circle animate-pulse"></i>SYSTEM ONLINE`;
    } else if (state === "degraded") {
        badge.classList.add("status-warning");
        badge.innerHTML = `<i class="fa-solid fa-circle-dot animate-pulse"></i>DEGRADED`;
    } else {
        badge.classList.add("status-offline");
        badge.innerHTML = `<i class="fa-solid fa-circle-xmark"></i>OFFLINE`;
    }
}

// ── Leaflet GPS Map ────────────────────────────────────────────────────────
function initLeafletMap() {
    map = L.map("gps-map", { zoomControl: true, attributionControl: false })
             .setView([37.7749, -122.4194], 14);

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19
    }).addTo(map);

    const carIcon = L.divIcon({
        className: "custom-car-icon",
        html: `<i class="fa-solid fa-car-side text-info fs-3 animate-pulse" style="text-shadow:0 0 12px #00f2fe;"></i>`,
        iconSize: [32, 32],
        iconAnchor: [16, 16]
    });

    vehicleMarker = L.marker([37.7749, -122.4194], { icon: carIcon })
        .addTo(map)
        .bindPopup("<b>VigilNetra Vehicle</b><br>Live Tracking Active");

    // GPS breadcrumb trail (last 100 positions)
    gpsTrail = L.polyline([], {
        color: "#00f2fe",
        weight: 2,
        opacity: 0.5,
        dashArray: "4 6"
    }).addTo(map);
}

function updateMapPosition(lat, lon) {
    if (!vehicleMarker || !map || !lat || !lon) return;
    const pos = [lat, lon];
    vehicleMarker.setLatLng(pos);
    map.panTo(pos, { animate: true, duration: 0.8 });

    // Append to trail (cap at 100)
    const trail = gpsTrail.getLatLngs();
    trail.push(pos);
    if (trail.length > 100) trail.shift();
    gpsTrail.setLatLngs(trail);
}

// ── Chart.js ───────────────────────────────────────────────────────────────
function initChart() {
    const ctx = document.getElementById("telemetry-chart").getContext("2d");
    telemetryChart = new Chart(ctx, {
        type: "line",
        data: chartData,
        options: {
            animation: false,
            responsive: true,
            maintainAspectRatio: false,
            interaction: { mode: "index", intersect: false },
            scales: {
                x: {
                    grid: { color: "rgba(255,255,255,0.04)" },
                    ticks: { color: "#6b7a99", maxTicksLimit: 8, font: { size: 10, family: "Inter" } }
                },
                yLeft: {
                    type: "linear",
                    position: "left",
                    grid: { color: "rgba(255,255,255,0.04)" },
                    ticks: { color: "#6b7a99", font: { size: 10, family: "Inter" } }
                },
                yRight: {
                    type: "linear",
                    position: "right",
                    grid: { drawOnChartArea: false },
                    ticks: { color: "#00e676", font: { size: 10, family: "Inter" } }
                }
            },
            plugins: {
                legend: {
                    labels: {
                        color: "#8b95a8",
                        font: { size: 11, family: "Inter" },
                        usePointStyle: true,
                        pointStyleWidth: 12,
                        padding: 16
                    }
                },
                tooltip: {
                    backgroundColor: "rgba(7,11,20,0.92)",
                    borderColor: "rgba(0,242,254,0.3)",
                    borderWidth: 1,
                    titleColor: "#00f2fe",
                    bodyColor: "#c8d0e0",
                    padding: 10,
                    callbacks: {
                        label: ctx => ` ${ctx.dataset.label}: ${ctx.parsed.y?.toFixed(2)}`
                    }
                }
            }
        }
    });
}

function pushChartPoint(speed, gforce, rpm, temp) {
    const t = new Date().toLocaleTimeString("en", { hour12: false, hour: "2-digit", minute: "2-digit", second: "2-digit" });
    const ds = chartData.datasets;
    const maxPts = MAX_CHART_POINTS;

    if (chartData.labels.length >= maxPts) {
        chartData.labels.shift();
        ds.forEach(d => d.data.shift());
    }

    chartData.labels.push(t);
    ds[0].data.push(speed ?? 0);
    ds[1].data.push(gforce ?? 1);
    ds[2].data.push((rpm ?? 0) / 100);
    ds[3].data.push(temp ?? 0);

    telemetryChart.update("none");
}

// ── Telemetry — SSE with HTTP polling fallback ─────────────────────────────
function startTelemetry() {
    if (typeof EventSource !== "undefined") {
        connectSSE();
    } else {
        startPolling();
    }
}

function connectSSE() {
    if (sseSource) { sseSource.close(); sseSource = null; }

    sseSource = new EventSource("/api/telemetry/stream");

    sseSource.addEventListener("telemetry", e => {
        try {
            handleTelemetryData(JSON.parse(e.data));
        } catch (err) {
            console.warn("SSE parse error:", err);
        }
    });

    sseSource.onopen = () => {
        consecutiveErrors = 0;
        setSystemStatus("online");
        setApiBanner(false);
        if (pollInterval) { clearInterval(pollInterval); pollInterval = null; }
    };

    sseSource.onerror = () => {
        sseSource.close();
        sseSource = null;
        consecutiveErrors++;
        if (consecutiveErrors === 1) {
            setSystemStatus("degraded");
            setApiBanner(true, "SSE stream lost — falling back to REST polling...");
        }
        // Fallback to polling; retry SSE after 30s
        startPolling();
        setTimeout(() => { if (!sseSource) connectSSE(); }, 30000);
    };
}

function startPolling() {
    if (pollInterval) return;
    pollInterval = setInterval(async () => {
        try {
            const res = await fetch("/api/telemetry/live", { signal: AbortSignal.timeout(3000) });
            if (!res.ok) throw new Error(`HTTP ${res.status}`);
            const data = await res.json();
            handleTelemetryData(data);
            consecutiveErrors = 0;
            setSystemStatus("online");
            setApiBanner(false);
        } catch (err) {
            consecutiveErrors++;
            if (consecutiveErrors >= 3) {
                setSystemStatus("offline");
                setApiBanner(true, `API unreachable — retrying... (${err.message})`);
            }
        }
    }, POLL_INTERVAL_MS);
}

function handleTelemetryData(data) {
    if (!data) return;

    // Defensive access with fallbacks
    const gps     = data.gps     || {};
    const sensors = data.sensors || {};
    const ai      = data.ai      || {};

    const speed   = gps.speed_kmh     ?? 0;
    const gforce  = sensors.total_g_force ?? 1.0;
    const rpm     = sensors.rpm        ?? 0;
    const temp    = sensors.coolant_temp_c ?? 0;
    const fuel    = sensors.fuel_level_percent ?? 0;
    const lat     = gps.latitude  ?? null;
    const lon     = gps.longitude ?? null;
    const sats    = gps.satellites ?? 0;
    const alt     = gps.altitude  ?? 0;
    const fix     = gps.fix_status || "No Fix";
    const ax      = sensors.g_force_x ?? 0;
    const ay      = sensors.g_force_y ?? 0;

    // ── Update metric cards ──
    updateVal("metric-speed", `${speed.toFixed(1)} <small class="fs-6 text-muted">km/h</small>`);
    updateVal("metric-gforce", `${gforce.toFixed(2)} <small class="fs-6 text-muted">G</small>`);
    updateVal("metric-satellites", `${sats} <small class="fs-6 text-muted">Sats</small>`);

    // AI hazard badge
    const hazard = ai.severity_label || (gforce > 3.5 ? "ALERT" : "NORMAL");
    const aiEl = document.getElementById("metric-ai-status");
    aiEl.textContent = hazard;
    aiEl.className = gforce > 3.5 ? "fs-4 fw-bold text-danger animate-pulse" : "fs-4 fw-bold text-success";

    // ── OBD/IMU panel ──
    updateVal("obd-rpm",  `${rpm.toLocaleString()} RPM`);
    updateVal("obd-temp", `${temp} °C`);
    updateVal("obd-fuel", `${fuel} %`);
    updateVal("imu-angles", `R: ${(sensors.roll_deg ?? 0).toFixed(1)}° | P: ${(sensors.pitch_deg ?? 0).toFixed(1)}°`);

    // ── GPS ──
    if (lat !== null) {
        document.getElementById("gps-lat").textContent = lat.toFixed(5);
        document.getElementById("gps-lon").textContent = lon.toFixed(5);
        document.getElementById("gps-alt").textContent = `${alt.toFixed(0)}m`;
        document.getElementById("gps-fix-quality").textContent = fix;
        updateMapPosition(lat, lon);
    }

    pushChartPoint(speed, gforce, rpm, temp);
}

function updateVal(id, html) {
    const el = document.getElementById(id);
    if (!el) return;
    el.innerHTML = html;
    el.classList.remove("value-flash");
    void el.offsetWidth; // force reflow
    el.classList.add("value-flash");
}

// ── Camera Feed ────────────────────────────────────────────────────────────
function setupCameraFeed() {
    const img = document.getElementById("live-video-stream");
    if (!img) return;

    img.onerror = () => {
        img.style.opacity = "0.3";
        const wrapper = img.closest(".camera-wrapper");
        if (wrapper && !wrapper.querySelector(".camera-offline-overlay")) {
            const overlay = document.createElement("div");
            overlay.className = "camera-offline-overlay";
            overlay.innerHTML = `
                <i class="fa-solid fa-video-slash fs-3" style="color:#ff2d78;"></i>
                <span style="color:#6b7a99;font-size:0.8rem;">Camera unavailable — reconnecting...</span>`;
            wrapper.appendChild(overlay);
        }
        schedulesCameraRetry(img);
    };

    img.onload = () => {
        img.style.opacity = "1";
        const wrapper = img.closest(".camera-wrapper");
        if (wrapper) {
            const overlay = wrapper.querySelector(".camera-offline-overlay");
            if (overlay) overlay.remove();
        }
        if (cameraRetryTimer) { clearTimeout(cameraRetryTimer); cameraRetryTimer = null; }
    };
}

function schedulesCameraRetry(img) {
    if (cameraRetryTimer) return;
    cameraRetryTimer = setTimeout(() => {
        cameraRetryTimer = null;
        const src = img.src;
        img.src = "";
        setTimeout(() => { img.src = src + (src.includes("?") ? "&" : "?") + "_r=" + Date.now(); }, 100);
    }, CAM_RETRY_MS);
}

function switchCamera(camId) {
    const img = document.getElementById("live-video-stream");
    if (!img) return;
    document.querySelectorAll(".btn-cam").forEach(b => b.classList.remove("active"));
    const clicked = document.getElementById(`cam-btn-${camId ?? "quad"}`);
    if (clicked) clicked.classList.add("active");
    img.src = camId === null ? "/api/video/feed" : `/api/video/feed?camera_id=${camId}`;
}

// ── Incident Log ───────────────────────────────────────────────────────────
function renderSkeletonTable() {
    const tbody = document.getElementById("incidents-table-body");
    tbody.innerHTML = Array(4).fill(null).map(() => `
        <tr class="skeleton-row">
            ${Array(8).fill(null).map(() => `
                <td><span class="skeleton" style="width:${60 + Math.random() * 60}px;"></span></td>
            `).join("")}
        </tr>
    `).join("");
}

async function fetchIncidentsLog() {
    const tbody = document.getElementById("incidents-table-body");
    try {
        const res = await fetch("/api/incidents", { signal: AbortSignal.timeout(5000) });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const incidents = await res.json();

        if (!incidents || incidents.length === 0) {
            tbody.innerHTML = `
                <tr><td colspan="8" class="text-center py-5">
                    <i class="fa-solid fa-check-circle fs-3 text-success d-block mb-2"></i>
                    <span class="text-muted">No incident records in black box log.</span>
                </td></tr>`;
            return;
        }

        tbody.innerHTML = incidents.map(item => `
            <tr>
                <td><small class="font-monospace text-muted">${item.timestamp || "—"}</small></td>
                <td><code>${item.event_id || item.accident_id || "—"}</code></td>
                <td>${severityBadge(item.severity_level || item.severity)}</td>
                <td><strong class="text-danger font-monospace">${(item.max_g_force || 1.0).toFixed(2)}G</strong></td>
                <td class="font-monospace">${(item.speed_kmh || 0).toFixed(1)} km/h</td>
                <td class="font-monospace text-muted">${(item.latitude || 0).toFixed(4)}, ${(item.longitude || 0).toFixed(4)}</td>
                <td>
                    <button class="btn btn-sm btn-outline-info" onclick="playVideoClip('${item.report_path || item.video_clip_path || ""}')">
                        <i class="fa-solid fa-play me-1"></i>Clip
                    </button>
                </td>
                <td>
                    <button class="btn btn-sm btn-outline-warning" onclick="openReportModal('${item.event_id || ""}')">
                        <i class="fa-solid fa-file-pdf me-1"></i>Report
                    </button>
                </td>
            </tr>
        `).join("");
    } catch (e) {
        tbody.innerHTML = `
            <tr><td colspan="8" class="text-center py-4">
                <i class="fa-solid fa-circle-exclamation text-danger me-2"></i>
                <span class="text-muted">Failed to load incident log — <a href="#" onclick="fetchIncidentsLog(); return false;" class="text-info">retry</a></span>
            </td></tr>`;
    }
}

function severityBadge(sev) {
    const s = (sev || "").toUpperCase();
    const map = {
        FATAL:    ["badge-fatal",    "Fatal"],
        MAJOR:    ["badge-major",    "Major"],
        MODERATE: ["badge-moderate", "Moderate"],
        MINOR:    ["badge-minor",    "Minor"],
        CRITICAL: ["badge-fatal",    "Critical"],
        HIGH:     ["badge-major",    "High"],
        MEDIUM:   ["badge-moderate", "Medium"],
        LOW:      ["badge-minor",    "Low"],
    };
    const [cls, label] = map[s] || ["badge-none", sev || "Unknown"];
    return `<span class="badge ${cls} font-monospace">${label}</span>`;
}

// ── Modals ─────────────────────────────────────────────────────────────────
function playVideoClip(videoPath) {
    if (!videoPath) {
        showToast("No video clip available for this incident.", "warning");
        return;
    }
    const player = document.getElementById("incident-video-player");
    player.src = videoPath;
    const modal = new bootstrap.Modal(document.getElementById("videoModal"));
    modal.show();
    player.play().catch(() => {});
}

function openReportModal(eventId) {
    if (!eventId) {
        showToast("No report available for this incident.", "warning");
        return;
    }
    document.getElementById("report-iframe").src = `/api/reports/${eventId}`;
    new bootstrap.Modal(document.getElementById("reportModal")).show();
}

// ── Actions ────────────────────────────────────────────────────────────────
async function triggerManualIncident() {
    if (!confirm("Trigger Black Box Incident Recording snapshot across all 4 cameras?")) return;
    const btn = document.getElementById("btn-trigger-incident");
    if (btn) { btn.disabled = true; btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin me-1"></i>Recording...`; }

    try {
        const res = await fetch("/api/incidents/trigger", { method: "POST", signal: AbortSignal.timeout(10000) });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
        showToast(`Incident snapshot created! Event: ${data.event_id}`, "success");
        setTimeout(fetchIncidentsLog, 1500);
    } catch (e) {
        showToast(`Failed to trigger incident: ${e.message}`, "error");
    } finally {
        if (btn) { btn.disabled = false; btn.innerHTML = `<i class="fa-solid fa-circle-dot me-1"></i>Trigger Test Incident`; }
    }
}

async function triggerEmergencySOS() {
    const sosBtn = document.getElementById("btn-manual-sos");
    if (!confirm("DISPATCH EMERGENCY SOS VIA SIM800L GSM MODEM?")) return;

    sosBtn.disabled = true;
    sosBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin me-2"></i>DISPATCHING...`;

    try {
        const res = await fetch("/api/sos/emergency", { method: "POST", signal: AbortSignal.timeout(15000) });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
        showToast(`SOS Dispatched! Call: ${data.call_status} | SMS: ${data.sms_status}`, "success", 7000);
    } catch (e) {
        showToast(`SOS dispatch failed: ${e.message}`, "error", 7000);
    } finally {
        sosBtn.disabled = false;
        sosBtn.innerHTML = `<i class="fa-solid fa-triangle-exclamation me-2"></i>EMERGENCY SOS`;
    }
}
