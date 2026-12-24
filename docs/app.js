"use strict";
const TZ = "America/Porto_Velho";
const KEY = "dapra.city";
const DEFAULT_CITY = "1100205"; // Porto Velho
const STALE_HOURS = 9;

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (v) => (v == null ? "–" : v.toLocaleString("pt-BR", { maximumFractionDigits: 1 }));
const WD = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];

let data, history = {}, fires = [], city, map, layers = {}, tip;

async function getJSON(url, optional) {
  try {
    const r = await fetch(url, { cache: "no-cache" });
    if (!r.ok) throw new Error(r.status);
    return await r.json();
  } catch (e) {
    if (optional) return null;
    throw e;
  }
}

function levelOf(code) { return code == null ? null : data.levels[code]; }
function colorOf(code) { return code == null ? "#7785ad" : data.levels[code].color; }
function levelForValue(v) {
  const L = data.levels;
  for (const l of L) if (l.max != null && v <= l.max) return l;
  return L[L.length - 1];
}
function dayName(iso, i) {
  if (i === 0) return "Hoje";
  if (i === 1) return "Amanhã";
  const d = new Date(iso + "T12:00:00");
  return WD[d.getDay()];
}
function localStamp(z) {
  if (!z) return "sem registro";
  return new Date(z.replace("Z", ":00Z")).toLocaleString("pt-BR", { timeZone: TZ, day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
}
function hoursSince(z) { return z ? (Date.now() - new Date(z.replace("Z", ":00Z"))) / 3.6e6 : Infinity; }

function saved() {
  try { return localStorage.getItem(KEY); } catch { return null; }
}
function select(code) {
  city = data.cities.find((c) => c.code === code) || data.cities.find((c) => c.code === DEFAULT_CITY) || data.cities[0];
  try { localStorage.setItem(KEY, city.code); } catch { /* modo privado */ }
  $("city").value = city.code;
  render();
}

function render() {
  const lv = levelOf(city.level);
  const color = colorOf(city.level);
  $("verdict").style.setProperty("--lv", color);
  $("answer").textContent = lv ? lv.answer : "Sem dados agora.";
  $("where").textContent = lv
    ? `${city.name} · ar ${lv.name.toLowerCase()} hoje`
    : `${city.name} · o modelo de qualidade do ar não retornou valores.`;
  const pill = $("pill");
  pill.hidden = !lv;
  if (lv) pill.lastElementChild.textContent = `${lv.name}: ${fmt(city.today.mean)} µg/m³ de PM2,5`;

  const t = city.today, n = city.now;
  $("stats").innerHTML = t ? [
    [fmt(t.mean), "média do dia, µg/m³"],
    [n ? fmt(n.pm25) : "–", "agora, µg/m³"],
    [`${fmt(t.peak)} às ${esc(t.peak_hour)}`, "pico do dia, µg/m³"],
    [city.fires_24h == null ? "–" : city.fires_24h, `focos de calor em ${data.radius_km} km, 24 h`],
  ].map(([b, s]) => `<div><b>${b}</b><span>${s}</span></div>`).join("") : "";

  $("advice").innerHTML = lv ? `
    <div><h3>Para todos</h3><p>${esc(lv.everyone)}</p></div>
    <div><h3>Grupos sensíveis: asma, crianças, idosos, gestantes</h3><p>${esc(lv.sensitive)}</p></div>
    <div><h3>Referência OMS 2021</h3><p>Hoje está ${esc(city.who)}.</p></div>` : "";

  const sm = $("smoke");
  const f = city.fires_24h;
  sm.hidden = !(f > 0);
  if (f > 0) sm.innerHTML = `<b>${f} foco${f > 1 ? "s" : ""} de calor</b> detectado${f > 1 ? "s" : ""} pelo INPE a até ${data.radius_km} km nas últimas 24 h. Pode haver fumaça local que o modelo, de resolução grosseira, não mostra. Se sentir cheiro de fumaça, trate o ar como um nível pior do que o indicado.`;

  $("upd").textContent = `Qualidade do ar atualizada em ${localStamp(data.air_updated_at)} · focos do INPE em ${localStamp(data.fires_updated_at)} (hora de Rondônia). O site atualiza a cada 3 horas.`;
  const old = [["qualidade do ar", data.air_updated_at], ["focos de calor", data.fires_updated_at]].filter(([, z]) => hoursSince(z) > STALE_HOURS);
  const st = $("stale");
  st.style.display = old.length ? "block" : "none";
  st.textContent = old.length ? `Atenção: ${old.map(([n]) => n).join(" e ")} sem atualização há mais de ${STALE_HOURS} h. A fonte pode estar fora do ar; os valores são os últimos disponíveis.` : "";

  renderDays(); renderHourly(); renderHistory(); paintMap();
}

function renderDays() {
  $("days").innerHTML = (city.days || []).map((d, i) => {
    const l = data.levels[d.level];
    return `<div class="day" style="--c:${l.color}"><h3>${esc(dayName(d.date, i))} · ${d.date.slice(8)}/${d.date.slice(5, 7)}</h3>
      <b>${fmt(d.mean)}<small style="display:inline"> µg/m³</small></b><span class="nm">${esc(l.name)}</span>
      <small>pico ${fmt(d.peak)} às ${esc(d.peak_hour)}</small></div>`;
  }).join("");
}

function barChart(el, vals, opts) {
  // vals: [{v, label, color, x?}], opts: {w,h,refs,ticks:[{i,text}],mark}
  const W = opts.w, H = opts.h, padL = 30, padB = 22, padT = 8;
  const max = Math.max(30, ...vals.map((p) => p.v || 0)) * 1.08;
  const bw = (W - padL) / vals.length;
  const y = (v) => padT + (H - padT - padB) * (1 - v / max);
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(opts.aria)}">`;
  for (const r of opts.refs) s += `<line class="ref" x1="${padL}" x2="${W}" y1="${y(r)}" y2="${y(r)}"/><text x="${padL - 4}" y="${y(r) + 3}" text-anchor="end">${r}</text>`;
  vals.forEach((p, i) => {
    if (p.v == null) return;
    const x = padL + i * bw, yy = y(p.v);
    s += `<rect data-i="${i}" x="${x + 0.6}" y="${yy}" width="${Math.max(bw - 1.2, 1)}" height="${H - padB - yy}" rx="1.5" fill="${p.color}"${opts.mark === i ? ' stroke="#fff" stroke-width="1.2"' : ""}/>`;
  });
  for (const t of opts.ticks) s += `<text x="${padL + t.i * bw}" y="${H - 6}">${esc(t.text)}</text>`;
  s += "</svg><div class='tip'></div>";
  el.innerHTML = s;
  const tipEl = el.querySelector(".tip");
  const show = (e) => {
    const r = e.target.closest("rect");
    if (!r) { tipEl.classList.remove("on"); return; }
    const i = +r.dataset.i, box = el.getBoundingClientRect(), rb = r.getBoundingClientRect();
    tipEl.textContent = vals[i].label;
    tipEl.style.left = `${rb.left - box.left + rb.width / 2}px`;
    tipEl.style.top = `${rb.top - box.top}px`;
    tipEl.classList.add("on");
  };
  el.onpointermove = show; el.onpointerdown = show;
  el.onpointerleave = () => tipEl.classList.remove("on");
}

function renderHourly() {
  const h = city.hourly;
  if (!h || !h.pm25) { $("hourly").innerHTML = ""; return; }
  const start = h.start;
  const nowKey = city.now && city.now.time;
  const vals = h.pm25.map((v, i) => {
    const t = new Date(start + ":00Z"); t.setUTCHours(t.getUTCHours() + i);
    const iso = t.toISOString().slice(0, 16);
    const l = v == null ? null : levelForValue(v);
    return { v, iso, color: l ? l.color : "#7785ad", label: `${iso.slice(8, 10)}/${iso.slice(5, 7)} ${iso.slice(11)} · ${fmt(v)} µg/m³${l ? " · " + l.name : ""}` };
  });
  const ticks = vals.map((p, i) => ({ p, i })).filter(({ p }) => p.iso.endsWith("T00:00") || p.iso.endsWith("T12:00"))
    .map(({ p, i }) => ({ i, text: p.iso.endsWith("T00:00") ? `${p.iso.slice(8, 10)}/${p.iso.slice(5, 7)}` : "12h" }));
  barChart($("hourly"), vals, { w: 960, h: 200, refs: [15, 25], ticks, mark: vals.findIndex((p) => p.iso === nowKey), aria: "PM2,5 por hora nos próximos dias" });
}

function renderHistory() {
  const hist = history[city.code] || {};
  const days = Object.keys(hist).sort();
  if (!days.length) { $("history").innerHTML = ""; $("histnote").textContent = "O histórico começa a ser guardado a partir da primeira atualização."; return; }
  const vals = days.map((d) => {
    const l = levelForValue(hist[d]);
    return { v: hist[d], color: l.color, label: `${d.slice(8)}/${d.slice(5, 7)} · média ${fmt(hist[d])} µg/m³ · ${l.name}` };
  });
  const step = Math.ceil(days.length / 6);
  const ticks = days.map((d, i) => ({ i, text: `${d.slice(8)}/${d.slice(5, 7)}` })).filter((_, i) => i % step === 0);
  barChart($("history"), vals, { w: 960, h: 180, refs: [15, 25], ticks, aria: "Média diária de PM2,5 nos últimos dias" });
  $("histnote").textContent = `${days.length} dias completos, de ${days[0].slice(8)}/${days[0].slice(5, 7)} a ${days.at(-1).slice(8)}/${days.at(-1).slice(5, 7)}. O histórico cresce a cada dia (até 30).`;
}

/* ---- mapa ---- */
async function initMap() {
  const geo = await getJSON("rondonia_municipios.geojson");
  map = L.map("map", { zoomSnap: 0.25, zoomControl: true, attributionControl: true }).setView([-10.9, -62.8], 6);
  L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}", {
    maxZoom: 13, attribution: "Tiles &copy; Esri &mdash; Esri, HERE, Garmin, OpenStreetMap · IBGE · CAMS · INPE",
  }).addTo(map);
  layers.geo = L.geoJSON(geo, {
    style: styleFor,
    onEachFeature: (f, lyr) => {
      const c = data.cities.find((x) => x.code === f.properties.codigo);
      const l = c && levelOf(c.level);
      lyr.bindTooltip(`${f.properties.nome}${l ? " · " + l.name : ""}`, { sticky: true });
      lyr.on("click", () => select(f.properties.codigo));
    },
  }).addTo(map);
  map.invalidateSize();
  map.fitBounds(layers.geo.getBounds(), { padding: [4, 4] });
  layers.fires = L.layerGroup(fires.map(([la, lo, t]) => L.circleMarker([la, lo], { radius: 3, color: "#fb8c7a", weight: 1, fillColor: "#fb8c7a", fillOpacity: .8 }).bindTooltip(`foco ${t}`))).addTo(map);
  buildLegend();
}
function styleFor(f) {
  const c = data.cities.find((x) => x.code === f.properties.codigo);
  const sel = city && f.properties.codigo === city.code;
  return { fillColor: colorOf(c && c.level), fillOpacity: sel ? .95 : .62, color: sel ? "#ffffff" : "#0b1120", weight: sel ? 2.5 : 1 };
}
function paintMap() {
  if (!layers.geo) return;
  layers.geo.setStyle(styleFor);
  layers.geo.eachLayer((l) => { if (l.feature.properties.codigo === city.code) l.bringToFront(); });
}
function buildLegend() {
  $("legend").innerHTML = data.levels.map((l) => `<span><i style="background:${l.color}"></i>${esc(l.name)}</span>`).join("") +
    `<label><input type="checkbox" id="tg" checked> focos de calor (24 h, ${fires.length})</label>`;
  $("tg").onchange = (e) => (e.target.checked ? layers.fires.addTo(map) : map.removeLayer(layers.fires));
}

function buildTable() {
  const rows = data.levels.map((l, i) => {
    const lo = i === 0 ? "0" : `> ${data.levels[i - 1].max}`;
    const range = l.max == null ? `> ${data.levels[i - 1].max}` : i === 0 ? `≤ ${l.max}` : `${lo} a ${l.max}`;
    return `<tr><td><i style="background:${l.color}"></i><b>${esc(l.name)}</b></td><td>${range} µg/m³</td><td>${esc(l.answer)}</td></tr>`;
  });
  $("levels").innerHTML = `<tr><th>Nível</th><th>PM2,5, média 24 h</th><th>Resposta</th></tr>${rows.join("")}`;
}

async function main() {
  try {
    [data, history, fires] = await Promise.all([getJSON("data/latest.json"), getJSON("data/history.json", true), getJSON("data/fires.json", true)]);
  } catch (e) {
    $("answer").textContent = "Não consegui carregar os dados agora.";
    $("where").textContent = "Tente de novo em alguns minutos.";
    return;
  }
  history = history || {};
  fires = (fires && fires.points) || [];
  $("radius").textContent = data.radius_km;
  const sel = $("city");
  sel.innerHTML = [...data.cities].sort((a, b) => a.name.localeCompare(b.name, "pt-BR")).map((c) => `<option value="${esc(c.code)}">${esc(c.name)}</option>`).join("");
  sel.onchange = () => select(sel.value);
  buildTable();
  city = data.cities.find((c) => c.code === (saved() || DEFAULT_CITY)) || data.cities[0];
  sel.value = city.code;
  render();
  initMap().then(paintMap).catch(() => { $("map").textContent = "Mapa indisponível."; });
}
main();
