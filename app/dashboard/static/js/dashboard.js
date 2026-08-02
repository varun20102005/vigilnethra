/* VigilNetra Realtime Dashboard Telemetry Handler */
document.addEventListener("DOMContentLoaded", () => {
    // Chart.js Telemetry Chart Initialization
    const ctx = document.getElementById("telemetryChart").getContext("2d");
    const telemetryChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: [],
            datasets: [
                {
                    label: 'Speed (km/h)',
                    data: [],
                    borderColor: '#00d2ff',
                    backgroundColor: 'rgba(0, 210, 255, 0.1)',
                    fill: true,
                    tension: 0.4
                },
                {
                    label: 'G-Force (G)',
                    data: [],
                    borderColor: '#ffab00',
                    borderDash: [5, 5],
                    fill: false,
                    tension: 0.2
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                x: {
                    grid: { color: 'rgba(255,255,255,0.05)' },
                    ticks: { color: '#94a3b8' }
                },
                y: {
                    grid: { color: 'rgba(255,255,255,0.05)' },
                    ticks: { color: '#94a3b8' }
                }
            },
            plugins: {
                legend: { labels: { color: '#e2e8f0' } }
            }
        }
    });

    // Poll Telemetry Data every 1 second
    async function updateTelemetry() {
        try {
            const res = await fetch("/api/telemetry/live");
            if (!res.ok) return;
            const data = await res.json();

            // Update UI elements
            document.getElementById("val-speed").innerText = data.sensors.speed_obd_kmh.toFixed(1);
            document.getElementById("val-gforce").innerText = data.sensors.total_g_force.toFixed(2);
            document.getElementById("val-rpm").innerText = data.sensors.rpm;
            document.getElementById("val-latlon").innerText = `${data.gps.latitude.toFixed(4)}, ${data.gps.longitude.toFixed(4)}`;
            
            // Status Indicators
            const fcwBadge = document.getElementById("badge-fcw");
            if (data.ai.forward_collision_warning) {
                fcwBadge.className = "badge badge-glow-red";
                fcwBadge.innerText = "WARNING! COLLISION DANGER";
            } else {
                fcwBadge.className = "badge badge-glow-green";
                fcwBadge.innerText = "PATH CLEAR";
            }

            const dmsBadge = document.getElementById("badge-dms");
            if (data.ai.driver_drowsy) {
                dmsBadge.className = "badge badge-glow-red";
                dmsBadge.innerText = "DROWSINESS DETECTED";
            } else {
                dmsBadge.className = "badge badge-glow-blue";
                dmsBadge.innerText = "DRIVER ALERT";
            }

            // Update Chart
            const timeStr = new Date().toLocaleTimeString();
            if (telemetryChart.data.labels.length > 20) {
                telemetryChart.data.labels.shift();
                telemetryChart.data.datasets[0].data.shift();
                telemetryChart.data.datasets[1].data.shift();
            }
            telemetryChart.data.labels.push(timeStr);
            telemetryChart.data.datasets[0].data.push(data.sensors.speed_obd_kmh);
            telemetryChart.data.datasets[1].data.push(data.sensors.total_g_force);
            telemetryChart.update('none');

        } catch (e) {
            console.error("Telemetry fetch error:", e);
        }
    }

    setInterval(updateTelemetry, 1000);
    updateTelemetry();

    // Trigger Manual Incident Recording
    document.getElementById("btn-trigger-incident").addEventListener("click", async () => {
        try {
            const res = await fetch("/api/incidents/trigger", { method: "POST" });
            const result = await res.json();
            alert(`Black Box Triggered!\nEvent ID: ${result.event_id}\nSaved Video: ${result.video_clip_path}`);
            loadIncidentLogs();
        } catch (e) {
            alert("Error triggering incident recording.");
        }
    });

    // Trigger Emergency SOS Button
    document.getElementById("btn-trigger-sos").addEventListener("click", async () => {
        if (!confirm("Are you sure you want to dispatch Emergency SOS via GSM Cellular modem?")) return;
        try {
            const res = await fetch("/api/sos/emergency", { method: "POST" });
            const result = await res.json();
            alert(`Emergency SOS Dispatched!\nLocation: ${result.latitude}, ${result.longitude}\nStatus: ${result.status}`);
        } catch (e) {
            alert("Failed sending SOS alert.");
        }
    });

    // Load Incident Log Table
    async function loadIncidentLogs() {
        try {
            const res = await fetch("/api/incidents");
            const logs = await res.json();
            const tbody = document.getElementById("incident-log-rows");
            tbody.innerHTML = "";

            if (logs.length === 0) {
                tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted py-3">No incidents recorded yet. System operational.</td></tr>`;
                return;
            }

            logs.forEach(item => {
                const tr = document.createElement("tr");
                tr.innerHTML = `
                    <td><code>${item.event_id}</code></td>
                    <td><span class="badge bg-danger">${item.event_type}</span></td>
                    <td>${new Date(item.timestamp).toLocaleString()}</td>
                    <td>${item.speed_kmh.toFixed(1)} km/h</td>
                    <td>${item.max_g_force.toFixed(2)} G</td>
                    <td><a href="/api/reports/${item.event_id}" target="_blank" class="btn btn-sm btn-outline-info">Report</a></td>
                `;
                tbody.appendChild(tr);
            });
        } catch (e) {
            console.error("Log fetch error:", e);
        }
    }

    loadIncidentLogs();
});
