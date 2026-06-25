const map = L.map('map').setView([37.5, -4.7], 8);
L.tileLayer('https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png', {
    attribution: '© <a href="https://carto.com/">CartoDB</a>',
    maxZoom: 18,
}).addTo(map);

const etiquetaRecomendacion = {
    "REPOSTAR_AHORA":       "✅ Repostar ahora",
    "REPOSTAR_BUENA_ZONA":  "👍 Buena zona",
    "NEUTRO":               "➡️ Sin señal clara",
    "ESPERA":               "⏳ Espera",
    "ESPERA_O_CAMBIA_ZONA": "⚠️ Espera o cambia zona",
    "CAMBIA_ZONA":          "🚫 Cambia de zona",
};

const colorRecomendacion = {
    "REPOSTAR_AHORA":       "#2ca02c",
    "REPOSTAR_BUENA_ZONA":  "#7fbf3f",
    "NEUTRO":               "#e6ac00",
    "ESPERA":               "#e07b00",
    "ESPERA_O_CAMBIA_ZONA": "#d62728",
    "CAMBIA_ZONA":          "#d62728",
};

function sparkline(precios) {
    if (!precios || precios.length < 2) return "<i style='color:#ccc'>—</i>";
    let fl = "";
    for (let i = 1; i < precios.length; i++) {
        const d = precios[i] - precios[i - 1];
        const s = d > 0.001 ? "▲" : d < -0.001 ? "▼" : "▬";
        const c = d > 0.001 ? "#d62728" : d < -0.001 ? "#2ca02c" : "#bbb";
        fl += `<span style="color:${c}">${s}</span>`;
    }
    return `${precios[0].toFixed(3)} → <b>${precios[precios.length-1].toFixed(3)}€</b> ${fl}`;
}

// === Modal ===
function abrirModal(p, coords) {
    const recColor  = colorRecomendacion[p.recomendacion] || "#888";
    const recLabel  = etiquetaRecomendacion[p.recomendacion] || p.recomendacion;
    const mapsUrl   = `https://www.google.com/maps/dir/?api=1&destination=${coords[1]},${coords[0]}`;

    const badgeBarata = p.es_barata_cluster
        ? `<span style="background:#2ca02c;color:#fff;font-size:11px;padding:3px 10px;border-radius:20px;font-weight:700;">💚 MÁS BARATA DE LA ZONA</span>`
        : "";
    const badgeCara = p.es_cara_cluster
        ? `<span style="background:#d62728;color:#fff;font-size:11px;padding:3px 10px;border-radius:20px;font-weight:700;">🔴 MÁS CARA DE LA ZONA</span>`
        : "";

    document.getElementById('modal-content').innerHTML = `
        <div style="padding-right:44px;margin-bottom:10px;">
            <h3 style="margin:0 0 3px;font-size:20px;">${p.rotulo || 'Estación'}</h3>
            <span style="color:#aaa;font-size:14px;">${p.municipio || ''}</span>
        </div>

        ${badgeBarata || badgeCara
            ? `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:14px;">${badgeBarata}${badgeCara}</div>`
            : ""}

        <div style="display:flex;gap:10px;margin-bottom:14px;">
            <div class="precio-card diesel">
                <div class="precio-label">🚛 Diésel A</div>
                <div class="precio-valor">${p.precio_diesel.toFixed(3)}</div>
                <div class="precio-unidad">€/L</div>
            </div>
            <div class="precio-card">
                <div class="precio-label">⛽ Gasolina 95</div>
                <div class="precio-valor">${p.precio_g95 != null ? p.precio_g95.toFixed(3) : '—'}</div>
                <div class="precio-unidad">€/L</div>
            </div>
        </div>

        <div style="background:${recColor}18;border-left:4px solid ${recColor};border-radius:8px;padding:10px 14px;margin-bottom:14px;">
            <div style="font-weight:700;color:${recColor};margin-bottom:4px;">${recLabel}</div>
            <div style="font-size:13px;color:#555;line-height:1.5;">${p.razon || ''}</div>
        </div>

        <div style="font-size:13px;color:#555;margin-bottom:18px;line-height:1.8;">
            <div>🚛 <b>Diésel — última semana:</b> ${sparkline(p.evolucion_diesel)}</div>
            <div>⛽ <b>G95 — última semana:</b> ${sparkline(p.evolucion_g95)}</div>
        </div>

        <a class="btn-llegar" href="${mapsUrl}" target="_blank">🗺️ Cómo llegar</a>
    `;
    document.getElementById('modal').style.display = 'block';
}

function cerrarModal() {
    document.getElementById('modal').style.display = 'none';
}
document.addEventListener('keydown', e => { if (e.key === 'Escape') cerrarModal(); });

// === Capa 0: isobaras de precio diesel ===
fetch('data/isobaras.geojson')
    .then(r => r.json())
    .then(geojson => {
        L.geoJSON(geojson, {
            style: f => ({
                color: f.properties.color,
                weight: 1.5,
                opacity: 0.5,
                dashArray: '7 5',
                smoothFactor: 3,
            }),
            onEachFeature: (feature, layer) => {
                layer.bindTooltip(`Isobara ${feature.properties.nivel_precio}€/L diésel`,
                    { sticky: true, className: 'leaflet-tooltip-light' });
            }
        }).addTo(map);
    });

// === Capa 1: zonas de cluster ===
fetch('data/clusters.geojson')
    .then(r => r.json())
    .then(geojson => {
        L.geoJSON(geojson, {
            style: f => ({
                color: f.properties.color,
                weight: 2,
                fillColor: f.properties.color,
                fillOpacity: 0.08,
                smoothFactor: 2,
            }),
            onEachFeature: (feature, layer) => {
                const p = feature.properties;
                layer.bindPopup(
                    `<b>Zona ${p.cluster}</b><br>Diésel medio: <b>${p.precio_medio_diesel}€</b><br>${p.n_estaciones} estaciones`
                );
            }
        }).addTo(map);
    });

// === Capa 2: marcadores de estaciones ===
fetch('data/estaciones.geojson')
    .then(r => r.json())
    .then(geojson => {
        L.geoJSON(geojson, {
            pointToLayer: (feature, latlng) => {
                const p = feature.properties;
                const color = p.color || "#888";

                if (p.es_barata_cluster) {
                    return L.marker(latlng, {
                        icon: L.divIcon({
                            html: `<div class="marker-especial marker-barata" style="background:${color}"></div>`,
                            className: '',
                            iconSize:   [30, 30],
                            iconAnchor: [15, 15],
                        }),
                        zIndexOffset: 1000,
                    });
                }
                if (p.es_cara_cluster) {
                    return L.marker(latlng, {
                        icon: L.divIcon({
                            html: `<div class="marker-especial marker-cara" style="background:${color}"></div>`,
                            className: '',
                            iconSize:   [24, 24],
                            iconAnchor: [12, 12],
                        }),
                        zIndexOffset: 500,
                    });
                }
                return L.circleMarker(latlng, {
                    radius:      9,
                    color:       'rgba(255,255,255,0.7)',
                    weight:      1.5,
                    fillColor:   color,
                    fillOpacity: 0.92,
                });
            },
            onEachFeature: (feature, layer) => {
                const p = feature.properties;
                layer.bindTooltip(
                    `<b>${p.rotulo}</b><br>🚛 ${p.precio_diesel}€ &nbsp;|&nbsp; ⛽ ${p.precio_g95 != null ? p.precio_g95 : '—'}€`,
                    { sticky: true }
                );
                layer.on('click', () => abrirModal(p, feature.geometry.coordinates));
            }
        }).addTo(map);
    });
