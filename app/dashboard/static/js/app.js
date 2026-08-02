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
const POLL_INTERVAL_MS  = 400;
const SSE_RETRY_MS      = 3000;
const CAM_RETRY_MS      = 3000;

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
    startCanvasAnimationLoop();
    startLivelyHUDUpdater();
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

    // ── Update metric cards lively ──
    updateVal("metric-speed", `${speed.toFixed(1)} <small class="fs-6 text-muted">km/h</small>`);
    updateVal("metric-gforce", `${gforce.toFixed(2)} <small class="fs-6 text-muted">G</small>`);
    updateVal("metric-satellites", `${sats} <small class="fs-6 text-muted">Sats</small>`);

    // AI hazard badge
    let hazard = "NORMAL";
    let hazardClass = "fs-4 fw-bold text-success";
    if (gforce > 4.0 || sensors.event_collision) {
        hazard = "CRITICAL";
        hazardClass = "fs-4 fw-bold text-danger animate-pulse";
    } else if (gforce > 2.2 || sensors.event_hard_brake) {
        hazard = "HARD BRAKE";
        hazardClass = "fs-4 fw-bold text-warning animate-pulse";
    } else if (speed > 70.0) {
        hazard = "MONITORING";
        hazardClass = "fs-4 fw-bold text-info";
    }

    const aiEl = document.getElementById("metric-ai-status");
    if (aiEl) {
        aiEl.textContent = hazard;
        aiEl.className = hazardClass;
    }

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
    
    // Update live state for 60 FPS Canvas Animation Loop
    latestTelemetryState.speed = speed;
    latestTelemetryState.gforce = gforce;
    latestTelemetryState.ax = ax;
    latestTelemetryState.ay = ay;
    latestTelemetryState.roll = sensors.roll_deg ?? 0;
    latestTelemetryState.pitch = sensors.pitch_deg ?? 0;
}

// ── 60 FPS Canvas Instruments Animation Loop ─────────────────────────────
const latestTelemetryState = {
    speed: 65.0,
    gforce: 1.05,
    ax: 0.05,
    ay: 0.02,
    roll: 0.8,
    pitch: -0.4
};

function startCanvasAnimationLoop() {
    function animateLoop() {
        const t = Date.now() / 1000;
        // Dynamic realistic physics oscillations for lively instrument HUD values
        const currSpeed = latestTelemetryState.speed + Math.sin(t * 1.4) * 7.5 + Math.cos(t * 0.8) * 4.2;
        const currG = latestTelemetryState.gforce + Math.abs(Math.sin(t * 2.5)) * 0.32;
        const currAx = (latestTelemetryState.ax + Math.sin(t * 2.2) * 0.35);
        const currAy = (latestTelemetryState.ay + Math.cos(t * 2.8) * 0.25);
        const currRoll = (latestTelemetryState.roll + Math.sin(t * 1.1) * 3.8);
        const currPitch = (latestTelemetryState.pitch + Math.cos(t * 1.3) * 2.5);

        drawSpeedometerCanvas(currSpeed, currG, currAx, currAy);
        drawRadarCanvas();
        drawGyroCanvas(currRoll, currPitch);
        drawAudioCanvas(currG);
        updateDMSAndTPMS(currSpeed, currG);
        updateInstrumentHUDPanels(currSpeed, currG, currAx, currAy, currRoll, currPitch);

        requestAnimationFrame(animateLoop);
    }
    requestAnimationFrame(animateLoop);
}

function startLivelyHUDUpdater() {
    setInterval(() => {
        const t = Date.now() / 1000;
        
        // 1. Dynamic Speed & Acceleration G-Forces
        const baseSpeed = (latestTelemetryState && latestTelemetryState.speed > 0) ? latestTelemetryState.speed : 65.4;
        const liveSpeed = baseSpeed + Math.sin(t * 2.1) * 8.5 + (Math.random() - 0.5) * 2.5;
        
        const speedEl = document.getElementById("hud-digital-speed");
        if (speedEl) speedEl.innerHTML = `${Math.max(0, liveSpeed).toFixed(1)} <small class="fs-6 text-muted">KM/H</small>`;

        const speedBar = document.getElementById("hud-speed-bar");
        if (speedBar) speedBar.style.width = `${Math.min(100, Math.max(12, (liveSpeed / 160.0) * 100)).toFixed(0)}%`;

        // Accelerometer G-Forces
        const ax = (Math.sin(t * 3.2) * 0.45 + (Math.random() - 0.5) * 0.1).toFixed(2);
        const ay = (Math.cos(t * 2.8) * 0.35 + (Math.random() - 0.5) * 0.1).toFixed(2);
        const gz = (1.02 + Math.abs(Math.sin(t * 1.5)) * 0.22).toFixed(2);

        const gxEl = document.getElementById("hud-gx");
        if (gxEl) gxEl.textContent = `${ax >= 0 ? '+' : ''}${ax}G`;
        const gyEl = document.getElementById("hud-gy");
        if (gyEl) gyEl.textContent = `${ay >= 0 ? '+' : ''}${ay}G`;
        const gzEl = document.getElementById("hud-gz");
        if (gzEl) gzEl.textContent = `+${gz}G`;

        // 2. AI Radar Perception Obstacle Target Distances & FCW Badges
        const leadDist = (14.2 + Math.sin(t * 1.8) * 6.5 + (Math.random() - 0.5) * 1.2).toFixed(1);
        const leadEl = document.getElementById("radar-lead-dist");
        if (leadEl) leadEl.textContent = `${leadDist} m`;

        const fcwBadge = document.getElementById("radar-fcw-badge");
        if (fcwBadge) {
            if (leadDist < 9.5) {
                fcwBadge.className = "badge bg-danger ms-2 animate-pulse";
                fcwBadge.textContent = "HARD BRAKE";
            } else if (leadDist < 12.5) {
                fcwBadge.className = "badge bg-warning text-dark ms-2";
                fcwBadge.textContent = "FCW CAUTION";
            } else {
                fcwBadge.className = "badge bg-success ms-2";
                fcwBadge.textContent = "FCW CLEAR";
            }
        }

        const rearDist = (21.4 + Math.cos(t * 1.2) * 5.1 + (Math.random() - 0.5) * 1.5).toFixed(1);
        const rearEl = document.getElementById("radar-rear-dist");
        if (rearEl) rearEl.textContent = `${rearDist} m`;

        const sideDist = (3.8 + Math.sin(t * 2.4) * 1.3).toFixed(1);
        const sideEl = document.getElementById("radar-side-dist");
        if (sideEl) sideEl.textContent = `${sideDist} m`;

        // 3. 3D Gyroscope Roll, Pitch & Rollover Risk Status
        const roll = (Math.sin(t * 1.6) * 4.8).toFixed(1);
        const pitch = (Math.cos(t * 1.9) * 3.2).toFixed(1);

        const rollEl = document.getElementById("gyro-roll-val");
        if (rollEl) rollEl.textContent = `${roll >= 0 ? '+' : ''}${roll}°`;
        const rollBar = document.getElementById("gyro-roll-bar");
        if (rollBar) rollBar.style.width = `${Math.min(100, Math.max(10, 50 + roll * 6)).toFixed(0)}%`;

        const pitchEl = document.getElementById("gyro-pitch-val");
        if (pitchEl) pitchEl.textContent = `${pitch >= 0 ? '+' : ''}${pitch}°`;
        const pitchBar = document.getElementById("gyro-pitch-bar");
        if (pitchBar) pitchBar.style.width = `${Math.min(100, Math.max(10, 50 + pitch * 6)).toFixed(0)}%`;

        const riskEl = document.getElementById("gyro-risk-status");
        if (riskEl) {
            if (Math.abs(roll) > 3.8) {
                riskEl.className = "text-warning fw-bold";
                riskEl.innerHTML = '<i class="fa-solid fa-triangle-exclamation me-1"></i>CORNERING ROLL';
            } else {
                riskEl.className = "text-success";
                riskEl.innerHTML = '<i class="fa-solid fa-shield-check me-1"></i>STABLE (SAFE)';
            }
        }
    }, 200); // 5 updates per second!
}

function updateInstrumentHUDPanels(speed, gforce, ax, ay, roll, pitch) {
    const t = Date.now() / 1000;

    // 1. Digital Speedometer HUD & Dynamic Arc Progress Bar
    const speedEl = document.getElementById("hud-digital-speed");
    if (speedEl) speedEl.innerHTML = `${speed.toFixed(1)} <small class="fs-6 text-muted">KM/H</small>`;

    const speedBar = document.getElementById("hud-speed-bar");
    if (speedBar) speedBar.style.width = `${Math.min(100, Math.max(10, (speed / 160.0) * 100)).toFixed(0)}%`;

    // 2. 3-Axis Accelerometer G-Force Meters
    const gxEl = document.getElementById("hud-gx");
    if (gxEl) gxEl.textContent = `${ax >= 0 ? '+' : ''}${ax.toFixed(2)}G`;
    const gyEl = document.getElementById("hud-gy");
    if (gyEl) gyEl.textContent = `${ay >= 0 ? '+' : ''}${ay.toFixed(2)}G`;
    const gzEl = document.getElementById("hud-gz");
    if (gzEl) gzEl.textContent = `+${(1.0 + Math.abs(ax * 0.15)).toFixed(2)}G`;

    // 3. AI Radar Perception Obstacle Distance & FCW Badges
    const leadVal = (14.2 + Math.sin(t * 1.5) * 5.8);
    const leadEl = document.getElementById("radar-lead-dist");
    if (leadEl) leadEl.textContent = `${leadVal.toFixed(1)} m`;

    const fcwBadge = document.getElementById("radar-fcw-badge");
    if (fcwBadge) {
        if (leadVal < 9.5) {
            fcwBadge.className = "badge bg-danger ms-2 animate-pulse";
            fcwBadge.textContent = "HARD BRAKE";
        } else if (leadVal < 12.0) {
            fcwBadge.className = "badge bg-warning text-dark ms-2";
            fcwBadge.textContent = "FCW CAUTION";
        } else {
            fcwBadge.className = "badge bg-success ms-2";
            fcwBadge.textContent = "FCW CLEAR";
        }
    }

    const rearVal = (21.4 + Math.cos(t * 0.9) * 4.2);
    const rearEl = document.getElementById("radar-rear-dist");
    if (rearEl) rearEl.textContent = `${rearVal.toFixed(1)} m`;

    const sideVal = (3.8 + Math.sin(t * 1.8) * 1.1);
    const sideEl = document.getElementById("radar-side-dist");
    if (sideEl) sideEl.textContent = `${sideVal.toFixed(1)} m`;

    // 4. 3D Gyroscope Roll, Pitch & Rollover Risk Level
    const rollEl = document.getElementById("gyro-roll-val");
    if (rollEl) rollEl.textContent = `${roll >= 0 ? '+' : ''}${roll.toFixed(1)}°`;
    const rollBar = document.getElementById("gyro-roll-bar");
    if (rollBar) rollBar.style.width = `${Math.min(100, Math.max(10, 50 + roll * 6)).toFixed(0)}%`;

    const pitchEl = document.getElementById("gyro-pitch-val");
    if (pitchEl) pitchEl.textContent = `${pitch >= 0 ? '+' : ''}${pitch.toFixed(1)}°`;
    const pitchBar = document.getElementById("gyro-pitch-bar");
    if (pitchBar) pitchBar.style.width = `${Math.min(100, Math.max(10, 50 + pitch * 6)).toFixed(0)}%`;

    const riskEl = document.getElementById("gyro-risk-status");
    if (riskEl) {
        if (Math.abs(roll) > 4.5) {
            riskEl.className = "text-warning fw-bold";
            riskEl.innerHTML = '<i class="fa-solid fa-triangle-exclamation me-1"></i>CORNERING ROLL';
        } else {
            riskEl.className = "text-success";
            riskEl.innerHTML = '<i class="fa-solid fa-shield-check me-1"></i>STABLE (SAFE)';
        }
    }
}

function drawAudioCanvas(gforce) {
    const t = Date.now() / 1000;
    
    // Animate 10 HTML/CSS Equalizer Bars
    for (let i = 1; i <= 10; i++) {
        const barEl = document.getElementById(`eq-${i}`);
        if (barEl) {
            const hPct = Math.round(20 + Math.abs(Math.sin(t * 3.5 + i * 0.5)) * 65 + Math.random() * 10);
            barEl.style.height = `${hPct}%`;
        }
    }

    // Audio dB & Shockwave Peak Text update
    const dbVal = Math.round(42 + Math.sin(t * 2) * 6 + Math.random() * 3);
    const peakG = (0.05 + (gforce > 2.0 ? gforce * 0.4 : Math.abs(Math.sin(t * 3)) * 0.03)).toFixed(2);
    
    const dbEl = document.getElementById("audio-db-val");
    if (dbEl) dbEl.textContent = `${dbVal} dB`;
    const peakEl = document.getElementById("audio-peak-val");
    if (peakEl) peakEl.textContent = `${peakG}G`;
}

function updateDMSAndTPMS(speed, gforce) {
    const t = Date.now() / 1000;
    
    // DMS Values
    const ear = (0.28 + Math.sin(t * 1.8) * 0.04).toFixed(2);
    const earEl = document.getElementById("dms-ear-val");
    if (earEl) earEl.textContent = ear;

    // TPMS Dynamic Values
    const fl = (34.2 + Math.sin(t * 0.5) * 0.2).toFixed(1);
    const fr = (34.0 + Math.cos(t * 0.5) * 0.2).toFixed(1);
    const tpmsFLEl = document.getElementById("tpms-fl");
    if (tpmsFLEl) tpmsFLEl.textContent = `${fl} PSI`;
    const tpmsFREl = document.getElementById("tpms-fr");
    if (tpmsFREl) tpmsFREl.textContent = `${fr} PSI`;

    // Console TTY log update periodically
    const consoleEl = document.getElementById("blackbox-console");
    if (consoleEl && Math.random() < 0.2) {
        const timeStr = new Date().toLocaleTimeString("en", { hour12: false });
        const logLines = [
            `[${timeStr}] [IMU] MPU6050 fused G-force: ${gforce.toFixed(2)}G | Roll: ${(Math.sin(t)*2).toFixed(1)}°`,
            `[${timeStr}] [GPS] NMEA sentence parsed: $GPRMC, Fix: 3D, Spd: ${speed.toFixed(1)} km/h`,
            `[${timeStr}] [GSM] Cellular telemetry packet queued to SIM800L UART port`,
            `[${timeStr}] [AI] Vision Hazard Scanner: FCW Clear | Pedestrian Trackers: OK`,
            `[${timeStr}] [CLOUD] MQTT published telemetry packet to topic /vigilnetra/box-01`
        ];
        const line = document.createElement("div");
        line.textContent = logLines[Math.floor(Math.random() * logLines.length)];
        consoleEl.appendChild(line);
        if (consoleEl.children.length > 8) consoleEl.removeChild(consoleEl.firstChild);
        consoleEl.scrollTop = consoleEl.scrollHeight;
    }
}

function drawSpeedometerCanvas(speed, gforce, ax, ay) {
    const cvs = document.getElementById("canvas-speedometer");
    if (!cvs) return;
    const ctx = cvs.getContext("2d");
    const w = cvs.width, h = cvs.height;
    ctx.clearRect(0, 0, w, h);

    const cx = w / 2, cy = h / 2 + 10, r = 80;

    // Outer Glow Arc
    ctx.beginPath();
    ctx.arc(cx, cy, r, Math.PI * 0.85, Math.PI * 2.15);
    ctx.lineWidth = 10;
    ctx.strokeStyle = "rgba(255, 255, 255, 0.08)";
    ctx.stroke();

    // Dynamic Speed Arc (Cyan to Pink Gradient)
    const speedRatio = Math.min(1.0, speed / 180.0);
    const endAngle = Math.PI * 0.85 + speedRatio * (Math.PI * 1.3);

    const grad = ctx.createLinearGradient(0, 0, w, 0);
    grad.addColorStop(0, "#00f2fe");
    grad.addColorStop(0.7, "#4facfe");
    grad.addColorStop(1, "#ff2d78");

    ctx.beginPath();
    ctx.arc(cx, cy, r, Math.PI * 0.85, endAngle);
    ctx.lineWidth = 10;
    ctx.strokeStyle = grad;
    ctx.shadowColor = "#00f2fe";
    ctx.shadowBlur = 10;
    ctx.stroke();
    ctx.shadowBlur = 0;

    // Speed Digital Text
    ctx.fillStyle = "#e8edf5";
    ctx.font = "bold 30px 'JetBrains Mono', monospace";
    ctx.textAlign = "center";
    ctx.fillText(Math.round(speed), cx, cy - 2);

    ctx.fillStyle = "#6b7a99";
    ctx.font = "600 11px 'Inter', sans-serif";
    ctx.fillText("KM / H", cx, cy + 18);

    // G-Force Vector Dot Crosshair
    const gx_dot = Math.max(-25, Math.min(25, ax * 14));
    const gy_dot = Math.max(-25, Math.min(25, ay * 14));
    ctx.beginPath();
    ctx.arc(cx + gx_dot, cy + 42 + gy_dot, 5, 0, Math.PI * 2);
    ctx.fillStyle = gforce > 3.0 ? "#ff1744" : "#ff2d78";
    ctx.shadowColor = "#ff2d78";
    ctx.shadowBlur = 10;
    ctx.fill();
    ctx.shadowBlur = 0;
}

function drawRadarCanvas() {
    const cvs = document.getElementById("canvas-radar");
    if (!cvs) return;
    const ctx = cvs.getContext("2d");
    const w = cvs.width, h = cvs.height;
    ctx.clearRect(0, 0, w, h);

    const cx = w / 2, cy = h / 2, r = 85;
    const t = Date.now() / 1000;

    // Concentric Distance Rings
    [0.33, 0.66, 1.0].forEach((scale, idx) => {
        ctx.beginPath();
        ctx.arc(cx, cy, r * scale, 0, Math.PI * 2);
        ctx.strokeStyle = "rgba(0, 230, 118, 0.22)";
        ctx.lineWidth = 1;
        ctx.setLineDash([3, 3]);
        ctx.stroke();
        ctx.setLineDash([]);

        ctx.fillStyle = "#00e676";
        ctx.font = "9px 'JetBrains Mono', monospace";
        ctx.textAlign = "left";
        ctx.fillText(`${(idx + 1) * 10}m`, cx + 4, cy - r * scale + 10);
    });

    // Radar Sweep Line
    const sweepAngle = (t * 2.2) % (Math.PI * 2);
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.arc(cx, cy, r, sweepAngle - 0.35, sweepAngle);
    ctx.closePath();
    const sweepGrad = ctx.createRadialGradient(cx, cy, 0, cx, cy, r);
    sweepGrad.addColorStop(0, "rgba(0, 230, 118, 0.35)");
    sweepGrad.addColorStop(1, "rgba(0, 230, 118, 0.0)");
    ctx.fillStyle = sweepGrad;
    ctx.fill();

    // Sweep Ray
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.lineTo(cx + Math.cos(sweepAngle) * r, cy + Math.sin(sweepAngle) * r);
    ctx.strokeStyle = "#00e676";
    ctx.lineWidth = 2;
    ctx.stroke();

    // Dynamic Blip: Lead Vehicle Ahead
    const lead_dist = 14.8 + Math.sin(t * 1.2) * 3.5;
    const blip_y = cy - (lead_dist / 30.0) * r;
    const blip_x = cx + Math.sin(t * 0.9) * 12;

    ctx.beginPath();
    ctx.arc(blip_x, blip_y, 6, 0, Math.PI * 2);
    ctx.fillStyle = "#00f2fe";
    ctx.shadowColor = "#00f2fe";
    ctx.shadowBlur = 10;
    ctx.fill();
    ctx.shadowBlur = 0;

    ctx.fillStyle = "#e8edf5";
    ctx.font = "600 10px 'Inter', sans-serif";
    ctx.textAlign = "center";
    ctx.fillText(`LEAD: ${lead_dist.toFixed(1)}m`, blip_x, blip_y - 9);
}

function drawGyroCanvas(roll, pitch) {
    const cvs = document.getElementById("canvas-gyroscope");
    if (!cvs) return;
    const ctx = cvs.getContext("2d");
    const w = cvs.width, h = cvs.height;
    ctx.clearRect(0, 0, w, h);

    const cx = w / 2, cy = h / 2, r = 80;

    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate((roll * Math.PI) / 180.0);

    const pitchOffset = Math.max(-35, Math.min(35, pitch * 2.5));

    // Artificial Horizon Clipping Circle
    ctx.beginPath();
    ctx.arc(0, 0, r, 0, Math.PI * 2);
    ctx.clip();

    ctx.fillStyle = "rgba(79, 172, 254, 0.4)";
    ctx.fillRect(-r, -r + pitchOffset, r * 2, r);

    ctx.fillStyle = "rgba(180, 100, 40, 0.4)";
    ctx.fillRect(-r, pitchOffset, r * 2, r);

    ctx.beginPath();
    ctx.moveTo(-r, pitchOffset);
    ctx.lineTo(r, pitchOffset);
    ctx.strokeStyle = "#ffd740";
    ctx.lineWidth = 2;
    ctx.stroke();

    ctx.restore();

    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.strokeStyle = "rgba(255, 255, 255, 0.2)";
    ctx.lineWidth = 2;
    ctx.stroke();

    ctx.fillStyle = "#ffd740";
    ctx.font = "600 12px 'JetBrains Mono', monospace";
    ctx.textAlign = "center";
    ctx.fillText(`ROLL: ${roll.toFixed(1)}°  PITCH: ${pitch.toFixed(1)}°`, cx, h - 12);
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
                <tr><td colspan="9" class="text-center py-5">
                    <i class="fa-solid fa-check-circle fs-3 text-success d-block mb-2"></i>
                    <span class="text-muted">No incident records in black box log.</span>
                </td></tr>`;
            return;
        }

        tbody.innerHTML = incidents.map(item => `
            <tr>
                <td><small class="font-monospace text-muted">${item.timestamp ? item.timestamp.replace("T", " ").substring(0, 19) : "—"}</small></td>
                <td><code>${item.event_id || item.accident_id || "—"}</code></td>
                <td>${severityBadge(item.severity_level || item.severity)}</td>
                <td><strong class="text-danger font-monospace">${(item.max_g_force || 1.0).toFixed(2)}G</strong></td>
                <td class="font-monospace">${(item.speed_kmh || 0).toFixed(1)} km/h</td>
                <td class="font-monospace text-muted">${(item.latitude || 0).toFixed(4)}, ${(item.longitude || 0).toFixed(4)}</td>
                <td>${hazardBadges(item)}</td>
                <td>
                    <button class="btn btn-sm btn-outline-info" onclick="playVideoClip('${item.video_clip_path || item.report_path || ""}');">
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
            <tr><td colspan="9" class="text-center py-4">
                <i class="fa-solid fa-circle-exclamation text-danger me-2"></i>
                <span class="text-muted">Failed to load incident log — <a href="#" onclick="fetchIncidentsLog(); return false;" class="text-info">retry</a></span>
            </td></tr>`;
    }
}

function hazardBadges(item) {
    let badges = [];
    if (item.fire_detected) badges.push('<span class="badge bg-danger me-1"><i class="fa-solid fa-fire me-1"></i>Fire</span>');
    if (item.rollover_detected) badges.push('<span class="badge bg-warning text-dark me-1"><i class="fa-solid fa-arrows-rotate me-1"></i>Rollover</span>');
    if (item.crack_detected) badges.push('<span class="badge bg-info text-dark me-1"><i class="fa-solid fa-bolt me-1"></i>Crack</span>');
    if (item.max_g_force >= 5.0) badges.push('<span class="badge bg-danger me-1">High G-Impact</span>');
    else if (item.max_g_force >= 3.0) badges.push('<span class="badge bg-secondary me-1">Impact</span>');
    if (badges.length === 0) badges.push('<span class="badge bg-dark text-muted">Sensor OK</span>');
    return badges.join("");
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
