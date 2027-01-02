/* Alles, was nach draußen geht: Android-Brücke, Internet, Kartendienste, KI, Stimme. */
'use strict';
const SF = window.SF || null; // Android-Teil. Fehlt im normalen Browser.

// ---------- HTTP: in der App über Android (läuft auch bei ausgeschaltetem Bildschirm), sonst fetch
const offen = new Map(); let httpNr = 0;
window.sfHttp = (id, status, text) => { const o = offen.get(id); if (o) { offen.delete(id); o({ status, text }); } };
async function http(url, { method = 'GET', kopf = {}, inhalt = '' } = {}) {
  if (SF) return new Promise(ok => { const id = ++httpNr; offen.set(id, ok); SF.http(id, method, url, JSON.stringify(kopf), inhalt); });
  const c = new AbortController(), z = setTimeout(() => c.abort(), 120000);
  try { const r = await fetch(url, { method, headers: kopf, body: method === 'GET' ? undefined : inhalt, signal: c.signal }); return { status: r.status, text: await r.text() }; }
  catch (e) { return { status: 0, text: String(e.message || e) }; } finally { clearTimeout(z); }
}
class Fehler extends Error { constructor(text, art) { super(text); this.art = art || 'fehler'; } }
async function hole(url, o) {
  const r = await http(url, o); if (r.status === 0) throw new Fehler('Keine Internetverbindung.', 'netz');
  if (r.status !== 200) throw new Fehler('Kartendienst antwortet nicht (' + r.status + ').', 'dienst');
  try { return JSON.parse(r.text); } catch (e) { throw new Fehler('Kartendienst schickt Unlesbares.', 'dienst'); }
}

// ---------- Orte
const OVERPASS = ['https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter'];
async function overpass(ql) {
  let f; for (const u of OVERPASS) try {
    const j = await hole(u, { method: 'POST', kopf: { 'content-type': 'application/x-www-form-urlencoded' }, inhalt: 'data=' + encodeURIComponent(ql) });
    if (j.remark && /error|timed out/i.test(j.remark) && !(j.elements || []).length) throw new Fehler('Kartendienst ist überlastet.', 'dienst');
    return j;
  } catch (e) { f = e; if (e.art === 'netz') break; } throw f;
}
const um = (p, r) => `(around:${Math.round(r)},${p.lat.toFixed(6)},${p.lon.toFixed(6)})`;
/** Orte für die Planung. Fällt Overpass aus, springt die Umkreissuche von Wikipedia ein. */
async function orteWeit(p, r) {
  const a = um(p, r);
  try {
    const o = Kern.orteAus(await overpass(`[out:json][timeout:50];(nwr${a}[name][wikipedia];nwr${a}[name][tourism~"^(attraction|museum|viewpoint)$"];nwr${a}[name][historic][wikidata];);out center tags 3000;`));
    if (o.length >= 3) return o;
  } catch (e) { if (e.art === 'netz') throw e; }
  return wikiOrte(p, r);
}
async function orteNah(p, r) {
  const a = um(p, r);
  try { return Kern.orteAus(await overpass(`[out:json][timeout:20];(nwr${a}[name][wikipedia];nwr${a}[name][wikidata];nwr${a}[historic];nwr${a}[name][tourism~"^(attraction|museum|viewpoint|artwork|gallery)$"];nwr${a}[name][leisure~"^(park|garden)$"];nwr${a}[name][place=square];nwr${a}[name][man_made=bridge];);out center tags 400;`)); }
  catch (e) { if (e.art === 'netz') throw e; return wikiOrte(p, Math.max(r, 300)); }
}
async function wikiOrte(p, r) {
  const l = [];
  for (const s of ['de', 'en']) {
    const j = await hole(`https://${s}.wikipedia.org/w/api.php?action=query&format=json&origin=*&list=geosearch&gscoord=${p.lat}%7C${p.lon}&gsradius=${Math.round(Math.min(10000, Math.max(10, r)))}&gslimit=200`);
    for (const g of (j.query && j.query.geosearch) || []) l.push({ id: s + g.pageid, name: g.title, original: g.title, lat: g.lat, lon: g.lon, art: 'Ort', gewicht: 3, wiki: s + ':' + g.title, wd: '', info: '' });
    if (l.length >= 5) break;
  }
  return Kern.ohneDoppelte(l);
}
const PAUSEN = { cafe: { name: 'Café', min: 30, f: '[amenity=cafe]' }, essen: { name: 'Essen', min: 60, f: '[amenity=restaurant]' }, bar: { name: 'Bar', min: 45, f: '[amenity~"^(bar|pub)$"]' }, wc: { name: 'Toilette', min: 5, f: '[amenity=toilets]' }, blick: { name: 'Aussicht', min: 10, f: '[tourism=viewpoint]' } };
async function pausenOrte(p, r, arten) {
  if (!arten.length) return [];
  const a = um(p, r), j = await overpass(`[out:json][timeout:25];${arten.map(k => `nwr${a}${PAUSEN[k].f}${k === 'wc' ? '' : '[name]'};out center tags 60;`).join('')}`), l = [];
  const passt = { cafe: t => t.amenity === 'cafe', essen: t => t.amenity === 'restaurant', bar: t => /^(bar|pub)$/.test(t.amenity || ''), wc: t => t.amenity === 'toilets' && !/^(no|private)$/.test(t.access || ''), blick: t => t.tourism === 'viewpoint' };
  for (const e of j.elements || []) { const t = e.tags || {}, lat = e.lat != null ? e.lat : e.center && e.center.lat, lon = e.lon != null ? e.lon : e.center && e.center.lon, k = arten.find(x => passt[x](t)); if (!k || lat == null) continue;
    l.push({ id: e.type[0] + e.id, name: t['name:de'] || t.name || PAUSEN[k].name, original: t.name || '', lat, lon, art: PAUSEN[k].name, pause: k, gewicht: 0, wiki: t.wikipedia || '', wd: '', info: [t.opening_hours && 'Öffnungszeiten ' + t.opening_hours, t.cuisine && 'Küche ' + t.cuisine].filter(Boolean).join('; ') }); }
  return l;
}
let letzteAdresse = 0;
async function adresse(text, nahe) {
  const warte = letzteAdresse + 1100 - Date.now(); letzteAdresse = Date.now() + Math.max(0, warte); if (warte > 0) await new Promise(r => setTimeout(r, warte));
  const k = nahe ? `&viewbox=${nahe.lon - 0.12},${nahe.lat + 0.08},${nahe.lon + 0.12},${nahe.lat - 0.08}` + (nahe.streng ? '&bounded=1' : '') : '';
  const j = await hole('https://nominatim.openstreetmap.org/search?format=jsonv2&limit=1&accept-language=de&q=' + encodeURIComponent(text) + k);
  return j[0] ? { lat: +j[0].lat, lon: +j[0].lon, name: j[0].name || String(j[0].display_name).split(',')[0], lang: j[0].display_name } : null;
}
/** Ungefähre Adresse zum Standort, damit die KI weiß, wo man ist */
async function wobin(p) { letzteAdresse = Date.now(); const j = await hole(`https://nominatim.openstreetmap.org/reverse?format=jsonv2&zoom=16&accept-language=de&lat=${p.lat.toFixed(5)}&lon=${p.lon.toFixed(5)}`); return String(j.display_name || '').slice(0, 200); }
const artikel = new Map();
/** Anfang des Wikipedia-Artikels als gesicherte Grundlage für die KI */
async function wissen(o) {
  if (!o.wiki) return ''; if (artikel.has(o.wiki)) return artikel.get(o.wiki);
  const m = /^([a-z-]{2,12}):(.+)$/.exec(o.wiki), s = m ? m[1] : 'en', titel = m ? m[2] : o.wiki;
  try {
    const j = await hole(`https://${s}.wikipedia.org/w/api.php?action=query&format=json&origin=*&redirects=1&prop=extracts%7Clanglinks&explaintext=1&exchars=1800&lllang=de&titles=${encodeURIComponent(titel)}`);
    const pg = Object.values((j.query && j.query.pages) || {})[0] || {}; let t = pg.extract || '';
    const de = s !== 'de' && pg.langlinks && pg.langlinks[0] && pg.langlinks[0]['*'];
    if (de) { const d = await hole(`https://de.wikipedia.org/w/api.php?action=query&format=json&origin=*&redirects=1&prop=extracts&explaintext=1&exchars=1800&titles=${encodeURIComponent(de)}`); t = (Object.values((d.query && d.query.pages) || {})[0] || {}).extract || t; }
    artikel.set(o.wiki, t); return t;
  } catch (e) { return ''; }
}

// ---------- Wege
const OSRM = 'https://routing.openstreetmap.de/routed-foot/', ko = l => l.map(p => p.lon.toFixed(6) + ',' + p.lat.toFixed(6)).join(';');
async function wegeMatrix(p) {
  const luft = p.map(a => p.map(b => Kern.abstand(a, b) * 1.3));
  try { const j = await hole(OSRM + 'table/v1/foot/' + ko(p) + '?annotations=distance'); if (j.distances) return j.distances.map((z, i) => z.map((d, k) => d == null ? luft[i][k] * 3 : d)); } catch (e) { if (e.art === 'netz') throw e; }
  return luft;
}
async function fussweg(p) {
  const j = await hole(OSRM + 'route/v1/foot/' + ko(p) + '?overview=full&geometries=geojson&steps=true');
  if (j.code !== 'Ok' || !j.routes || !j.routes[0]) throw new Fehler('Kein Fußweg gefunden.', 'dienst');
  const r = j.routes[0]; let w = 0;
  return { linie: r.geometry.coordinates, meter: r.distance, manoever: Kern.manoever(r), enden: r.legs.map(l => w += l.distance), tueren: (j.waypoints || []).slice(1).map(x => ({ lon: x.location[0], lat: x.location[1] })) };
}

/** Ganzer Weg über alle Stopps: zu Fuß über OSRM, zwischen Ein- und Ausstieg die Linie der Fahrt */
async function ganzerWeg(start, stopps) {
  const teile = []; let fuss = [start];
  for (const o of stopps) {
    if (o.halt !== 'aus') { fuss.push(o); continue; }
    if (fuss.length > 1) teile.push(await fussweg(fuss));
    teile.push(Kern.fahrtTeil(fuss[fuss.length - 1], o)); fuss = [o];
  }
  if (fuss.length > 1) teile.push(await fussweg(fuss));
  return Kern.fuege(teile);
}
/** Fahrplanauskunft von Transitous. Liefert null, wenn Laufen genauso gut ist. */
async function nahverkehr(a, b, ab, gehMin) {
  const ort = p => p.lat.toFixed(6) + '%2C' + p.lon.toFixed(6);
  const j = await hole(`https://api.transitous.org/api/v6/plan?fromPlace=${ort(a)}&toPlace=${ort(b)}&time=${encodeURIComponent(new Date(ab).toISOString())}&timetableView=false&transitModes=TRAM,SUBWAY,BUS,SUBURBAN,REGIONAL_RAIL,FERRY,FUNICULAR,AERIAL_LIFT&language=de`);
  return Kern.verbindung(j, ab, gehMin);
}

// ---------- KI
const MODELLE = [ // Preise in Dollar je Million Tokens, Claude Stand Dezember 2026, OpenAI Stand Januar 2027
  { id: 'claude-sonnet-5-6', name: 'Sonnet 5.6, empfohlen', ein: 2, aus: 10 }, { id: 'claude-opus-5-6', name: 'Opus 5.6, am klügsten, doppelter Preis', ein: 4, aus: 20 }, { id: 'claude-haiku-5-5', name: 'Haiku 5.5, sehr günstig', ein: 0.1, aus: 0.5 },
  { id: 'gpt-6.2-sol', name: 'GPT-6.2 Sol, ausgewogen', ein: 2, aus: 10, von: 'openai' }, { id: 'gpt-6.3-astra', name: 'GPT-6.3 Astra, am klügsten, vierfacher Preis', ein: 8, aus: 40, von: 'openai' }, { id: 'gpt-6-luna', name: 'GPT-6 Luna, sehr günstig', ein: 0.1, aus: 0.5, von: 'openai' }];
const ANBIETER = { anthropic: 'Anthropic', openai: 'OpenAI' };
const anbieterVon = id => (MODELLE.find(m => m.id === id) || MODELLE[0]).von || 'anthropic';
/** Fehler, die bei beiden Anbietern gleich aussehen */
function kiFehler(r, j, wer) {
  const e = (j && j.error) || {}, t = e.message || '';
  if (r.status === 0) return new Fehler('Keine Internetverbindung.', 'netz');
  if (r.status === 401) return new Fehler(`Der API-Schlüssel stimmt nicht (${ANBIETER[wer]}).`, 'schluessel');
  if (r.status === 402 || e.code === 'insufficient_quota' || e.type === 'insufficient_quota' || /credit balance|billing/i.test(t)) return new Fehler(`Das Guthaben des API-Schlüssels ist leer (${ANBIETER[wer]}).`, 'schluessel');
  if (r.status === 403 || e.code === 'model_not_found') return new Fehler('Der API-Schlüssel darf das nicht. ' + t, 'schluessel');
  if (r.status === 429 || r.status >= 500) return new Fehler('Die KI ist gerade überlastet.', 'voll');
  return new Fehler('Die KI meldet einen Fehler: ' + (t || r.status), 'ki');
}
async function kiOpenAI({ schluessel, system, inhalt, schema, effort, suche, kosten }, preis) {
  const b = { model: preis.id, store: false, max_output_tokens: 25000, instructions: system, input: inhalt, reasoning: { effort }, text: { format: { type: 'json_schema', name: 'antwort', strict: true, schema } } };
  if (suche) { b.tools = [{ type: 'web_search', search_context_size: 'low' }]; b.max_tool_calls = suche; }
  for (let i = 0; i < 2; i++) {
    const r = await http('https://api.openai.com/v1/responses', { method: 'POST', kopf: { 'content-type': 'application/json', authorization: 'Bearer ' + schluessel }, inhalt: JSON.stringify(b) });
    let j = null; try { j = JSON.parse(r.text); } catch (e) { }
    if (r.status !== 200 || !j) {
      if (r.status === 400 && b.tools && /web.?search/i.test((j && j.error && j.error.message) || '')) { delete b.tools; delete b.max_tool_calls; continue; }
      throw kiFehler(r, j, 'openai');
    }
    const u = j.usage || {}, alt = (u.input_tokens_details && u.input_tokens_details.cached_tokens) || 0, aus = j.output || [], such = aus.filter(o => o.type === 'web_search_call' && (!o.action || o.action.type === 'search')).length;
    if (kosten) kosten(((u.input_tokens || 0) - alt * 0.9) * preis.ein / 1e6 + (u.output_tokens || 0) * preis.aus / 1e6 + such * 0.01);
    const teile = aus.filter(o => o.type === 'message').flatMap(o => o.content || []), t = teile.filter(c => c.type === 'output_text').pop();
    if (teile.some(c => c.type === 'refusal')) throw new Fehler('Dazu sagt die KI nichts.', 'ki');
    if (j.status === 'incomplete' || !t) throw new Fehler('Die Antwort der KI war unvollständig.', 'ki');
    let a; try { a = JSON.parse(t.text); } catch (e) { throw new Fehler('Die Antwort der KI war unvollständig.', 'ki'); }
    // OpenAI verlangt, dass Quellen aus der Websuche anklickbar angezeigt werden
    const q = new Map(); for (const n of t.annotations || []) if (n.type === 'url_citation' && /^https:\/\//.test(n.url || '')) q.set(n.url, n.title || n.url);
    if (q.size) a.quellen = [...q].slice(0, 4).map(([url, titel]) => ({ url, titel })); return a;
  }
  throw new Fehler('Die KI wird nicht fertig.', 'ki');
}
async function ki(auftrag) {
  const { schluessel, modell, system, inhalt, schema, effort, suche, kosten } = auftrag, preis = MODELLE.find(m => m.id === modell) || MODELLE[0], wer = anbieterVon(modell);
  if (!schluessel) throw new Fehler(`Es fehlt der API-Schlüssel von ${ANBIETER[wer]}. Trag ihn in den Einstellungen ein.`, 'schluessel');
  if (wer === 'openai') return kiOpenAI(auftrag, preis);
  const b = { model: preis.id, max_tokens: 16000, system, messages: [{ role: 'user', content: inhalt }], output_config: { effort, format: { type: 'json_schema', schema } } };
  if (suche) b.tools = [{ type: 'web_search_20260318', name: 'web_search', max_uses: suche, allowed_callers: ['direct'] }];
  for (let i = 0; i < 4; i++) {
    const r = await http('https://api.anthropic.com/v1/messages', { method: 'POST', kopf: { 'content-type': 'application/json', 'x-api-key': schluessel, 'anthropic-version': '2023-06-01', 'anthropic-dangerous-direct-browser-access': 'true' }, inhalt: JSON.stringify(b) });
    let j = null; try { j = JSON.parse(r.text); } catch (e) { }
    if (r.status !== 200 || !j) {
      const t = (j && j.error && j.error.message) || '';
      if (r.status === 400 && b.tools && /web.?search/i.test(t)) { delete b.tools; continue; } // Websuche im Konto abgeschaltet
      throw kiFehler(r, j, 'anthropic');
    }
    const u = j.usage || {}, such = (u.server_tool_use && u.server_tool_use.web_search_requests) || 0;
    if (kosten) kosten(((u.input_tokens || 0) + (u.cache_creation_input_tokens || 0) * 1.25 + (u.cache_read_input_tokens || 0) * 0.1) * preis.ein / 1e6 + (u.output_tokens || 0) * preis.aus / 1e6 + such * 0.01);
    if (j.stop_reason === 'pause_turn') { b.messages.push({ role: 'assistant', content: j.content }); continue; }
    if (j.stop_reason === 'refusal') throw new Fehler('Dazu sagt die KI nichts.', 'ki');
    const t = (j.content || []).filter(c => c.type === 'text').pop();
    try { return JSON.parse(t.text); } catch (e) { throw new Fehler('Die Antwort der KI war unvollständig.', 'ki'); }
  }
  throw new Fehler('Die KI wird nicht fertig.', 'ki');
}

// ---------- Stimme: Warteschlange aus Sätzen, damit Abbiege-Ansagen dazwischenpassen
const Stimme = {
  schlange: [], jetzt: null, nr: 0, tempo: 1, wenn: null, fertig: 0,
  sag(text, { vor = false, art = 'text', gilt = 0 } = {}) {
    const l = Kern.saetze(text).map((t, i) => ({ t, i, art, bis: gilt ? Date.now() + gilt : 0 })); if (!l.length) return;
    if (vor) this.schlange.unshift(...l); else this.schlange.push(...l); this.naechster();
  },
  naechster() {
    if (this.jetzt) return; let s; do s = this.schlange.shift(); while (s && s.bis && s.bis < Date.now());
    if (!s) { this.fertig = Date.now(); if (this.wenn) this.wenn(null); return; }
    const id = ++this.nr; this.jetzt = { ...s, id, seit: Date.now() }; if (this.wenn) this.wenn(s);
    if (SF) SF.sprich(id, s.t, this.tempo);
    else if (window.speechSynthesis) { const u = new SpeechSynthesisUtterance(s.t); u.lang = 'de-DE'; u.rate = this.tempo; u.onend = u.onerror = () => window.sfSprach(id); speechSynthesis.speak(u); }
    else window.sfSprach(id);
  },
  /** Hängt die Stimme (kommt bei manchen Sprachausgaben vor), geht es nach reichlich Wartezeit weiter. */
  wache() { if (this.jetzt && Date.now() - this.jetzt.seit > 12000 + this.jetzt.t.length * 150) window.sfSprach(this.jetzt.id); },
  still() { this.schlange = []; this.jetzt = null; this.nr++; if (SF) SF.still(); else if (window.speechSynthesis) speechSynthesis.cancel(); this.fertig = Date.now(); if (this.wenn) this.wenn(null); },
  get spricht() { return !!this.jetzt || this.schlange.length > 0; }
};
window.sfSprach = id => { if (Stimme.jetzt && Stimme.jetzt.id === id) { Stimme.jetzt = null; Stimme.naechster(); } };
