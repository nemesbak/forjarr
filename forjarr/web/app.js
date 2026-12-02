/* Forjarr — interfaz web (sin dependencias) */
"use strict";
let I = {}, LANG = localStorage.forjarrLang || "es", EST = null, VISTA = "panel", temp = null;
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
function t(k, v) { let s = I[k] || k; for (const x in (v || {})) s = s.replaceAll("{" + x + "}", v[x]); return s; }
const tn = o => (o && typeof o === "object") ? (o[LANG] || o.es || o.en || "") : (o || "");
const GB = b => (b || 0) >= 1e12 ? ((b / 1e12).toFixed(2) + " TB") : ((b || 0) / 1e9).toFixed(2) + " GB";
const pct = (a, b) => b ? Math.round(a / b * 100) + " %" : "—";
const dur = s => { s = Math.round(s || 0); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60); return h ? `${h} h ${m} min` : m ? `${m} min` : `${s} s`; };

async function api(ruta, datos) {
  const op = datos === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(datos)};
  const r = await fetch(ruta, op);
  if (r.status === 401) { mostrarLogin(); throw new Error("login"); }
  const j = await r.json();
  if (j && j.error) { toast("⚠️ " + j.error); throw new Error(j.error); }
  return j;
}
function toast(m) { const d = document.createElement("div"); d.textContent = m; $("#toast").appendChild(d); setTimeout(() => d.remove(), 4000); }
async function cargarIdioma(l) { LANG = l; localStorage.forjarrLang = l; I = await (await fetch(`/i18n/${l}.json`)).json(); document.documentElement.lang = l;
  document.querySelectorAll("[data-t]").forEach(e => e.textContent = t(e.dataset.t));
  document.querySelectorAll("[data-ph]").forEach(e => e.placeholder = t(e.dataset.ph)); }
async function cambiarIdioma(l) { await cargarIdioma(l); api("/api/ajustes", {idioma: l}).catch(() => {}); pintarMenu(); ir(VISTA, true); }

const MENU = [["panel", "🔥"], ["cola", "📋"], ["bibliotecas", "📚"], ["perfiles", "🎛️"], ["nodos", "🖥️"], ["plugins", "🧩"], ["ajustes", "⚙️"]];
function pintarMenu() {
  const pend = EST ? EST.nodos.filter(n => n.estado === "pendiente").length : 0;
  $("#menu").innerHTML = MENU.map(([k, ic]) => `<a href="#${k}" class="${VISTA === k ? "activo" : ""}">${ic} <span class="txt">${t("menu." + k)}</span>${k === "nodos" && pend ? `<span class="n">${pend}</span>` : ""}</a>`).join("");
}
function ir(v, forzar) { v = v || "panel"; if (!VISTAS[v]) v = "panel"; if (VISTA === v && !forzar && $("#vista").dataset.v === v) return;
  VISTA = v; $("#vista").dataset.v = v; $("#titulo").textContent = t("menu." + v); pintarMenu(); VISTAS[v](); }
window.addEventListener("hashchange", () => ir(location.hash.slice(1)));

function mostrarLogin() { $("#app").classList.add("oculto"); $("#login").classList.remove("oculto"); }
async function entrar(e) { e.preventDefault();
  const r = await fetch("/api/login", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({clave: $("#clave").value})});
  if (r.ok) { $("#login").classList.add("oculto"); arrancar(); } else $("#login-error").textContent = t("login.mal"); return false; }

function tema(x) { x = x || (localStorage.forjarrTema === "claro" ? "oscuro" : "claro"); localStorage.forjarrTema = x;
  document.documentElement.dataset.tema = x; const b = $("#btn-tema"); if (b) b.textContent = x === "claro" ? "🌙" : "☀️"; }
tema(localStorage.forjarrTema || (matchMedia("(prefers-color-scheme: light)").matches ? "claro" : "oscuro"));
async function arrancar() {
  const s = await (await fetch("/api/sesion")).json();
  await cargarIdioma(localStorage.forjarrLang || s.idioma || "es");
  $("#idioma").value = LANG;
  if (!s.ok) return mostrarLogin();
  $("#app").classList.remove("oculto");
  $("#version").textContent = "Forjarr " + s.version;
  await refrescar();
  ir(location.hash.slice(1) || "panel", true);
  setInterval(refrescar, 3000);
}
async function refrescar() {
  try { EST = await api("/api/estado"); } catch (e) { return; }
  $("#btn-pausa").textContent = EST.pausa ? "▶️ " + t("cab.reanudar") : "⏸️ " + t("cab.pausar");
  $("#btn-pausa").className = "btn" + (EST.pausa ? " ascua" : "");
  const f = $("#freno"); f.classList.toggle("oculto", !EST.freno); f.textContent = "⏸️ " + (EST.freno || "");
  pintarMenu();
  if (VISTA === "panel") VISTAS.panel();
  const firma = EST.nodos.map(n => n.id + n.estado).join();
  if (VISTA === "nodos" && firma !== window._firmaNodos) VISTAS.nodos();
  window._firmaNodos = firma;
}
async function pausar() { await api("/api/pausa", {pausa: !EST.pausa}); refrescar(); }
function modal(html) { $("#modal-cuerpo").innerHTML = html; $("#modal").classList.remove("oculto"); }
function cerrar() { $("#modal").classList.add("oculto"); }
$("#modal")?.addEventListener("click", e => { if (e.target.id === "modal") cerrar(); });

/* ───────────── campos de formulario ───────────── */
function campo(tipo, k, v, label, extra = {}) {
  const id = "f_" + k;
  let inp;
  if (tipo === "bool") return `<div class="campo ${extra.ancho ? "ancho" : ""}"><label class="interruptor"><input type="checkbox" id="${id}" ${v ? "checked" : ""}> ${esc(label)}</label>${extra.ayuda ? `<div class="ayuda">${esc(extra.ayuda)}</div>` : ""}</div>`;
  if (tipo === "seleccion") inp = `<select id="${id}">${extra.valores.map(([a, b]) => `<option value="${esc(a)}" ${String(a) === String(v) ? "selected" : ""}>${esc(b)}</option>`).join("")}</select>`;
  else if (tipo === "area") inp = `<textarea id="${id}">${esc(v)}</textarea>`;
  else inp = `<input id="${id}" type="${tipo === "numero" ? "number" : tipo === "clave" ? "password" : "text"}" value="${esc(v)}" ${extra.step ? `step="${extra.step}"` : ""} ${extra.ph ? `placeholder="${esc(extra.ph)}"` : ""}>`;
  return `<div class="campo ${extra.ancho ? "ancho" : ""}"><label for="${id}">${esc(label)}</label>${inp}${extra.ayuda ? `<div class="ayuda">${esc(extra.ayuda)}</div>` : ""}</div>`;
}
function leer(k, tipo) { const e = document.getElementById("f_" + k); if (!e) return undefined;
  if (tipo === "bool") return e.checked; if (tipo === "numero") return e.value === "" ? 0 : Number(e.value); return e.value; }

/* ───────────── PANEL ───────────── */
const VISTAS = {};
VISTAS.panel = function () {
  if (!EST) return;
  const T = EST.totales, pe = T.por_estado || {};
  const hechos = pe.hecho || 0, total = hechos + T.faltan + (pe.saltado || 0) + (pe.error || 0);
  const maxDia = Math.max(1, ...EST.dias.map(d => (d.antes || 0) - (d.despues || 0)));
  const trab = EST.trabajos.length ? EST.trabajos.map(x => `<div class="trabajo">
      <div class="fila"><span class="nom" title="${esc(x.fichero)}">${esc(x.fichero)}</span><span class="meta">${x.pct ?? 0}%</span></div>
      <div class="fila"><span class="meta">🖥️ ${esc(x.nombre_nodo || x.nodo)} · <span class="chip">${esc(x.motor)}</span> · ${esc(t("fase." + (x.fase || "convirtiendo")))}${x.fps ? ` · ${x.fps} fps` : ""} · ${dur(x.seg)} · ${GB(x.size)}</span>
      ${x.pausado ? `<span class="chip aviso">⏸️ ${esc(x.pausado)}</span>` : ""}</div>
      <div class="barra ${x.pausado ? "pausa" : ""}"><i style="width:${x.pct || 0}%"></i></div></div>`).join("")
    : `<div class="vacio">${EST.pausa ? "⏸️ " + t("panel.en_pausa") : t("panel.nada")}</div>`;
  const nodos = EST.nodos.map(n => `<div class="trabajo"><div class="fila"><span><span class="punto ${n.conectado ? "on" : ""}"></span> <b>${esc(n.nombre)}</b> ${n.estado === "pendiente" ? `<span class="chip aviso">${t("nodos.pendiente")}</span>` : ""}</span>
      <span class="meta">${(n.caps.gpus || []).map(esc).join(", ") || "CPU"}</span></div></div>`).join("") || `<div class="vacio">${t("nodos.ninguno")}</div>`;
  const esc_ = Object.entries(EST.escaneando || {}).map(([k, v]) => `<span class="chip aviso">🔎 ${t("panel.escaneando")} ${v.vistos} / ${t("panel.nuevos")} ${v.nuevos}</span>`).join(" ");
  $("#vista").innerHTML = `
  <div class="rejilla kpis">
    <div class="tarjeta kpi"><h3>💰 ${t("panel.ahorrado")}</h3><div class="v ascua">${GB(T.ahorro)}</div><div class="s">${GB(T.antes)} → ${GB(T.despues)} (${pct(T.despues, T.antes)})</div></div>
    <div class="tarjeta kpi"><h3>✅ ${t("panel.hechos")}</h3><div class="v">${hechos.toLocaleString()}</div><div class="s">${t("panel.de")} ${total.toLocaleString()} · ${pct(hechos, total)}</div></div>
    <div class="tarjeta kpi"><h3>📋 ${t("panel.en_cola")}</h3><div class="v">${T.faltan.toLocaleString()}</div><div class="s">${GB(T.faltan_bytes)}</div></div>
    <div class="tarjeta kpi"><h3>⏱️ ${t("panel.ritmo")}</h3><div class="v">${T.ritmo_24h}</div><div class="s">${T.dias ? t("panel.dias", {d: Math.round(T.dias)}) : t("panel.sin_ritmo")}</div></div>
  </div>
  <div style="margin:10px 0">${esc_}</div>
  <div class="rejilla dos" style="margin-top:16px">
    <div class="tarjeta"><h3>🔥 ${t("panel.forjando")} <span class="chip">${EST.trabajos.length}</span></h3>${trab}</div>
    <div class="rejilla">
      <div class="tarjeta"><h3>🖥️ ${t("menu.nodos")}</h3>${nodos}</div>
      <div class="tarjeta"><h3>📈 ${t("panel.ahorro_dia")}</h3><div class="grafico">${EST.dias.map(d => { const a = (d.antes || 0) - (d.despues || 0);
        return `<div class="col" title="${d.dia}: ${d.n} · ${GB(a)}"><i style="height:${Math.max(2, a / maxDia * 120)}px"></i><small>${d.dia.slice(8)}</small></div>`; }).join("") || `<div class="vacio">—</div>`}</div></div>
    </div>
  </div>
  <div class="rejilla dos" style="margin-top:16px">
    <div class="tarjeta"><h3>📜 ${t("panel.eventos")}</h3><div class="eventos">${EST.eventos.map(e => `<div><small>${esc(e.fecha.slice(5, 16))}</small>${esc(e.texto)}</div>`).join("")}</div></div>
    <div class="tarjeta"><h3>⚙️ ${t("panel.por_motor")}</h3><table><tr><th>${t("col.motor")}</th><th class="num">${t("col.n")}</th><th class="num">${t("col.ahorro")}</th><th class="num">VMAF</th></tr>
      ${EST.por_motor.map(m => `<tr><td><span class="chip">${esc(m.motor)}</span></td><td class="num">${m.n}</td><td class="num">${GB((m.antes || 0) - (m.despues || 0))} (${pct(m.despues, m.antes)})</td><td class="num">${m.vmaf ? m.vmaf.toFixed(1) : "—"}</td></tr>`).join("")}</table></div>
  </div>`;
};

/* ───────────── COLA ───────────── */
let COLA = {estado: "pendiente", q: "", pag: 0, sel: new Set()};
VISTAS.cola = async function () {
  const ests = ["pendiente", "en_curso", "hecho", "saltado", "error", "ignorado", "todos"];
  const d = await api(`/api/cola?estado=${COLA.estado}&q=${encodeURIComponent(COLA.q)}&pag=${COLA.pag}`);
  const pe = EST?.totales.por_estado || {};
  const filas = d.filas.map(f => `<tr>
    <td><input type="checkbox" data-id="${f.id}" ${COLA.sel.has(f.id) ? "checked" : ""} onchange="selCola(this)"></td>
    <td class="ruta" title="${esc(f.ruta)}">${esc(f.ruta.split("/").pop())}<br><small style="color:var(--tenue)">${esc(f.bib || "")} · ${esc((f.codec || "?").toUpperCase())} ${f.alto ? f.alto + "p" : ""} · ${f.kbps ? f.kbps + " kbps" : ""}</small></td>
    <td class="num">${GB(f.size)}</td>
    <td class="num">${f.nuevo ? GB(f.nuevo) + `<br><small>${pct(f.nuevo, f.size)}</small>` : "—"}</td>
    <td class="num">${f.vmaf ? f.vmaf.toFixed(1) : "—"}</td>
    <td>${f.motor ? `<span class="chip">${esc(f.motor)}</span>` : ""} ${f.prioridad ? "⭐" : ""}</td>
    <td>${esc(f.motivo || "")}<br><small style="color:var(--tenue)">${esc(f.fecha || "")}</small></td></tr>`).join("");
  $("#vista").innerHTML = `<div class="pestanas">${ests.map(e => `<a href="#cola" onclick="COLA.estado='${e}';COLA.pag=0;COLA.sel.clear();VISTAS.cola();return false" class="${COLA.estado === e ? "activo" : ""}">${t("estado." + e)}${pe[e] !== undefined ? ` · ${pe[e].toLocaleString()}` : ""}</a>`).join("")}</div>
  <div class="barra-herr"><input type="search" placeholder="${t("cola.buscar")}" value="${esc(COLA.q)}" onkeydown="if(event.key==='Enter'){COLA.q=this.value;COLA.pag=0;VISTAS.cola()}">
    <button class="btn" onclick="accionCola('reintentar')">🔁 ${t("cola.reintentar")}</button>
    <button class="btn" onclick="accionCola('priorizar')">⭐ ${t("cola.priorizar")}</button>
    <button class="btn" onclick="accionCola('solo_cpu')">🧠 ${t("cola.solo_cpu")}</button>
    <button class="btn peligro" onclick="accionCola('ignorar')">🚫 ${t("cola.ignorar")}</button></div>
  <div class="tarjeta" style="padding:0;overflow:auto"><table><tr><th><input type="checkbox" onchange="document.querySelectorAll('[data-id]').forEach(c=>{c.checked=this.checked;selCola(c)})"></th>
    <th>${t("col.archivo")}</th><th class="num">${t("col.tamano")}</th><th class="num">${t("col.nuevo")}</th><th class="num">VMAF</th><th>${t("col.motor")}</th><th>${t("col.motivo")}</th></tr>
    ${filas || `<tr><td colspan="7" class="vacio">${t("cola.vacia")}</td></tr>`}</table></div>
  <div class="barra-herr" style="margin-top:12px;justify-content:center">
    <button class="btn peq" ${COLA.pag ? "" : "disabled"} onclick="COLA.pag--;VISTAS.cola()">←</button>
    <span>${COLA.pag * 100 + 1}–${Math.min((COLA.pag + 1) * 100, d.total)} / ${d.total.toLocaleString()}</span>
    <button class="btn peq" ${(COLA.pag + 1) * 100 < d.total ? "" : "disabled"} onclick="COLA.pag++;VISTAS.cola()">→</button></div>`;
};
function selCola(c) { const id = Number(c.dataset.id); c.checked ? COLA.sel.add(id) : COLA.sel.delete(id); }
async function accionCola(a) { if (!COLA.sel.size) return toast(t("cola.elige")); const r = await api("/api/cola/accion", {ids: [...COLA.sel], accion: a}); toast("✔ " + r.n); COLA.sel.clear(); VISTAS.cola(); }

/* ───────────── BIBLIOTECAS ───────────── */
let PLUGINS = [], PERFILES = [];
VISTAS.bibliotecas = async function () {
  const [bibs, prfs, plgs] = await Promise.all([api("/api/bibliotecas"), api("/api/perfiles"), api("/api/plugins")]);
  PERFILES = prfs; PLUGINS = plgs;
  const nomPerfil = id => (prfs.find(p => p.id === id) || {}).nombre || "?";
  $("#vista").innerHTML = `<div class="barra-herr"><button class="btn ascua" onclick="editarBib()">➕ ${t("bib.nueva")}</button></div>
  <div class="tarjetas">${bibs.map(b => `<div class="tarjeta">
    <div class="cab-tarjeta"><b>📚 ${esc(b.nombre)}</b>${b.activa ? `<span class="chip ok">${t("bib.activa")}</span>` : `<span class="chip">${t("bib.parada")}</span>`}</div>
    <div class="mono" style="color:var(--suave)">${esc(b.ruta)}</div>
    <div class="caps"><span class="chip ascua">🎛️ ${esc(nomPerfil(b.perfil))}</span>${(b.filtros || []).map(f => `<span class="chip">${esc(tn((plgs.find(p => p.id === f) || {}).nombre) || f)}</span>`).join("")}</div>
    <div class="caps">${Object.entries(b.cuenta || {}).map(([k, v]) => `<span class="chip">${t("estado." + k)}: ${v.toLocaleString()}</span>`).join("")}</div>
    <div style="color:var(--tenue);font-size:12px">${t("bib.escaneada")}: ${esc(b.escaneada || "—")} ${b.escaneando ? "· 🔎 " + t("panel.escaneando") : ""}</div>
    <div class="fila-btn"><button class="btn peq" onclick="escanearBib(${b.id})">🔎 ${t("bib.escanear")}</button>
      <button class="btn peq" onclick='editarBib(${JSON.stringify(b).replace(/'/g, "&#39;")})'>✏️ ${t("comun.editar")}</button>
      <button class="btn peq peligro" onclick="borrarBib(${b.id})">🗑️</button></div></div>`).join("") || `<div class="tarjeta vacio">${t("bib.ninguna")}</div>`}</div>`;
};
async function escanearBib(id) { await api(`/api/bibliotecas/${id}/escanear`, {}); toast("🔎 " + t("panel.escaneando")); }
async function borrarBib(id) { if (!confirm(t("bib.borrar_seguro"))) return; await api(`/api/bibliotecas/${id}/borrar`, {}); VISTAS.bibliotecas(); }
function editarBib(b) {
  b = b || {nombre: "", ruta: "", perfil: PERFILES[0]?.id, activa: 1, cada_min: 360, filtros: ["filtro_bitrate", "filtro_hdr"], prioridad: 0};
  const filtros = PLUGINS.filter(p => p.tipo === "filtro");
  modal(`<h3>📚 ${b.id ? t("comun.editar") : t("bib.nueva")}</h3><div class="form">
    ${campo("texto", "nombre", b.nombre, t("bib.nombre"))}
    <div class="campo ancho"><label>${t("bib.ruta")}</label><div style="display:flex;gap:8px"><input id="f_ruta" value="${esc(b.ruta)}" style="flex:1"><button class="btn" onclick="explorar(document.getElementById('f_ruta').value||'/')">📂</button></div><div id="explorador"></div></div>
    ${campo("seleccion", "perfil", b.perfil, t("bib.perfil"), {valores: PERFILES.map(p => [p.id, p.nombre])})}
    ${campo("numero", "cada_min", b.cada_min, t("bib.cada"), {ayuda: t("bib.cada_ayuda")})}
    ${campo("numero", "prioridad", b.prioridad, t("bib.prioridad"))}
    ${campo("bool", "activa", b.activa, t("bib.activa"))}
    <div class="campo ancho"><label>${t("bib.filtros")}</label>${filtros.map(p => `<label class="interruptor" title="${esc(tn(p.desc))}"><input type="checkbox" class="filtro" value="${p.id}" ${(b.filtros || []).includes(p.id) ? "checked" : ""}> ${esc(tn(p.nombre))} <small style="color:var(--tenue)">— ${esc(tn(p.desc))}</small></label>`).join("")}
      <div class="ayuda">${t("bib.filtros_ayuda")}</div></div>
  </div><div class="fila-btn"><button class="btn ascua" onclick="guardarBib(${b.id || 0})">💾 ${t("comun.guardar")}</button><button class="btn" onclick="cerrar()">${t("comun.cancelar")}</button></div>`);
}
async function explorar(r) { const d = await api("/api/explorar?ruta=" + encodeURIComponent(r));
  $("#f_ruta").value = d.ruta;
  $("#explorador").innerHTML = `<div class="explorador"><div onclick="explorar('${esc(d.padre).replace(/'/g, "\\'")}')">⬆️ ..</div>${d.dirs.map(x => `<div onclick="explorar('${esc((d.ruta.replace(/\/$/, "") + "/" + x)).replace(/'/g, "\\'")}')">📁 ${esc(x)}</div>`).join("")}</div>`; }
async function guardarBib(id) {
  const d = {id: id || undefined, nombre: leer("nombre"), ruta: leer("ruta"), perfil: Number(leer("perfil")), cada_min: leer("cada_min", "numero"),
    prioridad: leer("prioridad", "numero"), activa: leer("activa", "bool"), filtros: [...document.querySelectorAll(".filtro:checked")].map(c => c.value)};
  await api("/api/bibliotecas", d); cerrar(); toast("💾 " + t("comun.guardado")); VISTAS.bibliotecas();
}

/* ───────────── PERFILES ───────────── */
const MOTORES = ["nvenc", "amf", "qsv", "vaapi", "cpu"];
VISTAS.perfiles = async function () {
  PERFILES = await api("/api/perfiles");
  $("#vista").innerHTML = `<div class="barra-herr"><button class="btn ascua" onclick="editarPerfil()">➕ ${t("prf.nuevo")}</button></div>
  <div class="tarjetas">${PERFILES.map(p => `<div class="tarjeta"><div class="cab-tarjeta"><b>🎛️ ${esc(p.nombre)}</b><span class="chip ascua">${esc(p.codec.toUpperCase())}${p.bits10 ? " · 10 bits" : ""}</span></div>
    <div class="caps">${p.motores.map(m => `<span class="chip">${m} ${p.calidad?.[m] ?? ""}</span>`).join("→")}</div>
    <div style="color:var(--suave);font-size:13px">${p.vmaf ? `VMAF ≥ ${p.vmaf_gpu} GPU / ${p.vmaf_cpu} CPU · ` : t("prf.sin_vmaf") + " · "}${t("prf.max_ratio")} ${Math.round(p.max_ratio * 100)} % · ${esc(p.contenedor)} · ${t("prf.audio_" + p.audio)}</div>
    <div class="fila-btn"><button class="btn peq" onclick='editarPerfil(${JSON.stringify(p).replace(/'/g, "&#39;")})'>✏️ ${t("comun.editar")}</button>
      <button class="btn peq" onclick='editarPerfil(Object.assign(${JSON.stringify(p).replace(/'/g, "&#39;")},{id:0,nombre:"${esc(p.nombre)} (2)"}))'>📄 ${t("comun.duplicar")}</button>
      <button class="btn peq peligro" onclick="borrarPerfil(${p.id})">🗑️</button></div></div>`).join("")}</div>`;
};
let PRF_MOT = [];
function editarPerfil(p) {
  p = p || JSON.parse(JSON.stringify(PERFILES[0] || {})); if (!p.id) p.id = 0; if (!PERFILES.length) p = {nombre: "", codec: "hevc", motores: [...MOTORES], calidad: {}, bits10: true};
  PRF_MOT = MOTORES.map(m => ({m, on: p.motores.includes(m)})).sort((a, b) => (p.motores.indexOf(a.m) + 1 || 99) - (p.motores.indexOf(b.m) + 1 || 99));
  temp = p;
  modal(`<h3>🎛️ ${p.id ? t("comun.editar") : t("prf.nuevo")}</h3><div class="form">
    ${campo("texto", "nombre", p.nombre, t("prf.nombre"))}
    ${campo("seleccion", "codec", p.codec, t("prf.codec"), {valores: [["hevc", "HEVC / H.265"], ["av1", "AV1"], ["h264", "H.264"]]})}
    ${campo("seleccion", "contenedor", p.contenedor || "mkv", t("prf.contenedor"), {valores: [["mkv", "MKV"], ["mp4", "MP4"]]})}
    ${campo("seleccion", "audio", p.audio || "copiar", t("prf.audio"), {valores: [["copiar", t("prf.audio_copiar")], ["aac", t("prf.audio_aac")], ["opus", t("prf.audio_opus")]]})}
    ${campo("bool", "bits10", p.bits10, t("prf.bits10"), {ayuda: t("prf.bits10_ayuda")})}
    ${campo("numero", "max_alto", p.max_alto || 0, t("prf.max_alto"), {ayuda: t("prf.max_alto_ayuda")})}
    <div class="campo ancho"><label>${t("prf.motores")}</label><div class="motores" id="motores"></div><div class="ayuda">${t("prf.motores_ayuda")}</div></div>
    ${campo("bool", "vmaf", p.vmaf, t("prf.vmaf"), {ayuda: t("prf.vmaf_ayuda"), ancho: 1})}
    ${campo("numero", "vmaf_gpu", p.vmaf_gpu, t("prf.vmaf_gpu"), {step: "0.5"})}
    ${campo("numero", "vmaf_cpu", p.vmaf_cpu, t("prf.vmaf_cpu"), {step: "0.5"})}
    ${campo("numero", "vmaf_trozos", p.vmaf_trozos || 3, t("prf.vmaf_trozos"))}
    ${campo("numero", "max_ratio", Math.round((p.max_ratio || .85) * 100), t("prf.max_ratio_pct"), {ayuda: t("prf.max_ratio_ayuda")})}
    ${campo("bool", "a_cpu_si_falla", p.a_cpu_si_falla, t("prf.a_cpu"), {ayuda: t("prf.a_cpu_ayuda")})}
    ${campo("texto", "preset_cpu", (p.preset_cpu || {})[p.codec] || "", t("prf.preset_cpu"), {ayuda: t("prf.preset_cpu_ayuda")})}
    ${campo("bool", "etiqueta", p.etiqueta, t("prf.etiqueta"), {ayuda: t("prf.etiqueta_ayuda")})}
  </div><div class="fila-btn"><button class="btn ascua" onclick="guardarPerfil()">💾 ${t("comun.guardar")}</button><button class="btn" onclick="cerrar()">${t("comun.cancelar")}</button></div>`);
  pintarMotores();
}
const DEF_Q = {hevc: {nvenc: 28, amf: 23, qsv: 24, vaapi: 24, cpu: 21}, av1: {nvenc: 32, amf: 30, qsv: 28, vaapi: 30, cpu: 30}, h264: {nvenc: 23, amf: 20, qsv: 22, vaapi: 22, cpu: 20}};
function pintarMotores() {
  const cod = document.getElementById("f_codec")?.value || temp.codec;
  $("#motores").innerHTML = PRF_MOT.map((x, i) => `<div class="motor"><label class="interruptor"><input type="checkbox" ${x.on ? "checked" : ""} onchange="PRF_MOT[${i}].on=this.checked"> <b>${x.m}</b></label>
    <small style="color:var(--tenue)">${t("motor." + x.m)}</small>
    <span style="margin-left:12px">${t("prf.calidad_" + x.m)}</span><input type="number" id="q_${x.m}" value="${temp.calidad?.[x.m] ?? DEF_Q[cod][x.m]}">
    <span class="flechas"><button class="btn peq" onclick="moverMotor(${i},-1)">▲</button><button class="btn peq" onclick="moverMotor(${i},1)">▼</button></span></div>`).join("");
}
function moverMotor(i, d) { const j = i + d; if (j < 0 || j >= PRF_MOT.length) return; guardarQ(); [PRF_MOT[i], PRF_MOT[j]] = [PRF_MOT[j], PRF_MOT[i]]; pintarMotores(); }
function guardarQ() { temp.calidad = temp.calidad || {}; MOTORES.forEach(m => { const e = document.getElementById("q_" + m); if (e) temp.calidad[m] = Number(e.value); }); }
async function guardarPerfil() {
  guardarQ();
  const codec = leer("codec");
  const d = {id: temp.id || undefined, nombre: leer("nombre") || "Perfil", codec, contenedor: leer("contenedor"), audio: leer("audio"), bits10: leer("bits10", "bool"),
    max_alto: leer("max_alto", "numero"), motores: PRF_MOT.filter(x => x.on).map(x => x.m), calidad: temp.calidad, vmaf: leer("vmaf", "bool"),
    vmaf_gpu: leer("vmaf_gpu", "numero"), vmaf_cpu: leer("vmaf_cpu", "numero"), vmaf_trozos: leer("vmaf_trozos", "numero"),
    max_ratio: leer("max_ratio", "numero") / 100, a_cpu_si_falla: leer("a_cpu_si_falla", "bool"), etiqueta: leer("etiqueta", "bool"),
    preset_cpu: Object.assign({}, temp.preset_cpu || {}, leer("preset_cpu") ? {[codec]: leer("preset_cpu")} : {})};
  if (!d.motores.length) return toast(t("prf.sin_motores"));
  await api("/api/perfiles", d); cerrar(); toast("💾 " + t("comun.guardado")); VISTAS.perfiles();
}
async function borrarPerfil(id) { if (!confirm(t("prf.borrar_seguro"))) return; await api(`/api/perfiles/${id}/borrar`, {}); VISTAS.perfiles(); }

/* ───────────── NODOS ───────────── */
VISTAS.nodos = async function () {
  const [ns, bibs] = await Promise.all([api("/api/nodos"), api("/api/bibliotecas")]);
  const caps = n => Object.entries(n.caps.codecs || {}).map(([c, ms]) => ms.length ? `<span class="chip">${c.toUpperCase()}: ${ms.join(", ")}</span>` : "").join("");
  $("#vista").innerHTML = `<div class="tarjetas">${ns.map(n => `<div class="tarjeta" data-nodo="${esc(n.id)}">
    <div class="cab-tarjeta"><b><span class="punto ${n.conectado ? "on" : ""}"></span> ${esc(n.nombre)}</b>
      ${n.estado === "pendiente" ? `<span class="chip aviso">${t("nodos.pendiente")}</span>` : n.estado === "rechazado" ? `<span class="chip mal">${t("nodos.rechazado")}</span>` : n.interno ? `<span class="chip ascua">${t("nodos.interno")}</span>` : `<span class="chip ok">${n.conectado ? t("nodos.conectado") : t("nodos.hace", {t: dur(n.hace)})}</span>`}</div>
    <div style="color:var(--suave);font-size:12.5px">${esc(n.ip || "")} · v${esc(n.version || "?")} · ${esc(n.caps.so || "")} · ${n.caps.cpus || "?"} CPU · ${(n.caps.gpus || []).map(esc).join(", ")}</div>
    <div class="caps">${caps(n)}${n.caps.vmaf ? `<span class="chip ok">VMAF</span>` : `<span class="chip mal">${t("nodos.sin_vmaf")}</span>`}</div>
    ${n.estado === "pendiente" ? `<div class="fila-btn"><button class="btn ascua" onclick="accionNodo('${n.id}','aceptar')">✔ ${t("nodos.aceptar")}</button><button class="btn peligro" onclick="accionNodo('${n.id}','rechazar')">✖ ${t("nodos.rechazar")}</button></div>` : `
    <div class="form" style="margin-top:10px">
      ${campo("texto", n.id + "_nombre", n.nombre, t("nodos.nombre"))}
      ${campo("numero", n.id + "_huecos_gpu", n.cfg.huecos_gpu, t("nodos.huecos_gpu"))}
      ${campo("numero", n.id + "_huecos_cpu", n.cfg.huecos_cpu, t("nodos.huecos_cpu"))}
      ${campo("texto", n.id + "_horario", n.cfg.horario, t("nodos.horario"), {ph: "01:00-08:00, 14:00-16:00", ayuda: t("nodos.horario_ayuda")})}
      <div class="campo ancho"><label>${t("nodos.motores")}</label><div class="caps">${MOTORES.map(m => `<label class="interruptor"><input type="checkbox" class="mot_${esc(n.id)}" value="${m}" ${!n.cfg.motores.length || n.cfg.motores.includes(m) ? "checked" : ""}> ${m}</label>`).join("")}</div></div>
      ${campo("texto", n.id + "_pausar_si", (n.cfg.pausar_si || []).join(", "), t("nodos.pausar_si"), {ph: "Wow.exe, eldenring.exe", ayuda: t("nodos.pausar_si_ayuda"), ancho: 1})}
      ${campo("area", n.id + "_rutas", (n.cfg.rutas || []).map(r => r.join(" => ")).join("\n"), t("nodos.rutas"), {ayuda: t("nodos.rutas_ayuda"), ancho: 1})}
      <div class="campo ancho"><label>${t("nodos.bibliotecas")}</label><div class="caps">${bibs.map(b => `<label class="interruptor"><input type="checkbox" class="bib_${esc(n.id)}" value="${b.id}" ${!n.cfg.bibliotecas.length || n.cfg.bibliotecas.includes(b.id) ? "checked" : ""}> ${esc(b.nombre)}</label>`).join("")}</div></div>
      ${campo("bool", n.id + "_ceder", n.cfg.ceder, t("nodos.ceder"), {ayuda: t("nodos.ceder_ayuda")})}
      ${campo("bool", n.id + "_prioridad_baja", n.cfg.prioridad_baja, t("nodos.prioridad_baja"))}
      ${campo("bool", n.id + "_salida_directa", n.cfg.salida_directa, t("nodos.salida_directa"), {ayuda: t("nodos.salida_directa_ayuda")})}
    </div>
    <div class="fila-btn"><button class="btn ascua" onclick="guardarNodo('${n.id}')">💾 ${t("comun.guardar")}</button>${n.interno ? "" : `<button class="btn peligro" onclick="accionNodo('${n.id}','borrar')">🗑️ ${t("nodos.olvidar")}</button>`}</div>`}
  </div>`).join("")}
  <div class="tarjeta"><h3>➕ ${t("nodos.anadir")}</h3><p style="color:var(--suave)">${t("nodos.anadir_texto")}</p>
    <b>Docker / Unraid</b><pre>docker run -d --name forjarr-node --network host --restart unless-stopped \\
  -e FORJARR_MODE=node -v /mnt/user:/mnt/user -v forjarr-node:/config \\
  --gpus all nemesbak/forjarr:latest</pre>
    <b>Windows</b><pre>${t("nodos.windows")}</pre></div></div>`;
};
async function accionNodo(id, a) { if (a === "borrar" && !confirm(t("nodos.olvidar_seguro"))) return; await api(`/api/nodos/${id}`, {accion: a}); VISTAS.nodos(); }
async function guardarNodo(id) {
  const g = k => leer(id + "_" + k);
  const cfg = {huecos_gpu: Number(g("huecos_gpu")), huecos_cpu: Number(g("huecos_cpu")), horario: g("horario"),
    motores: [...document.querySelectorAll(`.mot_${CSS.escape(id)}:checked`)].map(c => c.value),
    bibliotecas: [...document.querySelectorAll(`.bib_${CSS.escape(id)}:checked`)].map(c => Number(c.value)),
    pausar_si: g("pausar_si").split(",").map(s => s.trim()).filter(Boolean),
    rutas: g("rutas").split("\n").map(l => l.split("=>").map(s => s.trim())).filter(r => r.length === 2 && r[0]),
    ceder: leer(id + "_ceder", "bool"), prioridad_baja: leer(id + "_prioridad_baja", "bool"), salida_directa: leer(id + "_salida_directa", "bool")};
  if (cfg.motores.length === MOTORES.length) cfg.motores = [];
  if (cfg.bibliotecas.length === document.querySelectorAll(`.bib_${CSS.escape(id)}`).length) cfg.bibliotecas = [];
  await api(`/api/nodos/${id}`, {cfg, nombre: g("nombre")}); toast("💾 " + t("comun.guardado"));
}

/* ───────────── PLUGINS ───────────── */
VISTAS.plugins = async function () {
  PLUGINS = await api("/api/plugins");
  const grupos = ["filtro", "integracion", "aviso"];
  $("#vista").innerHTML = grupos.map(g => `<h3 style="margin:22px 0 10px">${t("plg.tipo_" + g)}</h3><p style="color:var(--suave);margin-top:-4px">${t("plg.tipo_" + g + "_ayuda")}</p>
    <div class="tarjetas">${PLUGINS.filter(p => p.tipo === g).map(p => `<div class="tarjeta">
      <div class="cab-tarjeta"><b>🧩 ${esc(tn(p.nombre))}</b><label class="interruptor"><input type="checkbox" id="f_${p.id}__on" ${p.activo ? "checked" : ""}> ${t("plg.activo")}</label></div>
      <p style="color:var(--suave);margin-top:0">${esc(tn(p.desc))}</p>
      ${p.tipo === "filtro" ? `<p class="ayuda" style="color:var(--tenue);font-size:12px">${t("plg.filtro_nota")}</p>` : ""}
      <div class="form">${(p.opciones || []).map(o => campo(o.tipo === "lista" ? "texto" : o.tipo, p.id + "__" + o.k, p.opts[o.k], tn(o.label), o.tipo === "seleccion" ? {valores: o.valores} : {})).join("")}</div>
      <div class="fila-btn"><button class="btn ascua" onclick="guardarPlugin('${p.id}')">💾 ${t("comun.guardar")}</button>${p.origen === "usuario" ? `<span class="chip">${t("plg.tuyo")}</span>` : ""}</div></div>`).join("")}</div>`).join("") +
    `<div class="tarjeta" style="margin-top:22px"><h3>🛠️ ${t("plg.crear")}</h3><p style="color:var(--suave)">${t("plg.crear_texto")}</p><pre>${esc(`PLUGIN = {
    "id": "mi_filtro", "tipo": "filtro",
    "nombre": {"es": "Mi filtro", "en": "My filter"},
    "desc": {"es": "Salta lo que dure menos de X minutos", "en": "Skip anything shorter than X minutes"},
    "opciones": [{"k": "min", "tipo": "numero", "def": 10, "label": {"es": "Minutos", "en": "Minutes"}}],
}

def filtro(ruta, info, opts):
    if info["dur"] < opts["min"] * 60:
        return "muy corto"`)}</pre></div>`;
};
async function guardarPlugin(id) {
  const p = PLUGINS.find(x => x.id === id);
  const opts = {};
  (p.opciones || []).forEach(o => { opts[o.k] = leer(id + "__" + o.k, o.tipo === "bool" ? "bool" : o.tipo === "numero" ? "numero" : "texto"); });
  await api(`/api/plugins/${id}`, {activo: document.getElementById(`f_${id}__on`).checked, opts}); toast("💾 " + t("comun.guardado"));
}

/* ───────────── AJUSTES ───────────── */
VISTAS.ajustes = async function () {
  const a = await api("/api/ajustes");
  $("#vista").innerHTML = `<div class="tarjeta"><div class="form">
    ${campo("texto", "nombre", a.nombre, t("aj.nombre"))}
    ${campo("seleccion", "idioma", a.idioma, t("aj.idioma"), {valores: [["es", "Español"], ["en", "English"]]})}
    ${campo("clave", "clave", a.clave, t("aj.clave"), {ayuda: t("aj.clave_ayuda")})}
    ${campo("seleccion", "orden", a.orden, t("aj.orden"), {valores: [["grande", t("aj.orden_grande")], ["pequeno", t("aj.orden_pequeno")], ["ruta", t("aj.orden_ruta")], ["antiguo", t("aj.orden_antiguo")]]})}
    ${campo("seleccion", "original", a.original, t("aj.original"), {valores: [["borrar", t("aj.original_borrar")], ["papelera", t("aj.original_papelera")]]})}
    ${campo("texto", "papelera", a.papelera, t("aj.papelera"), {ayuda: t("aj.papelera_ayuda")})}
    ${campo("numero", "max_intentos", a.max_intentos, t("aj.max_intentos"))}
    ${campo("numero", "resumen_hora", a.resumen_hora, t("aj.resumen_hora"))}
    ${campo("numero", "caduca_nodo", a.caduca_nodo, t("aj.caduca_nodo"))}
    ${campo("bool", "auto_aceptar", a.auto_aceptar, t("aj.auto_aceptar"), {ayuda: t("aj.auto_aceptar_ayuda")})}
    ${campo("bool", "nodo_interno", a.nodo_interno, t("aj.nodo_interno"), {ayuda: t("aj.nodo_interno_ayuda")})}
    <div class="campo ancho"><label>API key</label><code>${esc(a.api_key)}</code><div class="ayuda">${t("aj.api_ayuda")}</div></div>
  </div><div class="fila-btn"><button class="btn ascua" onclick="guardarAjustes()">💾 ${t("comun.guardar")}</button></div></div>`;
};
async function guardarAjustes() {
  const d = {};
  [["nombre"], ["idioma"], ["clave"], ["orden"], ["original"], ["papelera"], ["max_intentos", "numero"], ["resumen_hora", "numero"], ["caduca_nodo", "numero"],
    ["auto_aceptar", "bool"], ["nodo_interno", "bool"]].forEach(([k, tp]) => d[k] = leer(k, tp));
  await api("/api/ajustes", d); toast("💾 " + t("comun.guardado"));
  if (d.idioma !== LANG) cambiarIdioma(d.idioma);
}

arrancar();
