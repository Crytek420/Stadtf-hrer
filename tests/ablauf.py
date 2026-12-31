"""Spielt eine ganze Tour im Browser durch, mit nachgebauten Kartendiensten, KI, Android-Brücke und einem Fußgänger."""
import json, math, re, sys, threading, functools, http.server, pathlib
from urllib.parse import unquote, urlparse, parse_qs
from playwright.sync_api import sync_playwright
WWW = pathlib.Path(__file__).parent.parent / 'www'; BILD = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else None
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=str(WWW))); threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{srv.server_port}/index.html'
S = (47.4876, 19.0603)
def bei(n, o): return dict(lat=S[0] + n / 111195, lon=S[1] + o / (111195 * math.cos(math.radians(S[0]))))
ORTE = [('Große Markthalle', -70, -130), ('Nationalmuseum', 330, 160), ('Kálvin tér', 170, 130), ('Freiheitsbrücke', -210, -350), ('Universitätskirche', 420, -90), ('Corvinus-Universität', -180, -230), ('Ungarische Altstadt <img src=x onerror=window.XSS=1>', 500, 300)]
def elemente(ql):
    if 'cafe' in ql: return [dict(type='node', id=90 + i, tags=dict(amenity='cafe', name=f'Café {i}'), **bei(200 + i * 40, 40)) for i in range(3)]
    return [dict(type='way', id=i + 1, center=bei(n, o), tags={'name': name, 'wikipedia': 'de:' + name, 'historic': 'yes'}) for i, (name, n, o) in enumerate(ORTE)]
class Welt:
    def __init__(s): s.ki = []; s.fehler = None; s.overpass_tot = False; s.osrm_tot = False; s.stumm = False; s.pause_turn = False
    def antwort(s, methode, url, inhalt, kopf):
        u = urlparse(url); q = parse_qs(u.query)
        if 'overpass' in u.netloc: return (504, 'weg') if s.overpass_tot else (200, json.dumps(dict(elements=elemente(unquote(inhalt)))))
        if 'wikipedia' in u.netloc:
            if q.get('list') == ['geosearch']: return 200, json.dumps(dict(query=dict(geosearch=[dict(pageid=i, title=o[0], **bei(o[1], o[2])) for i, o in enumerate(ORTE)])))
            return 200, json.dumps(dict(query=dict(pages={'1': dict(extract='Gesicherter Artikeltext.')})))
        if 'nominatim' in u.netloc: return 200, json.dumps([dict(lat=str(S[0]), lon=str(S[1]), name='Vámház körút', display_name='Vámház körút, Budapest')])
        if 'routing' in u.netloc:
            if s.osrm_tot: return 503, ''
            p = [tuple(map(float, x.split(','))) for x in url.split('?')[0].split('/')[-1].split(';')]
            def d(a, b): return math.hypot((a[0] - b[0]) * 75150, (a[1] - b[1]) * 111195)
            if '/table/' in url: return 200, json.dumps(dict(code='Ok', distances=[[d(a, b) for b in p] for a in p]))
            legs = []; linie = [p[0]]
            for a, b in zip(p, p[1:]):
                e = (b[0], a[1]); linie += [e, b]
                legs.append(dict(distance=d(a, e) + d(e, b), steps=[dict(distance=d(a, e), maneuver=dict(type='depart')), dict(distance=d(e, b), name='Váci utca', maneuver=dict(type='turn', modifier='left')), dict(distance=0, maneuver=dict(type='arrive'))]))
            return 200, json.dumps(dict(code='Ok', routes=[dict(distance=sum(l['distance'] for l in legs), geometry=dict(coordinates=linie), legs=legs)], waypoints=[dict(location=x) for x in p]))
        if 'anthropic' in u.netloc:
            b = json.loads(inhalt); s.ki.append(b); assert kopf['x-api-key'] == 'sk-ant-test1234' and 'thinking' not in b
            if s.fehler: return s.fehler
            use = dict(input_tokens=2000, output_tokens=300)
            if s.pause_turn: s.pause_turn = False; return 200, json.dumps(dict(stop_reason='pause_turn', usage=use, content=[dict(type='server_tool_use', id='x', name='web_search', input={})]))
            n = json.loads(b['messages'][0]['content'])
            if 'orte' in n: a = dict(titel='Rund um den Kálvin tér', stopps=[dict(id=o['id'], warum='Lohnt sich.', wichtig=5 - i % 4, minuten=4) for i, o in enumerate(n['orte'])] + [dict(id='erfunden', warum='', wichtig=9, minuten=999)], pausen=[o['id'] for o in n['zwischenstopps']], gesucht=[])
            else:
                x = n.get('stopp') or (n['umgebung'] or [dict(name='die Stadt', id='')])[0]
                a = dict(sprich=not s.stumm, text='' if s.stumm else f"Das hier ist {x['name']}. Gebaut im 19. Jahrhundert. Nummer {len(s.ki)}.", orte=[x['id']])
            return 200, json.dumps(dict(stop_reason='end_turn', usage=use, content=[dict(type='text', text='Ich suche kurz.'), dict(type='text', text=json.dumps(a))]))
        return 404, ''
BRUECKE = """window.LOG=[];window.UHR=0;window.GEHEIM=%s;const echt=Date.now.bind(Date),t0=echt();Date.now=()=>t0+window.UHR*1000+(echt()-t0);
window.SF={http:(i,m,u,k,b)=>window.pyHttp(m,u,k,b).then(r=>sfHttp(i,r[0],r[1])),geheimLies:()=>GEHEIM,geheimSchreib:s=>{GEHEIM=s},orten(){},tour(t){LOG.push(['tour',t])},tourEnde(){LOG.push(['ende'])},notiz(t){LOG.push(['notiz',t])},
sprich(i,t){LOG.push(['sprich',t]);window.LETZT=i},still(){LOG.push(['still'])},stimmen:()=>JSON.stringify([{id:'de-x-a',guete:500,netz:true,land:'DE'},{id:'de-x-b',guete:400,netz:false,land:'DE'}]),stimme(n){LOG.push(['stimme',n])},mikro(){sfGehoert('Was ist das da links?')}};"""
OK = 0
def pruef(b, was):
    global OK
    if not b: raise AssertionError(was)
    OK += 1
def warte(p, bedingung, ms=8000):
    # Nicht wait_for_function: Das nutzt eval, und das verbietet die Sicherheitsregel der Seite
    for _ in range(ms // 10):
        if p.evaluate(bedingung): return
        p.wait_for_timeout(10)
    raise AssertionError('Zeit abgelaufen: ' + bedingung)
class Lauf:
    def __init__(s, br, welt, geheim='sk-ant-test1234', dunkel=False):
        s.w = welt; s.c = br.new_context(viewport=dict(width=390, height=844), color_scheme='dark' if dunkel else 'light', device_scale_factor=2); s.p = s.c.new_page(); s.f = []
        s.p.on('pageerror', lambda e: s.f.append(str(e))); s.p.on('console', lambda m: m.type in ('error','warning') and 'net::' not in m.text and print('   Konsole:', m.text[:200])); s.p.expose_function('pyHttp', lambda m, u, k, b: list(welt.antwort(m, u, b, json.loads(k))))
        s.p.route('https://**', lambda r: r.abort()); s.p.add_init_script(BRUECKE % json.dumps(geheim)); s.p.goto(URL); s.pos = dict(lat=S[0], lon=S[1])
    def js(s, c): return s.p.evaluate(c)
    def ort(s, o, sek=5, acc=8):
        s.pos = o; s.js(f"UHR+={sek};sfOrt({{lat:{o['lat']},lon:{o['lon']},acc:{acc},speed:0,bearing:null}});0"); s.p.wait_for_timeout(15)
    def rede(s):
        for _ in range(60):
            if not s.js("Stimme.jetzt?(sfSprach(LETZT),1):0"): break
    def ruhe(s):
        warte(s.p, '!U||!U.arbeit&&!U.wegLaedt&&!U.orteLaedt')
    def geh(s, ziel, tempo=1.4, stopp=lambda: False):
        for _ in range(900):
            k = 111195 * math.cos(math.radians(S[0])); dn = (ziel['lat'] - s.pos['lat']) * 111195; do = (ziel['lon'] - s.pos['lon']) * k; d = math.hypot(dn, do)
            if d < 3 or stopp(): return
            m = min(d, tempo * 5); s.ort(dict(lat=s.pos['lat'] + dn / d * m / 111195, lon=s.pos['lon'] + do / d * m / k)); s.ruhe(); s.rede()
    def gesagt(s): return s.js("LOG.filter(x=>x[0]=='sprich').map(x=>x[1])")
    def bild(s, n):
        if BILD: s.p.wait_for_timeout(300); s.p.screenshot(path=str(BILD / (n + '.png')))
    def zu(s): pruef(not s.f, 'JS-Fehler: ' + str(s.f)); pruef(s.js('document.documentElement.scrollWidth<=innerWidth'), 'Seite zu breit'); s.c.close()
with sync_playwright() as pw:
    br = pw.chromium.launch(executable_path='/usr/bin/google-chrome' if pathlib.Path('/usr/bin/google-chrome').exists() else None)
    # 1. Ganze Tour
    w = Welt(); l = Lauf(br, w); l.ort(dict(lat=S[0], lon=S[1])); l.p.click('label[for=p_cafe]'); l.bild('1-planen')
    l.p.click('#los'); l.p.wait_for_selector('#plan h2:visible'); l.bild('2-plan')
    st = l.js("P.stopps.map(o=>({n:o.name,p:o.pause||'',h:!!o.heim,m:o.minuten}))"); pruef(sum(x['p'] == 'cafe' for x in st) == 1, 'genau ein Café'); pruef(st[-1]['h'], 'endet am Start'); pruef(all(x['m'] <= 30 for x in st), 'Minuten begrenzt'); pruef(l.js('window.XSS') is None, 'fremder Text bleibt Text')
    ziele = l.js('P.stopps.map(o=>({lat:o.lat,lon:o.lon,p:!!o.pause,n:o.name}))'); l.p.click('#startTour'); pruef(l.js("LOG.some(x=>x[0]=='tour')"), 'Android-Dienst startet')
    for i, z in enumerate(ziele):
        l.geh(z, stopp=lambda: l.js('!T||T.ziel') is True or l.js('T?T.ziel:99') > i); l.ruhe(); l.ort(l.pos); l.ruhe()
        if i == 1: l.bild('3-tour')
        if z['p']:
            pruef(l.js('U.pause'), 'Café: Pause an'); n = len(w.ki); l.rede()
            for _ in range(30): l.ort(l.pos, 60)
            pruef(len(w.ki) == n, 'in der Pause keine KI-Aufrufe')
        l.rede()
    l.ort(l.pos); l.rede(); l.ort(l.pos); pruef(l.js('T===null'), 'Tour endet von selbst'); pruef(l.js("LOG.at(-1)[0]=='ende'||LOG.some(x=>x[0]=='ende')"), 'Dienst endet')
    g = l.gesagt()
    for z in ziele[:-1]:
        if not z['p']: pruef(any(t.startswith('Das hier ist ' + z['n'][:12]) for t in g), 'erzählt von ' + z['n'])
    pruef(any('Gleich links' in t for t in g), 'Abbiegen angesagt'); pruef(any('19. Jahrhundert' in t for t in g), 'Satz bleibt ganz'); pruef(any('wieder am Start' in t for t in g), 'Abschied')
    print('  Tour:', len(ziele), 'Stopps,', len(w.ki), 'KI-Aufrufe,', len(g), 'Sätze'); l.zu()
    # 2. Freie Runde: Stillstand, links/rechts, Frage, Pause, Fehler
    w = Welt(); l = Lauf(br, w); l.ort(dict(lat=S[0], lon=S[1])); l.p.click('#frei'); l.rede(); l.geh(bei(120, 0)); n = len(w.ki); pruef(n >= 1, 'erzählt beim Laufen')
    x = [json.loads(b['messages'][0]['content']) for b in w.ki][-1]; pruef(x['gehrichtung'] in ('Norden', 'unbekannt'), 'Gehrichtung'); 
    for o in x['umgebung']: pruef(('links' in o['lage']) == (next(q for q in ORTE if q[0] == o['name'])[2] < 0) or not re.search('links|rechts', o['lage']), 'Seite stimmt: ' + str(o))
    for _ in range(60): l.ort(l.pos, 60); l.ruhe(); l.rede()
    pruef(len(w.ki) - n <= 9, f'eine Stunde Stillstand kostet fast nichts ({len(w.ki) - n})')
    l.p.click('#mikro'); l.ruhe(); pruef(json.loads(w.ki[-1]['messages'][0]['content'])['frage'] == 'Was ist das da links?', 'Frage kommt an'); pruef(w.ki[-1]['tools'][0]['max_uses'] == 2, 'Suche erlaubt'); l.bild('4-frage'); l.rede()
    w.pause_turn = True; l.p.click('#mehr'); l.ruhe(); pruef(len(w.ki[-1]['messages']) == 2, 'pause_turn wird fortgesetzt'); l.rede()
    w.stumm = True; n = len(l.gesagt()); l.geh(bei(420, 0)); pruef(len(l.gesagt()) == n, 'KI darf schweigen'); w.stumm = False
    w.fehler = (401, '{"error":{"message":"invalid x-api-key"}}'); n = len(w.ki); l.p.click('#mehr'); l.ruhe(); pruef('Schlüssel stimmt nicht' in l.p.inner_text('#text'), 'klare Meldung')
    for _ in range(8): l.ort(l.pos, 5)
    pruef(len(w.ki) == n + 1, 'kein Dauerfeuer bei falschem Schlüssel'); w.fehler = None
    l.p.click('#pause'); n = len(w.ki); l.rede(); l.geh(bei(500, 60)); pruef(len(w.ki) == n, 'Pause ist Pause'); l.p.click('#pause')
    l.ort(l.pos, 9 * 3600); l.rede(); l.ort(l.pos); pruef(l.js('T===null'), 'vergessene Tour endet'); l.zu()
    # 3. Dienste fallen aus, Seite wird neu geladen, übersprungener Stopp
    w = Welt(); w.overpass_tot = w.osrm_tot = True; l = Lauf(br, w, dunkel=True); l.p.fill('#start', 'Vámház körút'); l.p.click('#los'); l.p.wait_for_selector('#plan h2:visible'); pruef(l.js('P.weg===null&&P.stopps.length>2'), 'Plan auch ohne Overpass und OSRM'); l.bild('5-dunkel')
    l.p.click('#startTour'); w.osrm_tot = False; l.ort(dict(lat=S[0], lon=S[1])); l.ort(l.pos, 40); l.ruhe(); l.ort(l.pos, 40); l.ruhe(); pruef(l.js('!!T.weg'), 'Weg wird nachgeholt')
    z = l.js('T.stopps[1]'); l.rede(); l.geh(z, stopp=lambda: l.js('T.ziel') >= 2); pruef(l.js('T.ziel') == 2, 'Abkürzung zählt'); l.p.click('#skip'); pruef(l.js('T.ziel') == 3, 'Weiter-Knopf'); l.ruhe()
    l.p.reload(); l.p.click('#weiterJa'); pruef(l.js('T.ziel') == 3, 'Tour überlebt Neuladen'); l.p.click('#ende'); pruef(l.js('T!==null'), 'Beenden fragt nach'); l.p.click('#ende'); pruef(l.js('T===null'), 'beendet'); l.zu()
    # 4. Tram: Ort wird vorausgerechnet, kein Umplanen, keine Abbiege-Ansagen
    w = Welt(); l = Lauf(br, w); l.ort(bei(-600, 0)); l.p.click('#frei'); l.geh(bei(500, 0), 9); x = json.loads(w.ki[-1]['messages'][0]['content']); pruef('fährt' in x['bewegung'], 'merkt, dass man fährt'); l.zu()
    # 5. Ohne Schlüssel; Schlüssel eintragen
    l = Lauf(br, Welt(), geheim=''); l.p.click('#los'); pruef(l.js("document.getElementById('einst').open"), 'fragt nach Schlüssel'); l.p.fill('#schluessel', 'sk-ant-test1234'); l.p.select_option('#stimme', 'de-x-b'); pruef(l.js("LOG.some(x=>x[0]=='stimme'&&x[1]=='de-x-b')") and any('Stadtführer' in t for t in l.gesagt()), 'Stimme wird gewählt und vorgespielt'); l.bild('6-einst'); l.p.click('#fertig'); l.p.wait_for_timeout(50); pruef(l.js('GEHEIM') == 'sk-ant-test1234', 'Schlüssel gespeichert'); pruef(l.js('E.stimme') == 'de-x-b', 'Stimme gemerkt'); l.p.click('#zuEinst'); pruef(l.p.input_value('#stimme') == 'de-x-b', 'Stimme bleibt gewählt'); l.p.click('#fertig'); pruef('sk-ant' not in l.js('JSON.stringify(localStorage)'), 'Schlüssel nicht im Webspeicher'); l.zu()
    # 6. Normaler Browser ohne Android-Teil
    c = br.new_context(viewport=dict(width=1200, height=800), geolocation=dict(latitude=S[0], longitude=S[1]), permissions=['geolocation']); p = c.new_page(); f = []; p.on('pageerror', lambda e: f.append(str(e))); p.route('https://**', lambda r: r.abort()); p.goto(URL); warte(p, '!!S.pos'); pruef(not f and p.is_hidden('#mikro'), 'läuft im Browser ' + str(f)); c.close(); br.close()
print(f'Alles grün, {OK} Prüfungen')
