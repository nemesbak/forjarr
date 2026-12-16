/* Forjarr — interfaz web (sin dependencias) */
"use strict";
let IDIOMAS = [{codigo: "en", nombre: "English"}, {codigo: "es", nombre: "Español"}];
let I = {}, LANG = localStorage.forjarrLang || "es", EST = null, VISTA = "panel", temp = null;
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
function t(k, v) { let s = I[k] || k; for (const x in (v || {})) s = s.replaceAll("{" + x + "}", v[x]); return s; }
const tn = o => (o && typeof o === "object") ? (o[LANG] || o.es || o.en || "") : (o || "");
const num = n => (n || 0).toLocaleString(LANG);
const GB = b => (b || 0) >= 1e12 ? (b / 1e12).toLocaleString(LANG, {maximumFractionDigits: 2}) + " TB" : ((b || 0) / 1e9).toLocaleString(LANG, {maximumFractionDigits: 2}) + " GB";
const pct = (a, b) => b ? Math.round(a / b * 100) + " %" : "—";
const dur = s => { s = Math.round(s || 0); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60); return h ? `${h} h ${m} min` : m ? `${m} min` : `${s} s`; };

/* ───────────── iconos (trazos estilo Lucide) ───────────── */
const P = {
  tijera: '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4 8.12 15.88M14.47 14.48 20 20M8.12 8.12 12 12"/>',
  panel: '<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
  cola: '<path d="M8 6h13M8 12h13M8 18h13"/><path d="M3.5 6h.01M3.5 12h.01M3.5 18h.01"/>',
  bibliotecas: '<path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.7-.9l-.8-1.2A2 2 0 0 0 7.9 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2z"/>',
  perfiles: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
  servidor: '<circle cx="12" cy="5" r="2.5"/><circle cx="5" cy="19" r="2.5"/><circle cx="19" cy="19" r="2.5"/><path d="M12 7.5v4M12 11.5l-5.5 5.5M12 11.5l5.5 5.5"/>',
  candado: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
  mundo: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
  nodos: '<rect x="2" y="3" width="20" height="7" rx="2"/><rect x="2" y="14" width="20" height="7" rx="2"/><path d="M6 6.5h.01M6 17.5h.01"/>',
  plugins: '<path d="M14 4a2 2 0 1 0-4 0v2H6a2 2 0 0 0-2 2v3h2a2 2 0 1 1 0 4H4v3a2 2 0 0 0 2 2h3v-2a2 2 0 1 1 4 0v2h3a2 2 0 0 0 2-2v-4h2a2 2 0 1 0 0-4h-2V8a2 2 0 0 0-2-2h-2z"/>',
  ajustes: '<path d="M12.2 2h-.4a2 2 0 0 0-2 2v.2a2 2 0 0 1-1 1.7l-.4.3a2 2 0 0 1-2 0l-.2-.1a2 2 0 0 0-2.7.7l-.2.4a2 2 0 0 0 .7 2.7l.2.1a2 2 0 0 1 1 1.7v.5a2 2 0 0 1-1 1.8l-.2.1a2 2 0 0 0-.7 2.7l.2.4a2 2 0 0 0 2.7.7l.2-.1a2 2 0 0 1 2 0l.4.3a2 2 0 0 1 1 1.7v.2a2 2 0 0 0 2 2h.4a2 2 0 0 0 2-2v-.2a2 2 0 0 1 1-1.7l.4-.3a2 2 0 0 1 2 0l.2.1a2 2 0 0 0 2.7-.7l.2-.4a2 2 0 0 0-.7-2.7l-.2-.1a2 2 0 0 1-1-1.8v-.5a2 2 0 0 1 1-1.7l.2-.1a2 2 0 0 0 .7-2.7l-.2-.4a2 2 0 0 0-2.7-.7l-.2.1a2 2 0 0 1-2 0l-.4-.3a2 2 0 0 1-1-1.7V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/>',
  pausa: '<rect x="6" y="4" width="4" height="16" rx="1"/><rect x="14" y="4" width="4" height="16" rx="1"/>',
  play: '<path d="M7 4.5v15l12-7.5z"/>',
  sol: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M6.3 17.7l-1.4 1.4M19.1 4.9l-1.4 1.4"/>',
  luna: '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9z"/>',
  mas: '<path d="M12 5v14M5 12h14"/>',
  editar: '<path d="M17 3a2.8 2.8 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5z"/>',
  borrar: '<path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
  copiar: '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
  refrescar: '<path d="M21 12a9 9 0 1 1-2.6-6.4L21 8"/><path d="M21 3v5h-5"/>',
  ok: '<path d="M20 6 9 17l-5-5"/>', x: '<path d="M18 6 6 18M6 6l12 12"/>',
  estrella: '<path d="m12 2 3.1 6.3 6.9 1-5 4.9 1.2 6.8-6.2-3.2L5.8 21 7 14.2 2 9.3l6.9-1z"/>',
  cpu: '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6" rx="1"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/>',
  prohibido: '<circle cx="12" cy="12" r="10"/><path d="m4.9 4.9 14.2 14.2"/>',
  disco: '<path d="M22 12H2M5.5 5.1 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.5-6.9A2 2 0 0 0 16.8 4H7.2a2 2 0 0 0-1.7 1.1z"/><path d="M6 16h.01M10 16h.01"/>',
  hecho: '<circle cx="12" cy="12" r="10"/><path d="m8 12 3 3 5-6"/>',
  reloj: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
  llama: '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.4-.5-2-1-3-1.1-2.1-.2-4 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.2.4-2.3 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
  grafico: '<path d="M3 3v18h18"/><path d="M7 16v-5M12 16V7M17 16v-8"/>',
  actividad: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
  carpeta: '<path d="M6 14l1.5-2.9A2 2 0 0 1 9.2 10H20a2 2 0 0 1 1.9 2.5l-1.5 6a2 2 0 0 1-1.9 1.5H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.7.9l.8 1.2a2 2 0 0 0 1.7.9H18a2 2 0 0 1 2 2v2"/>',
  arriba: '<path d="m18 15-6-6-6 6"/>', abajo: '<path d="m6 9 6 6 6-6"/>', izq: '<path d="m15 18-6-6 6-6"/>', der: '<path d="m9 18 6-6-6-6"/>',
  campana: '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
  campana_off: '<path d="M8.7 3A6 6 0 0 1 18 8a21.3 21.3 0 0 0 .6 5"/><path d="M17 17H3s3-2 3-9a4.67 4.67 0 0 1 .3-1.7"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/><path d="m2 2 20 20"/>',
  buscar: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
  terminal: '<path d="m4 17 6-6-6-6M12 19h8"/>',
  sueltos: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m17 8-5-5-5 5M12 3v12"/>',
  subir: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m17 8-5-5-5 5M12 3v12"/>',
  bajar: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5M12 15V3"/>',
  salud: '<path d="M19 14c1.5-1.5 3-3.2 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.8 0-3 .5-4.5 2-1.5-1.5-2.7-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4 3 5.5l7 7z"/><path d="M3.2 12h4.3l1.5-3 3 6 1.5-3h7.3"/>',
  aviso: '<path d="m21.7 18-8-14a2 2 0 0 0-3.4 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.7-3z"/><path d="M12 9v4M12 17h.01"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
  chevron: '<path d="m6 9 6 6 6-6"/>',
  check: '<path d="M20 6 9 17l-5-5"/>',
};
const ico = (n, cls = "") => `<svg class="ico ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[n] || ""}</svg>`;

async function api(ruta, datos) {
  const op = datos === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(datos)};
  const r = await fetch(ruta, op);
  if (r.status === 401) { mostrarLogin(); throw new Error("login"); }
  const j = await r.json();
  if (j && j.error) { toast(j.error, "mal"); throw new Error(j.error); }
  return j;
}
// Avisos: tarjetas apiladas abajo a la derecha, con icono, cierre y barra de tiempo (se paran al pasar el ratón)
function toast(m, tipo = "ok", ms) {
  ms = ms || (tipo === "mal" ? 6000 : 3500);
  const d = document.createElement("div"); d.className = "aviso-t " + tipo; d.setAttribute("role", tipo === "mal" ? "alert" : "status");
  d.innerHTML = `<span class="t-ico">${ico(tipo === "mal" ? "aviso" : tipo === "info" ? "info" : "ok")}</span><span class="t-txt">${esc(m)}</span>
    <button class="t-x" aria-label="${esc(t("comun.cerrar"))}">${ico("x")}</button><i class="t-barra" style="animation-duration:${ms}ms"></i>`;
  const fuera = () => { if (d.dataset.fuera) return; d.dataset.fuera = 1; d.classList.add("sale"); setTimeout(() => d.remove(), 220); };
  d.querySelector(".t-x").onclick = fuera;
  d.querySelector(".t-barra").addEventListener("animationend", fuera);
  $("#toast").appendChild(d);
  while ($("#toast").children.length > 4) $("#toast").firstElementChild.remove();
}
// Diálogos propios en vez de confirm()/alert() del navegador. Devuelve una promesa: true = aceptar.
function dialogo(texto, o = {}) {
  return new Promise(res => {
    const capa = document.createElement("div"); capa.className = "dialogo-capa";
    capa.innerHTML = `<div class="dialogo" role="alertdialog" aria-modal="true"><div class="d-ico ${o.peligro ? "mal" : ""}">${ico(o.peligro ? "aviso" : "info")}</div>
      <div class="d-txt">${o.titulo ? `<b>${esc(o.titulo)}</b>` : ""}<p>${esc(texto)}</p></div>
      <div class="d-pie">${o.solo_ok ? "" : `<button class="btn" data-r="0">${esc(o.no || t("comun.cancelar"))}</button>`}
      <button class="btn ${o.peligro ? "peligro-lleno" : "ascua"}" data-r="1">${esc(o.si || (o.solo_ok ? t("comun.aceptar") : o.peligro ? t("comun.borrar") : t("comun.aceptar")))}</button></div></div>`;
    const fin = r => { document.removeEventListener("keydown", tecla, true); capa.classList.add("sale"); setTimeout(() => capa.remove(), 160); res(r); };
    const tecla = e => { if (e.key === "Escape") { e.stopPropagation(); fin(false); } };
    capa.addEventListener("mousedown", e => { if (e.target === capa) fin(false); });
    capa.querySelectorAll("[data-r]").forEach(b => b.onclick = () => fin(b.dataset.r === "1"));
    document.addEventListener("keydown", tecla, true);
    document.body.appendChild(capa);
    capa.querySelector(o.peligro ? "[data-r='0']" : "[data-r='1']")?.focus();
  });
}
// equipos que se enseñan en el panel: solo los que están trabajando para el servidor ahora mismo
function activos(conPendientes) { return (EST?.nodos || []).filter(n => n.conectado && (n.estado === "aceptado" || (conPendientes && n.estado === "pendiente"))); }
async function cargarIdioma(l) { LANG = l; localStorage.forjarrLang = l; I = await (await fetch(`/i18n/${l}.json`)).json(); document.documentElement.lang = l;
  document.querySelectorAll("[data-t]").forEach(e => e.textContent = t(e.dataset.t));
  document.querySelectorAll("[data-ph]").forEach(e => e.placeholder = t(e.dataset.ph)); }
async function cambiarIdioma(l) { await cargarIdioma(l); api("/api/ajustes", {idioma: l}).catch(() => {}); pintarMenu(); ir(VISTA, true); }

const MENU = ["panel", "cola", "sueltos", "bibliotecas", "perfiles", "nodos", "plugins", "ajustes"];
function pintarMenu() {
  const pend = EST ? EST.nodos.filter(n => n.estado === "pendiente").length : 0;
  $("#menu").innerHTML = MENU.map(k => `<a href="#${k}" class="${VISTA === k ? "activo" : ""}" title="${esc(t("menu." + k))}">${ico(k)}<span class="txt">${t("menu." + k)}</span>${k === "nodos" && pend ? `<span class="n">${pend}</span>` : ""}</a>`).join("");
}
function ir(v, forzar) { v = v || "panel"; if (!Object.hasOwn(VISTAS, v)) v = "panel"; if (VISTA === v && !forzar && $("#vista").dataset.v === v) return;
  VISTA = v; $("#vista").dataset.v = v; $("#titulo").textContent = t("menu." + v); $("#subtitulo").textContent = t("sub." + v);
  pintarMenu();
  // Se pinta la pantalla nueva (puede tardar: pide datos) y solo entonces aparece con un fundido corto. Antes se usaba
  // View Transitions, que congelaba la imagen mientras llegaban los datos y luego todo saltaba de golpe.
  Promise.resolve(VISTAS[v]()).finally(() => {
    if (VISTA !== v) return;                     // ya se ha ido a otra
    window.scrollTo(0, 0);
    if (!forzar && !matchMedia("(prefers-reduced-motion: reduce)").matches)
      $("#vista").animate([{opacity: 0, transform: "translateY(6px)"}, {opacity: 1, transform: "none"}], {duration: 220, easing: "cubic-bezier(.2,.8,.2,1)"});
  }); }
window.addEventListener("hashchange", () => {
  // «Atrás» del navegador o un enlace con la ventana abierta: se cierra, si no se queda flotando sobre otra sección
  if (!$("#modal").classList.contains("oculto")) $("#ed-v") ? cerrarEditor() : cerrar();
  ir(location.hash.slice(1));
});

function mostrarLogin() { $("#app").classList.add("oculto"); $("#login").classList.remove("oculto"); }
async function entrar(e) { e.preventDefault();
  const r = await fetch("/api/login", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({clave: $("#clave").value})});
  if (r.ok) { $("#login").classList.add("oculto"); arrancar(); } else $("#login-error").textContent = t("login.mal"); return false; }

function tema(x) { x = x || (document.documentElement.dataset.tema === "claro" ? "oscuro" : "claro"); localStorage.forjarrTema = x;
  document.documentElement.dataset.tema = x; const b = $("#btn-tema"); if (b) { b.innerHTML = ico(x === "claro" ? "luna" : "sol"); b.title = t(x === "claro" ? "cab.oscuro" : "cab.claro"); } }
tema(localStorage.forjarrTema || (matchMedia("(prefers-color-scheme: light)").matches ? "claro" : "oscuro"));

async function arrancar() {
  const s = await (await fetch("/api/sesion")).json();
  IDIOMAS = await (await fetch("/i18n/index.json")).json().catch(() => IDIOMAS);
  $("#idioma").innerHTML = IDIOMAS.map(x => `<option value="${x.codigo}">${x.codigo.toUpperCase()}</option>`).join("");
  // sin idioma elegido todavía: el del navegador si lo tenemos, si no inglés
  const nav = (navigator.languages || [navigator.language || ""]).map(x => x.slice(0, 2).toLowerCase()).find(x => IDIOMAS.some(i => i.codigo === x));
  await cargarIdioma(localStorage.forjarrLang || s.idioma || nav || "en");
  $("#idioma").value = LANG; tema(document.documentElement.dataset.tema);
  if (!s.ok) return mostrarLogin();
  $("#app").classList.remove("oculto");
  $("#version").textContent = "v" + s.version;
  await refrescar();
  ir(location.hash.slice(1) || "panel", true);
  enDirecto();
}
// en directo: el servidor manda el estado al cambiar (SSE); si se corta, se pregunta cada 3 s hasta reconectar
function enDirecto() {
  let reserva = setInterval(refrescar, 3000);
  if (!window.EventSource) return;
  const es = new EventSource("/api/vivo");
  es.onopen = () => { clearInterval(reserva); reserva = null; };
  es.onmessage = e => { try { aplicarEstado(JSON.parse(e.data)); } catch (x) {} };
  es.onerror = () => { if (!reserva) reserva = setInterval(refrescar, 3000); };
}
async function refrescar() {
  try { aplicarEstado(await api("/api/estado")); } catch (e) {}
}
// avisos del navegador: terminado algo grande (≥ 10 GB), un error o un equipo que se desconecta
const AV = {visto: null};
function avisosOn() { return localStorage.getItem("fj_avisos") === "1" && window.Notification && Notification.permission === "granted"; }
async function alternarAvisos() {
  if (avisosOn()) { localStorage.setItem("fj_avisos", "0"); toast(t("av.off")); return pintarCampana(); }
  if (!isSecureContext) return toast(t("av.https"), "mal");
  if (!window.Notification) return toast(t("av.no_soporta"), "mal");
  const p = await Notification.requestPermission();
  if (p !== "granted") return toast(t("av.denegado"), "mal");
  localStorage.setItem("fj_avisos", "1"); toast(t("av.on")); pintarCampana();
}
function pintarCampana() {
  const b = $("#btn-avisos"); if (!b) return;
  b.innerHTML = ico(avisosOn() ? "campana" : "campana_off"); b.title = t(avisosOn() ? "av.titulo_on" : "av.titulo_off");
  b.classList.toggle("ascua-t", avisosOn());
}
function revisarAvisos(evs) {
  const ids = (evs || []).map(e => e.id);
  if (AV.visto === null) { AV.visto = Math.max(0, ...ids); return; }
  const nuevos = (evs || []).filter(e => e.id > AV.visto).reverse();
  AV.visto = Math.max(AV.visto, ...ids);
  if (!avisosOn()) return;
  const conecta = new RegExp("^" + t("ev.conectado", {nombre: "\u0000"}).replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace("\u0000", ".*") + "$");
  for (const e of nuevos) {
    let ok = e.tipo === "error" || (e.tipo === "nodo" && !conecta.test(e.texto.split("\n")[0]));
    if (e.tipo === "hecho") { const m = e.texto.match(/([\d.,]+)\s*(GB|TB)/); ok = m && parseFloat(m[1].replace(",", ".")) * (m[2] === "TB" ? 1000 : 1) >= 10; }
    if (!ok) continue;
    const o = {body: e.texto.slice(0, 220), icon: "logo.png", tag: "fj-" + e.id};
    const titulo = e.tipo === "hecho" ? t("av.hecho") : e.tipo === "error" ? t("av.error") : t("av.nodo");
    const directo = () => { try { new Notification(titulo, o); } catch (x) {} };
    if (navigator.serviceWorker) navigator.serviceWorker.getRegistration().then(r => r ? r.showNotification(titulo, o) : directo()).catch(directo);
    else directo();
  }
}
function aplicarEstado(d) {
  EST = d;
  revisarAvisos(d.eventos);
  const b = $("#btn-pausa");
  b.innerHTML = ico(EST.pausa ? "play" : "pausa") + `<span>${t(EST.pausa ? "cab.reanudar" : "cab.pausar")}</span>`;
  b.className = "btn" + (EST.pausa ? " ascua" : "");
  const f = $("#freno"); f.classList.toggle("oculto", !EST.freno); f.innerHTML = ico("pausa") + esc(EST.freno || "");
  pintarMenu();
  pintarCampana();
  avisarSueltos();
  if (VISTA === "panel") VISTAS.panel();
  if (VISTA === "sueltos") refrescarSueltos();
  const fs = JSON.stringify([EST.salud || {}, Object.keys(EST.escaneando || {})]);   // también al empezar/acabar un escaneo
  if (VISTA === "bibliotecas" && fs !== window._firmaSalud && $("#modal").classList.contains("oculto")) VISTAS.bibliotecas();
  window._firmaSalud = fs;
  const firma = EST.nodos.map(n => n.id + n.estado + n.conectado).join();
  if (VISTA === "nodos" && firma !== window._firmaNodos && $("#modal").classList.contains("oculto")) VISTAS.nodos();
  window._firmaNodos = firma;
}
async function pausar() { await api("/api/pausa", {pausa: !EST.pausa}); refrescar(); }
function modal(html) { $("#modal .modal-caja").classList.remove("ancha"); $("#modal-cuerpo").innerHTML = html; $("#modal").classList.remove("oculto"); document.body.style.overflow = "hidden"; }
function cerrar() { $("#modal").classList.add("oculto"); document.body.style.overflow = ""; }
$("#modal")?.addEventListener("mousedown", e => { if (e.target.id === "modal") cerrar(); });
document.addEventListener("keydown", e => { if (e.key === "Escape") cerrar(); });
const cabModal = (titulo, sub) => `<div class="modal-cab"><div><h3>${esc(titulo)}</h3>${sub ? `<p>${esc(sub)}</p>` : ""}</div><button class="btn btn-icono plano" onclick="cerrar()" title="${t("comun.cerrar")}">${ico("x")}</button></div>`;
const pieModal = accion => `<div class="modal-pie"><button class="btn plano" onclick="cerrar()">${t("comun.cancelar")}</button><button class="btn ascua" onclick="${accion}">${ico("ok")}<span>${t("comun.guardar")}</span></button></div>`;
const seccion = (titulo, cuerpo, sub = "") => `<div class="seccion"><div class="seccion-t">${esc(titulo)}${sub ? `<small>${esc(sub)}</small>` : ""}</div><div class="form">${cuerpo}</div></div>`;

/* ───────────── campos de formulario ───────────── */
function campo(tipo, k, v, label, extra = {}) {
  const id = "f_" + k, ay = extra.ayuda ? `<div class="ayuda">${esc(extra.ayuda)}</div>` : "";
  const fila = (ctl, cls = "") => `<div class="campo fila ${cls}"><div class="fila-t"><label for="${id}">${esc(label)}</label>${ay}</div><div class="fila-c">${ctl}</div></div>`;
  if (tipo === "bool") return fila(`<input type="checkbox" class="sw" id="${id}" ${v ? "checked" : ""}>`, "fila-sw");
  let inp;
  if (tipo === "seleccion") inp = `<select id="${id}">${extra.valores.map(([a, b]) => `<option value="${esc(a)}" ${String(a) === String(v) ? "selected" : ""}>${esc(b)}</option>`).join("")}</select>`;
  else if (tipo === "area") inp = `<textarea id="${id}" ${extra.ph ? `placeholder="${esc(extra.ph)}"` : ""}>${esc(v)}</textarea>`;
  else inp = `<input id="${id}" type="${tipo === "numero" ? "number" : tipo === "clave" ? "password" : "text"}" value="${esc(v)}" ${extra.step ? `step="${extra.step}"` : ""} ${extra.ph ? `placeholder="${esc(extra.ph)}"` : ""} autocomplete="off">`;
  return fila(inp, tipo === "area" ? "fila-larga" : "");
}
function leer(k, tipo) { const e = document.getElementById("f_" + k); if (!e) return undefined;
  if (tipo === "bool") return e.checked; if (tipo === "numero") return e.value === "" ? 0 : Number(e.value); return e.value; }
/* copiar también por http (navigator.clipboard solo existe en https) */
function copiar(id) {
  const e = document.getElementById(id);
  if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(e.value);
  else { e.select(); document.execCommand("copy"); e.setSelectionRange(0, 0); }
  toast(t("comun.copiado"));
}
const vacio = (icono, titulo, texto, boton = "") => `<div class="vacio">${ico(icono, "grande")}<b>${esc(titulo)}</b>${texto ? `<span>${esc(texto)}</span>` : ""}${boton}</div>`;

/* ───────────── PANEL ───────────── */
const VISTAS = {};
// Aspecto de cada apartado del panel (por navegador). Más apartados: añadir clave aquí y su selector en Ajustes.
const ESTILO = Object.assign({equipos: "c", act: "a"}, (() => { try { return JSON.parse(localStorage.forjarrEstilos || "{}"); } catch (e) { return {}; } })());
function cambiarEstilo(k, v) { if (v) ESTILO[k] = v; try { localStorage.forjarrEstilos = JSON.stringify(ESTILO); } catch (e) {} }
// «2026-12-03 10:20:11» → «hoy 10:20» / «03/12 10:20»
function fechaCorta(f) { if (!f) return "—"; const d = f.slice(0, 10), h = f.slice(11, 16), hoy = new Date();
  const iso = `${hoy.getFullYear()}-${String(hoy.getMonth() + 1).padStart(2, "0")}-${String(hoy.getDate()).padStart(2, "0")}`;
  return d === iso ? `${t("comun.hoy")} ${h}` : `${d.slice(8, 10)}/${d.slice(5, 7)}${d.slice(0, 4) !== iso.slice(0, 4) ? "/" + d.slice(2, 4) : ""} ${h}`; }
const MOT = {nvenc: "NVIDIA", amf: "AMD", qsv: "Intel", vaapi: "VAAPI", cpu: "CPU"};
// «Serie (2021) - S01E02 - Título [WEBDL-1080p][x264].mkv» → «Serie (2021) · S01E02 · Título»
const nombreLimpio = f => String(f || "").replace(/\.[a-z0-9]{2,4}$/i, "").replace(/\s*\[[^\]]*\]/g, "").replace(/-[A-Za-z0-9]+$/, "").replace(/\s+-\s+/g, " · ").replace(/[\s·-]+$/, "").trim();
function evento(e) { const m = /^(.*?): ([\d.]+) GB → ([\d.]+) GB \((\d+)%\)(?: · VMAF ([\d.]+))?(?: · (\w+))?(?: · (.+))?/.exec(e.texto.split("\n")[0]);
  return m ? {n: nombreLimpio(m[1]), a: +m[2], d: +m[3], p: +m[4], v: m[5], m: m[6], dur: m[7]} : null; }
function huecosNodo(n) { const mis = EST.trabajos.filter(x => x.nodo === n.id), g = mis.filter(x => x.motor !== "cpu"), c = mis.filter(x => x.motor === "cpu"), cf = n.cfg || {};
  return {g: [...Array(Math.max(cf.huecos_gpu || 0, g.length))].map((_, i) => g[i]), c: [...Array(Math.max(cf.huecos_cpu || 0, c.length))].map((_, i) => c[i])}; }
const hwNodo = n => (n.caps.gpus || []).filter(g => !g.startsWith("VAAPI"))[0] || "CPU";
const barritas = (p, n = 32) => `<div class="barritas">${[...Array(n)].map((_, i) => `<i class="${i < p / 100 * n ? "on" : ""}" style="height:${34 + (i * 37) % 66}%"></i>`).join("")}</div>`;
// un trozo de un archivo repartido en equipo: título limpio + «trozo 12/15»
const nomTrabajo = x => x.trozo ? `${esc(nombreLimpio(x.fichero.split(" · ")[0]))} <span class="chip trozo">${t("panel.trozo", {k: x.trozo[0], n: x.trozo[1]})}</span>` : esc(nombreLimpio(x.fichero));
function bloquesPanel(st) {
  const T = EST.trabajos, nada = vacio("llama", EST.pausa ? t("panel.en_pausa") : t("panel.nada"), EST.pausa ? t("panel.en_pausa_txt") : t("panel.nada_txt"));
  const meta = x => `${esc(x.nombre_nodo || x.nodo)} · ${MOT[x.motor] || esc(x.motor)}${x.fps ? ` · ${Math.round(x.fps)} fps` : ` · ${esc(t("fase." + (x.fase || "convirtiendo")))}`}`;
  const evs = EST.eventos.map(e => ({e, x: e.tipo === "hecho" ? evento(e) : null}));
  const maxA = Math.max(1, ...evs.map(v => v.x ? v.x.a : 0));
  const linea = e => { const [l0, ...mas] = e.texto.replace(/<\/?b>/g, "").split("\n");
    return `<div class="ev"><span class="punto ${TIPO_EV[e.tipo] || "neutro"}"></span><span class="ev-txt">${esc(l0)}${e.tipo === "nodo" && mas.length ? `<small class="ev-lista">${mas.slice(0, 6).map(x => esc(nombreLimpio(x))).join("<br>")}</small>` : ""}</span><time>${esc(e.fecha.slice(11, 16))}</time></div>`; };
  const pausa = x => x.pausado ? `<span class="chip aviso">${esc(x.pausado)}</span>` : "";
  if (st === "a") return {
    curso: T.length ? T.map(x => `<div class="a-job"><div class="lista-txt"><b title="${esc(x.fichero)}">${nomTrabajo(x)}</b><small>${meta(x)} · ${dur(x.seg)} ${pausa(x)}</small></div><span class="pct">${Math.round(x.pct || 0)}%</span>${barritas(x.pct || 0)}</div>`).join("") : nada,
    nodos: activos().map(n => { const h = huecosNodo(n);
      return `<div class="a-nodo"><span class="punto ${n.conectado ? "on" : ""}"></span><div class="lista-txt"><b>${esc(n.nombre)}</b><small>${esc(hwNodo(n))}</small></div><div class="a-huecos">${h.g.map(x => `<span><i style="height:${x ? x.pct : 0}%"></i></span>`).join("")}${h.c.map(x => `<span class="cpu"><i style="height:${x ? x.pct : 0}%"></i></span>`).join("")}</div></div>`; }).join(""),
    act: evs.map(({e, x}) => x ? `<div class="a-ev"><time>${esc(e.fecha.slice(11, 16))}</time><div class="lista-txt"><b title="${esc(x.n)}">${esc(x.n)}</b><small>${x.a.toFixed(2)} → ${x.d.toFixed(2)} GB${x.v ? " · VMAF " + esc(x.v) : ""}${x.dur ? " · " + esc(x.dur) : ""}</small></div><span class="a-chips">${x.m ? `<span class="chip">${MOT[x.m] || esc(x.m)}</span>` : ""}<span class="chip ok">−${100 - x.p}%</span></span><div class="a-peso" style="width:${x.a / maxA * 100}%"><i style="width:${x.p}%"></i></div></div>` : linea(e)).join("") || `<p class="tenue">—</p>`};
  if (st === "b") return {
    curso: T.length ? `<div class="b-fichas">${T.map(x => `<div class="b-ficha"><div class="b-anillo ${x.motor === "cpu" ? "cpu" : ""}" style="--p:${(x.pct || 0) * 3.6}deg"><b>${Math.round(x.pct || 0)}%</b></div><div class="lista-txt"><b title="${esc(x.fichero)}">${nomTrabajo(x)}</b><small>${meta(x)}</small><small>${dur(x.seg)} ${pausa(x)}</small></div></div>`).join("")}</div>` : nada,
    nodos: activos().map(n => { const h = huecosNodo(n), tot = h.g.length + h.c.length, oc = [...h.g, ...h.c].filter(Boolean).length;
      return `<div class="b-rack"><div class="lista-txt"><b><span class="punto ${n.conectado ? "on" : ""}"></span> ${esc(n.nombre)}</b><small>${esc(hwNodo(n))} · ${oc}/${tot}</small></div><div class="b-carga">${[...Array(10)].map((_, i) => `<i class="${tot && i < Math.round(oc / tot * 10) ? "on" : ""}"></i>`).join("")}</div></div>`; }).join(""),
    act: `<div class="scroll"><table><thead><tr><th>${t("col.hora")}</th><th>${t("col.archivo")}</th><th class="num">${t("col.ahorro")}</th><th class="num">VMAF</th><th>${t("col.motor")}</th></tr></thead><tbody>${evs.filter(v => v.x).map(({e, x}) => `<tr><td class="num tenue">${esc(e.fecha.slice(11, 16))}</td><td><span class="b-nom">${esc(x.n)}</span></td><td class="num">${x.a.toFixed(2)} → ${x.d.toFixed(2)} GB <small class="ok-t">−${100 - x.p}%</small></td><td class="num">${esc(x.v || "—")}</td><td><span class="chip">${MOT[x.m] || esc(x.m || "")}</span></td></tr>`).join("")}</tbody></table></div>`};
  const pista = (x, cpu) => `<div class="c-job ${cpu ? "cpu" : ""}" style="--p:${x.pct || 0}%"><span class="c-tipo">${cpu ? "CPU" : "GPU"}</span><span class="c-nom" title="${esc(x.fichero)}">${nomTrabajo(x)}</span>${pausa(x)}<span class="tenue num">${x.fps ? Math.round(x.fps) + " fps" : esc(t("fase." + (x.fase || "convirtiendo")))}</span>${x.pct > 2 && x.seg ? `<span class="tenue num c-eta">~${durCorta(Math.round(x.seg * (100 - x.pct) / x.pct))}</span>` : ""}<b class="num">${Math.round(x.pct || 0)}%</b></div>`;
  return {
    // un bloque por equipo: cabecera de una línea (nombre, hardware, huecos como puntitos) y debajo solo lo que convierte
    carriles: activos(true).map(n => { const h = huecosNodo(n), gl = h.g.filter(x => !x).length, cl = h.c.filter(x => !x).length;
      const ocupado = [...h.g.filter(Boolean).map(x => pista(x, false)), ...h.c.filter(Boolean).map(x => pista(x, true))].join("");
      const libres = [gl ? gl + " GPU" : "", cl ? cl + " CPU" : ""].filter(Boolean).join(" · ");
      const estado = n.estado === "pendiente" ? t("nodos.pendiente") : !h.g.length && !h.c.length ? t("panel.sin_huecos") : ocupado ? "" : t("panel.esperando", {libres});
      const grupo = (et, arr, cpu, hay) => !hay ? "" : !arr.length ? `<span class="c-mot off" title="${esc(t("panel.mot_off", {m: et}))}"><em>${et}</em>${ico("x")}</span>`
        : `<span class="c-mot ${cpu ? "cpu" : ""}" title="${esc(t("panel.mot_uso", {m: et, o: arr.filter(Boolean).length, t: arr.length}))}"><em>${et}</em>${arr.map(x => `<i class="${x ? "on" : ""}"></i>`).join("")}</span>`;
      const pips = grupo("GPU", h.g, false, hwNodo(n) !== "CPU" || h.g.length) + grupo("CPU", h.c, true, true);
      return `<div class="c-carril ${ocupado ? "" : "quieto"}"><div class="c-quien"><span class="punto on"></span><b>${esc(n.nombre)}</b><small>${esc(hwNodo(n))}</small>${ocupado ? `<span class="c-fps num">${Math.round([...h.g, ...h.c].reduce((a, x) => a + (x?.fps || 0), 0))} fps</span>` : ""}${estado ? `<span class="c-libres">${esc(estado)}</span>` : ""}<span class="c-pips" title="${esc(libres ? t("panel.libres", {libres}) : "")}">${pips}</span></div>${ocupado}</div>`; }).join("") || nada,
    act: (evs.some(v => !v.x) ? `<div class="eventos c-otros">${evs.filter(v => !v.x).slice(0, 8).map(v => linea(v.e)).join("")}</div>` : "") + `<div class="c-feed">${evs.filter(v => v.x).map(({e, x}) => x ? `<div class="c-ev"><div class="c-top"><span class="c-ini" style="--h:${[...x.n].reduce((h, c) => h * 31 + c.charCodeAt(0) & 1023, 7) % 360}">${esc(x.n[0] || "?")}</span><div class="lista-txt"><b title="${esc(x.n)}">${esc(x.n)}</b><small>${esc(e.fecha.slice(11, 16))}${x.m ? " · " + (MOT[x.m] || esc(x.m)) : ""}${x.dur ? " · " + esc(x.dur) : ""}</small></div><span class="chip ok">−${100 - x.p}%</span></div><div class="c-pesos"><span>${t("panel.antes")}</span><i></i><span>${t("panel.ahora")}</span><i class="v" style="width:${x.p}%"></i></div><small class="tenue num">${x.a.toFixed(2)} → ${x.d.toFixed(2)} GB${x.v ? " · VMAF " + esc(x.v) : ""}</small></div>` : `<div class="c-ev otro">${linea(e)}</div>`).join("")}</div>`};
}
const TIPO_EV = {hecho: "ok", saltado: "neutro", error: "mal", nodo: "info", escaneo: "info", info: "neutro", resumen: "neutro"};
// «Ahorro por día»: barras con la cifra encima y la fecha debajo
function graficoDias(dias) {
  if (!dias.length) return `<p class="tenue">${t("panel.sin_datos")}</p>`;
  const v = dias.map(d => (d.antes || 0) - (d.despues || 0)), max = Math.max(1, ...v);
  return `<div class="dias">${dias.map((d, i) => `<div class="dia clicable" onclick="abrirUltimas({dia:'${d.dia}'})" title="${esc(t("panel.ver_dia", {n: num(d.n), a: GB(v[i])}))}"><b>${(v[i] / 1e9).toLocaleString(LANG, {maximumFractionDigits: v[i] >= 1e10 ? 0 : v[i] >= 1e9 ? 1 : 2})}</b><i style="height:${Math.max(2, v[i] / max * 100)}%"></i><small>${d.dia.slice(8, 10)}/${d.dia.slice(5, 7)}</small></div>`).join("")}</div>`;
}
// «Últimas conversiones»: tabla como la del conversor, con filtro
const ULT = {f: "terminados", clave: "", html: ""};
const tituloDe = r => { const p = r.split(/[\\/]/), f = p.pop(), c = p.pop() || "";
  return (/^(season|temporada|specials)/i.test(c) ? p.pop() : c).replace(/\s*\[[^\]]*\]/g, "").replace(/\s*\(\d{4}\)\s*$/, m => /^(season|temporada)/i.test(c) ? "" : m).trim() || f; };
const durCorta = s => !s ? "—" : s < 60 ? s + " s" : s < 3600 ? Math.round(s / 60) + " min" : Math.floor(s / 3600) + " h " + Math.round(s % 3600 / 60) + " min";
function tablaUltimas(filas) {
  const nombre = id => (EST.nodos.find(n => n.id === id) || {}).nombre || id || "—";
  return filas.length ? `<div class="scroll"><table class="ultimas"><thead><tr><th>${t("ult.titulo")}</th><th>${t("ult.equipo")}</th><th class="num">${t("panel.antes")}</th><th class="num">${t("ult.despues")}</th><th class="num">${t("col.ahorro")}</th><th class="num">${t("ult.calidad")}</th><th class="num">${t("ult.tiempo")}</th><th class="num">${t("ult.cuando")}</th></tr></thead><tbody>${filas.map(r => {
    const ok = r.estado === "hecho" && r.nuevo, fich = (r.original || r.ruta).split(/[\\/]/).pop();
    return `<tr class="clicable" onclick="ficha(${r.id})"><td><b>${esc(tituloDe(r.original || r.ruta))}</b><small class="ult-f" title="${esc(fich)}">${esc(r.estado === "hecho" ? fich : (r.motivo || fich))}</small></td>
      <td>${r.nodo ? `<span class="chip">${esc(nombre(r.nodo))} · ${t(r.motor === "cpu" ? "ult.procesador" : "ult.grafica")}</span>` : `<span class="chip ${r.estado === "error" ? "mal" : ""}">${t("estado." + r.estado)}</span>`}</td>
      <td class="num">${GB(r.size)}</td><td class="num">${ok ? GB(r.nuevo) : "—"}</td>
      <td class="num">${ok ? `<span class="ok-t">−${Math.round((1 - r.nuevo / r.size) * 100)} %</span>` : "—"}</td>
      <td class="num">${r.vmaf ? r.vmaf.toFixed(1) : "—"}</td><td class="num">${durCorta(r.seg)}</td>
      <td class="num tenue">${esc((r.fecha || "").slice(8, 10) + "/" + (r.fecha || "").slice(5, 7) + " " + (r.fecha || "").slice(11, 16))}</td></tr>`; }).join("")}</tbody></table></div>` : `<p class="tenue vacio-busca">${t("panel.sin_resultados")}</p>`;
}
async function pintarUltimas() {
  let d; try { d = await api(`/api/cola?estado=${ULT.f}&n=25`); } catch (e) { return; }
  const clave = ULT.f + JSON.stringify(d.filas.map(r => [r.id, r.fecha]));
  if (clave === ULT.clave) return; ULT.clave = clave;
  ULT.html = tablaUltimas(d.filas);
  const el = document.getElementById("ultimas-tabla"); if (el) { el.innerHTML = ULT.html; cajaElastica(el); }
  const fr = document.querySelector("#ult-frente .ult-cuerpo"); if (fr && !FR.q && !FR.dia) fr.innerHTML = ULT.html;
  document.querySelectorAll("#ultimas .filtro-seg button").forEach((b, i) => b.classList.toggle("on", ["terminados", "hecho", "saltado", "error"][i] === ULT.f));
}
const limpiaNombre = f => f.replace(/\.\w{2,4}$/, "").split(/\s*\[/)[0].replace(/\s*-\s*$/, "").replace(/-[A-Za-z0-9]+$/, m => /\(\d{4}\)/.test(f) ? "" : m).trim() || f;
// «Actividad»: agrupada por día, con equipo, tipo y el detalle desplegable
const ACT = {f: ""};
const ICO_EV = {hecho: "hecho", saltado: "prohibido", error: "aviso", nodo: "cpu", escaneo: "refrescar", info: "info", resumen: "grafico"};
function actividad() {
  const hoy = new Date().toISOString().slice(0, 10), ayer = new Date(Date.now() - 864e5).toISOString().slice(0, 10);
  const pasa = e => !ACT.f || (ACT.f === "aviso" ? ["saltado", "nodo", "info"].includes(e.tipo) : e.tipo === ACT.f);
  let dia = "", h = "";
  for (const e of (EST.eventos || []).filter(pasa)) {
    const d = e.fecha.slice(0, 10);
    if (d !== dia) { dia = d; h += `<div class="reg-dia">${d === hoy ? t("act.hoy") : d === ayer ? t("act.ayer") : d.slice(8, 10) + "/" + d.slice(5, 7)}</div>`; }
    const [cab, ...resto] = e.texto.split("\n"), m = cab.match(/^(.*?\.(?:mkv|mp4|avi|m2ts|ts|mov|webm)):\s*(.*)$/i);
    const tit = m ? limpiaNombre(m[1]) : "", txt = m ? m[2] : cab;
    h += `<div class="reg ${TIPO_EV[e.tipo] || "neutro"}"><span class="reg-ico">${ico(ICO_EV[e.tipo] || "info")}</span><div class="reg-txt">${tit ? `<b title="${esc(m[1])}">${esc(tit)}</b>` : ""}<span>${esc(txt)}</span>${resto.length ? `<details><summary>${t("act.detalle", {n: resto.length})}</summary><pre>${esc(resto.join("\n"))}</pre></details>` : ""}</div><div class="reg-meta"><time>${esc(e.fecha.slice(11, 16))}</time>${e.nodo ? `<small>${esc(e.nodo)}</small>` : ""}</div></div>`;
  }
  return h || `<p class="tenue">—</p>`;
}
function pintarActividad() {
  const r = document.getElementById("registro"); if (!r) return;
  bloque("registro", actividad());
  r.closest(".tarjeta").querySelectorAll(".filtro-seg button").forEach((b, i) => b.classList.toggle("on", ["", "hecho", "aviso", "error"][i] === ACT.f));
}
// «Últimas conversiones»: caja corta sin scroll propio (la rueda siempre mueve la página); al quedarse encima ~1,5 s,
// pinchar o tocar, sale al frente en grande con su scroll. Se cierra al pinchar fuera, con Esc o al sacar el ratón.
function cajaElastica(el) {
  if (!el || el.dataset.elastica) return; el.dataset.elastica = 1;
  let tm;
  const esperar = () => { clearTimeout(tm); tm = setTimeout(abrirUltimas, 1200); };   // ratón quieto 1,2 s encima
  el.addEventListener("mouseenter", esperar);
  el.addEventListener("mousemove", esperar);
  el.addEventListener("mouseleave", () => clearTimeout(tm));
  window.addEventListener("wheel", () => clearTimeout(tm), {passive: true});          // bajando la página no salta
  let toques = 0, tq;
  el.addEventListener("wheel", e => {                 // un toque mueve la página; dos o más seguidos encima la abren
    toques++; clearTimeout(tq); tq = setTimeout(() => { toques = 0; }, 450);
    if (toques >= 2) { e.preventDefault(); toques = 0; abrirUltimas(); }
  }, {passive: false});
  el.addEventListener("click", e => { clearTimeout(tm); e.stopPropagation(); e.preventDefault(); abrirUltimas(); }, true);
}
// crece desde donde está la caja en la página hasta el centro (y vuelve a su sitio al cerrar)
function desdeCaja(caja) {
  const o = document.getElementById("ultimas").getBoundingClientRect(), d = caja.getBoundingClientRect();
  return `translate(${o.left - d.left}px, ${o.top - d.top}px) scale(${o.width / d.width}, ${Math.min(o.height, d.height * 1.2) / d.height})`;
}
// la ventana grande: con buscador; abierta desde una barra del ahorro diario muestra solo ese día
const FR = {q: "", dia: ""};
async function horarioDesde(h) {
  const ns = (await api("/api/nodos")).filter(n => n.estado === "aceptado");
  const hh = x => String((x + 24) % 24).padStart(2, "0") + ":00";
  modal(cabModal(t("hor.titulo"), t("hor.sub")) + `<div class="seccion"><div class="hor-rango">
      <label>${t("hor.desde")}<input id="hor-de" type="time" value="${hh(h)}"></label><span>→</span>
      <label>${t("hor.hasta")}<input id="hor-a" type="time" value="${hh(h + 8)}"></label></div>
    <div class="lista-check">${ns.map(n => `<label class="check-fila"><input type="checkbox" class="hor-n" value="${n.id}" ${n.interno ? "" : "checked"}><span><b>${esc(n.nombre)}</b><small>${esc(n.cfg.horario ? t("hor.ahora", {h: n.cfg.horario}) : t("hor.siempre"))}</small></span></label>`).join("")}</div></div>
    <div class="pie-modal"><button class="btn plano" onclick="guardarHorario(true)">${t("hor.quitar")}</button><button class="btn ascua" onclick="guardarHorario()">${ico("ok")}<span>${t("hor.poner")}</span></button></div>`);
}
async function guardarHorario(quitar) {
  const ids = [...document.querySelectorAll(".hor-n:checked")].map(c => c.value);
  if (!ids.length) return toast(t("hor.elige"), "mal");
  const h = quitar ? "" : `${$("#hor-de").value}-${$("#hor-a").value}`;
  for (const id of ids) await api(`/api/nodos/${id}`, {cfg: {horario: h}});
  cerrar(); toast(quitar ? t("hor.quitado") : t("hor.puesto", {h}));
}
function abrirUltimas(opc = {}) {
  if (document.getElementById("ult-frente") || (!ULT.html && !opc.dia)) return;
  FR.q = ""; FR.dia = opc.dia || "";
  const tit = FR.dia ? t("panel.dia_titulo", {d: FR.dia.slice(8, 10) + "/" + FR.dia.slice(5, 7)}) : t("panel.ultimas");
  const f = document.createElement("div"); f.id = "ult-frente";
  f.innerHTML = `<div class="ult-caja"><div class="t-cab"><h3>${esc(tit)}</h3><label class="buscador fr-busca">${ico("buscar")}<input type="search" placeholder="${t("panel.buscar_conv")}" oninput="buscarFrente(this.value)"></label><button class="btn btn-icono plano" onclick="cerrarUltimas()">${ico("x")}</button></div><div class="ult-cuerpo">${FR.dia ? `<p class="tenue">…</p>` : ULT.html}</div></div>`;
  document.body.appendChild(f);
  const caja = f.querySelector(".ult-caja");
  caja.style.transition = "none"; caja.style.transform = desdeCaja(caja);
  caja.getBoundingClientRect();
  requestAnimationFrame(() => { caja.style.transition = ""; caja.style.transform = ""; f.classList.add("abierto"); });
  let tm;
  f.addEventListener("mousedown", e => { if (e.target === f) cerrarUltimas(); });
  caja.addEventListener("mouseleave", () => { if (!FR.q && !FR.dia && document.activeElement?.tagName !== "INPUT") tm = setTimeout(cerrarUltimas, 700); });
  caja.addEventListener("mouseenter", () => clearTimeout(tm));
  cargarFrente();
}
let _tmBusca;
function buscarFrente(q) { FR.q = q.trim(); clearTimeout(_tmBusca); _tmBusca = setTimeout(cargarFrente, 250); }
async function cargarFrente() {
  const est = FR.dia ? "terminados" : ULT.f;
  let d; try { d = await api(`/api/cola?estado=${est}&n=100&q=${encodeURIComponent(FR.q)}${FR.dia ? "&dia=" + FR.dia : ""}`); } catch (e) { return; }
  const c = document.querySelector("#ult-frente .ult-cuerpo");
  if (c) c.innerHTML = tablaUltimas(d.filas) + (d.total > d.filas.length ? `<p class="tenue fr-mas">${t("panel.mostrando", {n: num(d.filas.length), total: num(d.total)})}</p>` : "");
}
function cerrarUltimas() {
  const f = document.getElementById("ult-frente"); if (!f || f.dataset.cerrando) return;
  f.dataset.cerrando = 1;
  const caja = f.querySelector(".ult-caja");
  caja.style.transform = desdeCaja(caja); f.classList.remove("abierto");
  setTimeout(() => f.remove(), 420);
}
document.addEventListener("keydown", e => { if (e.key === "Escape") cerrarUltimas(); });
// el panel se arma una vez; cada bloque se repinta solo si su contenido cambió (el scroll y lo desplegado no se tocan)
function bloque(id, html) {
  const el = document.getElementById(id);
  if (el && el._h !== html) { el._h = html; el.innerHTML = html; }
}
VISTAS.panel = function () {
  if (!EST) return;
  const v = $("#vista");
  if (!v.querySelector("#p-kpis") || v._estilo !== ESTILO.equipos) {
    v._estilo = ESTILO.equipos;
    v.innerHTML = `<div id="p-esc"></div><div class="rejilla kpis" id="p-kpis"></div><div id="p-equipos"></div>
  <div class="rejilla ahorro-act">
      <div class="tarjeta"><div class="t-cab"><h3>${t("panel.ahorro_dia")}</h3><small class="tenue">${t("panel.dos_semanas")}</small></div><div id="p-dias"></div></div>
      <div class="tarjeta"><div class="t-cab"><h3>${t("panel.mapa")}</h3><small class="tenue">${t("panel.cuatro_semanas")}</small></div><div id="p-mapa"></div></div>
    <div class="tarjeta"><div class="t-cab"><h3>${t("panel.eventos")}</h3><div class="filtro-seg">${[["", "ult.todas"], ["hecho", "ult.hechas"], ["aviso", "act.avisos"], ["error", "ult.errores"]].map(([k, l]) => `<button class="${ACT.f === k ? "on" : ""}" onclick="ACT.f='${k}';pintarActividad()">${t(l)}</button>`).join("")}</div></div><div class="registro" id="registro"></div></div>
  </div>
  <div class="tarjeta" id="ultimas"><div class="t-cab"><h3>${t("panel.ultimas")}</h3><div class="cab-der"><div class="filtro-seg motores-seg" id="p-motores"></div><div class="filtro-seg">${[["terminados", "ult.todas"], ["hecho", "ult.hechas"], ["saltado", "ult.saltadas"], ["error", "ult.errores"]].map(([k, l]) => `<button class="${ULT.f === k ? "on" : ""}" onclick="ULT.f='${k}';ULT.clave='';pintarUltimas()">${t(l)}</button>`).join("")}</div></div></div><p class="ult-pista">${ico("info")}<span class="p-raton">${t("panel.ult_pista")}</span><span class="p-tactil">${t("panel.ult_pista_tactil")}</span></p><div id="ultimas-tabla">${ULT.html || ""}</div></div>`;
    cajaElastica(document.getElementById("ultimas-tabla"));
  }
  const T = EST.totales, pe = T.por_estado || {};
  const hechos = pe.hecho || 0, total = hechos + T.faltan + (pe.saltado || 0) + (pe.error || 0);
  const dias = EST.dias.slice(-14);
  const kpi = (icono, titulo, valor, sub, cls = "", sp = "") => `<div class="tarjeta kpi"><span class="kpi-ico ${cls}">${ico(icono)}</span><div class="kpi-txt"><div class="kpi-cab">${esc(titulo)}</div><div class="v">${valor}</div><div class="s">${sub}</div></div>${sp}</div>`;
  const fin = T.dias ? new Date(Date.now() + T.dias * 864e5) : null;
  const B = bloquesPanel(ESTILO.equipos);
  bloque("p-esc", Object.values(EST.escaneando || {}).map(x => `<div class="aviso-linea">${ico("refrescar", "gira")}${t("panel.escaneando", {n: num(x.vistos), nuevos: num(x.nuevos)})}</div>`).join(""));
  bloque("p-kpis", `${kpi("disco", t("panel.ahorrado"), `<span class="ascua">${GB(T.ahorro)}</span>`, T.antes ? t("panel.ahorrado_sub", {a: GB(T.antes), d: GB(T.despues)}) : t("panel.aun_nada"), "azul", chispa(dias.map(d => (d.antes || 0) - (d.despues || 0)), "primario"))}
    ${kpi("hecho", t("panel.hechos"), num(hechos), total ? t("panel.hechos_sub", {total: num(total), p: pct(hechos, total)}) : "—", "verde", chispa(dias.map(d => d.n), "ok"))}
    ${kpi("cola", t("panel.en_cola"), num(T.faltan), T.faltan ? GB(T.faltan_bytes) : t("panel.cola_vacia"), "ambar", fin ? `<div class="kpi-fin">${t("panel.fin_largo")}<b class="kpi-fecha">${fin.toLocaleDateString(LANG, {day: "numeric", month: "short"})}</b></div>` : "")}
    ${kpi("reloj", t("panel.ritmo"), num(T.ritmo_24h), T.dias ? t("panel.dias_equipos", {d: Math.max(1, Math.round(T.dias)), n: T.equipos_fin || 0}) : t("panel.sin_ritmo"), "violeta", chispa(dias.map(d => d.n), "violeta"))}`);
  const cuenta = EST.trabajos.length ? `<span class="chip ascua">${EST.trabajos.length}</span>` : "";
  bloque("p-equipos", ESTILO.equipos === "c" ? `<div class="tarjeta"><div class="t-cab"><h3>${t("panel.equipos")}</h3>${cuenta}</div><div class="c-equipos">${B.carriles}</div></div>`
    : `<div class="rejilla dos"><div class="tarjeta"><div class="t-cab"><h3>${t("panel.forjando")}</h3>${cuenta}</div>${B.curso}</div>
    <div class="tarjeta"><div class="t-cab"><h3>${t("menu.nodos")}</h3><a class="enlace" href="#nodos">${t("comun.ver")}</a></div>${B.nodos}</div></div>`);
  bloque("p-dias", graficoDias(dias));
  bloque("registro", actividad());
  bloque("p-mapa", mapaActividad(EST.mapa));
  bloque("p-motores", (EST.por_motor || []).map(x => { const ah = (x.antes || 0) - (x.despues || 0);
    return `<span class="m-seg" title="${esc(t("panel.motor_linea", {n: num(x.n), a: GB(ah)}) + (x.vmaf ? " · VMAF " + x.vmaf.toFixed(1) : ""))}"><i class="${x.motor === "cpu" ? "cpu" : ""}"></i>${esc(MOT[x.motor] || x.motor)}<b>−${x.antes ? Math.round(ah / x.antes * 100) : 0} %</b></span>`; }).join(""));
  pintarUltimas();
};

/* ───────────── COLA ───────────── */
let COLA = {estado: "pendiente", q: "", pag: 0, sel: new Set()};
const ESTADO_CHIP = {hecho: "ok", saltado: "", error: "mal", ignorado: "", pendiente: "ascua", en_curso: "aviso", cambiando: "aviso", equipo: "aviso", troceando: "aviso", revisar: "ascua", recortando: "aviso"};
// los errores de ffmpeg en una frase; el texto entero sigue al pasar el ratón
const MOTIVOS = [[/Invalid data found when processing input/i, "mot.datos_rotos"], [/timed out after (\d+) seconds/i, "mot.tarde"],
  [/No space left on device/i, "mot.sin_espacio"], [/Permission denied/i, "mot.permiso"], [/No such file|ya no existe/i, "mot.no_existe"],
  [/out of memory|Cannot allocate memory/i, "mot.memoria"], [/Conversion failed|returned non-zero exit status|Task finished with error/i, "mot.ffmpeg"],
  // los veredictos (veredicto.py) se guardan en castellano en la base de datos: aquí se traducen al idioma de la web
  [/no compensa: iba a ~(?<p>\d+)%/, "mot.ritmo"], [/prueba, ~(?<p>\d+)%/, "mot.prueba_grande"],
  [/prueba,? (?:con )?VMAF (?<v>[\d.]+)/, "mot.prueba_vmaf"], [/VMAF (?<v>[\d.]+) < (?<n>[\d.]+)/, "mot.vmaf_bajo"],
  [/no compensa \((?<p>\d+)%\)/, "mot.grande"]];
function motivoCorto(m) {
  m = m || ""; const mo = /^(nvenc|amf|qsv|vaapi|cpu): /.exec(m), quien = mo ? t("motor." + mo[1]) + ": " : "";
  for (const [re, k] of MOTIVOS) { const x = re.exec(m); if (x) return quien + t(k, {m: x[1] && !x.groups ? Math.round(x[1] / 60) : "", ...(x.groups || {})}); }
  return m;
}
VISTAS.cola = async function () {
  const ests = ["pendiente", "en_curso", "revisar", "hecho", "saltado", "error", "ignorado", "todos"];
  const d = await api(`/api/cola?estado=${COLA.estado}&q=${encodeURIComponent(COLA.q)}&pag=${COLA.pag}`);
  const pe = EST?.totales.por_estado || {};
  const filas = d.filas.map(f => `<tr>
    <td class="chk"><input type="checkbox" data-id="${f.id}" ${COLA.sel.has(f.id) ? "checked" : ""} onchange="selCola(this)"></td>
    <td class="ruta clicable" onclick="ficha(${f.id})"><div class="nom" title="${esc(f.ruta)}">${esc(f.ruta.split(/[\\/]/).pop())}</div><small>${esc(f.bib === "__sueltos__" ? t("menu.sueltos") : (f.bib || ""))} · ${esc((f.codec || "?").toUpperCase())}${f.alto ? " · " + f.alto + "p" : ""}${f.kbps ? " · " + num(f.kbps) + " kbps" : ""}</small></td>
    <td class="num">${GB(f.size)}</td>
    <td class="num">${f.nuevo ? `${GB(f.nuevo)}<small>${pct(f.nuevo, f.size)}</small>` : "—"}</td>
    <td class="num">${f.vmaf ? f.vmaf.toFixed(1) : "—"}</td>
    <td>${COLA.estado === "todos" ? `<span class="chip ${ESTADO_CHIP[f.estado] || ""}">${t("estado1." + f.estado)}</span> ` : ""}${f.motor ? `<span class="chip">${esc(MOT[f.motor] || f.motor)}</span>` : ""}${f.prioridad ? ` <span class="chip aviso">${t("cola.prioritario")}</span>` : ""}</td>
    <td class="motivo"><span class="motivo-txt" title="${esc(f.motivo || "")}">${esc(motivoCorto(f.motivo))}</span>${f.fecha ? `<small>${esc(fechaCorta(f.fecha))}</small>` : ""}</td></tr>`).join("");
  $("#vista").innerHTML = `<div class="pestanas">${ests.map(e => `<a href="#cola" onclick="COLA.estado='${e}';COLA.pag=0;COLA.sel.clear();VISTAS.cola();return false" class="${COLA.estado === e ? "activo" : ""}">${t("estado." + e)}${pe[e] ? `<span class="cuenta">${num(pe[e])}</span>` : ""}</a>`).join("")}</div>
  <div class="barra-herr"><label class="buscador">${ico("buscar")}<input type="search" placeholder="${t("cola.buscar")}" value="${esc(COLA.q)}" onkeydown="if(event.key==='Enter'){COLA.q=this.value;COLA.pag=0;VISTAS.cola()}"></label>
    <div class="grupo-btn">
      <button class="btn" onclick="accionCola('reintentar')">${ico("refrescar")}<span>${t("cola.reintentar")}</span></button>
      <button class="btn" onclick="accionCola('priorizar')">${ico("estrella")}<span>${t("cola.priorizar")}</span></button>
      <button class="btn" onclick="accionCola('solo_cpu')">${ico("cpu")}<span>${t("cola.solo_cpu")}</span></button>
      <button class="btn peligro" onclick="accionCola('ignorar')">${ico("prohibido")}<span>${t("cola.ignorar")}</span></button></div></div>
  <div class="tarjeta sin-relleno">${d.filas.length ? `<div class="tabla-scroll"><table class="cola"><thead><tr><th class="chk"><input type="checkbox" onchange="document.querySelectorAll('[data-id]').forEach(c=>{c.checked=this.checked;selCola(c)})"></th>
    <th>${t("col.archivo")}</th><th class="num">${t("col.tamano")}</th><th class="num">${t("col.nuevo")}</th><th class="num">VMAF</th><th>${t("col.motor")}</th><th>${t("col.motivo")}</th></tr></thead><tbody>${filas}</tbody></table></div>`
    : vacio("cola", t("cola.vacia"), t("cola.vacia_txt"))}</div>
  ${d.total > 100 ? `<div class="paginas"><button class="btn btn-icono" ${COLA.pag ? "" : "disabled"} onclick="COLA.pag--;VISTAS.cola()">${ico("izq")}</button>
    <span>${num(COLA.pag * 100 + 1)}–${num(Math.min((COLA.pag + 1) * 100, d.total))} ${t("comun.de")} ${num(d.total)}</span>
    <button class="btn btn-icono" ${(COLA.pag + 1) * 100 < d.total ? "" : "disabled"} onclick="COLA.pag++;VISTAS.cola()">${ico("der")}</button></div>` : ""}`;
};
function selCola(c) { const id = Number(c.dataset.id); c.checked ? COLA.sel.add(id) : COLA.sel.delete(id); }
async function accionCola(a) { if (!COLA.sel.size) return toast(t("cola.elige"), "mal"); const r = await api("/api/cola/accion", {ids: [...COLA.sel], accion: a}); toast(t("cola.hecho", {n: r.n})); COLA.sel.clear(); VISTAS.cola(); }

/* ───────────── BIBLIOTECAS ───────────── */
let PLUGINS = [], PERFILES = [];
VISTAS.bibliotecas = async function () {
  const [bibs, prfs, plgs] = await Promise.all([api("/api/bibliotecas"), api("/api/perfiles"), api("/api/plugins")]);
  PERFILES = prfs; PLUGINS = plgs;
  const nomPerfil = id => (prfs.find(p => p.id === id) || {}).nombre || "?";
  const nuevo = `<button class="btn ascua" onclick="editarBib()">${ico("mas")}<span>${t("bib.nueva")}</span></button>`;
  $("#vista").innerHTML = bibs.length ? `<div class="barra-herr derecha">${nuevo}</div>
  <div class="tarjetas">${bibs.map(b => { const c = b.cuenta || {}, tot = Object.values(c).reduce((a, x) => a + x, 0);
    return `<div class="tarjeta bib">
    <div class="cab-tarjeta"><div class="titulo-ico"><span class="kpi-ico azul">${ico("bibliotecas")}</span><div><b>${esc(b.nombre)}</b><small class="mono">${esc(b.ruta)}</small></div></div>
      <span class="chip ${b.activa ? "ok" : ""}">${t(b.activa ? "bib.activa" : "bib.parada")}</span></div>
    <div class="datos">
      <div><small>${t("bib.videos")}</small><b>${num(tot)}</b></div>
      <div><small>${t("estado.hecho")}</small><b>${num(c.hecho)}</b></div>
      <div><small>${t("estado.pendiente")}</small><b>${num(c.pendiente)}</b></div>
    </div>
    ${tot ? `<div class="barra fina"><i style="width:${(c.hecho || 0) / tot * 100}%"></i></div>` : ""}
    <div class="bib-linea"><span class="chip" title="${t("bib.perfil")}">${ico("perfiles")}${esc(nomPerfil(b.perfil))}</span>${tot ? `<small class="tenue">${t("bib.pct_hecho", {p: Math.round((c.hecho || 0) / tot * 100)})}</small>` : ""}</div>
    ${EST?.salud?.[b.id] ? `<div class="salud-curso"><small>${t("salud.en_curso", {n: num(EST.salud[b.id].hechos), total: num(EST.salud[b.id].total), mal: num(EST.salud[b.id].mal)})}</small><div class="progreso"><i style="width:${EST.salud[b.id].hechos / Math.max(EST.salud[b.id].total, 1) * 100}%"></i></div></div>` : ""}
    <div class="pie-tarjeta"><small class="tenue">${b.escaneando ? t("bib.escaneando_ahora") : t("bib.escaneada", {f: fechaCorta(b.escaneada)})}</small>
      <div class="grupo-btn"><button class="btn btn-icono plano" title="${t("est.titulo")}" onclick="verEstadisticas(${b.id},'${esc(b.nombre).replace(/'/g, "")}')">${ico("grafico")}</button>
      <button class="btn btn-icono plano" title="${t("salud.comprobar")}" onclick="comprobarSalud(${b.id})">${ico("salud")}</button>
      <button class="btn btn-icono plano" title="${t("bib.escanear")}" onclick="escanearBib(${b.id})">${ico("refrescar")}</button>
      <button class="btn btn-icono plano" title="${t("comun.editar")}" onclick='editarBib(${JSON.stringify(b).replace(/'/g, "&#39;")})'>${ico("editar")}</button>
      <button class="btn btn-icono plano peligro" title="${t("comun.quitar")}" onclick="borrarBib(${b.id})">${ico("borrar")}</button></div></div></div>`; }).join("")}</div>`
    : `<div class="tarjeta">${vacio("bibliotecas", t("bib.ninguna"), t("bib.ninguna_txt"), nuevo)}</div>`;
};
async function escanearBib(id) { await api(`/api/bibliotecas/${id}/escanear`, {}); toast(t("bib.escaneo_lanzado")); }
async function borrarBib(id) { if (!await dialogo(t("bib.borrar_seguro"), {peligro: true})) return; await api(`/api/bibliotecas/${id}/borrar`, {}); VISTAS.bibliotecas(); }
function editarBib(b) {
  b = b || {nombre: "", ruta: "", perfil: PERFILES[0]?.id, activa: 1, cada_min: 360, filtros: ["filtro_bitrate", "filtro_hdr"], prioridad: 0};
  const filtros = PLUGINS.filter(p => p.tipo === "filtro");
  modal(cabModal(b.id ? b.nombre : t("bib.nueva"), t("bib.modal_sub")) +
    seccion(t("bib.sec_carpeta"), `${campo("texto", "nombre", b.nombre, t("bib.nombre"), {ph: t("bib.nombre_ph")})}
      <div class="campo ancho"><label for="f_ruta">${t("bib.ruta")}</label><div class="con-boton"><input id="f_ruta" value="${esc(b.ruta)}" placeholder="/mnt/user/media/series"><button class="btn" onclick="explorar(document.getElementById('f_ruta').value||'/')">${ico("carpeta")}<span>${t("bib.explorar")}</span></button></div><div id="explorador"></div></div>`) +
    seccion(t("bib.sec_como"), `${campo("seleccion", "perfil", b.perfil, t("bib.perfil"), {valores: PERFILES.map(p => [p.id, p.nombre])})}
      ${campo("numero", "cada_min", b.cada_min, t("bib.cada"), {ayuda: t("bib.cada_ayuda")})}
      ${campo("numero", "prioridad", b.prioridad, t("bib.prioridad"), {ayuda: t("bib.prioridad_ayuda")})}
      ${campo("bool", "activa", b.activa, t("bib.activa_larga"))}`) +
    `<div class="seccion"><div class="seccion-t">${t("bib.filtros")}</div><p class="ayuda">${t("bib.filtros_ayuda")}</p><div class="lista-check">${filtros.map(p => `<label class="check-fila"><input type="checkbox" class="filtro" value="${p.id}" ${(b.filtros || []).includes(p.id) ? "checked" : ""}><span><b>${esc(tn(p.nombre))}</b><small>${esc(tn(p.desc))}</small></span></label>`).join("")}</div></div>` +
    pieModal(`guardarBib(${b.id || 0})`));
}
async function explorar(r) { const d = await api("/api/explorar?ruta=" + encodeURIComponent(r));
  $("#f_ruta").value = d.ruta;
  // la ruta va en un atributo data- (escapado) y no dentro de un onclick: así ningún nombre de carpeta puede romper el código
  $("#explorador").innerHTML = `<div class="explorador"><div data-ruta="${esc(d.padre)}">${ico("arriba")}<span>..</span></div>${d.dirs.map(x => `<div data-ruta="${esc(d.ruta.replace(/\/$/, "") + "/" + x)}">${ico("bibliotecas")}<span>${esc(x)}</span></div>`).join("") || `<div class="tenue">${t("bib.sin_carpetas")}</div>`}</div>`;
  $("#explorador").querySelectorAll("[data-ruta]").forEach(el => el.onclick = () => explorar(el.dataset.ruta)); }
async function guardarBib(id) {
  const d = {id: id || undefined, nombre: leer("nombre"), ruta: leer("ruta"), perfil: Number(leer("perfil")), cada_min: leer("cada_min", "numero"),
    prioridad: leer("prioridad", "numero"), activa: leer("activa", "bool"), filtros: [...document.querySelectorAll(".filtro:checked")].map(c => c.value)};
  if (!d.ruta) return toast(t("bib.falta_ruta"), "mal");
  await api("/api/bibliotecas", d); cerrar(); toast(t("comun.guardado")); VISTAS.bibliotecas();
}

/* ───────────── PERFILES ───────────── */
const MOTORES = ["nvenc", "amf", "qsv", "vaapi", "cpu"];
VISTAS.perfiles = async function () {
  PERFILES = await api("/api/perfiles");
  const j = p => JSON.stringify(p).replace(/'/g, "&#39;");
  $("#vista").innerHTML = `<div class="barra-herr derecha"><button class="btn ascua" onclick="plantillasPerfil()">${ico("mas")}<span>${t("prf.nuevo")}</span></button></div>
  <div class="tarjetas">${PERFILES.map(p => `<div class="tarjeta">
    <div class="cab-tarjeta"><div class="titulo-ico"><span class="kpi-ico violeta">${ico("perfiles")}</span><div><b>${esc(p.nombre)}</b><small>${esc(p.codec === "copiar" ? t("prf.codec_copiar") : nomCodec(p.codec, p.variante))}${p.bits10 && !PRO_PRF.includes(p.codec) && !["h264", "mpeg2", "copiar"].includes(p.codec) ? " · 10 bits" : ""} · ${esc(p.contenedor.toUpperCase())}${Number(p.max_alto) ? " · " + p.max_alto + "p" : ""}</small></div></div></div>
    <div class="kv-perfil">
      <span>${t("prf.k_equipos")}</span><b>${p.codec === "copiar" ? "—" : esc(nomMotores(MOT_CODEC[p.codec] ? p.motores.filter(m => MOT_CODEC[p.codec].includes(m)) : p.motores))}</b>
      <span>${t("prf.k_calidad")}</span><b>${p.codec === "copiar" || PRO_PRF.includes(p.codec) ? "—" : p.objetivo === "espacio" ? `<span class="atencion-t">${t("prf.k_espacio")}</span>` : p.vmaf ? (Number(p.vmaf_gpu) || Number(p.vmaf_cpu) || "—") : t("prf.k_sin_comprobar")}</b>
      <span>${t("prf.k_tam")}</span><b>${PRO_PRF.includes(p.codec) ? t("prf.k_sin_limite") : p.objetivo === "espacio" ? "< 100 %" : Math.round(p.max_ratio * 100) + " %"}</b>
      <span>${t("prf.audio")}</span><b>${p.idiomas_audio ? esc(p.idiomas_audio) : t("prf.k_todos")}${p.audio && p.audio !== "copiar" ? " · " + t("prf.ar_" + p.audio).split(" ·")[0] : ""}</b>
    </div>
    ${chipsPerfil(p).length ? `<div class="pasos-mini">${chipsPerfil(p).map(x => `<span class="chip ${x[1] || ""}">${esc(x[0])}</span>`).join("")}</div>` : ""}
    <div class="pie-tarjeta"><span></span><div class="grupo-btn">
      <button class="btn btn-icono plano" title="${t("comun.editar")}" onclick='editarPerfil(${j(p)})'>${ico("editar")}</button>
      <button class="btn btn-icono plano" title="${t("comun.duplicar")}" onclick='editarPerfil(Object.assign(${j(p)},{id:0,nombre:${JSON.stringify(p.nombre + " (2)").replace(/'/g, "&#39;")}}))'>${ico("copiar")}</button>
      <button class="btn btn-icono plano peligro" title="${t("comun.borrar")}" onclick="borrarPerfil(${p.id})">${ico("borrar")}</button></div></div></div>`).join("")}</div>`;
};
// lo que hace el perfil además de convertir, en frases cortas
function chipsPerfil(p) {
  const c = p.condiciones || {}, r = (p.extras || []).filter(x => x.on !== false).map(x => [x.id === "audio_anadir" && x.a ? t("prf.chip_anadir", {a: (x.a || "").toUpperCase(), l: x.idioma || t("prf.k_todos")}) : t("paso." + x.id), "violeta"]);
  if (Number(c.min_dias)) r.push([t("prf.c_espera", {n: c.min_dias})]);
  if (c.saltar_enlazados) r.push([t("prf.c_enlaces")]);
  if (Number(c.min_alto)) r.push([t("prf.c_min_alto", {a: c.min_alto >= 2160 ? "4K" : c.min_alto + "p"})]);
  if (Number(c.max_alto_src)) r.push([t("prf.c_max_alto", {a: c.max_alto_src >= 2160 ? "4K" : c.max_alto_src + "p"})]);
  if (Number(c.min_gb)) r.push([t("prf.c_min_gb", {n: c.min_gb})]);
  if (c.solo_codecs) r.push([t("prf.c_solo", {c: c.solo_codecs})]);
  if (c.excluir) r.push([t("prf.c_excluir", {c: c.excluir.length > 40 ? c.excluir.slice(0, 40) + "…" : c.excluir})]);
  return r;
}
let PRF_MOT = [];
// ── editor de perfiles: cinco etapas a la izquierda, una a la vista; todo sigue en el formulario (se guarda de una vez)
const ETAPAS_PRF = [["basico", "editar"], ["calidad", "estrella"], ["audio", "actividad"], ["archivos", "carpeta"], ["extras", "ajustes"]];
let ETAPA_PRF = 0;
function editarPerfil(p) {
  p = p || Object.assign(JSON.parse(JSON.stringify(PERFILES[0] || {codec: "hevc", motores: [...MOTORES], calidad: {}, bits10: true})), {id: 0, nombre: ""});
  PRF_MOT = MOTORES.map(m => ({m, on: p.motores.includes(m)})).sort((a, b) => (p.motores.indexOf(a.m) + 1 || 99) - (p.motores.indexOf(b.m) + 1 || 99));
  temp = p; ETAPA_PRF = 0;
  const c = p.condiciones || {}, alto = Number(p.max_alto || 0);
  const altos = [[0, t("prf.max_alto_igual")], [2160, "4K (2160p)"], [1440, "1440p"], [1080, "1080p"], [900, "900p"], [720, "720p"], [576, "576p (PAL)"], [480, "480p"], [360, "360p"]];
  if (!altos.some(a => a[0] === alto)) altos.push([alto, alto + "p"]);
  altos.push(["otra", t("prf.alto_otra")]);
  const panel = (k, html) => `<div class="prf-panel" data-p="${k}"><div class="prf-panel-t"><h4>${t("prf.e_" + k)}</h4><p>${t("prf.e_" + k + "_sub")}</p></div>${html}</div>`;
  const mas = (html) => `<details class="prf-mas"><summary>${ico("chevron")}<span>${t("prf.mas_opciones")}</span></summary><div class="form">${html}</div></details>`;
  const cuerpo =
    panel("basico", `<div class="form">${campo("texto", "nombre", p.nombre, t("prf.nombre"), {ph: t("prf.nombre_ph"), ancho: 1})}
      ${campo("seleccion", "codec", p.codec, t("prf.codec"), {valores: CODECS_PRF.map(c => [c, t("codec." + c)]), ayuda: t("prf.codec_ayuda")})}
      ${campo("seleccion", "contenedor", p.contenedor || "mkv", t("prf.contenedor"), {valores: [["mkv", "MKV"], ["mp4", "MP4"], ["mov", "MOV"], ["webm", "WebM"], ["ts", "TS"]], ayuda: t("prf.contenedor_ayuda")})}
      ${campo("seleccion", "variante", p.variante || "", t("prf.variante"), {valores: [["", ""]], ayuda: t("prf.variante_ayuda")})}
      ${campo("seleccion", "max_alto", alto, t("prf.max_alto_sel"), {valores: altos, ayuda: t("prf.max_alto_ayuda2")})}
      ${campo("bool", "agrandar", p.agrandar, t("prf.agrandar"), {ayuda: t("prf.agrandar_ayuda")})}
      ${campo("bool", "bits10", p.bits10, t("prf.bits10"), {ayuda: t("prf.bits10_ayuda")})}</div>`) +
    panel("calidad", `<div class="form prf-sep">${campo("seleccion", "objetivo", p.objetivo || "calidad", t("prf.objetivo"), {valores: [["calidad", t("prf.obj_calidad")], ["espacio", t("prf.obj_espacio")]], ayuda: t("prf.objetivo_ayuda")})}</div>
      <div class="form prf-modo">${campo("seleccion", "modo", p.modo || "calidad", t("prf.modo"), {valores: [["calidad", t("prf.modo_calidad")], ["bitrate", t("prf.modo_bitrate")]], ayuda: t("prf.modo_ayuda")})}
      ${campo("numero", "kbps", p.kbps || "", t("prf.kbps"), {ph: "8000", ayuda: t("prf.kbps_ayuda")})}</div>
      <div class="seccion-t prf-sep">${t("prf.motores")}</div><p class="ayuda">${t("prf.motores_ayuda")}</p><div class="motores" id="motores"></div>
      <div id="prf-control"><div class="form prf-sep">${campo("bool", "vmaf", p.vmaf, t("prf.vmaf"), {ayuda: t("prf.vmaf_ayuda"), ancho: 1})}
      ${campo("numero", "vmaf_gpu", p.vmaf_gpu, t("prf.vmaf_gpu"), {step: "0.5"})}
      ${campo("numero", "vmaf_cpu", p.vmaf_cpu, t("prf.vmaf_cpu"), {step: "0.5"})}
      ${campo("numero", "max_ratio", Math.round((p.max_ratio || .85) * 100), t("prf.max_ratio_pct"), {ayuda: t("prf.max_ratio_ayuda"), ancho: 1})}</div>
      ${mas(`${campo("bool", "prueba", p.prueba !== false, t("prf.prueba"), {ayuda: t("prf.prueba_ayuda"), ancho: 1})}
      ${campo("bool", "a_cpu_si_falla", p.a_cpu_si_falla, t("prf.a_cpu"), {ayuda: t("prf.a_cpu_ayuda"), ancho: 1})}
      ${campo("bool", "calidad_auto", p.calidad_auto !== false, t("prf.calidad_auto"), {ayuda: t("prf.calidad_auto_ayuda"), ancho: 1})}
      ${campo("bool", "recomprimir", p.recomprimir !== false, t("prf.recomprimir"), {ayuda: t("prf.recomprimir_ayuda"), ancho: 1})}
      ${campo("numero", "vmaf_trozos", p.vmaf_trozos || 3, t("prf.vmaf_trozos"))}`)}</div><p class="ayuda" id="prf-espacio" hidden>${t("prf.espacio_aviso")}</p>`) +
    panel("audio", `<div class="form">${campo("texto", "idiomas_audio", p.idiomas_audio || "", t("prf.idiomas_audio"), {ayuda: t("prf.idiomas_audio_ayuda"), ph: "es, en, ja"})}
      ${campo("seleccion", "audio", p.audio || "copiar", t("prf.audio_resto"), {valores: ["copiar", "nucleo", "eac3", "ac3", "aac", "opus", "flac", "mp3"].map(a => [a, t("prf.ar_" + a)]), ayuda: t("prf.audio_resto_ayuda")})}
      ${campo("seleccion", "audio_canales", p.audio_canales || "", t("prf.audio_canales"), {valores: [["", t("prf.ac_igual")], ["2", t("prf.ac_2")], ["6", t("prf.ac_6")], ["8", t("prf.ac_8")]]})}
      ${campo("numero", "audio_kbps", p.audio_kbps || "", t("prf.audio_kbps"), {ph: t("prf.audio_kbps_ph"), ayuda: t("prf.audio_kbps_ayuda")})}
      ${campo("bool", "quitar_comentarios", p.quitar_comentarios, t("prf.quitar_comentarios"), {ayuda: t("prf.quitar_comentarios_ayuda"), ancho: 1})}</div>
      <div class="seccion-t prf-sep">${t("prf.pasos_audio")}</div><p class="ayuda">${t("prf.pasos_audio_ayuda")}</p><div class="pasos-zona" data-grupos="audio" data-recetas="1"></div>
      <div class="seccion-t prf-sep">${t("prf.sec_subs")}</div><div class="form">${campo("texto", "idiomas_subs", p.idiomas_subs || "", t("prf.idiomas_subs"), {ayuda: t("prf.idiomas_subs_ayuda"), ph: "es, en"})}
      ${campo("bool", "quitar_subs", p.quitar_subs, t("prf.quitar_subs"), {ayuda: t("prf.quitar_subs_ayuda")})}</div>
      <div class="pasos-zona prf-sep" data-grupos="subs" data-recetas="1"></div>`) +
    panel("archivos", `<div class="form">${campo("seleccion", "c_min_alto", c.min_alto || 0, t("cond.min_alto"), {valores: [[0, t("cond.cualquiera")], [480, "480p"], [720, "720p"], [1080, "1080p"], [2160, "4K"]]})}
      ${campo("seleccion", "c_max_alto_src", c.max_alto_src || 0, t("cond.max_alto"), {valores: [[0, t("cond.cualquiera")], [576, "SD"], [720, "720p"], [1080, "1080p"], [2160, "4K"]]})}
      ${campo("numero", "c_min_gb", c.min_gb || "", t("cond.min_gb"), {step: "0.1", ph: "0"})}
      ${campo("numero", "c_min_kbps", c.min_kbps || "", t("cond.min_kbps"), {ph: "0"})}
      ${campo("numero", "c_min_dias", c.min_dias || "", t("cond.min_dias"), {ph: "0", ayuda: t("cond.min_dias_ayuda")})}
      ${campo("texto", "c_solo_codecs", c.solo_codecs || "", t("cond.solo_codecs"), {ph: "h264, mpeg2video, vc1", ayuda: t("cond.solo_codecs_ayuda")})}
      ${campo("texto", "c_excluir", c.excluir || "", t("cond.excluir"), {ph: "/anime/, remux", ayuda: t("cond.excluir_ayuda")})}
      ${campo("bool", "c_saltar_enlazados", c.saltar_enlazados, t("cond.saltar_enlazados"), {ayuda: t("cond.saltar_enlazados_ayuda")})}</div>`) +
    panel("extras", `<div class="form">${campo("bool", "conservar_nombre", p.conservar_nombre, t("prf.conservar_nombre"), {ayuda: t("prf.conservar_nombre_ayuda"), ancho: 1})}
      ${campo("bool", "conservar_fecha", p.conservar_fecha, t("prf.conservar_fecha"), {ayuda: t("prf.conservar_fecha_ayuda"), ancho: 1})}
      ${campo("bool", "revisar", p.revisar, t("rev.marcar"), {ayuda: t("prf.revisar_ayuda"), ancho: 1})}
      ${campo("bool", "etiqueta", p.etiqueta, t("prf.etiqueta"), {ayuda: t("prf.etiqueta_ayuda"), ancho: 1})}
      ${campo("seleccion", "dolby_vision", p.dolby_vision || "quitar", t("prf.dolby_vision"), {valores: [["quitar", t("prf.dv_quitar")], ["conservar", t("prf.dv_conservar")]], ayuda: t("prf.dolby_vision_ayuda")})}</div>
      <div class="seccion-t prf-sep">${t("prf.pasos_video")}</div><p class="ayuda">${t("prf.pasos_video_ayuda")}</p><div class="pasos-zona" data-grupos="video,otros"></div>
      ${mas(campo("texto", "preset_cpu", (p.preset_cpu || {})[p.codec] || "", t("prf.preset_cpu"), {ayuda: t("prf.preset_cpu_ayuda"), ph: "medium"}))}`);
  modal(`<div class="prf-ed">${cabModal(p.id ? p.nombre : t("prf.nuevo"), t("prf.modal_sub2"))}
    <div class="prf-cuerpo"><nav class="prf-rail">${ETAPAS_PRF.map(([k, ic], n) => `<button class="prf-et" data-n="${n}" onclick="irEtapa(${n})"><span class="prf-num">${n + 1}</span><span><b>${t("prf.e_" + k)}</b><small class="prf-et-res" id="res-${k}"></small></span></button>`).join("")}<div class="prf-frase"><b>${t("prf.que_hara")}</b><p id="prf-frase"></p></div></nav>
    <div class="prf-paneles">${cuerpo}</div></div>
    <div class="modal-pie prf-pie"><button class="btn plano" onclick="cerrar()">${t("comun.cancelar")}</button><span class="hueco"></span>
      <button class="btn plano" id="prf-ant" onclick="irEtapa(ETAPA_PRF-1)">${t("prf.anterior")}</button><button class="btn plano" id="prf-sig" onclick="irEtapa(ETAPA_PRF+1)">${t("prf.siguiente")}</button>
      <button class="btn plano" onclick="probarPerfil()" title="${t("prb.ayuda")}">${ico("play")}<span>${t("prb.boton")}</span></button><button class="btn ascua" onclick="guardarPerfil()">${ico("ok")}<span>${t("comun.guardar")}</span></button></div></div>`);
  $("#modal .modal-caja")?.classList.add("ancha");
  document.getElementById("f_codec").onchange = () => { guardarQ(); temp.calidad = {}; pintarMotores(); ajustarCodec(); resumenEtapas(); };
  document.getElementById("f_contenedor").addEventListener("change", ajustarCodec);
  document.getElementById("f_modo").addEventListener("change", ajustarCodec);
  // canales y kbps solo cuando el resto de audios se convierte a un formato (copiar y el núcleo DTS no se recodifican)
  const verAudio = () => { const a = leer("audio"), conv = !["copiar", "nucleo"].includes(a);
    $("#f_audio_canales").closest(".campo").classList.toggle("oculto", !conv); $("#f_audio_kbps").closest(".campo").classList.toggle("oculto", !conv || a === "flac"); };
  document.getElementById("f_audio").addEventListener("change", verAudio); verAudio();
  // resolución a medida: una caja al lado del desplegable (alto en píxeles; el ancho sale solo manteniendo la proporción)
  const sa = document.getElementById("f_max_alto");
  sa.insertAdjacentHTML("afterend", `<input id="f_alto_otra" type="number" min="144" max="4320" step="2" class="oculto" placeholder="${t("prf.alto_px")}">`);
  sa.closest(".fila-c").classList.add("dos");
  sa.addEventListener("change", () => { const o = sa.value === "otra"; $("#f_alto_otra").classList.toggle("oculto", !o); if (o) $("#f_alto_otra").focus(); });
  ajustarCodec();
  $(".prf-paneles").addEventListener("input", resumenEtapas); $(".prf-paneles").addEventListener("change", resumenEtapas);
  temp.extras = JSON.parse(JSON.stringify(p.extras || []));
  pintarMotores();
  pintarPasos();
  irEtapa(0);
}
// el contenedor según el códec (WebM solo con AV1) y, sin recodificar, fuera lo que no aplica (motores, VMAF, filtros)
function ajustarCodec() {
  const c = leer("codec"), sel = $("#f_contenedor"), copia = c === "copiar";
  [...sel.options].forEach(o => o.disabled = !(CONT_OK[c] || CONT_OK.copiar).includes(o.value));
  // ProRes y DNxHR: la «calidad» es la variante; el resto no la tiene
  const vs = $("#f_variante"), vv = VARIANTES_PRF[c];
  if (vs) { const antes = vs.value || temp.variante; vs.innerHTML = (vv || []).map(x => `<option value="${esc(x)}">${t("var." + c + "_" + x)}</option>`).join("");
    if (vv) vs.value = vv.includes(antes) ? antes : vv[0]; vs.closest(".campo").classList.toggle("oculto", !vv); }
  const pro = PRO_PRF.includes(c);
  if (sel.selectedOptions[0]?.disabled) { sel.value = "mkv"; sel.dispatchEvent(new Event("change")); }
  const ay = sel.closest(".campo")?.querySelector(".ayuda");
  if (ay) ay.textContent = t(sel.value === "webm" ? "prf.contenedor_webm" : sel.value === "mp4" ? "prf.contenedor_mp4" : sel.value === "mov" ? "prf.contenedor_mov" : "prf.contenedor_ayuda");
  // VP9 no tiene codificador en NVIDIA ni AMD: esas filas se apagan solas
  marcarSinCodec(c);
  document.querySelectorAll('.prf-panel[data-p="calidad"] > *:not(.prf-panel-t), .pasos-zona[data-grupos="video,otros"], #f_bits10, #f_max_alto, #f_agrandar').forEach(e => (e.closest(".campo") || e).classList.toggle("oculto", copia));
  // códecs de edición y archivo: sin barra de calidad ni comprobación de tamaño (salen más grandes a propósito)
  document.querySelectorAll('.prf-panel[data-p="calidad"] .form:not(.prf-modo), .prf-panel[data-p="calidad"] .prf-mas').forEach(e => e.classList.toggle("oculto", copia || pro));
  const br = leer("modo") === "bitrate";
  document.querySelectorAll("#motores .q, #motores .qn").forEach(e => e.classList.toggle("invisible", pro || br));
  $("#f_kbps")?.closest(".campo").classList.toggle("oculto", !br);
  $(".prf-modo")?.classList.toggle("oculto", copia || pro);
  $("#f_bits10")?.closest(".campo").classList.toggle("oculto", copia || pro || c === "h264" || c === "mpeg2");
  const cal = $('.prf-panel[data-p="calidad"]'); let nota = $("#nota-copia");
  const txt = copia ? t("prf.copiar_nota") : pro ? t("prf.pro_nota") : "";
  if (txt && !nota) { nota = document.createElement("p"); nota.id = "nota-copia"; nota.className = "ayuda nota-pro"; cal.appendChild(nota); }
  if (nota) { if (txt) nota.textContent = txt; else nota.remove(); }
}
function irEtapa(n) {
  n = Math.max(0, Math.min(ETAPAS_PRF.length - 1, n)); ETAPA_PRF = n;
  document.querySelectorAll(".prf-panel").forEach((x, k) => x.classList.toggle("activo", k === n));
  document.querySelectorAll(".prf-et").forEach((x, k) => x.classList.toggle("activo", k === n));
  $("#prf-ant").disabled = n === 0; $("#prf-sig").classList.toggle("oculto", n === ETAPAS_PRF.length - 1);
  $(".prf-paneles").scrollTop = 0;
  resumenEtapas();
}
// una línea bajo cada etapa con lo que hay elegido: se ve el perfil entero sin abrir nada
function resumenEtapas() {
  const esp = leer("objetivo") === "espacio";
  if ($("#prf-control")) { $("#prf-control").hidden = esp; $("#prf-espacio").hidden = !esp; }
  const v = k => leer(k), b = k => leer(k, "bool"), pon = (k, x) => { const e = document.getElementById("res-" + k); if (e) e.textContent = x; };
  const cod = v("codec") === "copiar" ? t("prf.codec_copiar") : nomCodec(v("codec"), v("variante"));
  pon("basico", [cod, (v("contenedor") || "").toUpperCase(), v("codec") !== "copiar" && Number(v("max_alto")) ? v("max_alto") + "p" : "", !["copiar", "h264", "mpeg2", ...PRO_PRF].includes(v("codec")) && b("bits10") ? "10 bits" : ""].filter(Boolean).join(" · "));
  if (v("codec") === "copiar") pon("calidad", t("prf.no_aplica")); else if (PRO_PRF.includes(v("codec"))) pon("calidad", t("prf.k_sin_limite")); else pon("calidad", [PRF_MOT.filter(m => m.on).map(m => t("motor." + m.m)).join(" › "), b("vmaf") ? "VMAF " + (v("vmaf_gpu") || "") : t("prf.sin_vmaf")].filter(Boolean).join(" · "));
  const na = (temp.extras || []).filter(x => x.on !== false && grupoPaso(x.id) === "audio").length;
  pon("audio", [v("idiomas_audio") || t("prf.todos_idiomas"), na ? t(na === 1 ? "prf.un_paso" : "prf.n_pasos", {n: na}) : ""].filter(Boolean).join(" · "));
  const cs = [Number(v("c_min_alto")) ? "≥ " + v("c_min_alto") + "p" : "", Number(v("c_min_gb")) ? "> " + v("c_min_gb") + " GB" : "", v("c_solo_codecs"), v("c_excluir") ? "− " + v("c_excluir") : ""].filter(Boolean);
  pon("archivos", cs.length ? cs.join(" · ") : t("prf.todos_archivos"));
  const nv = (temp.extras || []).filter(x => x.on !== false && grupoPaso(x.id) !== "audio").length;
  const f = document.getElementById("prf-frase");
  if (f) f.textContent = frasePerfil({modo: v("modo"), kbps: v("kbps"), codec: v("codec"), variante: v("variante"), max_alto: v("max_alto") === "otra" ? $("#f_alto_otra")?.value : v("max_alto"), agrandar: b("agrandar"), contenedor: v("contenedor"), bits10: b("bits10"), motores: PRF_MOT.filter(m => m.on).map(m => m.m), vmaf: b("vmaf"), objetivo: v("objetivo"),
    vmaf_gpu: v("vmaf_gpu"), max_ratio: Number(v("max_ratio")) / 100, idiomas_audio: v("idiomas_audio"), condiciones: {min_dias: v("c_min_dias"), saltar_enlazados: b("c_saltar_enlazados"), solo_codecs: v("c_solo_codecs")}});
  pon("extras", [b("conservar_nombre") ? t("prf.mismo_nombre") : "", nv ? t(nv === 1 ? "prf.un_paso" : "prf.n_pasos", {n: nv}) : ""].filter(Boolean).join(" · ") || "—");
}
// ── pasos extra: se añaden con un clic, cada uno con su nombre, una frase y sus opciones a la vista.
// Los de audio dicen en una frase lo que van a hacer («Añade AC3 5.1 sacada de la mejor pista en castellano, si no hay ya una»).
const FORMATOS = [["truehd", "TrueHD"], ["dts-hd", "DTS-HD"], ["dts", "DTS"], ["eac3", "E-AC3"], ["ac3", "AC3"], ["aac", "AAC"], ["flac", "FLAC"], ["pcm", "PCM"], ["opus", "Opus"], ["mp3", "MP3"]];
const SFORMATOS = [["srt", "SRT"], ["ass", "ASS/SSA"], ["pgs", "PGS"], ["vobsub", "VobSub"], ["vtt", "WebVTT"], ["mov_text", "MP4 text"]];
const IDIOMAS_A = ["", "es", "en", "ja", "fr", "de", "it", "pt", "ca", "eu", "gl", "ko", "zh", "ru"];
// fichas de los pasos y recetas: las da el servidor (forjarr/pasos); la web solo las pinta
let CAT = null, PASOS = {}, REPETIBLES = new Set(), RECETAS = {}, GRUPO_DE = {};
async function cargarCatalogo() {
  if (CAT) return CAT;
  CAT = await api("/api/pasos");
  for (const f of CAT.pasos) { PASOS[f.id] = f.opciones; GRUPO_DE[f.id] = f.grupo; if (f.repetible) REPETIBLES.add(f.id); }
  RECETAS = CAT.recetas;
  return CAT;
}
const grupoPaso = id => GRUPO_DE[id] || "otros";
const nomIdioma = c => { if (!c) return t("paso.v_cualquiera"); try { return new Intl.DisplayNames([LANG], {type: "language"}).of(c).replace(/^./, m => m.toUpperCase()); } catch (e) { return c; } };
const nomFmt = f => (FORMATOS.find(x => x[0] === f) || [f, f])[1];
// las reglas guardadas antes («de»: texto libre; «codecs») pasan a botones sin cambiar lo que hacen
function migrarPaso(x) {
  if (x.de === undefined && x.codecs === undefined) return x;
  const fs = [], idi = []; let crit;
  for (const w of String(x.de ?? x.codecs ?? "").toLowerCase().split(/[,\s]+/).filter(Boolean)) {
    if (w === "primera" || w === "mejor") crit = w;
    else if (w === "todas") continue;
    else if (w === "dts") fs.push("dts", "dts-hd");
    else if (w === "dtshd" || w === "dts-hd") fs.push("dts-hd");
    else if (FORMATOS.some(f => f[0] === w)) fs.push(w);
    else idi.push(w);
  }
  const y = Object.assign({}, x, {formatos: [...new Set(fs)], idioma: idi[0] || ""});
  if (x.id === "audio_anadir") Object.assign(y, {criterio: crit || (idi.length || fs.length ? "primera" : "primera"), si_falta: false});
  delete y.de; delete y.codecs;
  return y;
}
function frasePaso(x) {
  const idi = x.idioma ? t("paso.f_en", {i: nomIdioma(x.idioma).toLowerCase()}) : "";
  const fs = (x.formatos || []).map(nomFmt).join(", ");
  const ch = {"2": "2.0", "6": "5.1", "8": "7.1"}[x.canales] || "";
  const fmt = x.a === "nucleo" ? t("paso.v_nucleo") : x.a === "copiar" ? t("paso.v_copiar") : (x.a || "").toUpperCase().replace("EAC3", "E-AC3") + (ch ? " " + ch : "");
  const vol = x.volumen ? " · " + t("paso.v_" + x.volumen).toLowerCase() : "";
  if (x.id === "audio_anadir") return t("paso.f_anadir", {f: fmt, de: t(x.criterio === "primera" ? "paso.f_primera" : "paso.f_mejor") + (fs ? " " + t("paso.f_de_fmt", {f: fs}) : "") + idi}) + vol + (x.si_falta ? " · " + t("paso.f_si_falta") : "");
  if (x.id === "audio_convertir") return t("paso.f_convertir", {p: (fs || t("paso.f_todas")) + idi, f: fmt}) + vol;
  if (x.id === "audio_quitar") return fs ? t("paso.f_quitar", {f: fs}) : t("paso.f_quitar_nada");
  if (x.id === "subs_quitar") { const sf = (x.formatos || []).map(f => (SFORMATOS.find(y => y[0] === f) || [f, f])[1]).join(", "); return sf ? t("paso.f_quitar", {f: sf}) : t("paso.f_quitar_nada"); }
  if (x.id === "subs_ordenar") return t("paso.f_subs_ordenar", {i: nomIdioma(x.idioma || "es")}) + (x.forzados ? " · " + t("paso.f_forzados") : "");
  if (x.id === "audio_ordenar" || x.id === "idioma_defecto") return t("paso.f_" + x.id, {i: nomIdioma(x.idioma || "es")});
  return t("paso." + x.id + "_ayuda");
}
function campoPaso(x, i, k, tp, def) {
  const v = x[k] ?? (Array.isArray(def) && tp !== "sel" ? def : tp === "sel" ? def[0] : def), set = `temp.extras[${i}].${k}`;
  if (tp === "fmt" || tp === "sfmt") return `<div class="chips-fmt">${(tp === "fmt" ? FORMATOS : SFORMATOS).map(([f, n]) => `<button type="button" class="chip-f ${(v || []).includes(f) ? "on" : ""}" onclick="togFmt(${i},'${f}')">${n}</button>`).join("")}</div>`;
  if (tp === "bool") return `<label class="check-mini"><input type="checkbox" ${v ? "checked" : ""} onchange="${set}=this.checked;pintarPasos()"><span>${t("paso.o_" + k)}</span></label>`;
  if (tp === "idi") return `<select onchange="${set}=this.value;pintarPasos()">${IDIOMAS_A.filter(c => c || !["audio_ordenar", "idioma_defecto", "subs_ordenar"].includes(x.id)).map(c => `<option value="${c}" ${v === c ? "selected" : ""}>${esc(nomIdioma(c))}</option>`).join("")}</select>`;
  if (tp === "sel") return `<select onchange="${set}=this.value;pintarPasos()">${def.map(o => `<option value="${o}" ${String(v) === o ? "selected" : ""}>${t("paso.v_" + (o || (k === "volumen" ? "vol_igual" : "igual")))}</option>`).join("")}</select>`;
  return `<input ${tp === "num" ? 'type="number"' : 'type="text" class="mono"'} value="${esc(v)}" placeholder="${esc(t("paso." + x.id + "_" + k + "_ph"))}" oninput="${set}=${tp === "num" ? "Number(this.value)" : "this.value"};this.closest('.paso-x').querySelector('.paso-frase').textContent=frasePaso(temp.extras[${i}])">`;
}
function togFmt(i, f) { const x = temp.extras[i], l = x.formatos || (x.formatos = []); const k = l.indexOf(f); k < 0 ? l.push(f) : l.splice(k, 1); pintarPasos(); }
function pintarPasos() {
  if (!CAT) return cargarCatalogo().then(pintarPasos);
  temp.extras = temp.extras.map(migrarPaso);
  const L = temp.extras, usados = new Set(L.map(x => x.id));
  document.querySelectorAll(".pasos-zona").forEach(zona => {
    const grupos = zona.dataset.grupos.split(","), mios = L.map((x, i) => [x, i]).filter(([x]) => grupos.includes(grupoPaso(x.id)));
    zona.innerHTML = (mios.length ? `<div class="pasos">${mios.map(([x, i]) => { const ops = PASOS[x.id] || [], anchos = ops.filter(o => o[1] === "fmt" || o[1] === "sfmt" || o[1] === "bool");
      return `<div class="paso-x ${x.on === false ? "apagado" : ""} ${anchos.length ? "ancho" : ""}">
        <div class="paso-txt"><label class="interruptor"><input type="checkbox" class="sw" ${x.on !== false ? "checked" : ""} onchange="temp.extras[${i}].on=this.checked;this.closest('.paso-x').classList.toggle('apagado',!this.checked);resumenEtapas()"><span><b>${t("paso." + x.id)}</b></span></label><small class="paso-frase">${esc(frasePaso(x))}</small></div>
        <div class="paso-opc">${ops.filter(o => !["fmt", "sfmt", "bool"].includes(o[1])).map(([k, tp, def]) => `<label class="paso-campo"><span>${t("paso.o_" + k)}</span>${campoPaso(x, i, k, tp, def)}</label>`).join("")}</div>
        <span class="flechas"><button class="btn btn-icono peq plano" ${mios[0][1] === i ? "disabled" : ""} onclick="moverPaso(${i},-1)" title="${t("prf.subir")}">${ico("arriba")}</button><button class="btn btn-icono peq plano" onclick="temp.extras.splice(${i},1);pintarPasos()" title="${t("comun.borrar")}">${ico("x")}</button></span>
        ${anchos.length ? `<div class="paso-ancho">${anchos.map(([k, tp, def]) => tp !== "bool" ? `<div class="paso-campo"><span>${t("paso.o_formatos_" + x.id)}</span>${campoPaso(x, i, k, tp, def)}</div>` : campoPaso(x, i, k, tp, def)).join("")}</div>` : ""}</div>`; }).join("")}</div>` : `<p class="pasos-vacio">${t("prf.sin_pasos")}</p>`) +
      `<div class="pasos-nuevos"><button type="button" class="btn plano anadir-paso" onclick="this.nextElementSibling.classList.toggle('oculto')">${ico("mas")}<span>${t(mios.length ? "prf.anadir_otro" : "prf.anadir_primero")}</span></button>
      <div class="pasos-menu oculto">${zona.dataset.recetas && Object.keys(RECETAS).some(k => grupos.includes(grupoPaso(RECETAS[k].id))) ? `<small class="pm-t">${t("prf.pm_recetas")}</small><div class="pm-rejilla">${Object.keys(RECETAS).filter(k => grupos.includes(grupoPaso(RECETAS[k].id))).map(k => `<button type="button" class="pm-op receta" onclick="anadirReceta('${k}')"><b>${ico("estrella")} ${t("receta." + k)}</b><small>${esc(t("receta." + k + "_ayuda"))}</small></button>`).join("")}</div>` : ""}
        <small class="pm-t">${t(zona.dataset.recetas ? "prf.pm_a_medida" : "prf.pm_pasos")}</small><div class="pm-rejilla">${CAT.pasos.filter(f => grupos.includes(f.grupo) && (f.repetible || !usados.has(f.id))).map(f => `<button type="button" class="pm-op ${f.avanzado ? "tenue-b" : ""}" onclick="anadirPaso('${f.id}')"><b>${t("paso." + f.id)}</b><small>${esc(t("paso." + f.id + "_ayuda"))}</small></button>`).join("")}</div></div></div>`;
  });
  if (typeof resumenEtapas === "function" && document.querySelector(".prf-ed")) resumenEtapas();
}
function anadirPaso(id) { const x = {id, on: true}; (PASOS[id] || []).forEach(([k, tp, def]) => x[k] = tp === "sel" ? def[0] : Array.isArray(def) ? [...def] : def); temp.extras.push(x); pintarPasos(); }
function anadirReceta(k) { temp.extras.push(Object.assign({on: true}, JSON.parse(JSON.stringify(RECETAS[k])))); pintarPasos(); }
function moverPaso(i, d) { const g = grupoPaso(temp.extras[i].id); let j = i + d; while (j >= 0 && j < temp.extras.length && grupoPaso(temp.extras[j].id) !== g) j += d; if (j < 0 || j >= temp.extras.length) return; [temp.extras[i], temp.extras[j]] = [temp.extras[j], temp.extras[i]]; pintarPasos(); }
// el perfil en una o dos frases normales: lo que va a pasar, sin siglas
const NOM_COD = {hevc: "HEVC", av1: "AV1", h264: "H.264", vp9: "VP9", prores: "ProRes", dnxhr: "DNxHR", ffv1: "FFV1", mpeg2: "MPEG-2"};
const nomCodec = (c, v) => (NOM_COD[c] || (c || "").toUpperCase()) + (VARIANTES_PRF[c] ? " " + (VARIANTES_PRF[c].includes(v) ? v : VARIANTES_PRF[c][0]).toUpperCase() : "");
const nomMotores = l => l.map(m => t("motor." + m)).join(" → ");
function frasePerfil(p) {
  const c = p.condiciones || {};
  if (p.codec === "copiar") return t("prf.fr_copiar", {c: (p.contenedor || "").toUpperCase()});
  const pro = PRO_PRF.includes(p.codec), mot = MOT_CODEC[p.codec] ? p.motores.filter(m => MOT_CODEC[p.codec].includes(m)) : p.motores;
  const r = [t("prf.fr_convierte", {f: [nomCodec(p.codec, p.variante), p.bits10 && !pro && !["h264", "mpeg2"].includes(p.codec) ? "10 bits" : ""].filter(Boolean).join(" "), c: (p.contenedor || "").toUpperCase(), m: mot.length ? nomMotores(mot) : "—"})];
  if (p.modo === "bitrate" && Number(p.kbps) && !pro) r.push(t("prf.fr_bitrate", {k: p.kbps}));
  if (Number(p.max_alto)) r.push(t(p.agrandar ? "prf.fr_alto_fijo" : "prf.fr_alto_max", {a: p.max_alto}));
  r.push(pro ? t("prf.fr_pro") : p.objetivo === "espacio" ? t("prf.fr_espacio") : p.vmaf ? t("prf.fr_seguro", {q: p.vmaf_gpu, p: Math.round((p.max_ratio || .85) * 100)}) : t("prf.fr_sin_vmaf", {p: Math.round((p.max_ratio || .85) * 100)}));
  r.push(p.idiomas_audio ? t("prf.fr_audios", {i: p.idiomas_audio}) : t("prf.fr_todos_audios"));
  if (Number(c.min_dias)) r.push(t("prf.fr_espera", {n: c.min_dias}));
  if (c.solo_codecs) r.push(t("prf.fr_solo", {c: c.solo_codecs}));
  if (c.saltar_enlazados) r.push(t("prf.fr_enlaces"));
  return r.join(" ");
}
function resumenCond(p) {
  const c = p.condiciones || {}, r = [];
  if (Number(c.min_gb)) r.push("> " + c.min_gb + " GB");
  if (Number(c.min_kbps)) r.push("> " + c.min_kbps + " kbps");
  if (Number(c.min_alto)) r.push("≥ " + c.min_alto + "p");
  if (Number(c.max_alto_src)) r.push("≤ " + c.max_alto_src + "p");
  if (Number(c.min_dias)) r.push("⏳ " + c.min_dias + " d");
  if (c.solo_codecs) r.push(c.solo_codecs);
  if (c.excluir) r.push("− " + c.excluir);
  if (c.saltar_enlazados) r.push("🔗✕");
  return r.join(" · ");
}
// ── nuevo perfil: se parte de una plantilla y se cambia lo que se quiera
const PLANTILLAS = {
  equilibrado: {codec: "hevc", bits10: true, contenedor: "mkv", audio: "copiar", vmaf: true, vmaf_gpu: 90, vmaf_cpu: 87, max_ratio: .85, prueba: true, a_cpu_si_falla: true},
  maximo: {codec: "av1", bits10: true, contenedor: "mkv", audio: "copiar", vmaf: true, vmaf_gpu: 90, vmaf_cpu: 88, max_ratio: .8, prueba: true, a_cpu_si_falla: true},
  espacio: {codec: "hevc", bits10: true, contenedor: "mkv", audio: "copiar", objetivo: "espacio", vmaf: false, max_ratio: 1, prueba: false, calidad_auto: false, a_cpu_si_falla: false},
  rapido: {codec: "hevc", bits10: true, contenedor: "mkv", audio: "copiar", vmaf: false, max_ratio: .9, prueba: false, a_cpu_si_falla: false, solo_gpu: true},
  compatible: {codec: "h264", bits10: false, contenedor: "mp4", audio: "aac", vmaf: true, vmaf_gpu: 90, vmaf_cpu: 88, max_ratio: .9, prueba: true, a_cpu_si_falla: true, extras: [{id: "estereo", on: true, kbps: 192}]},
  antiguo: {codec: "hevc", bits10: true, contenedor: "mkv", audio: "copiar", vmaf: true, vmaf_gpu: 88, vmaf_cpu: 86, max_ratio: .85, prueba: true, a_cpu_si_falla: true, extras: [{id: "desentrelazar", on: true}, {id: "ruido", on: true, nivel: "suave"}], condiciones: {max_alto_src: 576}},
  vacio: {codec: "hevc", bits10: true, contenedor: "mkv", audio: "copiar", vmaf: true, vmaf_gpu: 90, vmaf_cpu: 87, max_ratio: .85, prueba: true}};
function plantillasPerfil() {
  modal(cabModal(t("prf.nuevo"), t("plt.sub")) + `<div class="plantillas">${Object.keys(PLANTILLAS).map(k => `<button class="plantilla" onclick="usarPlantilla('${k}')"><b>${t("plt." + k)}</b><small>${t("plt." + k + "_ayuda")}</small></button>`).join("")}</div>`);
}
function usarPlantilla(k) {
  const b = JSON.parse(JSON.stringify(PLANTILLAS[k])), mot = b.solo_gpu ? MOTORES.filter(m => m !== "cpu") : [...MOTORES];
  delete b.solo_gpu;
  editarPerfil(Object.assign({id: 0, nombre: t("plt." + k), motores: mot, calidad: {}, vmaf_trozos: 3, idiomas_audio: "", idiomas_subs: "", conservar_nombre: true}, b));
}
const QMIN = 1, QMAX = 51;
// códecs que se pueden elegir; con qué contenedores van; cuáles son de edición/archivo y con qué motores cuenta cada uno
const CODECS_PRF = ["hevc", "av1", "h264", "vp9", "prores", "dnxhr", "ffv1", "mpeg2", "copiar"];
const CONT_OK = {hevc: ["mkv", "mp4", "mov", "ts"], h264: ["mkv", "mp4", "mov", "ts"], av1: ["mkv", "mp4", "webm"], vp9: ["mkv", "mp4", "webm"],
  prores: ["mov", "mkv"], dnxhr: ["mov", "mkv"], ffv1: ["mkv"], mpeg2: ["ts", "mkv", "mp4"], copiar: ["mkv", "mp4", "mov", "webm", "ts"]};
const PRO_PRF = ["prores", "dnxhr", "ffv1"];
const VARIANTES_PRF = {prores: ["hq", "proxy", "lt", "standard", "4444", "4444xq"], dnxhr: ["hq", "lb", "sq", "hqx", "444"]};
const MOT_CODEC = {vp9: ["qsv", "vaapi", "cpu"], prores: ["cpu"], dnxhr: ["cpu"], ffv1: ["cpu"], mpeg2: ["cpu"]};
function marcarSinCodec(c) {
  document.querySelectorAll("#motores .motor").forEach(m => { const mo = (m.querySelector(".qn")?.id || "").slice(2);
    m.classList.toggle("no-codec", !!MOT_CODEC[c] && !MOT_CODEC[c].includes(mo)); });
}
const DEF_Q = {hevc: {nvenc: 28, amf: 23, qsv: 24, vaapi: 24, cpu: 21}, av1: {nvenc: 32, amf: 30, qsv: 28, vaapi: 30, cpu: 30}, h264: {nvenc: 23, amf: 20, qsv: 22, vaapi: 22, cpu: 20}, vp9: {nvenc: 30, amf: 30, qsv: 28, vaapi: 30, cpu: 31}, mpeg2: {nvenc: 4, amf: 4, qsv: 4, vaapi: 4, cpu: 4},
  prores: {nvenc: 0, amf: 0, qsv: 0, vaapi: 0, cpu: 0}, dnxhr: {nvenc: 0, amf: 0, qsv: 0, vaapi: 0, cpu: 0}, ffv1: {nvenc: 0, amf: 0, qsv: 0, vaapi: 0, cpu: 0}};
function pintarMotores() {
  const cod = document.getElementById("f_codec")?.value || temp.codec;
  if (cod === "copiar") { $("#motores").innerHTML = ""; return; }      // sin recodificar no hay motores ni calidad
  $("#motores").innerHTML = PRF_MOT.map((x, i) => `<div class="motor ${x.on ? "" : "apagado"}">
    <span class="orden">${i + 1}</span>
    <label class="interruptor"><input type="checkbox" class="sw" ${x.on ? "checked" : ""} onchange="PRF_MOT[${i}].on=this.checked;this.closest('.motor').classList.toggle('apagado',!this.checked);resumenEtapas()"><span><b>${t("motor.n_" + x.m)}</b><small>${t("motor.d_" + x.m)}</small></span></label>
    <div class="q"><input type="range" min="${QMIN}" max="${QMAX}" step="1" value="${temp.calidad?.[x.m] ?? DEF_Q[cod][x.m]}" oninput="this.closest('.motor').querySelector('.qn').value=this.value" title="${t("prf.calidad_" + x.m)}"><div class="q-esc"><span>${t("prf.mas_calidad")}</span><span>${t("prf.mas_ahorro")}</span></div></div>
    <input type="number" class="qn" id="q_${x.m}" min="${QMIN}" max="${QMAX}" value="${temp.calidad?.[x.m] ?? DEF_Q[cod][x.m]}" oninput="this.closest('.motor').querySelector('input[type=range]').value=this.value" title="${t("prf.calidad_" + x.m)}">
    <span class="flechas"><button class="btn btn-icono peq plano" ${i ? "" : "disabled"} onclick="moverMotor(${i},-1)">${ico("arriba")}</button><button class="btn btn-icono peq plano" ${i < PRF_MOT.length - 1 ? "" : "disabled"} onclick="moverMotor(${i},1)">${ico("abajo")}</button></span></div>`).join("");
  marcarSinCodec(cod);
  if (document.querySelector(".prf-ed")) resumenEtapas();
}
function moverMotor(i, d) { const j = i + d; if (j < 0 || j >= PRF_MOT.length) return; guardarQ(); [PRF_MOT[i], PRF_MOT[j]] = [PRF_MOT[j], PRF_MOT[i]]; pintarMotores(); }
function guardarQ() { temp.calidad = temp.calidad || {}; MOTORES.forEach(m => { const e = document.getElementById("q_" + m); if (e) temp.calidad[m] = Number(e.value); }); }
function datosPerfil() {
  guardarQ();
  const codec = leer("codec");
  const d = {id: temp.id || undefined, nombre: leer("nombre") || t("prf.sin_nombre"), codec, contenedor: leer("contenedor"), audio: leer("audio"), bits10: leer("bits10", "bool"),
    modo: leer("modo"), kbps: leer("kbps", "numero"), audio_canales: leer("audio_canales") || "", audio_kbps: leer("audio_kbps", "numero"),
    variante: VARIANTES_PRF[codec] ? leer("variante") : undefined, agrandar: leer("agrandar", "bool"),
    max_alto: leer("max_alto") === "otra" ? Number($("#f_alto_otra")?.value || 0) : leer("max_alto", "numero"), motores: PRF_MOT.filter(x => x.on).map(x => x.m), calidad: temp.calidad, vmaf: leer("vmaf", "bool"), objetivo: leer("objetivo"),
    vmaf_gpu: leer("vmaf_gpu", "numero"), vmaf_cpu: leer("vmaf_cpu", "numero"), vmaf_trozos: leer("vmaf_trozos", "numero"),
    max_ratio: leer("max_ratio", "numero") / 100, a_cpu_si_falla: leer("a_cpu_si_falla", "bool"), prueba: leer("prueba", "bool"), calidad_auto: leer("calidad_auto", "bool"), recomprimir: leer("recomprimir", "bool"), etiqueta: leer("etiqueta", "bool"), conservar_nombre: leer("conservar_nombre", "bool"), conservar_fecha: leer("conservar_fecha", "bool"), dolby_vision: leer("dolby_vision"), revisar: leer("revisar", "bool"),
    idiomas_audio: leer("idiomas_audio") || "", idiomas_subs: leer("idiomas_subs") || "", quitar_comentarios: leer("quitar_comentarios", "bool"), quitar_subs: leer("quitar_subs", "bool"),
    preset_cpu: Object.assign({}, temp.preset_cpu || {}, leer("preset_cpu") ? {[codec]: leer("preset_cpu")} : {}),
    extras: temp.extras || [],
    condiciones: {min_gb: leer("c_min_gb", "numero"), min_kbps: leer("c_min_kbps", "numero"), min_dias: leer("c_min_dias", "numero"), min_alto: Number(leer("c_min_alto")), max_alto_src: Number(leer("c_max_alto_src")),
      solo_codecs: leer("c_solo_codecs").trim(), saltar_enlazados: leer("c_saltar_enlazados", "bool"), excluir: leer("c_excluir").trim()}};
  return d;
}
async function guardarPerfil() {
  const d = datosPerfil();
  if (!d.motores.length) return toast(t("prf.sin_motores"), "mal");
  await api("/api/perfiles", d); cerrar(); toast(t("comun.guardado")); VISTAS.perfiles();
}
// probar el perfil sin guardarlo: 15 s de un vídeo real, pistas de antes y después y lo que ocuparía
async function probarPerfil() {
  const d = datosPerfil();
  if (!d.motores.length) return toast(t("prf.sin_motores"), "mal");
  let caja = $("#prf-prueba");
  if (!caja) { caja = document.createElement("div"); caja.id = "prf-prueba"; $(".prf-ed").appendChild(caja); }
  caja.className = "prf-prueba abierta";
  const q = $("#prb-q")?.value || "";
  caja.innerHTML = `<div class="prb-cab"><b>${t("prb.titulo")}</b><label class="buscador">${ico("buscar")}<input id="prb-q" type="search" value="${esc(q)}" placeholder="${t("prb.buscar")}" onkeydown="if(event.key==='Enter')probarPerfil()"></label><button class="btn btn-icono plano peq" onclick="$('#prf-prueba').remove()">${ico("x")}</button></div><p class="tenue prb-espera"><span class="girando">${ico("refrescar")}</span> ${t("prb.probando")}</p>`;
  let r; try { r = await api("/api/perfiles/probar", {perfil: d, q}); } catch (e) { r = {ok: false, motivo: String(e)}; }
  const fila = x => `<tr class="${x.defecto ? "defecto" : ""}"><td>${t("prb.t_" + x.tipo)}</td><td><b>${esc((x.codec || "").toUpperCase())}</b>${x.perfil && x.tipo === "audio" ? ` <small class="tenue">${esc(x.perfil)}</small>` : ""}</td><td>${x.tipo === "video" ? (x.alto ? x.alto + "p" : "") : x.canales ? ({1: "1.0", 2: "2.0", 6: "5.1", 8: "7.1"}[x.canales] || x.canales) : ""}</td><td>${esc(x.idioma)}</td><td class="tenue">${esc(x.titulo)}${x.defecto ? ` <span class="chip">${t("prb.principal")}</span>` : ""}</td></tr>`;
  const tabla = (tit, l) => `<div><small class="prb-sub">${tit}</small><table class="prb-t">${l.map(fila).join("")}</table></div>`;
  caja.querySelector(".prb-espera").outerHTML = r.ok
    ? `<p class="prb-res"><b>${esc(r.archivo)}</b> · ${esc(r.motor.toUpperCase())} · ${r.estimado ? t("prb.ocuparia", {a: GB(r.size), d: GB(r.estimado), p: Math.round(r.estimado / r.size * 100)}) : t("prb.igual", {s: r.seg})}</p><div class="prb-dos">${tabla(t("prb.antes"), r.antes)}${tabla(t("prb.despues"), r.despues)}</div><details><summary class="tenue">${t("prb.comando")}</summary><pre>${esc(r.cmd.join(" "))}</pre></details>`
    : `<p class="mal-t">${esc(r.archivo ? r.archivo + ": " : "")}${esc(r.motivo || "")}</p>${r.cmd ? `<details><summary class="tenue">${t("prb.comando")}</summary><pre>${esc(r.cmd.join(" "))}</pre></details>` : ""}`;
}
async function borrarPerfil(id) { if (!await dialogo(t("prf.borrar_seguro"), {peligro: true})) return; await api(`/api/perfiles/${id}/borrar`, {}); VISTAS.perfiles(); }

/* ───────────── NODOS ───────────── */
let NODOS = [], BIBS = [];
VISTAS.nodos = async function () {
  [NODOS, BIBS] = await Promise.all([api("/api/nodos"), api("/api/bibliotecas")]);
  const caps = n => Object.entries(n.caps.codecs || {}).filter(([, ms]) => ms.length).map(([c, ms]) => `<span class="chip"><b>${NOM_COD[c] || c.toUpperCase()}</b>&nbsp;${ms.map(m => t("motor." + m)).join(" · ")}</span>`).join("");
  const resumenCfg = n => [t("nodos.r_gpu", {n: n.cfg.huecos_gpu}), t("nodos.r_cpu", {n: n.cfg.huecos_cpu}), n.cfg.horario ? t("nodos.r_horario", {h: n.cfg.horario}) : t("nodos.r_siempre"),
    (n.cfg.pausar_si || []).length ? t("nodos.r_pausa", {p: n.cfg.pausar_si.join(", ")}) : ""].filter(Boolean).join(" · ");
  $("#vista").innerHTML = `<div class="tarjetas">${NODOS.map(n => `<div class="tarjeta nodo">
    <div class="cab-tarjeta"><div class="titulo-ico"><span class="kpi-ico ${n.conectado ? "verde" : ""}">${ico(n.interno ? "nodos" : "cpu")}</span><div><b>${esc(n.nombre)}</b><small>${esc(n.ip || "")} · ${esc(n.caps.so || "")} · v${esc(n.version || "?")}</small></div></div>
      ${n.estado === "pendiente" ? `<span class="chip aviso">${t("nodos.pendiente")}</span>` : n.estado === "rechazado" ? `<span class="chip mal">${t("nodos.rechazado")}</span>` : `<span class="chip ${n.conectado ? "ok" : ""}"><span class="punto ${n.conectado ? "on" : ""}"></span>${n.conectado ? t("nodos.conectado") : t("nodos.hace", {t: dur(n.hace)})}</span>`}</div>
    <div class="hw">${esc((n.caps.gpus || []).filter(g => !g.startsWith("VAAPI")).join(" + ") || "—")} · ${n.caps.cpus || "?"} ${t("nodos.hilos")}</div>
    ${n.estado === "aceptado" && !n.al_dia ? avisoVersion(n) : ""}
    <div class="caps">${caps(n)}${n.caps.vmaf ? `<span class="chip ok">VMAF</span>` : `<span class="chip mal">${t("nodos.sin_vmaf")}</span>`}</div>
    ${n.estado === "pendiente" ? `<p class="ayuda">${t("nodos.pendiente_txt")}</p><div class="pie-tarjeta"><span></span><div class="grupo-btn"><button class="btn peligro" onclick="accionNodo('${n.id}','rechazar')">${ico("x")}<span>${t("nodos.rechazar")}</span></button><button class="btn ascua" onclick="accionNodo('${n.id}','aceptar')">${ico("ok")}<span>${t("nodos.aceptar")}</span></button></div></div>`
      : `<div class="pie-tarjeta"><small class="tenue">${esc(resumenCfg(n))}${n.interno ? " · " + t("nodos.interno") : ""}</small><div class="grupo-btn">
      <button class="btn btn-icono plano" title="${t("nodos.configurar")}" onclick="editarNodo('${n.id}')">${ico("ajustes")}</button>
      ${n.interno ? "" : `<button class="btn btn-icono plano peligro" title="${t("nodos.olvidar")}" onclick="accionNodo('${n.id}','borrar')">${ico("borrar")}</button>`}</div></div>`}
  </div>`).join("")}</div>
  <div class="tarjeta anadir-guia"><div class="t-cab"><div class="titulo-ico"><span class="kpi-ico azul">${ico("mas")}</span><div><b>${t("nodos.anadir")}</b><small>${t("nodos.anadir_texto")} ${t("nodos.paso3_txt")}</small></div></div></div>
    <div class="guia-cols">
      <div class="guia-col"><b>${ico("cpu")} Windows</b><p class="ayuda">${t("nodos.windows")}</p>
        <div class="con-boton"><input readonly class="mono" id="linea-win" value="irm ${esc(origenNodos())}/nodo.ps1 | iex"><button class="btn btn-icono" title="${t("comun.copiar")}" onclick="copiar('linea-win')">${ico("copiar")}</button></div></div>
      <div class="guia-col"><b>${ico("nodos")} Docker</b><p class="ayuda">${t("nodos.docker_ayuda")}</p>
        <div class="filtro-seg docker-seg"><button class="on" onclick="verDocker('run',this)">docker run</button><button onclick="verDocker('compose',this)">Docker Compose</button></div>
        <div class="con-boton"><textarea readonly class="mono" id="linea-docker" rows="4">${esc(lineaDocker("run"))}</textarea><button class="btn btn-icono" title="${t("comun.copiar")}" onclick="copiar('linea-docker')">${ico("copiar")}</button></div></div>
      <div class="guia-col"><b>${ico("subir")} ${t("nodos.remoto")}</b><p class="ayuda">${t("nodos.remoto_corto")}</p>
        <div class="vias">${VIAS.map(([v, icono, nombre, sub]) => `<button class="via" onclick="invitarNodo('${v}')"><span class="via-ico">${ico(icono)}</span><span><b>${nombre === "web" ? t("nodos.invitar_web") : nombre}</b><small>${t(sub)}</small></span></button>`).join("")}</div></div>
    </div></div>`;
};
const VIAS = [["tailscale", "nodos", "Tailscale", "nodos.via_ts"], ["headscale", "servidor", "Headscale", "nodos.via_hs"],
  ["wireguard", "candado", "WireGuard", "nodos.via_wg"], ["publica", "mundo", "web", "nodos.via_web"]];
// Abriendo la web en el propio servidor (localhost) las líneas de instalar llevarían 127.0.0.1, que en otro equipo no sirve
function origenNodos() {
  return /^(localhost|127\.|\[::1\])/.test(location.hostname) && EST?.lan ? EST.lan : location.origin;
}
function lineaDocker(tipo) {
  const srv = origenNodos();
  return tipo === "compose" ? `services:
  forjarr-node:
    image: ghcr.io/nemesbak/forjarr
    container_name: forjarr-node
    network_mode: host
    restart: unless-stopped
    environment:
      - FORJARR_MODE=node
      - FORJARR_SERVER=${srv}
    volumes:
      - /mnt/media:/mnt/media
    # solo con gráfica NVIDIA:
    runtime: nvidia` : `docker run -d --name forjarr-node --network host --restart unless-stopped \\
  -e FORJARR_MODE=node -e FORJARR_SERVER=${srv} \\
  --runtime=nvidia -v /mnt/media:/mnt/media ghcr.io/nemesbak/forjarr`;
}
function verDocker(tipo, b) {
  b.parentNode.querySelectorAll("button").forEach(x => x.classList.toggle("on", x === b));
  const a = $("#linea-docker"); a.value = lineaDocker(tipo); a.rows = tipo === "compose" ? 13 : 4;
}
async function invitarNodo(via) {
  const r = await api("/api/nodos/invitar", {via});
  if (r.error) return toast(r.error, "mal");
  if (via !== r.via) toast(t("nodos.sin_via", {via, otra: r.via}), "aviso");
  const [, icono, nombre] = VIAS.find(x => x[0] === r.via) || VIAS[3];
  const pasos = {tailscale: t("nodos.ts_pasos"), headscale: t("nodos.hs_pasos", {url: r.headscale || "https://tu-headscale"}), wireguard: t("nodos.wg_pasos")}[r.via] || t("nodos.web_pasos");
  modal(cabModal(nombre === "web" ? t("nodos.invitar_web") : nombre, t("nodos.remoto")) +
    `<div class="seccion"><p class="ayuda">${esc(pasos)}</p><div class="con-boton"><input readonly class="mono" id="linea-inv" value="${esc(r.linea)}"><button class="btn btn-icono" title="${t("comun.copiar")}" onclick="copiar('linea-inv')">${ico("copiar")}</button></div>
    <p class="ayuda">${ico("reloj")} ${t("nodos.invitacion_dura", {h: r.horas})}</p></div>
    <div class="pie-modal"><span></span><button class="btn ascua" onclick="cerrar()">${t("comun.listo")}</button></div>`);
  void icono;
}
function avisoVersion(n) {
  if (!n.auto) return `<p class="ayuda aviso-version">${ico("aviso")} ${t((n.caps.so || "").startsWith("Windows") ? "nodos.vieja_windows" : "nodos.vieja_docker")}</p>`;
  return `<div class="aviso-version"><span class="chip aviso">${t(n.drenando ? "nodos.actualiza_al_terminar" : "nodos.vieja_auto")}</span>
    <button class="btn plano" onclick="actualizarNodo('${n.id}')">${ico("subir")}<span>${t("nodos.actualizar_ya")}</span></button></div>`;
}
async function actualizarNodo(id) {
  const n = (EST.trabajos || []).filter(x => x.nodo === id).length;
  if (n && !await dialogo(t("nodos.actualizar_seguro", {n}), {si: t("nodos.actualizar_ya"), peligro: true})) return;
  await api(`/api/nodos/${id}`, {accion: "actualizar"}); toast(t("nodos.actualizando")); VISTAS.nodos();
}
async function accionNodo(id, a) { if (a === "borrar" && !await dialogo(t("nodos.olvidar_seguro"), {peligro: true, si: t("nodos.olvidar")})) return; await api(`/api/nodos/${id}`, {accion: a}); if (a === "aceptar") toast(t("nodos.aceptado")); VISTAS.nodos(); refrescar(); }
function editarNodo(id) {
  const n = NODOS.find(x => x.id === id), c = n.cfg;
  modal(cabModal(n.nombre, t("nodos.modal_sub")) +
    seccion(t("nodos.sec_trabajo"), `${campo("texto", "n_nombre", n.nombre, t("nodos.nombre"))}
      ${campo("numero", "n_huecos_gpu", c.huecos_gpu, t("nodos.huecos_gpu"))}
      ${campo("numero", "n_huecos_cpu", c.huecos_cpu, t("nodos.huecos_cpu"))}
      <div class="campo ancho"><label>${t("nodos.motores")}</label><div class="caps">${MOTORES.map(m => `<label class="pildora"><input type="checkbox" class="n_mot" value="${m}" ${!c.motores.length || c.motores.includes(m) ? "checked" : ""}><span>${t("motor." + m)}</span></label>`).join("")}</div></div>
      <div class="campo ancho"><label>${t("nodos.bibliotecas")}</label><div class="caps">${BIBS.map(b => `<label class="pildora"><input type="checkbox" class="n_bib" value="${b.id}" ${!c.bibliotecas.length || c.bibliotecas.includes(b.id) ? "checked" : ""}><span>${esc(b.nombre)}</span></label>`).join("") || `<span class="tenue">—</span>`}</div></div>`) +
    seccion(t("nodos.sec_cuando"), `${campo("texto", "n_horario", c.horario, t("nodos.horario"), {ph: "01:00-08:00", ayuda: t("nodos.horario_ayuda")})}
      ${campo("texto", "n_pausar_si", (c.pausar_si || []).join(", "), t("nodos.pausar_si"), {ph: "game.exe", ayuda: t("nodos.pausar_si_ayuda")})}
      ${campo("bool", "n_pausar_solo_gpu", c.pausar_solo_gpu, t("nodos.pausar_solo_gpu"), {ayuda: t("nodos.pausar_solo_gpu_ayuda")})}
      ${campo("bool", "n_ceder", c.ceder, t("nodos.ceder"), {ayuda: t("nodos.ceder_ayuda")})}
      ${campo("numero", "n_ceder_max_min", c.ceder_max_min ?? 30, t("nodos.ceder_max"), {ayuda: t("nodos.ceder_max_ayuda")})}
      ${campo("bool", "n_prioridad_baja", c.prioridad_baja, t("nodos.prioridad_baja"), {ayuda: t("nodos.prioridad_baja_ayuda")})}`) +
    seccion(t("nodos.sec_archivos"), `${campo("area", "n_rutas", (c.rutas || []).map(r => r.join(" => ")).join("\n"), t("nodos.rutas"), {ayuda: t("nodos.rutas_ayuda"), ph: "/mnt/user => Z:/", ancho: 1})}
      ${campo("bool", "n_salida_directa", c.salida_directa, t("nodos.salida_directa"), {ayuda: t("nodos.salida_directa_ayuda"), ancho: 1})}`) +
    pieModal(`guardarNodo('${id}')`));
}
async function guardarNodo(id) {
  const cfg = {huecos_gpu: leer("n_huecos_gpu", "numero"), huecos_cpu: leer("n_huecos_cpu", "numero"), horario: leer("n_horario").trim(),
    motores: [...document.querySelectorAll(".n_mot:checked")].map(c => c.value),
    bibliotecas: [...document.querySelectorAll(".n_bib:checked")].map(c => Number(c.value)),
    pausar_si: leer("n_pausar_si").split(",").map(s => s.trim()).filter(Boolean),
    rutas: leer("n_rutas").split("\n").map(l => l.split("=>").map(s => s.trim())).filter(r => r.length === 2 && r[0]),
    pausar_solo_gpu: leer("n_pausar_solo_gpu", "bool"), ceder: leer("n_ceder", "bool"), ceder_max_min: leer("n_ceder_max_min", "numero") ?? 30, prioridad_baja: leer("n_prioridad_baja", "bool"), salida_directa: leer("n_salida_directa", "bool")};
  if (cfg.motores.length === MOTORES.length) cfg.motores = [];
  if (cfg.bibliotecas.length === document.querySelectorAll(".n_bib").length) cfg.bibliotecas = [];
  await api(`/api/nodos/${id}`, {cfg, nombre: leer("n_nombre")}); cerrar(); toast(t("comun.guardado")); VISTAS.nodos();
}

/* ───────────── PLUGINS ───────────── */
const ICO_TIPO = {filtro: "buscar", integracion: "plugins", aviso: "actividad"};
VISTAS.plugins = async function () {
  let MODS;
  [PLUGINS, MODS] = await Promise.all([api("/api/plugins"), api("/api/modulos")]);
  $("#vista").innerHTML = `<div class="grupo"><div class="grupo-cab cab-con-botones"><div><h3>${t("mod.titulo")}</h3><p>${t("mod.ayuda")}</p></div>
      <div class="botones"><button class="btn plano peq" onclick="buscarModulos(this)">${ico("refrescar")}<span>${t("mod.buscar")}</span></button><button class="btn plano peq" onclick="instalarModulo()">${ico("mas")}<span>${t("mod.instalar")}</span></button></div></div>
    <div class="tarjetas">${MODS.map(m => `<div class="tarjeta plugin"><div class="cab-tarjeta"><div class="titulo-ico"><span class="kpi-ico ${m.origen === "serie" ? "azul" : "violeta"}">${ico(m.id === "audio" ? "actividad" : m.id === "video" ? "grafico" : "plugins")}</span>
        <div><b>${esc(t("mod.n_" + m.id) === "mod.n_" + m.id ? m.id : t("mod.n_" + m.id))} <span class="chip">v${esc(m.version)}</span></b><small>${esc(m.pasos.map(i => t("paso." + i)).join(" · "))}</small></div></div></div>
      <div class="pie-tarjeta"><small class="tenue">${t(m.origen === "serie" ? "mod.de_serie" : "mod.instalado")}${m.vetados.length ? " · " + t("mod.vetados", {v: m.vetados.join(", ")}) : ""}</small>
        ${m.anterior || m.origen !== "serie" ? `<button class="btn plano peq" onclick="volverModulo('${m.id}')">${t("mod.volver")}</button>` : ""}</div></div>`).join("")}</div></div>` + ["filtro", "integracion", "aviso"].map(g => `<div class="grupo"><div class="grupo-cab"><h3>${t("plg.tipo_" + g)}</h3><p>${t("plg.tipo_" + g + "_ayuda")}</p></div>
    <div class="tarjetas">${PLUGINS.filter(p => p.tipo === g).map(p => `<div class="tarjeta plugin">
      <div class="cab-tarjeta"><div class="titulo-ico"><span class="kpi-ico ${p.activo ? "azul" : ""}">${ico(ICO_TIPO[g])}</span><div><b>${esc(tn(p.nombre))}</b><small>${esc(tn(p.desc))}</small></div></div>
        ${g === "filtro" ? "" : `<label class="interruptor solo" title="${t("plg.activo")}"><input type="checkbox" class="sw" id="f_${p.id}__on" ${p.activo ? "checked" : ""} onchange="guardarPlugin('${p.id}')"></label>`}</div>
      ${(p.opciones || []).length ? `<details><summary>${t("plg.opciones")}</summary><div class="form">${p.opciones.map(o => campo(o.tipo === "lista" ? "texto" : o.tipo, p.id + "__" + o.k, p.opts[o.k], tn(o.label), o.tipo === "seleccion" ? {valores: o.valores} : {})).join("")}</div>
        <div class="pie-tarjeta"><small class="tenue">${p.origen === "usuario" ? t("plg.tuyo") : ""}</small><button class="btn ascua peq" onclick="guardarPlugin('${p.id}', true)">${t("comun.guardar")}</button></div></details>` : ""}
    </div>`).join("")}</div></div>`).join("") +
    `<div class="tarjeta"><div class="titulo-ico"><span class="kpi-ico violeta">${ico("terminal")}</span><div><b>${t("plg.crear")}</b><small>${t("plg.crear_texto")}</small></div></div><pre>${esc(`PLUGIN = {
    "id": "sin_cortos", "tipo": "filtro",
    "nombre": {"es": "Sin cortos", "en": "No shorts"},
    "opciones": [{"k": "min", "tipo": "numero", "def": 10,
                  "label": {"es": "Minutos", "en": "Minutes"}}],
}

def filtro(ruta, info, opts):
    if info["dur"] < opts["min"] * 60:
        return "dura menos de lo indicado"`)}</pre></div>`;
};
async function buscarModulos(b) {
  b.disabled = true;
  try { const r = await api("/api/modulos/revisar", {});
    toast(r.hecho.length ? r.hecho.map(x => `${x.id} ${x.version}: ${x.resultado === "ok" ? t("mod.ok") : x.resultado}`).join(" · ") : t("mod.al_dia"), r.hecho.some(x => x.resultado !== "ok") ? "mal" : "");
  } catch (e) { toast(t("mod.sin_red"), "mal"); }
  ir("plugins", true);
}
function instalarModulo() {
  modal(cabModal(t("mod.instalar"), t("mod.instalar_sub")) + `<div class="seccion"><div class="aviso-caja">${ico("aviso")}<span>${t("mod.aviso_ajeno")}</span></div>
    <div class="form">${campo("texto", "mod_url", "", t("mod.url"), {ph: "https://raw.githubusercontent.com/…/mi_paso.py", ancho: 1, ayuda: t("mod.url_ayuda")})}</div></div>
    <div class="modal-pie"><button class="btn plano" onclick="cerrar()">${t("comun.cancelar")}</button><button class="btn ascua" onclick="instalarModuloYa(this)">${ico("ok")}<span>${t("mod.probar_instalar")}</span></button></div>`);
}
async function instalarModuloYa(b) {
  b.disabled = true;
  const r = await api("/api/modulos/instalar", {url: leer("mod_url").trim()});
  b.disabled = false;
  if (!r.ok) return toast(t("mod.rechazado", {m: r.motivo}), "mal");
  cerrar(); CAT = null; toast(t("mod.instalado_ok")); ir("plugins", true);
}
async function volverModulo(id) {
  await api(`/api/modulos/${id}/volver`, {}); CAT = null; toast(t("mod.vuelto")); ir("plugins", true);
}
async function guardarPlugin(id, aviso) {
  const p = PLUGINS.find(x => x.id === id), opts = {};
  (p.opciones || []).forEach(o => { const v = leer(id + "__" + o.k, o.tipo === "bool" ? "bool" : o.tipo === "numero" ? "numero" : "texto"); opts[o.k] = v === undefined ? p.opts[o.k] : v; });
  const on = document.getElementById(`f_${id}__on`);
  await api(`/api/plugins/${id}`, {activo: on ? on.checked : p.activo, opts});
  p.activo = on ? on.checked : p.activo;
  if (aviso) toast(t("comun.guardado")); else toast(t(p.activo ? "plg.activado" : "plg.desactivado", {n: tn(p.nombre)}));
}

/* ───────────── AJUSTES ───────────── */
VISTAS.ajustes = async function () {
  const a = await api("/api/ajustes");
  $("#vista").innerHTML = `<div class="ajustes" id="aj">
    ${seccion(t("aj.sec_general"), `${campo("texto", "nombre", a.nombre, t("aj.nombre"))}
      ${campo("seleccion", "idioma", a.idioma, t("aj.idioma"), {valores: IDIOMAS.map(x => [x.codigo, x.nombre])})}
      ${campo("clave", "clave", a.clave, t("aj.clave"), {ayuda: t("aj.clave_ayuda"), ph: t("aj.sin_clave")})}
      ${campo("seleccion", "estilo_equipos", ESTILO.equipos, t("aj.estilo_equipos"), {valores: [["c", t("aj.estilo_c")], ["a", t("aj.estilo_a")], ["b", t("aj.estilo_b")]], ayuda: t("aj.estilo_panel_ayuda")})}`)}
    ${seccion(t("aj.sec_cola"), `${campo("seleccion", "orden", a.orden, t("aj.orden"), {valores: [["grande", t("aj.orden_grande")], ["pequeno", t("aj.orden_pequeno")], ["ruta", t("aj.orden_ruta")], ["antiguo", t("aj.orden_antiguo")]]})}
      ${campo("bool", "usar_papelera", !!a.papelera, t("aj.usar_papelera"), {ayuda: t("aj.usar_papelera_ayuda")})}
      <div id="aj-pap" class="${a.papelera ? "" : "oculto"}">${campo("texto", "papelera", a.papelera, t("aj.papelera"), {ayuda: t("aj.papelera_ayuda"), ph: "/mnt/user/forjarr-papelera"})}</div>
      ${campo("bool", "descomprimir", a.descomprimir !== false, t("aj.descomprimir"), {ayuda: t("aj.descomprimir_ayuda")})}
      ${campo("bool", "rar_borrar", a.rar_borrar !== false, t("aj.rar_borrar"))}`)}
    ${seccion(t("aj.sec_nodos"), `${campo("bool", "auto_aceptar", a.auto_aceptar, t("aj.auto_aceptar"), {ayuda: t("aj.auto_aceptar_ayuda")})}
      ${campo("bool", "nodo_interno", a.nodo_interno, t("aj.nodo_interno"), {ayuda: t("aj.nodo_interno_ayuda")})}
      ${campo("bool", "en_equipo", a.en_equipo !== false, t("aj.en_equipo"), {ayuda: t("aj.en_equipo_ayuda")})}`)}
    <details class="prf-mas aj-mas"><summary>${ico("chevron")}<span>${t("aj.mas")}</span></summary>
    ${seccion(t("aj.sec_fuera"), `${campo("texto", "url_publica", a.url_publica || "", t("aj.url_publica"), {ayuda: t("aj.url_publica_ayuda"), ph: "https://forjarr.midominio.com"})}
      ${campo("texto", "headscale_url", a.headscale_url || "", t("aj.headscale_url"), {ayuda: t("aj.headscale_url_ayuda"), ph: "https://headscale.midominio.com"})}`)}
    ${seccion(t("aj.sec_avanzado"), `${campo("numero", "max_intentos", a.max_intentos, t("aj.max_intentos"))}
      ${campo("numero", "caduca_nodo", a.caduca_nodo, t("aj.caduca_nodo"), {ayuda: t("aj.caduca_nodo_ayuda")})}
      ${campo("numero", "resumen_hora", a.resumen_hora, t("aj.resumen_hora"), {ayuda: t("aj.resumen_hora_ayuda")})}
      <div class="campo fila"><div class="fila-t"><label for="api-key">API</label><div class="ayuda">${t("aj.api_ayuda")}</div></div><div class="fila-c con-boton"><input readonly id="api-key" value="${esc(a.api_key)}" class="mono"><button class="btn btn-icono" title="${t("comun.copiar")}" onclick="copiar('api-key')">${ico("copiar")}</button></div></div>`)}
    </details>
    <div class="barra-guardar oculto" id="aj-barra"><span>${t("comun.sin_guardar")}</span><button class="btn plano" onclick="VISTAS.ajustes()">${t("comun.deshacer")}</button><button class="btn ascua" onclick="guardarAjustes()">${ico("ok")}<span>${t("comun.guardar")}</span></button></div></div>`;
  $("#f_usar_papelera").addEventListener("change", e => { $("#aj-pap").classList.toggle("oculto", !e.target.checked); if (e.target.checked) $("#f_papelera").focus(); });
  const ver = () => $("#aj-barra").classList.remove("oculto");
  $("#aj").addEventListener("input", ver); $("#aj").addEventListener("change", ver);
};
async function guardarAjustes() {
  const d = {};
  [["nombre"], ["idioma"], ["clave"], ["orden"], ["papelera"], ["max_intentos", "numero"], ["resumen_hora", "numero"], ["caduca_nodo", "numero"],
    ["url_publica"], ["descomprimir", "bool"], ["rar_borrar", "bool"], ["auto_aceptar", "bool"], ["nodo_interno", "bool"], ["en_equipo", "bool"], ["headscale_url"]].forEach(([k, tp]) => d[k] = leer(k, tp));
  if (!leer("usar_papelera", "bool")) d.papelera = "";
  else if (!d.papelera.trim()) { $("#f_papelera").focus(); return toast(t("aj.papelera_falta"), "mal"); }
  cambiarEstilo("equipos", leer("estilo_equipos"));
  await api("/api/ajustes", d); toast(t("comun.guardado")); $("#aj-barra")?.classList.add("oculto");
  if (d.idioma !== LANG) cambiarIdioma(d.idioma);
}

arrancar();

/* ───────────── efectos «gelatina» ─────────────
   Cuando la ventana cambia de tamaño y la rejilla recoloca las tarjetas, cada una se desliza a su sitio nuevo. */
(() => {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches || !Element.prototype.animate) return;
  // deslizamiento al recolocarse (técnica FLIP: se recuerda dónde estaba cada tarjeta y se anima el salto)
  // Mientras se arrastra el borde de la ventana no se anima nada (cada fotograma lanzaba otro salto y todo temblaba):
  // se pausan las transiciones y, cuando el tamaño se queda quieto, cada tarjeta se desliza UNA vez desde donde estaba.
  const sitio = new WeakMap();
  const pos = el => { const r = el.getBoundingClientRect(); return {x: r.left + scrollX, y: r.top + scrollY}; };
  const medir = animar => document.querySelectorAll("#vista .tarjeta").forEach(el => {
    const ahora = pos(el), antes = sitio.get(el);
    sitio.set(el, ahora);
    if (!animar || !antes) return;
    const dx = antes.x - ahora.x, dy = antes.y - ahora.y;
    if (Math.abs(dx) < 40 && Math.abs(dy) < 40) return;      // solo cuando salta de fila o columna
    el.getAnimations().forEach(a => a.cancel());
    el.animate([{transform: `translate(${dx}px, ${dy}px)`, opacity: .6}, {transform: "none", opacity: 1}],
      {duration: 420, easing: "cubic-bezier(.2,.8,.2,1)"});
  });
  let quieto = 0, ancho = innerWidth, alto = innerHeight;
  addEventListener("resize", () => {
    if (innerWidth === ancho && innerHeight === alto) return;   // barra del navegador del móvil, zoom sin cambio…
    ancho = innerWidth; alto = innerHeight;
    document.documentElement.classList.add("redimensionando");
    clearTimeout(quieto);
    quieto = setTimeout(() => { document.documentElement.classList.remove("redimensionando"); medir(true); }, 180);
  });
  // cuando cambia el contenido (otra pantalla, datos en directo) se apunta dónde está todo SIN animar: así al redimensionar
  // solo se desliza lo que mueve el cambio de tamaño, no lo que ya se había movido por otra cosa
  let apuntar = 0;
  new MutationObserver(() => { if (quieto && document.documentElement.classList.contains("redimensionando")) return;
    cancelAnimationFrame(apuntar); apuntar = requestAnimationFrame(() => medir(false)); })
    .observe(document.getElementById("vista"), {childList: true, subtree: true});
  requestAnimationFrame(() => medir(false));      // la primera pantalla ya está pintada cuando llega aquí
})();

// ── Archivos sueltos: arrastrar vídeos a la web, se convierten los primeros y se descargan
const SUB = [];            // subidas en marcha: {nombre, tam, sub, estado, error}
let SUELTOS_FIRMA = "";
VISTAS.sueltos = async function () {
  const [d, prf] = await Promise.all([api("/api/sueltos"), api("/api/perfiles")]);
  PERFILES = prf;
  $("#vista").innerHTML = `<div class="tarjeta zona-soltar" id="zona" onclick="$('#elegir').click()" tabindex="0" onkeydown="if(event.key==='Enter')$('#elegir').click()">
      ${ico("subir", "grande")}<b>${t("sueltos.suelta")}</b><span>${t("sueltos.suelta_txt")}</span>
      <input type="file" id="elegir" multiple accept="video/*,.mkv,.ts,.m2ts" class="oculto" onchange="subirArchivos(this.files);this.value=''">
    </div>
    <div class="barra-herr"><label class="tenue">${t("sueltos.perfil")}
      <select onchange="api('/api/sueltos/perfil',{perfil:Number(this.value)}).then(()=>toast(t('comun.guardado')))">${prf.map(p => `<option value="${p.id}" ${p.id === d.perfil ? "selected" : ""}>${esc(p.nombre)}</option>`).join("")}</select></label>
      <span class="tenue peque">${t("sueltos.donde", {carpeta: esc(d.carpeta)})}</span></div>
    <div id="subidas"></div>
    <div class="tarjeta sin-relleno" id="lista-sueltos"></div>`;
  pintarSubidas(); pintarSueltos(d);
};
function pintarSubidas() {
  const quedan = SUB.filter(s => s.estado === "espera" || s.estado === "subiendo");
  let b = $("#banda-subida");
  if (quedan.length) {
    if (!b) { b = document.createElement("div"); b.id = "banda-subida"; document.body.appendChild(b); }
    const tam = quedan.reduce((a, s) => a + s.tam, 0), sub = quedan.reduce((a, s) => a + s.sub, 0);
    b.innerHTML = `${ico("subir")}<span>${t("sueltos.banda", {n: quedan.length})}</span><b>${Math.round(sub / Math.max(tam, 1) * 100)}%</b><i style="width:${sub / Math.max(tam, 1) * 100}%"></i>`;
  } else if (b) b.remove();
  const el = $("#subidas"); if (!el) return;
  el.innerHTML = SUB.filter(s => s.estado !== "hecho").map(s => `<div class="subida"><div class="nom">${esc(s.nombre)}</div>
    <div class="progreso"><i style="width:${Math.round(s.sub / Math.max(s.tam, 1) * 100)}%"></i></div>
    <small>${s.error ? `<span class="error">${esc(s.error)}</span>` : s.estado === "espera" ? t("sueltos.en_espera") : `${GB(s.sub)} / ${GB(s.tam)}`}</small></div>`).join("");
}
function pintarSueltos(d) {
  const el = $("#lista-sueltos"); if (!el) return;
  SUELTOS_FIRMA = JSON.stringify(d.filas.map(f => [f.id, f.estado, f.pct, f.fase]));
  el.innerHTML = d.filas.length ? `<div class="tabla-scroll"><table class="cola"><thead><tr><th>${t("col.archivo")}</th><th>${t("col.estado")}</th>
    <th class="num">${t("ult.antes")}</th><th class="num">${t("ult.despues")}</th><th class="num">VMAF</th><th></th></tr></thead><tbody>${d.filas.map(f => {
      const nom = f.ruta.split(/[\\/]/).pop(), vivo = ["en_curso", "cambiando", "equipo", "troceando"].includes(f.estado);
      const est = vivo ? `<div class="progreso"><i style="width:${Math.round(f.pct || 0)}%"></i></div><small>${Math.round(f.pct || 0)} % · ${esc(f.nombre_nodo || f.nodo || "")}${f.motor ? " · " + esc(MOT[f.motor] || f.motor) : ""}</small>`
        : `<span class="chip ${ESTADO_CHIP[f.estado] || ""}">${t("estado1." + f.estado)}</span>${f.motivo ? `<small>${esc(f.motivo)}</small>` : ""}`;
      const acc = [!vivo && f.estado !== "pendiente" ? `<a class="btn btn-icono" href="/api/sueltos/descargar/${f.id}" title="${t("sueltos.descargar")}">${ico("bajar")}</a>` : "",
        ["ignorado", "saltado", "error"].includes(f.estado) ? `<button class="btn btn-icono" onclick="accionSuelto(${f.id},'forzar')" title="${t("sueltos.forzar")}">${ico("refrescar")}</button>` : "",
        !vivo ? `<button class="btn btn-icono peligro" onclick="accionSuelto(${f.id},'borrar')" title="${t("comun.borrar")}">${ico("borrar")}</button>` : ""].join("");
      return `<tr><td class="ruta"><div class="nom" title="${esc(nom)}">${esc(nom)}</div><small>${esc((f.codec || "?").toUpperCase())}${f.alto ? " · " + f.alto + "p" : ""}${f.dur ? " · " + dur(f.dur) : ""}</small>${chipsOpc(f.ajustes)}</td>
        <td class="estado-suelto">${est}</td><td class="num">${GB(f.size)}</td><td class="num">${f.nuevo ? `${GB(f.nuevo)}<small>${pct(f.nuevo, f.size)}</small>` : "—"}</td>
        <td class="num">${f.vmaf ? f.vmaf.toFixed(1) : "—"}</td><td class="acciones">${acc}</td></tr>`; }).join("")}</tbody></table></div>`
    : vacio("sueltos", t("sueltos.vacio"), t("sueltos.vacio_txt"));
}
function chipsOpc(aj) {
  if (!aj) return ""; try { aj = JSON.parse(aj); } catch (e) { return ""; }
  const c = [];
  if (aj.perfil) { const p = (PERFILES || []).find(x => String(x.id) === String(aj.perfil)); if (p) c.push(p.nombre); }
  if (aj.calidad) c.push(t("opc.cal_" + aj.calidad));
  if (aj.codec) c.push(aj.codec.toUpperCase());
  if (aj.alto) c.push(aj.alto === "0" ? t("opc.original") : aj.alto + "p");
  if (aj.nodo) { const n = (EST?.nodos || []).find(x => x.id === aj.nodo); c.push(n ? n.nombre : aj.nodo); }
  if (aj.motor) c.push(aj.motor === "gpu" ? "GPU" : MOT[aj.motor] || aj.motor);
  if (aj.siempre) c.push(t("opc.siempre_corto"));
  return c.length ? `<div class="chips-opc">${c.map(x => `<span class="chip">${esc(x)}</span>`).join("")}</div>` : "";
}
async function refrescarSueltos() { const d = await api("/api/sueltos").catch(() => null);
  if (d && VISTA === "sueltos" && JSON.stringify(d.filas.map(f => [f.id, f.estado, f.pct, f.fase])) !== SUELTOS_FIRMA) pintarSueltos(d); }
async function accionSuelto(id, a) { if (a === "borrar" && !await dialogo(t("sueltos.borrar_seguro"), {peligro: true})) return;
  await api(`/api/sueltos/${id}/${a}`, {}); refrescarSueltos(); }
let SUBIENDO = false;
// Al soltar o elegir vídeos: ventana para decidir cómo se convierten (se recuerda la última elección)
function pedirAvisos() { if ("Notification" in window && Notification.permission === "default") Notification.requestPermission(); }
async function subirArchivos(lista) {
  pedirAvisos(); lista = [...lista]; if (!lista.length) return;
  const [prf, nodos] = await Promise.all([api("/api/perfiles"), api("/api/nodos")]);
  const o = JSON.parse(localStorage.forjarrOpc || "{}");
  const op = (v, txt, sel) => `<option value="${esc(v)}" ${String(sel ?? "") === String(v) ? "selected" : ""}>${esc(txt)}</option>`;
  const eq = nodos.filter(n => n.estado === "aceptado");
  const motores = [...new Set(eq.flatMap(n => Object.values(n.caps.codecs || {}).flat()))];
  const tot = lista.reduce((a, f) => a + f.size, 0);
  const ok = await new Promise(res => {
    modal(`<div class="modal-cab"><div><h3>${t("opc.titulo", {n: lista.length})}</h3><p>${esc(lista.length === 1 ? lista[0].name : lista.map(f => f.name).slice(0, 3).join(" · ") + (lista.length > 3 ? " …" : ""))} · ${GB(tot)}</p></div>
      <button class="btn btn-icono plano" onclick="cerrar()">${ico("x")}</button></div>
      <div class="form">
        <div class="campo"><label>${t("opc.perfil")}</label><select id="o_perfil">${op("", t("opc.el_de_sueltos"), o.perfil)}${prf.map(p => op(p.id, p.nombre, o.perfil)).join("")}</select></div>
        <div class="campo"><label>${t("opc.calidad")}</label><select id="o_calidad">${["", "maxima", "alta", "normal", "pequeno", "minimo"].map(k => op(k, t("opc.cal_" + (k || "perfil")), o.calidad)).join("")}</select></div>
        <div class="campo"><label>${t("opc.codec")}</label><select id="o_codec">${op("", t("opc.del_perfil"), o.codec)}${op("hevc", "HEVC (H.265)", o.codec)}${op("av1", "AV1", o.codec)}${op("h264", "H.264", o.codec)}</select></div>
        <div class="campo"><label>${t("opc.alto")}</label><select id="o_alto">${op("", t("opc.del_perfil"), o.alto)}${op("0", t("opc.original"), o.alto)}${["2160", "1080", "720", "480"].map(h => op(h, h + "p", o.alto)).join("")}</select></div>
        <div class="campo"><label>${t("opc.equipo")}</label><select id="o_nodo">${op("", t("opc.cualquiera"), o.nodo)}${eq.map(n => op(n.id, n.nombre + (n.conectado ? "" : " · " + t("nodos.desconectado")), o.nodo)).join("")}</select></div>
        <div class="campo"><label>${t("opc.motor")}</label><select id="o_motor">${op("", t("opc.cualquiera"), o.motor)}${op("gpu", t("opc.gpu"), o.motor)}${motores.map(m => op(m, MOT[m] || m, o.motor)).join("")}</select></div>
        <div class="campo interruptor-campo ancho"><label class="interruptor"><input type="checkbox" class="sw" id="o_siempre" ${o.siempre ? "checked" : ""}><span>${t("opc.siempre")}</span></label><div class="ayuda">${t("opc.siempre_txt")}</div></div>
      </div>
      <div class="modal-pie"><button class="btn" id="o_no">${t("comun.cancelar")}</button><button class="btn ascua" id="o_si">${ico("subir")}<span>${t("opc.subir")}</span></button></div>`);
    $("#o_no").onclick = () => { cerrar(); res(false); };
    $("#o_si").onclick = () => { cerrar(); res(true); };
    const vigila = new MutationObserver(() => { if ($("#modal").classList.contains("oculto")) { vigila.disconnect(); res(false); } });
    vigila.observe($("#modal"), {attributes: true, attributeFilter: ["class"]});
  });
  if (!ok) return;
  const opc = {perfil: $("#o_perfil").value, calidad: $("#o_calidad").value, codec: $("#o_codec").value, alto: $("#o_alto").value,
               nodo: $("#o_nodo").value, motor: $("#o_motor").value, siempre: $("#o_siempre").checked};
  localStorage.forjarrOpc = JSON.stringify(opc);
  for (const f of lista) SUB.push({archivo: f, nombre: f.name, tam: f.size, sub: 0, estado: "espera", opc});
  if (location.hash !== "#sueltos") location.hash = "sueltos"; else pintarSubidas();
  if (!SUBIENDO) siguienteSubida();
}
function siguienteSubida() {
  const s = SUB.find(x => x.estado === "espera"); SUBIENDO = !!s; if (!s) return;
  s.estado = "subiendo";
  const x = new XMLHttpRequest();
  x.open("PUT", "/api/sueltos/subir?nombre=" + encodeURIComponent(s.nombre) + "&opc=" + encodeURIComponent(JSON.stringify(s.opc || {})));
  x.upload.onprogress = e => { s.sub = e.loaded; pintarSubidas(); };
  x.onload = () => { let j = {}; try { j = JSON.parse(x.responseText); } catch (e) {}
    if (x.status === 200 && j.ok) { s.estado = "hecho"; toast(t("sueltos.subido", {nombre: s.nombre}) + (j.estado === "ignorado" ? " · " + j.motivo : "")); }
    else { s.estado = "fallo"; s.error = j.error || "HTTP " + x.status; }
    s.archivo = null; pintarSubidas(); refrescarSueltos(); siguienteSubida(); };
  x.onerror = () => { s.estado = "fallo"; s.error = t("sueltos.cortado"); s.archivo = null; pintarSubidas(); siguienteSubida(); };
  x.send(s.archivo);
}
// soltar en cualquier parte de la página
(() => {
  let cuenta = 0;
  const hayArchivos = e => [...(e.dataTransfer?.types || [])].includes("Files");
  addEventListener("dragenter", e => { if (!hayArchivos(e)) return; cuenta++; document.body.classList.add("soltando"); });
  addEventListener("dragleave", e => { if (!hayArchivos(e)) return; if (--cuenta <= 0) { cuenta = 0; document.body.classList.remove("soltando"); } });
  addEventListener("dragover", e => { if (hayArchivos(e)) e.preventDefault(); });
  addEventListener("drop", e => { if (!hayArchivos(e)) return; e.preventDefault(); cuenta = 0; document.body.classList.remove("soltando");
    if ($("#app").classList.contains("oculto")) return;
    const v = [...e.dataTransfer.files].filter(f => /\.(mkv|mp4|m4v|avi|mov|ts|m2ts|wmv|mpg|mpeg|webm|flv)$/i.test(f.name));
    if (!v.length) return toast(t("sueltos.no_video"), "mal");
    subirArchivos(v); });
  addEventListener("beforeunload", e => { if (SUBIENDO) { e.preventDefault(); e.returnValue = ""; } });
})();

// ── Salud y estadísticas por biblioteca
async function comprobarSalud(id, a_fondo = false, todo = false) {
  await api(`/api/bibliotecas/${id}/salud`, {a_fondo, todo}); toast(t("salud.lanzada")); setTimeout(() => VISTA === "bibliotecas" && VISTAS.bibliotecas(), 1500); }
async function pararSalud(id) { await api(`/api/bibliotecas/${id}/salud_parar`, {}); toast(t("salud.parada")); }
async function verEstadisticas(id, nombre) {
  const e = await api(`/api/bibliotecas/${id}/estadisticas`);
  const COL = {HEVC: "var(--ok)", AV1: "var(--violeta)", H264: "var(--aviso)", ok: "var(--ok)", mal: "var(--mal)", sin: "var(--borde2)"};
  const bloque = (titulo, lista, nom = x => x) => `<div class="est-bloque"><b>${esc(titulo)}</b>${lista.slice(0, 8).map(x => `<div class="est-fila">
      <span>${esc(x.k === "?" ? t("est.sin_datos") : nom(x.k))}</span><div class="progreso"><i style="width:${x.n / Math.max(e.total, 1) * 100}%;background:${COL[x.k] || "var(--primario)"}"></i></div>
      <small>${num(x.n)} · ${GB(x.gb * 1e9)}</small></div>`).join("") || `<small class="tenue">—</small>`}</div>`;
  const c = e.comprobando;
  modal(`${cabModal(t("est.titulo") + " · " + nombre, t("est.sub", {n: num(e.total), gb: GB(e.gb * 1e9), ahorro: GB(e.ahorro_gb * 1e9)}))}
    <div class="est-rejilla">${bloque(t("est.codec"), e.codec)}${bloque(t("est.resolucion"), e.resolucion)}${bloque(t("est.hdr"), e.hdr)}
      ${bloque(t("est.contenedor"), e.contenedor, k => k.toUpperCase())}${bloque(t("est.salud"), e.salud, k => t("salud." + k))}</div>
    ${e.rotos.length ? `<div class="seccion"><div class="seccion-t">${t("salud.rotos", {n: num(e.rotos.length)})}</div><div class="rotos">${e.rotos.map(r =>
      `<div><span class="mono" title="${esc(r.ruta)}">${esc(r.ruta.split(/[\\/]/).pop())}</span><small>${esc(r.msg || "")}</small></div>`).join("")}</div></div>` : ""}
    ${(e.forzados || []).length ? `<div class="seccion"><div class="seccion-t" title="${t("est.forzados_txt")}">${t("est.forzados", {n: num(e.forzados.length)})}</div><div class="rotos">${e.forzados.map(r =>
      `<div><span class="mono" title="${esc(r)}">${esc(r.split(/[\\/]/).pop())}</span></div>`).join("")}</div></div>` : ""}
    <div class="modal-pie">${c ? `<span class="tenue">${t("salud.en_curso", {n: num(c.hechos), total: num(c.total), mal: num(c.mal)})}</span>
      <button class="btn peligro" onclick="pararSalud(${id});cerrar()">${ico("pausa")}<span>${t("salud.parar")}</span></button>`
      : `<button class="btn" onclick="comprobarSalud(${id},false,true);cerrar()" title="${t("salud.todo_txt")}">${ico("refrescar")}<span>${t("salud.todo")}</span></button>
      <button class="btn" onclick="comprobarSalud(${id},true);cerrar()" title="${t("salud.a_fondo_txt")}">${ico("buscar")}<span>${t("salud.a_fondo")}</span></button>
      <button class="btn ascua" onclick="comprobarSalud(${id});cerrar()" title="${t("salud.rapida_txt")}">${ico("salud")}<span>${t("salud.comprobar")}</span></button>`}</div>`);
}

// ── Desplegables propios: cada <select> se queda (oculto) como fuente de verdad y encima va un botón con su lista.
// Funciona con todos los que se pinten (MutationObserver), con teclado y dentro de ventanas.
(() => {
  const listos = new WeakMap();   // select -> botón
  let abierto = null;
  const texto = s => s.selectedOptions[0]?.textContent || "—";
  function cerrarLista() { if (!abierto) return; abierto.lista.remove(); abierto.btn.setAttribute("aria-expanded", "false"); abierto = null; }
  function abrir(sel, btn) {
    cerrarLista();
    const lista = document.createElement("div"); lista.className = "sel-lista"; lista.setAttribute("role", "listbox");
    lista.innerHTML = [...sel.options].map((o, i) => `<div class="sel-op ${o.selected ? "sel-activa" : ""} ${o.disabled ? "sel-off" : ""}" role="option" data-i="${i}" aria-selected="${o.selected}">
      <span>${esc(o.textContent)}</span>${o.selected ? ico("check") : ""}</div>`).join("");
    document.body.appendChild(lista);
    const r = btn.getBoundingClientRect(), alto = Math.min(lista.scrollHeight, 320), abajo = innerHeight - r.bottom > alto + 12 || r.top < alto + 12;
    Object.assign(lista.style, {left: r.left + "px", minWidth: r.width + "px", top: (abajo ? r.bottom + 6 : r.top - alto - 6) + "px", maxHeight: alto + "px"});
    lista.classList.add(abajo ? "abajo" : "arriba");
    abierto = {sel, btn, lista, foco: sel.selectedIndex};
    btn.setAttribute("aria-expanded", "true");
    lista.querySelector(".sel-activa")?.scrollIntoView({block: "nearest"});
    lista.addEventListener("mousedown", e => e.preventDefault());
    lista.addEventListener("click", e => { const op = e.target.closest(".sel-op"); if (!op || op.classList.contains("sel-off")) return; elegir(sel, +op.dataset.i); cerrarLista(); btn.focus(); });
  }
  function elegir(sel, i) {
    if (sel.selectedIndex === i) return;
    sel.selectedIndex = i; refrescarSel(sel);
    sel.dispatchEvent(new Event("input", {bubbles: true})); sel.dispatchEvent(new Event("change", {bubbles: true}));
  }
  function marcar(i) {
    const ops = abierto.lista.querySelectorAll(".sel-op"); if (!ops.length) return;
    abierto.foco = Math.max(0, Math.min(ops.length - 1, i));
    ops.forEach((o, k) => o.classList.toggle("sel-foco", k === abierto.foco)); ops[abierto.foco].scrollIntoView({block: "nearest"});
  }
  function refrescarSel(sel) { const b = listos.get(sel); if (b) { b.querySelector("span").textContent = texto(sel); b.disabled = sel.disabled; } }
  function mejorar(sel) {
    if (listos.has(sel) || sel.multiple || sel.closest(".sin-sel")) return;
    const btn = document.createElement("button"); btn.type = "button"; btn.className = "sel-btn"; btn.setAttribute("aria-haspopup", "listbox"); btn.setAttribute("aria-expanded", "false");
    btn.innerHTML = `<span></span>${ico("chevron")}`;
    if (sel.id) btn.dataset.para = sel.id;
    sel.classList.add("sel-nativo"); sel.tabIndex = -1; sel.after(btn); listos.set(sel, btn); refrescarSel(sel);
    btn.addEventListener("click", () => abierto?.sel === sel ? cerrarLista() : abrir(sel, btn));
    btn.addEventListener("keydown", e => {
      if (!abierto || abierto.sel !== sel) {
        if (["ArrowDown", "ArrowUp", "Enter", " "].includes(e.key)) { e.preventDefault(); abrir(sel, btn); marcar(sel.selectedIndex); }
        return;
      }
      if (e.key === "ArrowDown") { e.preventDefault(); marcar(abierto.foco + 1); }
      else if (e.key === "ArrowUp") { e.preventDefault(); marcar(abierto.foco - 1); }
      else if (e.key === "Enter" || e.key === " ") { e.preventDefault(); elegir(sel, abierto.foco); cerrarLista(); }
      else if (e.key === "Escape" || e.key === "Tab") { e.stopPropagation(); cerrarLista(); }
    });
    sel.addEventListener("change", () => refrescarSel(sel));
  }
  // pinchar el nombre del campo (<label for> o <label> que lo envuelve) abría el desplegable nativo: abre el nuestro
  document.addEventListener("click", e => {
    const lb = e.target.closest("label"); if (!lb || e.target.closest(".sel-btn")) return;
    const sel = lb.control; if (!sel || sel.tagName !== "SELECT" || !listos.has(sel)) return;
    e.preventDefault(); const b = listos.get(sel); b.focus(); abrir(sel, b);
  }, true);
  const todos = root => root.querySelectorAll?.("select").forEach(mejorar);
  new MutationObserver(ms => { for (const m of ms) for (const n of m.addedNodes) if (n.nodeType === 1) { if (n.tagName === "SELECT") mejorar(n); else todos(n); } })
    .observe(document.body, {childList: true, subtree: true});
  todos(document);
  // por si el código cambia el valor sin avisar (sel.value = …)
  setInterval(() => document.querySelectorAll("select.sel-nativo").forEach(refrescarSel), 700);
  addEventListener("mousedown", e => { if (abierto && !abierto.lista.contains(e.target) && e.target.closest(".sel-btn") !== abierto.btn) cerrarLista(); }, true);
  addEventListener("scroll", e => { if (abierto && !abierto.lista.contains(e.target)) cerrarLista(); }, true);
  addEventListener("resize", cerrarLista);
})();

// ── gráfica diminuta bajo cada cifra (últimos 14 días)
function chispa(v, color) {
  if (v.length < 2) return "";
  const max = Math.max(1, ...v), w = 96, h = 30, pts = v.map((x, i) => `${(i / (v.length - 1) * w).toFixed(1)},${(h - 2 - x / max * (h - 4)).toFixed(1)}`);
  return `<svg class="chispa" viewBox="0 0 ${w} ${h}" style="--c:var(--${color})" aria-hidden="true"><polygon points="0,${h} ${pts.join(" ")} ${w},${h}"/><polyline points="${pts.join(" ")}"/></svg>`;
}
// ── mapa de actividad: 7 días × 24 horas, más intenso cuanto más se convirtió
function mapaActividad(m) {
  if (!m || !m.length) return `<p class="tenue">${t("panel.sin_datos")}</p>`;
  const max = Math.max(1, ...m.flat()), dias = t("panel.dias_sem").split(",");
  return `<div class="mapa">${m.map((fila, d) => `<span class="mapa-dia">${esc(dias[d] || "")}</span>${fila.map((v, h) => `<i class="clicable" onclick="horarioDesde(${h})" title="${esc(dias[d])} ${h}:00 · ${v} · ${esc(t("panel.mapa_clic"))}" style="--a:${v ? .15 + v / max * .85 : 0}"></i>`).join("")}`).join("")}
    <span></span>${[0, 6, 12, 18].map(h => `<small style="grid-column:${h + 2}/span 6">${h}h</small>`).join("")}</div>`;
}
// ── ficha de un archivo: antes y después, y comparador de fotogramas
async function ficha(id) {
  const r = await api(`/api/archivo?id=${id}`); if (!r.id) return;
  const i = r.info || {}, ok = r.estado === "hecho" && r.nuevo, nv = r.nuevo && (ok || r.estado === "revisar"), nodo = (EST.nodos.find(n => n.id === r.nodo) || {}).nombre || r.nodo || "—";
  const fila = (k, a, d) => `<tr><td class="tenue">${k}</td><td class="num">${a}</td><td class="num">${d}</td></tr>`;
  modal(`<div class="ficha"><div class="t-cab"><div class="lista-txt"><h3>${esc(tituloDe(r.original || r.ruta))}</h3><small class="tenue mono">${esc((r.ruta || "").split(/[\\/]/).pop())}</small></div><button class="btn btn-icono" onclick="cerrar()">${ico("x")}</button></div>
    <div class="ficha-chips"><span class="chip ${ESTADO_CHIP[r.estado] || ""}">${t("estado1." + r.estado)}</span>${r.motor ? `<span class="chip">${esc(nodo)} · ${MOT[r.motor] || esc(r.motor)}</span>` : ""}${r.vmaf ? `<span class="chip ok">VMAF ${r.vmaf.toFixed(1)}</span>` : ""}${r.seg ? `<span class="chip">${durCorta(r.seg)}</span>` : ""}${i.hdr ? `<span class="chip">HDR</span>` : ""}${i.dv ? `<span class="chip">Dolby Vision</span>` : ""}</div>
    ${ok ? `<div class="comparador" id="cmp" style="--x:50%"><img src="/api/foto/${r.id}/a" alt="" onerror="this.closest('.comparador').remove()"><img class="despues" src="/api/foto/${r.id}/d" alt=""><span class="et izq">${t("panel.antes")}</span><span class="et der">${t("panel.ahora")}</span><input type="range" min="0" max="100" value="50" aria-label="${t("ficha.comparar")}" oninput="this.parentNode.style.setProperty('--x', this.value + '%')"></div>` : ""}
    <table class="ficha-tabla"><thead><tr><th></th><th class="num">${t("panel.antes")}</th><th class="num">${t("panel.ahora")}</th></tr></thead><tbody>
      ${fila(t("ficha.tamano"), GB(r.size), nv ? `${GB(r.nuevo)} <small class="ok-t">−${Math.round((1 - r.nuevo / r.size) * 100)} %</small>` : "—")}
      ${fila(t("ficha.codec"), esc((i.codec || "?").toUpperCase()), ok ? esc((r.codec || "").toUpperCase()) : "—")}
      ${fila(t("ficha.resolucion"), i.width ? `${i.width}×${i.height}` : "—", ok ? (i.width ? `${i.width}×${i.height}` : "—") : "—")}
      ${fila(t("ficha.bitrate"), i.kbps ? num(i.kbps) + " kbps" : "—", nv && i.dur ? num(Math.round(r.nuevo * 8 / i.dur / 1000)) + " kbps" : "—")}
      ${fila(t("ficha.pistas"), `${i.audios || 0} · ${i.subs || 0}`, "")}
    </tbody></table>${r.motivo ? `<p class="ayuda">${esc(r.motivo)}</p>` : ""}
    ${r.estado === "revisar" ? `<div class="revision"><b>${t("rev.titulo")}</b><p class="ayuda">${t("rev.ayuda")}</p>
      ${r.estado === "revisar" ? `<div class="comparador" style="--x:50%"><img src="/api/foto/${r.id}/a" alt=""><img class="despues" src="/api/foto/${r.id}/d" alt=""><span class="et izq">${t("panel.antes")}</span><span class="et der">${t("panel.ahora")}</span><input type="range" min="0" max="100" value="50" oninput="this.parentNode.style.setProperty('--x', this.value + '%')"></div>` : ""}
      <div class="botones"><button class="btn ascua" onclick="revisar(${r.id}, 'aprobar')">${ico("ok")}<span>${t("rev.aprobar")}</span></button>
      <button class="btn" onclick="revisar(${r.id}, 'original')">${ico("prohibido")}<span>${t("rev.original")}</span></button>
      <button class="btn" onclick="editorCortes(${r.id})">${ico("tijera")}<span>${t("rev.recortar")}</span></button></div></div>` : ""}
    <div class="botones ficha-acc">${r.estado === "revisar" ? "" : `<button class="btn" onclick="editorCortes(${r.id})">${ico("tijera")}<span>${t("editor.abrir")}</span></button>`}
      ${r.editor && r.editor.fase === "metadatos" ? `<span class="chip">${t("meta.trabajando")}</span>` : !OCUPADO.includes(r.estado) && (r.estado === "hecho" ? r.codec : i.codec) === "hevc" && /\.mkv$/i.test(r.ruta || "") ? `${i.dv_perfil === 7 && r.estado !== "hecho" ? `<button class="btn" onclick="meta81(${r.id})">${t("meta.a81")}</button>` : ""}<button class="btn" onclick="metaCopiar(${r.id})">${t("meta.copiar")}</button>` : ""}
      ${["pendiente", "ignorado", "saltado", "error"].includes(r.estado) ? `<label class="chk-linea"><input type="checkbox" ${r.revisar ? "checked" : ""} onchange="api('/api/cola/accion', {ids: [${r.id}], accion: this.checked ? 'revisar' : 'no_revisar'}).then(() => toast(t('comun.guardado')))"> ${t("rev.marcar")}</label>` : ""}</div></div>`);
}
const OCUPADO = ["en_curso", "cambiando", "troceando", "equipo", "recortando"];
async function meta81(id) {
  if (!await dialogo(t("meta.a81_seguro"))) return;
  const r = await api("/api/metadatos", {id, accion: "dv81"}); r.error ? toast(r.error) : (toast(t("meta.empezado")), cerrar());
}
async function metaCopiar(id) {
  const r = await api(`/api/archivo?id=${id}`);
  modal(`${cabModal(t("meta.copiar"), t("meta.copiar_ayuda"))}<div class="form"><div class="campo ancho"><label for="meta-ruta">${t("meta.ruta")}</label><input id="meta-ruta" class="mono" readonly placeholder="${t("meta.elige")}"><div id="meta-exp"></div></div>
    <label class="chk-linea"><input type="checkbox" id="meta-dv" checked> ${t("meta.dv")}</label><label class="chk-linea"><input type="checkbox" id="meta-hp" checked> ${t("meta.hdr10plus")}</label></div>
    <div class="modal-pie"><button class="btn plano" onclick="ficha(${id})">${t("comun.cancelar")}</button><button class="btn ascua" onclick="metaCopiarYa(${id})">${ico("ok")}<span>${t("comun.aceptar")}</span></button></div>`);
  explorarArchivo((r.ruta || "/").replace(/[\/][^\/]*$/, "") || "/", r.ruta);
}
// elegir el archivo de origen: carpetas y vídeos del servidor (rutas en data-, nunca dentro de un onclick)
async function explorarArchivo(ruta, propio) {
  const d = await api("/api/explorar?archivos=1&ruta=" + encodeURIComponent(ruta)), base = d.ruta.replace(/\/$/, "");
  $("#meta-exp").innerHTML = `<div class="explorador"><div data-dir="${esc(d.padre)}">${ico("arriba")}<span>..</span></div>${d.dirs.map(x => `<div data-dir="${esc(base + "/" + x)}">${ico("bibliotecas")}<span>${esc(x)}</span></div>`).join("")}${(d.archivos || []).filter(x => base + "/" + x !== propio).map(x => `<div data-fich="${esc(base + "/" + x)}" class="${$("#meta-ruta").value === base + "/" + x ? "elegido" : ""}">${ico("play")}<span>${esc(x)}</span></div>`).join("")}</div>`;
  $("#meta-exp").querySelectorAll("[data-dir]").forEach(el => el.onclick = () => explorarArchivo(el.dataset.dir, propio));
  $("#meta-exp").querySelectorAll("[data-fich]").forEach(el => el.onclick = () => { $("#meta-ruta").value = el.dataset.fich; $("#meta-exp").querySelectorAll(".elegido").forEach(x => x.classList.remove("elegido")); el.classList.add("elegido"); });
}
async function metaCopiarYa(id) {
  if (!$("#meta-ruta").value) return toast(t("meta.elige"), "mal");
  const r = await api("/api/metadatos", {id, accion: "copiar", fuente: $("#meta-ruta").value, dv: $("#meta-dv").checked, hdr10plus: $("#meta-hp").checked});
  r.error ? toast(r.error) : (toast(t("meta.empezado")), cerrar());
}
async function revisar(id, accion) {
  if (accion === "original" && !await dialogo(t("rev.original_seguro"))) return;
  await api("/api/revision", {id, accion}); toast(t(accion === "aprobar" ? "rev.aprobado" : "rev.descartado")); cerrar(); refrescar?.();
}
// ── editor de cortes: vista previa generada al vuelo, barra con miniaturas, tramos rojos que se arrastran
const ED = {};
const hms = s => { s = Math.max(0, s || 0); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = (s % 60).toFixed(1).padStart(4, "0"); return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + x; };
const leerHms = v => String(v).split(":").reverse().reduce((a, x, k) => a + parseFloat(x || 0) * 60 ** k, 0);
async function editorCortes(id) {
  const r = await api(`/api/archivo?id=${id}`); if (!r.id) return;
  Object.assign(ED, {id, nada: false, dur: r.dur || 0, t0: 0, de: "o", cortes: (r.cortes.cortes || []).map(x => [...x]), propuestos: r.cortes.propuestos || [],
    puntos: r.cortes.puntos || [], marca: null, hayNuevo: r.hay_nuevo, nombre: r.ruta.split(/[\\/]/).pop()});
  modal(`<div class="editor"><div class="t-cab"><div class="lista-txt"><h3>${ico("tijera")} ${esc(ED.nombre)}</h3><small class="tenue">${t("editor.ayuda")}</small></div><button class="btn btn-icono" onclick="cerrarEditor()">${ico("x")}</button></div>
    <div class="ed-video"><video id="ed-v" autoplay playsinline onclick="edPlay()"></video><span id="ed-hora" class="ed-hora mono"></span>
      ${ED.hayNuevo ? `<div class="ed-de"><button class="btn activo" id="ed-de-o" onclick="edDe('o')">${t("panel.antes")}</button><button class="btn" id="ed-de-n" onclick="edDe('n')">${t("panel.ahora")}</button></div>` : ""}</div>
    <div class="ed-barra" id="ed-barra"><div class="ed-tira" id="ed-tira"></div><div id="ed-capas"></div><div class="ed-cabezal" id="ed-cab"></div></div>
    <div class="botones ed-herr">
      <button class="btn" onclick="edSalto(-10)" title="J">−10 s</button><button class="btn" onclick="edFot(-1)" title="←">◀︎ 1</button>
      <button class="btn" onclick="edPlay()" title="Espacio">${ico("play")}</button><button class="btn" onclick="edFot(1)" title="→">1 ▶︎</button><button class="btn" onclick="edSalto(10)" title="L">+10 s</button>
      <span class="sep"></span><button class="btn" onclick="edMarca('i')" title="I">[ ${t("editor.inicio")}</button><button class="btn" onclick="edMarca('o')" title="O">${t("editor.fin")} ]</button>
      <span class="sep"></span><button class="btn" id="ed-det" onclick="edDetectar()">${ico("buscar")}<span>${t("editor.detectar")}</span></button></div>
    <div id="ed-lista"></div>
    <div class="modal-pie"><span class="tenue" id="ed-resumen"></span><button class="btn" onclick="edGuardar(false)">${t("comun.guardar")}</button><button class="btn ascua" onclick="edGuardar(true)">${ico("tijera")}<span>${t("editor.aplicar")}</span></button></div></div>`);
  $("#modal .modal-caja").classList.add("ancha");
  const v = $("#ed-v"); v.ontimeupdate = edPintarCabezal;
  const barra = $("#ed-barra");
  barra.onclick = e => { if (e.target.closest(".ed-asa")) return; const b = barra.getBoundingClientRect(); edIr((e.clientX - b.left) / b.width * ED.dur); };
  document.addEventListener("keydown", edTeclas);
  edTira(); edIr(0); edPintar(); edVigilar();
}
function cerrarEditor() { document.removeEventListener("keydown", edTeclas); clearTimeout(ED.vig); const v = $("#ed-v"); if (v) { v.pause(); v.removeAttribute("src"); v.load(); } cerrar(); }
function edTeclas(e) {
  if (!$("#ed-v") || /INPUT|TEXTAREA/.test(e.target.tagName)) return;
  const k = e.key.toLowerCase(), acc = {i: () => edMarca("i"), o: () => edMarca("o"), " ": edPlay, arrowleft: () => edFot(-1), arrowright: () => edFot(1), j: () => edSalto(-10), l: () => edSalto(10)}[k];
  if (acc) { e.preventDefault(); acc(); }
}
async function edTira() {
  const r = await fetch(`/api/tira?id=${ED.id}`);
  if (r.status === 202) { ED.tiraT = setTimeout(edTira, 3000); return; }
  if (r.ok && $("#ed-tira")) $("#ed-tira").style.backgroundImage = `url(${URL.createObjectURL(await r.blob())})`;
}
const edAhora = () => ED.t0 + ($("#ed-v")?.currentTime || 0);
function edIr(s) { ED.t0 = Math.max(0, Math.min(ED.dur - 1, s)); const v = $("#ed-v"); v.src = `/api/previa?id=${ED.id}&t=${ED.t0.toFixed(2)}&de=${ED.de}`; edPintarCabezal(); }
function edDe(de) { const s = edAhora(); ED.de = de; $("#ed-de-o").classList.toggle("activo", de === "o"); $("#ed-de-n").classList.toggle("activo", de === "n"); edIr(s); }
function edSalto(d) { const v = $("#ed-v"), s = v.currentTime + d; if (s >= 0 && v.buffered.length && s <= v.buffered.end(v.buffered.length - 1)) v.currentTime = s; else edIr(edAhora() + d); }
function edFot(n) { const v = $("#ed-v"); v.pause(); v.currentTime = Math.max(0, v.currentTime + n / 24); }
function edPlay() { const v = $("#ed-v"); v.paused ? v.play() : v.pause(); }
function edMarca(cual) {
  const s = edAhora();
  if (cual === "i") { ED.marca = s; toast(t("editor.inicio_en", {t: hms(s)})); }
  else if (ED.marca !== null && s > ED.marca) { ED.cortes.push([ED.marca, s]); ED.marca = null; edPintar(); }
  else toast(t("editor.falta_inicio"), "mal");
}
function edPintarCabezal() { const c = $("#ed-cab"); if (c && ED.dur) { c.style.left = (edAhora() / ED.dur * 100) + "%"; $("#ed-hora").textContent = hms(edAhora()) + " / " + hms(ED.dur); } }
function edPintar() {
  ED.cortes.sort((a, b) => a[0] - b[0]);
  const pc = s => (s / ED.dur * 100) + "%";
  $("#ed-capas").innerHTML = ED.propuestos.filter(p => !ED.cortes.some(c => c[0] < p[1] && p[0] < c[1])).map((p, k) =>
      `<div class="ed-prop" style="left:${pc(p[0])};width:${pc(p[1] - p[0])}" title="${t("editor.propuesto")}" onclick="event.stopPropagation();edAceptar(${k})"></div>`).join("") +
    ED.puntos.map(x => `<div class="ed-punto" style="left:${pc(x)}"></div>`).join("") +
    ED.cortes.map((c, k) => `<div class="ed-corte" style="left:${pc(c[0])};width:${pc(c[1] - c[0])}"><span class="ed-asa izq" onpointerdown="edArrastrar(event,${k},0)"></span><span class="ed-asa der" onpointerdown="edArrastrar(event,${k},1)"></span></div>`).join("");
  const quita = ED.cortes.reduce((a, c) => a + c[1] - c[0], 0);
  $("#ed-resumen").textContent = ED.cortes.length ? t("editor.resumen", {n: ED.cortes.length, q: hms(quita), d: hms(ED.dur - quita)}) : "";
  $("#ed-lista").innerHTML = (ED.propuestos.length && ED.propuestos.some(p => !ED.cortes.some(c => c[0] < p[1] && p[0] < c[1])) ? `<p class="ayuda">${t("editor.hay_propuestos", {n: ED.propuestos.length})} <a href="#" onclick="edAceptarTodos();return false">${t("editor.aceptar_todos")}</a></p>` : "") +
    (ED.cortes.length ? `<table class="ed-tabla"><tbody>${ED.cortes.map((c, k) => `<tr><td>${k + 1}</td>
      <td><input class="mono" value="${hms(c[0])}" onchange="ED.cortes[${k}][0]=leerHms(this.value);edPintar()"> <button class="btn btn-icono" onclick="edIr(ED.cortes[${k}][0]-3)" title="${t("editor.ver")}">${ico("play")}</button></td>
      <td><input class="mono" value="${hms(c[1])}" onchange="ED.cortes[${k}][1]=leerHms(this.value);edPintar()"> <button class="btn btn-icono" onclick="edIr(ED.cortes[${k}][1]-1)" title="${t("editor.ver")}">${ico("play")}</button></td>
      <td class="tenue">${hms(c[1] - c[0])}</td><td><button class="btn btn-icono" onclick="ED.cortes.splice(${k},1);edPintar()">${ico("borrar")}</button></td></tr>`).join("")}</tbody></table>` : `<p class="ayuda">${t(ED.nada ? "editor.ninguno" : "editor.sin_cortes")}</p>`);
}
function edAceptar(k) { const libres = ED.propuestos.filter(p => !ED.cortes.some(c => c[0] < p[1] && p[0] < c[1])); ED.cortes.push([...libres[k]]); edPintar(); }
function edAceptarTodos() { ED.propuestos.forEach(p => { if (!ED.cortes.some(c => c[0] < p[1] && p[0] < c[1])) ED.cortes.push([...p]); }); edPintar(); }
function edArrastrar(e, k, lado) {
  e.stopPropagation(); e.preventDefault();
  const b = $("#ed-barra").getBoundingClientRect();
  const mover = ev => { const s = Math.max(0, Math.min(ED.dur, (ev.clientX - b.left) / b.width * ED.dur)); ED.cortes[k][lado] = s; edPintar(); };
  const soltar = () => { removeEventListener("pointermove", mover); removeEventListener("pointerup", soltar); const c = ED.cortes[k]; if (c[0] > c[1]) c.reverse(); edPintar(); edIr(c[lado] - (lado ? 1 : 3)); };
  addEventListener("pointermove", mover); addEventListener("pointerup", soltar);
}
async function edDetectar() { await api("/api/editor", {id: ED.id, accion: "detectar"}); ED.detectando = true; edVigilar(); }
async function edVigilar() {
  if (!$("#ed-v")) return;
  const r = await api(`/api/archivo?id=${ED.id}`), e = r.editor || {};
  const bt = $("#ed-det");
  if (e.fase === "detectando") { bt.disabled = true; bt.querySelector("span").textContent = t("editor.detectando", {p: e.pct || 0}); ED.vig = setTimeout(edVigilar, 2000); return; }
  bt.disabled = false; bt.querySelector("span").textContent = t("editor.detectar");
  if (ED.detectando) {
    ED.detectando = false; ED.propuestos = r.cortes.propuestos || []; ED.nada = e.fase !== "error" && !ED.propuestos.length; ED.puntos = r.cortes.puntos || []; edPintar();
    if (e.fase === "error" || ED.propuestos.length) toast(e.fase === "error" ? e.error : t("editor.detectados", {n: ED.propuestos.length}), e.fase === "error" ? "mal" : "");
  }
}
async function edGuardar(aplicar) {
  if (aplicar && !ED.cortes.length) return toast(t("editor.sin_cortes"), "mal");
  if (aplicar && !await dialogo(t("editor.aplicar_seguro", {n: ED.cortes.length, q: hms(ED.cortes.reduce((a, c) => a + c[1] - c[0], 0))}))) return;
  const r = await api("/api/editor", {id: ED.id, accion: aplicar ? "aplicar" : "guardar", cortes: ED.cortes});
  ED.cortes = r.cortes || ED.cortes; edPintar();
  toast(t(aplicar ? "editor.aplicando" : "comun.guardado")); if (aplicar) cerrarEditor();
}
// ── aviso del sistema cuando termina un archivo arrastrado y la web no está a la vista
let ULT_EV = null;
function avisarSueltos() {
  const ev = EST.eventos || [], top = ev[0] && ev[0].fecha + ev[0].texto;
  if (ULT_EV !== null && "Notification" in window && Notification.permission === "granted" && document.hidden) {
    const nombres = SUB.map(x => x.nombre.replace(/\.[^.]+$/, ""));
    for (const e of ev) { if (e.fecha + e.texto === ULT_EV) break;
      if (e.tipo === "hecho" && nombres.some(n => e.texto.includes(n))) new Notification("Forjarr", {body: e.texto.split("\n")[0], icon: "logo.png"}); }
  }
  ULT_EV = top || "";
}
// ── instalable como aplicación (solo funciona por HTTPS o en localhost)
if ("serviceWorker" in navigator && isSecureContext) navigator.serviceWorker.register("sw.js").catch(() => {});
