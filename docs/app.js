// docs/app.js
const map = L.map('map').setView([37.5, -4.7], 8);
L.tileLayer('https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png').addTo(map);

const colorPorRecomendacion = {
  "REPOSTAR_AHORA": "#2ca02c",
  "REPOSTAR_BUENA_ZONA": "#7fbf3f",
  "NEUTRO": "#fde725",
  "ESPERA": "#ff9900",
  "ESPERA_O_CAMBIA_ZONA": "#d62728",
  "CAMBIA_ZONA": "#d62728",
};

function generarSparkline(precios) {
  if (!precios || precios.length < 2) return "<i>Datos insuficientes</i>";
  let html = "";
  for (let i = 1; i < precios.length; i++) {
    const diff = precios[i] - precios[i - 1];
    const flecha = diff > 0.001 ? "▲" : diff < -0.001 ? "▼" : "▬";
    const color = diff > 0.001 ? "#d62728" : diff < -0.001 ? "#2ca02c" : "#888";
    html += `<span style="color:${color};font-weight:bold;">${flecha}</span> `;
  }
  return `${precios[0].toFixed(3)}€ → ${precios[precios.length - 1].toFixed(3)}€<br>${html}`;
}

// === Capa 1: isobaras (envolventes de cluster), debajo de los marcadores ===
fetch('data/clusters.geojson')
  .then(res => res.json())
  .then(geojson => {
    L.geoJSON(geojson, {
      style: (feature) => ({
        color: feature.properties.color,
        weight: 2,
        fillColor: feature.properties.color,
        fillOpacity: 0.12,
      }),
      onEachFeature: (feature, layer) => {
        const p = feature.properties;
        layer.bindPopup(
          `<b>Zona ${p.cluster}</b><br>Precio medio G95: ${p.precio_medio_g95}€<br>${p.n_estaciones} estaciones`
        );
      }
    }).addTo(map);
  });

// === Capa 2: marcadores de estaciones, por encima de las isobaras ===
fetch('data/estaciones.geojson')
  .then(res => res.json())
  .then(geojson => {
    L.geoJSON(geojson, {
      pointToLayer: (feature, latlng) => {
        const color = colorPorRecomendacion[feature.properties.recomendacion] || "#888";
        return L.circleMarker(latlng, {
          radius: 6, color: "#333", weight: 1,
          fillColor: color, fillOpacity: 0.9
        });
      },
      onEachFeature: (feature, layer) => {
        const p = feature.properties;
        layer.bindTooltip(`<b>${p.rotulo}</b><br>G95: ${p.precio_g95}€ | Diésel: ${p.precio_diesel}€`);

        const popupHtml = `
          <div style="min-width:220px;">
            <h4 style="margin:2px 0;">${p.rotulo}</h4>
            <p style="margin:2px 0;color:#666;">${p.municipio}</p>
            <p style="font-weight:bold;color:${colorPorRecomendacion[p.recomendacion]};">${p.recomendacion}</p>
            <p style="font-size:12px;">${p.razon}</p>
            <hr>
            <div><b>Gasolina 95</b><br>${generarSparkline(p.evolucion_g95)}</div>
            <div><b>Diésel A</b><br>${generarSparkline(p.evolucion_diesel)}</div>
          </div>
        `;
        layer.bindPopup(popupHtml, { maxWidth: 300 });

        let timer = null;
        layer.on('mouseover', () => { timer = setTimeout(() => layer.openPopup(), 700); });
        layer.on('mouseout', () => { clearTimeout(timer); setTimeout(() => layer.closePopup(), 300); });
      }
    }).addTo(map);
  });
