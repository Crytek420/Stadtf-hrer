const t = require('node:test'), a = require('node:assert'), K = require('../www/kern.js');
const P = { lat: 47.5056, lon: 19.0460 }; // Kossuth tér, Tram fährt nach Süden
t('Parlament liegt rechts, wenn man am Ufer nach Süden fährt und es im Westen steht', () => {
  const w = K.versetzt(P, 270, 80), o = K.versetzt(P, 90, 80);
  a.equal(K.lage(P, 180, w), 'rechts'); a.equal(K.lage(P, 180, o), 'links'); a.equal(K.lage(P, 0, w), 'links');
  a.equal(K.lage(P, 350, K.versetzt(P, 10, 80)), 'geradeaus voraus'); a.equal(K.lage(P, 180, K.versetzt(P, 0, 80)), 'hinten');
  a.equal(K.lage(P, null, w), 'in Richtung Westen'); });
t('Abstand und Versetzen passen zusammen', () => { for (const g of [0, 45, 133, 270]) { const q = K.versetzt(P, g, 500); a.ok(Math.abs(K.abstand(P, q) - 500) < 2); a.ok(Math.abs(K.peilung(P, q) - g) < 1); } });
t('Gehrichtung: Zittern im Stehen zählt nicht', () => {
  const s = [0, 1, 2, 3].map(i => ({ ...K.versetzt(P, i * 90, 4), t: i * 5000, acc: 8 })); a.equal(K.gehrichtung(s, 16000), null);
  const g = [0, 1, 2, 3, 4].map(i => ({ ...K.versetzt(P, 180, i * 7), t: i * 5000, acc: 8 })); a.ok(Math.abs(K.gehrichtung(g, 21000) - 180) < 2); a.ok(Math.abs(K.tempo(g, 21000) - 1.4) < 0.05);
  a.equal(K.gehrichtung(g, 200000), null); });
t('aufLinie misst Abstand und Fortschritt, auch auf dem Rückweg derselben Straße', () => {
  const b = K.versetzt(P, 0, 200), l = [[P.lon, P.lat], [b.lon, b.lat], [P.lon, P.lat]], q = K.versetzt(K.versetzt(P, 0, 50), 90, 20);
  let r = K.aufLinie(q, l, 0); a.ok(Math.abs(r.ab - 20) < 1 && Math.abs(r.weg - 50) < 2); r = K.aufLinie(q, l, 250); a.ok(Math.abs(r.weg - 350) < 3); });
t('Orte: Unbrauchbares und Doppeltes fliegt raus', () => {
  const o = K.orteAus({ elements: [{ type: 'way', id: 1, center: P, tags: { name: 'Országház', 'name:de': 'Parlament', wikipedia: 'hu:Országház', wikidata: 'Q1', tourism: 'attraction' } }, { type: 'relation', id: 2, center: P, tags: { name: 'Országház', wikidata: 'Q1', wikipedia: 'hu:Országház' } },
    { type: 'relation', id: 3, center: P, tags: { type: 'route', name: 'Tram 2', wikidata: 'Q2' } }, { type: 'node', id: 4, ...P, tags: { place: 'suburb', name: 'V.', wikidata: 'Q3' } }, { type: 'node', id: 5, tags: { name: 'x' } }] });
  a.equal(o.length, 1); a.equal(o[0].name, 'Parlament'); a.ok(o[0].gewicht >= 3); });
function matrix(p) { return p.map(x => p.map(y => K.abstand(x, y) * 1.3)); }
t('Planung hält die Zeit ein, bei jeder Dauer', () => {
  let z = 7; const r = () => (z = z * 16807 % 2147483647) / 2147483647;
  for (const minuten of [30, 60, 120, 240]) for (const rund of [true, false]) for (let n = 0; n < 8; n++) {
    const p = [P]; for (let i = 0; i < 16; i++) p.push({ ...K.versetzt(P, r() * 360, 100 + r() * 1800), wichtig: 1 + Math.floor(r() * 5), minuten: 4 }); for (let i = 0; i < 4; i++) p.push({ ...K.versetzt(P, r() * 360, r() * 700), pause: 'cafe', minuten: minuten > 60 ? 30 : 10 });
    const M = matrix(p), e = K.plane(p, M, { minuten, rund }), stopps = e.folge.filter(i => !p[i].pause);
    a.equal(new Set(e.folge).size, e.folge.length); a.equal(e.folge.length - stopps.length, 1, 'genau eine Café-Pause'); a.ok(stopps.length >= 1);
    if (stopps.length > 1) a.ok(e.minuten <= minuten * 1.05 + 0.01, minuten + ' → ' + e.minuten); } });
t('Reihenfolge: Rundweg um ein Quadrat ist kreuzungsfrei', () => { const e = [[0, 300], [90, 300], [180, 300], [270, 300]].map(([g, m]) => K.versetzt(P, g, m)), p = [P, e[0], e[2], e[1], e[3]], M = matrix(p); a.ok(K.laenge(K.sortiere([1, 2, 3, 4], M, true), M, true) < 300 * 1.3 * (2 + 3 * Math.SQRT2) + 5); });
t('Ein einziger, unerreichbar ferner Stopp hängt die Planung nicht auf', () => { const p = [P, { ...K.versetzt(P, 0, 9000), wichtig: 1, minuten: 4 }]; a.deepEqual(K.plane(p, matrix(p), { minuten: 30, rund: true }).folge, [1]); a.deepEqual(K.plane([P], [[0]], { minuten: 30, rund: true }).folge, []); });
t('Anlass: nie dazwischenreden, im Stehen verstummen', () => {
  const b = { frei: true, seit: 130000, takt: 120000, weg: 100, stand: 0, neu: 0 };
  a.equal(K.anlass(b), 'zeit'); a.equal(K.anlass({ ...b, frei: false }), null); a.equal(K.anlass({ ...b, seit: 50000 }), null); a.equal(K.anlass({ ...b, seit: 50000, neu: 5 }), 'ort'); a.equal(K.anlass({ ...b, seit: 5000, neu: 5 }), null); a.equal(K.anlass({ ...b, weg: 3, stand: 1 }), null); });
t('Sätze: Jahrhunderte und Abkürzungen bleiben ganz', () => {
  a.deepEqual(K.saetze('Im 19. Jahrhundert baute St. Stephan. Das war 1904. Dann kam z. B. Franz. Toll!'), ['Im 19. Jahrhundert baute St. Stephan.', 'Das war 1904.', 'Dann kam z. B. Franz.', 'Toll!']); a.deepEqual(K.saetze(''), []); });
t('Abbiegen: Strecke zählt auch über nicht angesagte Schritte', () => { const m = K.manoever({ legs: [{ steps: [{ distance: 100, maneuver: { type: 'depart', modifier: 'left' } }, { distance: 50, name: 'Váci utca', maneuver: { type: 'turn', modifier: 'right' } }, { distance: 0, maneuver: { type: 'arrive', modifier: 'left' } }] }] }); a.equal(m.length, 1); a.equal(m[0].weg, 100); a.equal(m[0].text, 'Gleich rechts, Váci utca.'); });
