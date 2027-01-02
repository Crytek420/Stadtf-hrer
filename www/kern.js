/* Rechenkern ohne Oberfläche und ohne Netz. Läuft im Browser (window.Kern) und in Node (Tests). */
(function (wurzel, bau) { if (typeof module === 'object' && module.exports) module.exports = bau(); else wurzel.Kern = bau(); })(this, function () {
  'use strict';
  const RAD = Math.PI / 180, ERDE = 6371000;

  // ---------- Geometrie
  function abstand(a, b) {
    const dLat = (b.lat - a.lat) * RAD, dLon = (b.lon - a.lon) * RAD;
    const h = Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * RAD) * Math.cos(b.lat * RAD) * Math.sin(dLon / 2) ** 2;
    return 2 * ERDE * Math.asin(Math.min(1, Math.sqrt(h)));
  }
  function peilung(a, b) {
    const f1 = a.lat * RAD, f2 = b.lat * RAD, d = (b.lon - a.lon) * RAD;
    return (Math.atan2(Math.sin(d) * Math.cos(f2), Math.cos(f1) * Math.sin(f2) - Math.sin(f1) * Math.cos(f2) * Math.cos(d)) / RAD + 360) % 360;
  }
  function versetzt(p, grad, meter) {
    return { lat: p.lat + meter * Math.cos(grad * RAD) / 111195, lon: p.lon + meter * Math.sin(grad * RAD) / (111195 * Math.cos(p.lat * RAD)) };
  }
  const HIMMEL = ['Norden', 'Nordosten', 'Osten', 'Südosten', 'Süden', 'Südwesten', 'Westen', 'Nordwesten'];
  const himmel = g => HIMMEL[Math.round(((g % 360) + 360) % 360 / 45) % 8];

  /** Wo liegt ein Ort aus Sicht der Gehenden? Ohne bekannte Gehrichtung gibt es nur die Himmelsrichtung, nie links oder rechts. */
  function lage(pos, richtung, ziel) {
    const p = peilung(pos, ziel);
    if (abstand(pos, ziel) < 12) return 'direkt hier';
    if (richtung == null) return 'in Richtung ' + himmel(p);
    const d = ((p - richtung + 540) % 360) - 180, w = Math.abs(d), s = d < 0 ? 'links' : 'rechts';
    if (w < 22) return 'geradeaus voraus';
    if (w < 65) return 'schräg voraus ' + s;
    if (w <= 115) return s;
    if (w < 158) return 'schräg hinten ' + s;
    return 'hinten';
  }

  /** Gehrichtung aus den letzten Messpunkten. Erst ab 15 m Strecke, sonst zittert sie im Stehen. */
  function gehrichtung(spur, jetzt) {
    if (!spur.length) return null;
    const e = spur[spur.length - 1];
    if (jetzt - e.t > 60000) return null;
    if (e.speed > 1 && e.bearing != null) return e.bearing;
    for (let i = spur.length - 2; i >= 0; i--) {
      if (jetzt - spur[i].t > 90000) break;
      const d = abstand(spur[i], e);
      if (d >= Math.max(15, Math.min(40, (e.acc || 0) * 0.8))) return peilung(spur[i], e);
    }
    return null;
  }
  function tempo(spur, jetzt) {
    if (spur.length < 2) return 0;
    const e = spur[spur.length - 1]; let a = null;
    for (let i = spur.length - 2; i >= 0 && jetzt - spur[i].t <= 40000; i--) a = spur[i];
    if (!a || e.t - a.t < 4000) return e.speed > 0 ? e.speed : 0;
    return abstand(a, e) / ((e.t - a.t) / 1000);
  }

  /** Nächste Stelle auf einer Linie [[lon,lat],…]: Abstand in Metern und zurückgelegte Strecke bis dahin. ab = erst ab dieser Strecke suchen. */
  function aufLinie(p, linie, ab) {
    let best = { ab: Infinity, weg: 0 }, weg = 0; const kx = 111195 * Math.cos(p.lat * RAD), ky = 111195;
    for (let i = 1; i < linie.length; i++) {
      const ax = (linie[i - 1][0] - p.lon) * kx, ay = (linie[i - 1][1] - p.lat) * ky, bx = (linie[i][0] - p.lon) * kx, by = (linie[i][1] - p.lat) * ky;
      const dx = bx - ax, dy = by - ay, l2 = dx * dx + dy * dy, len = Math.sqrt(l2);
      const t = l2 ? Math.max(0, Math.min(1, -(ax * dx + ay * dy) / l2)) : 0, d = Math.hypot(ax + t * dx, ay + t * dy), w = weg + t * len;
      if (w >= (ab || 0) - 30 && d < best.ab - 0.5) best = { ab: d, weg: w };
      weg += len;
    }
    return best;
  }

  // ---------- Orte aus OpenStreetMap
  const ART = { museum: 'Museum', attraction: 'Sehenswürdigkeit', viewpoint: 'Aussichtspunkt', artwork: 'Kunstwerk', gallery: 'Galerie', monument: 'Denkmal', memorial: 'Denkmal', castle: 'Burg oder Schloss',
    ruins: 'Ruine', church: 'Kirche', place_of_worship: 'Gotteshaus', park: 'Park', garden: 'Garten', square: 'Platz', theatre: 'Theater', bridge: 'Brücke', fountain: 'Brunnen', cathedral: 'Kathedrale', synagogue: 'Synagoge',
    townhall: 'Rathaus', university: 'Universität', library: 'Bibliothek', marketplace: 'Markt', city_gate: 'Stadttor', archaeological_site: 'Ausgrabung', palace: 'Palast', tower: 'Turm', cafe: 'Café', restaurant: 'Restaurant', bar: 'Bar', pub: 'Kneipe', toilets: 'Toilette' };
  function artVon(t) {
    for (const k of ['tourism', 'historic', 'amenity', 'leisure', 'place', 'man_made', 'building', 'natural']) if (t[k] && t[k] !== 'yes') return ART[t[k]] || t[k].replace(/_/g, ' ');
    return 'Bauwerk';
  }
  function taugt(t) {
    if (['route', 'boundary', 'network', 'public_transport'].includes(t.type)) return false;
    if (t.boundary || t.public_transport || t.railway && t.railway !== 'station' || t.shop && !t.historic && !t.wikipedia) return false;
    if (t.highway && !t.historic && !t.tourism && t.place !== 'square') return false;
    if (/^(city|town|suburb|quarter|neighbourhood|village|borough|island|locality)$/.test(t.place || '')) return false;
    if (t.disused === 'yes' || t.abandoned === 'yes' && !t.historic) return false;
    return true;
  }
  /** Bekanntheit: Wikipedia-Eintrag und viele Übersetzungen des Namens sprechen dafür, dass man es kennen will. */
  function gewicht(t) {
    let g = 0; if (t.wikipedia) g += 3; else if (t.wikidata) g += 1;
    g += Math.min(4, Object.keys(t).filter(k => /^name:[a-z]/.test(k)).length / 5);
    if (t.historic) g += 1; if (t.tourism === 'attraction') g += 2; if (/museum|viewpoint/.test(t.tourism || '')) g += 1; if (t.heritage) g += 0.5;
    return Math.round(g * 10) / 10;
  }
  function orteAus(antwort) {
    const l = [];
    for (const e of (antwort && antwort.elements) || []) {
      const t = e.tags || {}, lat = e.lat != null ? e.lat : e.center && e.center.lat, lon = e.lon != null ? e.lon : e.center && e.center.lon;
      if (lat == null || !taugt(t)) continue;
      const name = t['name:de'] || t.name || t.inscription && 'Gedenktafel' || ''; if (!name) continue;
      l.push({ id: e.type[0] + e.id, name, original: t.name || name, lat, lon, art: artVon(t), gewicht: gewicht(t), wiki: t.wikipedia || '', wd: t.wikidata || '',
        info: ['inception', 'start_date', 'architect', 'artist_name', 'inscription', 'description', 'heritage', 'height', 'opening_hours', 'material', 'subject'].filter(k => t[k]).map(k => k + ': ' + String(t[k]).slice(0, 220)).join('; ') });
    }
    return ohneDoppelte(l);
  }
  function ohneDoppelte(l) {
    l = l.slice().sort((a, b) => b.gewicht - a.gewicht); const aus = [];
    for (const o of l) if (!aus.some(a => a.id === o.id || a.wd && a.wd === o.wd || a.wiki && a.wiki === o.wiki || a.name === o.name && abstand(a, o) < 150)) aus.push(o);
    return aus;
  }

  // ---------- Tour planen
  /** Reihenfolge mit kurzem Weg: einfügen, wo es am wenigsten kostet, dann umdrehen und versetzen, bis nichts mehr hilft. 0 ist der Start. */
  function laenge(folge, M, rund) { let s = 0, v = 0; for (const i of folge) { s += M[v][i]; v = i; } return s + (rund && folge.length ? M[v][0] : 0); }
  function sortiere(menge, M, rund) {
    let f = [];
    for (const i of menge) { let b = null; for (let p = 0; p <= f.length; p++) { const n = f.slice(0, p).concat(i, f.slice(p)), l = laenge(n, M, rund); if (!b || l < b.l) b = { l, n }; } f = b.n; }
    for (let besser = true, runde = 0; besser && runde < 60; runde++) {
      besser = false; let akt = laenge(f, M, rund);
      for (let i = 0; i < f.length; i++) for (let j = 0; j < f.length; j++) {
        if (i === j) continue;
        const weg = f.slice(); const [x] = weg.splice(i, 1); weg.splice(j, 0, x);
        const dreh = i < j ? f.slice(0, i).concat(f.slice(i, j + 1).reverse(), f.slice(j + 1)) : weg;
        for (const n of [weg, dreh]) { const l = laenge(n, M, rund); if (l < akt - 0.5) { f = n; akt = l; besser = true; } }
      }
    }
    return f;
  }
  /**
   * punkte[0] ist der Start, danach Stopps {wichtig, minuten} und Pausen {pause:'cafe', minuten}. M = Wege in Metern.
   * Ergebnis: { folge:[Nummern], minuten, meter }. Es fallen so lange die Stopps mit dem schlechtesten Verhältnis raus, bis die Zeit passt.
   */
  function plane(punkte, M, { minuten, rund, kmh = 4 }) {
    const mpm = kmh * 1000 / 60, stopps = [], arten = {};
    punkte.forEach((p, i) => { if (!i) return; if (p.pause) (arten[p.pause] = arten[p.pause] || []).push(i); else stopps.push(i); });
    const wuensche = Object.keys(arten);
    function bau(menge) {
      let f = sortiere(menge, M, rund);
      wuensche.forEach((art, k) => {
        const ziel = (k + 1) / (wuensche.length + 1) * Math.max(1, laenge(f, M, rund)); let b = null;
        for (const c of arten[art]) for (let p = 0; p <= f.length; p++) {
          const n = f.slice(0, p).concat(c, f.slice(p)), bis = laenge(n.slice(0, p + 1), M, false), k2 = laenge(n, M, rund) + 0.4 * Math.abs(bis - ziel);
          if (!b || k2 < b.k2) b = { k2, n };
        }
        if (b) f = b.n;
      });
      const meter = laenge(f, M, rund);
      return { folge: f, meter, minuten: meter / mpm + f.reduce((s, i) => s + (punkte[i].minuten || 0), 0) };
    }
    let menge = stopps.slice(), erg = bau(menge); const raus = [];
    while (erg.minuten > minuten * 1.05 && menge.length > 1) {
      let b = null;
      for (const i of menge) { const r = bau(menge.filter(x => x !== i)), k = (erg.minuten - r.minuten + 0.5) / Math.pow(punkte[i].wichtig || 1, 1.5); if (!b || k > b.k) b = { k, i, r }; }
      menge = menge.filter(x => x !== b.i); raus.push(b.i); erg = b.r;
    }
    for (const i of raus.sort((a, b) => (punkte[b].wichtig || 1) - (punkte[a].wichtig || 1))) { const r = bau(menge.concat(i)); if (r.minuten <= minuten * 1.05) { menge = menge.concat(i); erg = r; } }
    return erg;
  }

  // ---------- Ansagen zum Weg
  const DREH = { left: 'links', right: 'rechts', 'slight left': 'leicht links', 'slight right': 'leicht rechts', 'sharp left': 'scharf links', 'sharp right': 'scharf rechts', uturn: 'umkehren' };
  /** Macht aus einer OSRM-Route eine Liste von Abbiegepunkten mit Strecke ab Start. */
  function manoever(route) {
    const l = []; let weg = 0;
    for (const leg of route.legs || []) for (const s of leg.steps || []) {
      const m = s.maneuver || {}, d = DREH[m.modifier];
      if (d && !/depart|arrive|new name|notification/.test(m.type)) l.push({ weg, text: (d === 'umkehren' ? 'Bitte umkehren' : 'Gleich ' + d) + (s.name ? ', ' + s.name : '') + '.', kurz: d, strasse: s.name || '' });
      weg += s.distance || 0;
    }
    return l;
  }

  // ---------- Bus und Bahn
  const FAHRZEUG = { TRAM: 'Tram', BUS: 'Bus', SUBWAY: 'U-Bahn', SUBURBAN: 'S-Bahn', REGIONAL_RAIL: 'Zug', FERRY: 'Fähre', FUNICULAR: 'Standseilbahn', AERIAL_LIFT: 'Seilbahn' };
  const WEIT = 1000; // kürzere Wege geht man zu Fuß
  /** Wege in Metern, lange Wege so weit verkürzt, wie Bus oder Bahn sie ungefähr machen: 10 Minuten für Weg und Warten, dann 15 km/h */
  const mitOepnv = (M, kmh = 4) => M.map(z => z.map(d => d > WEIT ? Math.min(d, (10 + d / 250) * kmh * 1000 / 60) : d));
  /** Linie aus dem Google-Format, als [[lon,lat],…] */
  function entpacke(text, stellen) {
    const l = [], f = 10 ** (stellen || 6); let i = 0, lat = 0, lon = 0;
    const zahl = () => { let e = 0, m = 1, b; do { b = text.charCodeAt(i++) - 63; e += (b & 31) * m; m *= 32; } while (b >= 32); return e % 2 ? -(e + 1) / 2 : e / 2; };
    while (i < (text || '').length) { lat += zahl(); lon += zahl(); l.push([lon / f, lat / f]); }
    return l;
  }
  /** Beste Verbindung aus einer MOTIS-Antwort, höchstens einmal umsteigen. null, wenn Laufen kaum länger dauert. ab = Aufbruch in ms, gehMin = Minuten zu Fuß */
  function verbindung(antwort, ab, gehMin) {
    let b = null;
    for (const v of (antwort && antwort.itineraries) || []) {
      const f = (v.legs || []).filter(l => l.mode !== 'WALK'), minuten = (Date.parse(v.endTime) - ab) / 60000, wert = minuten + (f.length - 1) * 5;
      if (!f.length || f.length > 2 || !(minuten > 0) || f.some(l => !FAHRZEUG[l.mode] || l.cancelled || !l.from || !l.to) || b && b.wert <= wert) continue;
      b = { wert, minuten, gehen: v.legs.reduce((s, l) => s + (l.mode === 'WALK' ? (l.duration || 0) / 60 : 0), 0), fahrten: f.map(l => {
        const art = FAHRZEUG[l.mode], nr = String(l.displayName || l.routeShortName || '').trim();
        return { linie: nr.toLowerCase().startsWith(art.toLowerCase()) ? nr : (art + ' ' + nr).trim(), richtung: l.headsign || '', stationen: (l.intermediateStops || []).length + 1, ab: Date.parse(l.startTime), von: { name: l.from.name, lat: l.from.lat, lon: l.from.lon }, nach: { name: l.to.name, lat: l.to.lat, lon: l.to.lon }, weg: l.legGeometry ? entpacke(l.legGeometry.points, l.legGeometry.precision) : [] };
      }) };
    }
    return b && b.minuten <= gehMin - 5 ? b : null;
  }
  /** Macht aus einer Verbindung Ein- und Ausstiege, die wie Stopps in der Tour stehen. Warte- und Fahrzeit stecken im ersten Einstieg. */
  function halte(v) {
    return v.fahrten.flatMap((f, i) => [
      { id: 'ein' + f.ab, name: 'Haltestelle ' + f.von.name, lat: f.von.lat, lon: f.von.lon, art: 'Haltestelle', halt: 'ein', minuten: i ? 0 : Math.max(1, Math.round(v.minuten - v.gehen)), fahrt: { linie: f.linie, richtung: f.richtung, stationen: f.stationen, ab: f.ab, bis: f.nach.name } },
      { id: 'aus' + f.ab, name: f.nach.name, lat: f.nach.lat, lon: f.nach.lon, art: 'Haltestelle', halt: 'aus', minuten: 0, linie: f.weg }]);
  }
  /** Fahrt von einem Punkt bis zum Ausstieg. Ist die gespeicherte Linie weit weg (mitten in der Fahrt neu geladen), reicht eine Gerade. */
  function fahrtTeil(von, aus) {
    const l = aus.linie || [], passt = l.length > 1 && abstand(von, { lon: l[0][0], lat: l[0][1] }) < 200;
    return { fahrt: true, linie: passt ? l : [[von.lon, von.lat], [aus.lon, aus.lat]] };
  }
  /** Fügt Fußwege und Fahrten zu einem Weg zusammen. meter zählt nur, was man läuft. */
  function fuege(teile) {
    const w = { linie: [], meter: 0, manoever: [], enden: [], tueren: [], fahrten: [] }; let s = 0;
    for (const t of teile) {
      if (t.fahrt) { for (let i = 1; i < t.linie.length; i++) s += abstand({ lon: t.linie[i - 1][0], lat: t.linie[i - 1][1] }, { lon: t.linie[i][0], lat: t.linie[i][1] }); w.enden.push(s); w.tueren.push(null); w.fahrten.push(t.linie); }
      else { w.manoever.push(...t.manoever.map(m => ({ ...m, weg: m.weg + s }))); w.enden.push(...t.enden.map(e => e + s)); w.tueren.push(...t.tueren); w.meter += t.meter; s += t.meter; }
      for (const p of t.linie) w.linie.push(p);
    }
    return w;
  }

  // ---------- Wann wird geredet?
  /** Gibt den Anlass zurück oder null. z: jetzt, frei, seit (ms seit letzter Rede oder Anfrage), takt (ms), weg (m seit letzter Anfrage), stand (Anfragen im Stehen), neu (bestes Gewicht neuer Orte in der Nähe) */
  function anlass(z) {
    if (!z.frei) return null;
    if (z.neu >= 3 && z.seit >= Math.max(20000, z.takt / 3)) return 'ort';
    if (z.seit >= z.takt && (z.weg >= 30 || z.stand < 1)) return 'zeit';
    return null;
  }

  /** Teilt Text in Sätze zum Vorlesen. „18. Jahrhundert“ und „St. Stephan“ bleiben zusammen. */
  function saetze(text) {
    const t = String(text || '').replace(/[*_#`]+/g, '').replace(/\s+/g, ' ').trim(), l = []; let a = 0;
    for (const m of t.matchAll(/[.!?…]+["“”»)]*\s+(?=["„«(]?[A-ZÄÖÜ0-9])/g)) {
      const davor = t.slice(a, m.index), wort = (davor.match(/(\S+)$/) || ['', ''])[1];
      if (t[m.index] === '.' && (/^\(?\d+$/.test(wort) && !/^\(?1\d{3}$|^\(?20\d\d$/.test(wort) || /^(St|Dr|Prof|Hl|Nr|ca|bzw|u|a|z|B|d|h|Chr|Jh|usw|geb|gest|[A-ZÄÖÜ])$/.test(wort.replace(/^.*\./, '')))) continue;
      const e = m.index + m[0].length; l.push(t.slice(a, e).trim()); a = e;
    }
    if (a < t.length) l.push(t.slice(a).trim());
    return l;
  }
  const dauerText = m => { m = Math.round(m); return m < 60 ? m + ' Min.' : Math.floor(m / 60) + ' Std.' + (m % 60 ? ' ' + m % 60 + ' Min.' : ''); };
  const wegText = m => m < 1000 ? Math.round(m / 10) * 10 + ' m' : (m / 1000).toFixed(1).replace('.', ',') + ' km';

  return { abstand, peilung, versetzt, himmel, lage, gehrichtung, tempo, aufLinie, orteAus, ohneDoppelte, gewicht, laenge, sortiere, plane, manoever, WEIT, mitOepnv, entpacke, verbindung, halte, fahrtTeil, fuege, anlass, saetze, dauerText, wegText };
});
