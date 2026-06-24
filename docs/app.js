const map = L.map('map').setView([37.5, -4.7], 8);
L.tileLayer('https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png', {
    attribution: '© <a href="https://carto.com/">CartoDB</a>'
}).addTo(map);

const colorPorRecomendacion = {
    "REPOSTAR_AHORA":       "#2ca02c",
    "REPOSTAR_BUENA_ZONA":  "#7fbf3f",
    "NEUTRO":               "#f5c400",
    "ESPERA":               "#ff9900",
    "ESPERA_O_CAMBIA_ZONA": "#d62728",
    "CAMBIA_ZONA":          "#d62728",
};

const etiquetaRecomendacion = {
    "REPOSTAR_AHORA":       "✅ Repostar ahora",
    "REPOSTAR_BUENA_ZONA":  "👍 Buena zona",
    "NEUTRO":               "➡️ Sin señal clara",
    "ESPERA":               "⏳ Espera",
    "ESPERA_O_CAMBIA_ZONA": "⚠️ Espera o cambia zona",
    "CAMBIA_ZONA":          "🚫 Cambia de zona",
};

function generarSparkline(precios) {
    if (!precios || precios.length < 2) return "<i style='color:#bbb'>Sin datos</i>";
    let flechas = "";
    for (let i = 1; i < precios.length; i++) {
        const diff = precios[i] - precios[i - 1];
        const f = diff > 0.001 ? "▲" : diff < -0.001 ? "▼" : "▬";
        const c = diff > 0.001 ? "#d62728" : diff < -0.001 ? "#2ca02c" : "#aaa";
        flechas += `<span style="color:${c}">${f}</span>`;
    }
    return `${precios[0].toFixed(3)}€ → <b>${precios[precios.length-1].toFixed(3)}€</b> ${flechas}`;
}

// === Modal ===
function abrirModal(p, coords) {
    const color = colorPorRecomendacion[p.recomendacion] || "#888";
    const etiqueta = etiquetaRecomendacion[p.recomendacion] || p.recomendacion;
    const lat = coords[1], lon = coords[0];
    const mapsUrl = `https://www.google.com/maps/dir/?api=1&destination=${lat},${lon}`;

    let badgeBarata = p.es_barata_cluster
        ? `<span style="background:#2ca02c;color:white;font-size:11px;padding:2px 8px;border-radius:20px;font-weight:bold;">💚 MÁS BARATA DE LA ZONA</span> `
        : "";
    let badgeCara = p.es_cara_cluster
        ? `<span style="background:#d62728;color:white;font-size:11px;padding:2px 8px;border-radius:20px;font-weight:bold;">🔴 MÁS CARA DE LA ZONA</span> `
        : "";

    document.getElementById('modal-content').innerHTML = `
        <div style="margin-bottom:4px;">
            <div style="padding-right:44px;">
                <h3 style="margin:0 0 2px;font-size:19px;line-height:1.2;">${p.rotulo || 'Estación'}</h3>
                <p style="margin:0 0 8px;color:#999;font-size:14px;">${p.municipio || ''}</p>
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:14px;">${badgeBarata}${badgeCara}</div>
        </div>

        <div style="display:flex;gap:10px;margin-bottom:14px;">
            <div class="precio-card">
                <div class="precio-label">GASOLINA 95</div>
                <div class="precio-valor">${p.precio_g95.toFixed(3)}</div>
                <div class="precio-unidad">€/L</div>
            </div>
            <div class="precio-card">
                <div class="precio-label">DIÉSEL A</div>
                <div class="precio-valor">${p.precio_diesel.toFixed(3)}</div>
                <div class="precio-unidad">€/L</div>
            </div>
        </div>

        <div style="background:${color}1a;border-left:4px solid ${color};border-radius:8px;padding:10px 12px;margin-bottom:14px;">
            <div style="font-weight:700;color:${color};margin-bottom:4px;">${etiqueta}</div>
            <div style="font-size:13px;color:#555;line-height:1.4;">${p.razon || ''}</div>
        </div>

        <div style="font-size:13px;color:#444;margin-bottom:18px;line-height:1.7;">
            <div><b>G95 — última semana:</b><br>${generarSparkline(p.evolucion_g95)}</div>
            <div style="margin-top:6px;"><b>Diésel — última semana:</b><br>${generarSparkline(p.evolucion_diesel)}</div>
        </div>

        <a class="btn-llegar" href="${mapsUrl}" target="_blank">🗺️ Cómo llegar</a>
    `;
    document.getElementById('modal').style.display = 'block';
}

function cerrarModal() {
    document.getElementById('modal').style.display = 'none';
}
document.addEventListener('keydown', e => { if (e.key === 'Escape') cerrarModal(); });

// === Capa 1: isobaras de cluster (bordes curvos) ===
fetch('data/clusters.geojson')
    .then(r => r.json())
    .then(geojson => {
        L.geoJSON(geojson, {
            style: f => ({
                color: f.properties.color,
                weight: 2,
                fillColor: f.properties.color,
                fillOpacity: 0.1,
                smoothFactor: 2,
            }),
            onEachFeature: (feature, layer) => {
                const p = feature.properties;
                layer.bindPopup(
                    `<b>Zona ${p.cluster}</b><br>G95 medio: <b>${p.precio_medio_g95}€</b><br>${p.n_estaciones} estaciones`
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
                const color = colorPorRecomendacion[p.recomendacion] || "#888";

                if (p.es_barata_cluster) {
                    return L.marker(latlng, {
                        icon: L.divIcon({
                            html: `<div class="marker-especial marker-barata" style="background:${color};"></div>`,
                            className: '',
                            iconSize: [26, 26],
                            iconAnchor: [13, 13],
                        }),
                        zIndexOffset: 1000,
                    });
                }
                if (p.es_cara_cluster) {
                    return L.marker(latlng, {
                        icon: L.divIcon({
                            html: `<div class="marker-especial marker-cara" style="background:${color};"></div>`,
                            className: '',
                            iconSize: [22, 22],
                            iconAnchor: [11, 11],
                        }),
                        zIndexOffset: 500,
                    });
                }
                return L.circleMarker(latlng, {
                    radius: 5, color: "#333", weight: 1,
                    fillColor: color, fillOpacity: 0.85,
                });
            },
            onEachFeature: (feature, layer) => {
                const p = feature.properties;
                layer.bindTooltip(
                    `<b>${p.rotulo}</b><br>G95: ${p.precio_g95}€ | Diésel: ${p.precio_diesel}€`,
                    { sticky: true }
                );
                layer.on('click', () => abrirModal(p, feature.geometry.coordinates));
            }
        }).addTo(map);
    });
