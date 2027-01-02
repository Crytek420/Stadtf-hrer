"""Spielt eine ganze Tour im Browser durch, mit nachgebauten Kartendiensten, KI, Android-Brücke und einem Fußgänger."""
import datetime, json, math, re, sys, threading, functools, http.server, pathlib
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
def polylinie(p):
    aus = ''; vor = (0, 0)
    for la, lo in p:
        j = (round(la * 1e6), round(lo * 1e6))
        for d in (j[0] - vor[0], j[1] - vor[1]):
            d = ~(d << 1) if d < 0 else d << 1
            while d >= 32: aus += chr((32 | d & 31) + 63); d >>= 5
            aus += chr(d + 63)
        vor = j
    return aus
class Welt:
    def __init__(s): s.ki = []; s.fehler = None; s.overpass_tot = False; s.osrm_tot = False; s.stumm = False; s.pause_turn = False; s.bahn = []; s.bahn_tot = False; s.weit = False; s.openai = []; s.openai_fehler = None
    def antwort(s, methode, url, inhalt, kopf):
        u = urlparse(url); q = parse_qs(u.query)
        if 'overpass' in u.netloc:
            e = elemente(unquote(inhalt))
            if s.weit and 'cafe' not in unquote(inhalt): e = e[:3] + [dict(type='way', id=50 + i, center=bei(3000 + i * 150, 100), tags={'name': f'Fernziel {i}', 'wikipedia': f'de:Fernziel {i}', 'historic': 'yes'}) for i in range(3)]
            return (504, 'weg') if s.overpass_tot else (200, json.dumps(dict(elements=e)))
        if 'transitous' in u.netloc:
            s.bahn.append(q)
            if s.bahn_tot: return 503, ''
            a, b = [dict(zip(('lat', 'lon'), map(float, q[k][0].split(',')))) for k in ('fromPlace', 'toPlace')]
            t0 = datetime.datetime.fromisoformat(q['time'][0].replace('Z', '+00:00')); zeit = lambda m: (t0 + datetime.timedelta(minutes=m)).isoformat().replace('+00:00', 'Z')
            ein, aus = dict(name='Kálvin tér', lat=a['lat'] + .0012, lon=a['lon']), dict(name='Endstelle', lat=b['lat'] - .0012, lon=b['lon']); pl = lambda *p: dict(points=polylinie([(x['lat'], x['lon']) for x in p]), precision=6, length=len(p))
            bein = lambda m, x, y, v, n, **k: dict(mode=m, duration=(n - v) * 60, startTime=zeit(v), endTime=zeit(n), legGeometry=pl(x, y), **{'from': x, 'to': y}, **k)
            return 200, json.dumps(dict(direct=[], itineraries=[dict(duration=900, startTime=zeit(0), endTime=zeit(15), transfers=0, id='x', legs=[bein('WALK', dict(name='START', **a), ein, 0, 2), bein('TRAM', ein, aus, 5, 13, displayName='47', headsign='Deák tér', intermediateStops=[{}, {}, {}]), bein('WALK', aus, dict(name='END', **b), 13, 15)])]))
        if 'wikipedia' in u.netloc:
            if q.get('list') == ['geosearch']: return 200, json.dumps(dict(query=dict(geosearch=[dict(pageid=i, title=o[0], **bei(o[1], o[2])) for i, o in enumerate(ORTE)])))
            return 200, json.dumps(dict(query=dict(pages={'1': dict(extract='Gesicherter Artikeltext.')})))
        if 'nominatim' in u.netloc and 'reverse' in u.path: return 200, json.dumps(dict(display_name='Vámház körút 9, Budapest'))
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
        if 'openai' in u.netloc:
            b = json.loads(inhalt); s.openai.append(b); assert kopf['authorization'] == 'Bearer sk-openai-9876' and 'x-api-key' not in kopf and b['text']['format']['strict'] and b['store'] is False
            if s.openai_fehler: return s.openai_fehler
            n = json.loads(b['input']); a = dict(titel='Mit GPT', stopps=[dict(id=o['id'], warum='Ja.', wichtig=3, minuten=4) for o in n['orte']], pausen=[], gesucht=[]) if 'orte' in n else dict(sprich=True, text='Hier spricht GPT.', orte=[])
            return 200, json.dumps(dict(status='completed', usage=dict(input_tokens=1000, output_tokens=100), output=[dict(type='reasoning', summary=[]), dict(type='web_search_call', action=dict(type='search')), dict(type='message', content=[dict(type='output_text', text=json.dumps(a), annotations=[dict(type='url_citation', url='https://example.org/a', title='Beispielquelle')])])]))
        if 'anthropic' in u.netloc:
            b = json.loads(inhalt); s.ki.append(b); assert kopf['x-api-key'] == 'sk-ant-test1234' and 'thinking' not in b
            if s.fehler: return s.fehler
            use = dict(input_tokens=2000, output_tokens=300)
            if s.pause_turn: s.pause_turn = False; return 200, json.dumps(dict(stop_reason='pause_turn', usage=use, content=[dict(type='server_tool_use', id='x', name='web_search', input={})]))
            n = json.loads(b['messages'][0]['content'])
            if 'verlauf' in n: a = s.rede(n)
            elif 'orte' in n: a = dict(titel='Rund um den Kálvin tér', stopps=[dict(id=o['id'], warum='Lohnt sich.', wichtig=5 - i % 4, minuten=4) for i, o in enumerate(n['orte'])] + [dict(id='erfunden', warum='', wichtig=9, minuten=999)], pausen=[o['id'] for o in n['zwischenstopps']], gesucht=[])
            else:
                x = n.get('stopp') or (n['umgebung'] or [dict(name='die Stadt', id='')])[0]
                a = dict(sprich=not s.stumm, text='' if s.stumm else f"Das hier ist {x['name']}. Gebaut im 19. Jahrhundert. Nummer {len(s.ki)}.", orte=[x['id']])
            return 200, json.dumps(dict(stop_reason='end_turn', usage=use, content=[dict(type='text', text='Ich suche kurz.'), dict(type='text', text=json.dumps(a))]))
        return 404, ''
BRUECKE = """window.LOG=[];window.UHR=0;window.GEHEIM=%s;window.GEHEIMO='';window.NACHT=false;const echt=Date.now.bind(Date),t0=echt();Date.now=()=>t0+window.UHR*1000+(echt()-t0);
window.SF={http:(i,m,u,k,b)=>window.pyHttp(m,u,k,b).then(r=>sfHttp(i,r[0],r[1])),geheimLies:w=>w=='openai'?GEHEIMO:GEHEIM,geheimSchreib:(w,s)=>{if(w=='openai')GEHEIMO=s;else GEHEIM=s},nacht:()=>NACHT,grund(d){LOG.push(['grund',d])},orten(){},tour(t){LOG.push(['tour',t])},tourEnde(){LOG.push(['ende'])},notiz(t){LOG.push(['notiz',t])},
sprich(i,t){LOG.push(['sprich',t]);window.LETZT=i},still(){LOG.push(['still'])},stimmen:()=>JSON.stringify([{id:'de-x-a',guete:500,netz:true,land:'DE'},{id:'de-x-b',guete:400,netz:false,land:'DE'}]),stimme(n){LOG.push(['stimme',n])},hoere(){LOG.push(['hoere'])},hoerAuf(){LOG.push(['hoerAuf'])}};"""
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
    def __init__(s, br, welt, geheim='sk-ant-test1234', dunkel=False, hand=True):
        s.w = welt; s.c = br.new_context(viewport=dict(width=390, height=844), color_scheme='dark' if dunkel else 'light', device_scale_factor=2); s.p = s.c.new_page(); s.f = []
        s.p.on('pageerror', lambda e: s.f.append(str(e))); s.p.on('console', lambda m: m.type in ('error','warning') and 'net::' not in m.text and print('   Konsole:', m.text[:200])); s.p.expose_function('pyHttp', lambda m, u, k, b: list(welt.antwort(m, u, b, json.loads(k))))
        s.p.route('https://**', lambda r: r.abort()); s.p.add_init_script(BRUECKE % json.dumps(geheim) + ('NACHT=true;' if dunkel else '')); s.p.goto(URL); hand and s.p.click('#vonHand'); s.pos = dict(lat=S[0], lon=S[1])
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
def gespraech(br):
    ang = lambda **k: dict(dict(start='', dauer_minuten=0, beginn='', ende='offen', bus_und_bahn='offen', pausen=[], wuensche='', gruppe='offen'), **k)
    w = Welt(); w.skript = []; w.rede = lambda n: w.skript.pop(0)
    def sag(text, aktion='reden', streichen=(), **k): w.skript.append(dict(sag=text, aktion=aktion, streichen=list(streichen), angaben=ang(**k)))
    l = Lauf(br, w, hand=False); l.ort(dict(lat=S[0], lon=S[1])); l.bild('20-start')
    stand = lambda x: warte(l.p, f"G&&G.stand==='{x}'"); hoeren = lambda: l.js("LOG.filter(x=>x[0]=='hoere').length")
    def runde(antwort): l.rede(); stand('hoert'); l.js("sfHoer('bereit','')"); l.js(f"sfHoer('teil',{json.dumps(antwort[:9])});sfHoer('text',{json.dumps(antwort)})")
    sag('Hallo ihr! Wie viel Zeit habt ihr?', 'starten'); l.p.click('#sprechen'); stand('spricht'); pruef(hoeren() == 0, 'hört nicht zu, solange es spricht'); pruef(l.js('T===null'), 'startet nicht von selbst')
    n = json.loads(w.ki[-1]['messages'][0]['content']); pruef('Vámház' in n['standort']['adresse'] and 'tools' not in w.ki[-1], 'KI kennt den Ort')
    l.rede(); stand('hoert'); pruef(hoeren() == 1, 'hört danach von selbst zu'); l.js("sfHoer('nichts','')"); pruef(hoeren() == 2, 'hört einmal nach'); l.js("sfHoer('nichts','')"); pruef(hoeren() == 2 and l.js('G.stand') == 'wartet', 'lauscht nicht endlos'); l.p.click('#sprechen'); stand('hoert')
    sag('Worauf habt ihr Lust?', dauer_minuten=120, gruppe='mehrere'); l.js("sfHoer('text','Zwei Stunden')"); stand('spricht'); l.bild('21-gespraech')
    l.p.click('#sprechen'); pruef(l.js('G.stand') == 'hoert', 'Unterbrechen geht')
    w.fehler = (529, '{}'); l.js("sfHoer('text','Geschichte und ein Café')"); warte(l.p, "G.stand==='wartet'"); w.fehler = None
    sag('Alles klar, ich suche euch was.', 'planen', dauer_minuten=120, ende='am_start', bus_und_bahn='nein', pausen=['cafe'], wuensche='Geschichte', gruppe='mehrere'); sag('Ich habe eine Route. Zuerst zum Kálvin tér. Soll es so losgehen?', 'planen', dauer_minuten=120, ende='am_start', pausen=['cafe'], wuensche='Geschichte')
    l.p.click('#sprechen'); warte(l.p, 'G&&P&&G.stand==="spricht"'); pruef(len(w.skript) == 0, 'plant nicht im Kreis'); pruef(l.js("E.dauer===120&&E.rund===1&&E.pausen[0]==='cafe'&&E.wunsch==='Geschichte'"), 'Angaben übernommen')
    plan = [json.loads(b['messages'][0]['content']) for b in w.ki if 'PLAN' not in b and 'orte' in json.loads(b['messages'][0]['content'])][-1]; pruef(plan['wuensche'] == 'Geschichte' and plan['dauer_minuten'] == 120, 'Planung kennt die Wünsche'); r = json.loads(w.ki[-1]['messages'][0]['content'])['route']; pruef(len(r['stopps']) > 2 and r['dauer_minuten'] <= 130, 'KI bekommt die echte Route'); l.bild('22-vorschlag')
    l.p.click('#redePlan'); pruef(l.p.is_visible('#stopps'), 'Liste ansehen'); l.p.click('#zurueck'); pruef(l.p.is_visible('#sprechen') and l.js('!!G&&!!P'), 'zurück ins Gespräch')
    weg = next(o for o in r['stopps'] if o.get('art') != 'Café' and o['id'] != 'heim'); vorher = l.js('P.stopps.length'); sag('Mach ich.', 'streichen', [weg['id']], dauer_minuten=120); sag('Ist raus. Losgehen?', dauer_minuten=120); l.p.fill('#tippT', 'Ohne ' + weg['name']); l.p.click('#tippen button'); warte(l.p, f'P.stopps.length==={vorher - 1}&&G.stand==="spricht"')
    sag('Los!', 'starten', dauer_minuten=120, gruppe='mehrere'); runde('Ja, passt, los gehts'); warte(l.p, 'T!==null'); pruef(l.p.is_visible('#tour') and l.js("G===null&&T.stopps.length>1&&LOG.some(x=>x[0]=='tour')"), 'Führung startet'); zahl = hoeren(); l.rede(); pruef(any('erstes Ziel' in t for t in l.gesagt()), 'sagt das erste Ziel'); pruef(l.js('T.kosten') > 0.03, 'Gespräch zählt bei den Kosten'); l.rede(); l.ort(l.pos); l.p.wait_for_timeout(400); pruef(hoeren() == zahl, 'Mikrofon bleibt in der Tour aus')
    l.p.click('#ende'); l.p.click('#ende'); pruef(l.p.is_visible('#sprechen'), 'danach wieder am Anfang')
    # Planung scheitert, KI fragt nach; später beginnen; Abbrechen mitten im Denken
    sag('Hallo!'); l.p.click('#sprechen'); stand('spricht'); w.overpass_tot = True; orte = ORTE[:]; ORTE.clear(); sag('Ich suche.', 'planen', dauer_minuten=60); sag('Hier finde ich nichts. Woanders?', dauer_minuten=60); runde('Eine Stunde'); warte(l.p, 'G.verlauf.some(x=>x.text.startsWith("Die Planung ist fehlgeschlagen"))&&G.stand==="spricht"'); ORTE.extend(orte); w.overpass_tot = False
    morgen = l.js('feldZeit(Date.now()+86400000)'); sag('Ich suche.', 'planen', dauer_minuten=60, beginn=morgen); sag('Passt das?', dauer_minuten=60, beginn=morgen); runde('Morgen früh'); warte(l.p, 'G&&P&&G.stand==="spricht"'); pruef(l.js('P.spaeter'), 'Beginn morgen'); sag('Bis morgen!', 'starten', dauer_minuten=60, beginn=morgen); runde('Ja'); warte(l.p, 'G===null'); pruef(l.js('T===null') and l.p.is_visible('#startTour'), 'startet morgen nicht schon heute')
    l.p.click('#zurueck'); l.p.click('#besprechen'); sag('Hallo!'); l.p.click('#sprechen'); l.p.click('#redeEnde'); l.p.wait_for_timeout(100); pruef(l.js('G===null') and l.p.inner_text('#blasen') == '', 'Abbrechen wirkt sofort'); l.zu()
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
    gespraech(br)
    # 2. Freie Runde: Stillstand, links/rechts, Frage, Pause, Fehler
    w = Welt(); l = Lauf(br, w); l.ort(dict(lat=S[0], lon=S[1])); l.p.click('#frei'); l.rede(); l.geh(bei(120, 0)); n = len(w.ki); pruef(n >= 1, 'erzählt beim Laufen')
    x = [json.loads(b['messages'][0]['content']) for b in w.ki][-1]; pruef(x['gehrichtung'] in ('Norden', 'unbekannt'), 'Gehrichtung'); 
    for o in x['umgebung']: pruef(('links' in o['lage']) == (next(q for q in ORTE if q[0] == o['name'])[2] < 0) or not re.search('links|rechts', o['lage']), 'Seite stimmt: ' + str(o))
    for _ in range(60): l.ort(l.pos, 60); l.ruhe(); l.rede()
    pruef(len(w.ki) - n <= 9, f'eine Stunde Stillstand kostet fast nichts ({len(w.ki) - n})')
    l.p.click('#mikro'); l.js("sfHoer('bereit','');sfHoer('teil','Was ist');sfHoer('text','Was ist das da links?')"); l.ruhe(); pruef(json.loads(w.ki[-1]['messages'][0]['content'])['frage'] == 'Was ist das da links?', 'Frage kommt an'); pruef(w.ki[-1]['tools'][0]['max_uses'] == 2, 'Suche erlaubt'); l.bild('4-frage'); l.rede()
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
    c = br.new_context(viewport=dict(width=1200, height=800), geolocation=dict(latitude=S[0], longitude=S[1]), permissions=['geolocation']); p = c.new_page(); f = []; p.on('pageerror', lambda e: f.append(str(e))); p.route('https://**', lambda r: r.abort()); p.goto(URL); warte(p, '!!S.pos'); pruef(not f and p.is_hidden('#mikro'), 'läuft im Browser ' + str(f)); c.close()
    # 7. Bus und Bahn: einsteigen, fahren, aussteigen
    def plane(l, std, bahn=True):
        l.ort(dict(lat=S[0], lon=S[1])); l.p.fill('#dauerH', str(std)); l.p.fill('#dauerM', '5'); l.p.press('#dauerM', 'Tab'); pruef(l.js('E.dauer') == std * 60 + 5, 'Dauer auf die Minute')
        if bahn: l.p.check('#oepnv')
    w = Welt(); w.weit = True; l = Lauf(br, w); plane(l, 3); l.bild('7-planen-bahn'); l.p.click('#los'); l.p.wait_for_selector('#plan h2:visible'); l.bild('8-plan-bahn')
    st = l.js('P.stopps'); art = [x.get('halt', '') for x in st]; pruef(art.count('ein') == 2 and art.count('aus') == 2, 'hin und zurück gefahren: ' + str(art)); pruef('Tram 47 Richtung Deák tér' in l.p.inner_text('#stopps') and '4 Stationen bis Endstelle' in l.p.inner_text('#stopps'), 'Fahrt steht im Plan')
    pruef(l.js('P.weg.meter') < 5000, 'Fahrt zählt nicht als Fußweg'); pruef(len(w.bahn) <= 8, f'wenige Fahrplanabfragen ({len(w.bahn)})'); pruef('bus_und_bahn' in w.ki[0]['messages'][0]['content'], 'KI weiß von Bus und Bahn')
    l.p.click('#startTour'); n = len(w.bahn)
    for i, z in enumerate(st):
        fertig = lambda: l.js('T?T.ziel:99') > i
        if z.get('halt') == 'aus': pruef(l.p.inner_text('#skip') == 'Bin raus', 'Knopf Aussteigen'); l.geh(z, 9, fertig)
        else:
            if z.get('halt') == 'ein': pruef(l.p.inner_text('#skip') == 'Bin drin', 'Knopf Einsteigen')
            l.geh(z, stopp=fertig)
        if i == art.index('ein'): l.bild('9-einsteigen')
        l.ruhe(); l.ort(l.pos); l.ruhe(); l.rede()
    g = l.gesagt(); pruef(any('Nehmt Tram 47' in t for t in g) and any('4 Stationen bis Endstelle' in t for t in g), 'Einsteigen angesagt'); pruef(any('Gleich aussteigen' in t for t in g) and any('Jetzt aussteigen' in t for t in g), 'Aussteigen angesagt'); pruef(any('wieder am Start' in t for t in g), 'kommt heim'); pruef(len(w.bahn) == n, 'keine Abfragen unterwegs'); l.zu()
    # Wer statt der Bahn läuft, kommt trotzdem weiter; Neuladen mitten in der Fahrt
    w = Welt(); w.weit = True; l = Lauf(br, w); plane(l, 3); l.p.click('#los'); l.p.wait_for_selector('#plan h2:visible'); l.p.click('#startTour'); i = l.js("T.stopps.findIndex(o=>o.halt=='ein')"); l.js(f'T.ziel={i};0'); l.geh(l.js(f'T.stopps[{i + 2}]'), stopp=lambda: l.js('T.ziel') > i + 1); pruef(l.js('T.ziel') > i, 'läuft weiter'); l.ruhe()
    l.js(f'T.ziel={i + 1};speichere();0'); l.p.reload(); l.p.click('#weiterJa'); l.ort(l.pos); l.ort(l.pos, 40); l.ruhe(); pruef(l.js('!!T.weg&&T.weg.fahrten.length>=1'), 'Weg nach Neuladen in der Fahrt'); l.zu()
    # Ausfall der Auskunft und zu wenig Zeit: zu Fuß, im Zeitrahmen
    w = Welt(); w.weit = w.bahn_tot = True; l = Lauf(br, w); plane(l, 2); l.p.click('#los'); l.p.wait_for_selector('#plan h2:visible'); pruef(l.js("!P.stopps.some(o=>o.halt)&&P.weg.meter/67<125"), 'ohne Auskunft zu Fuß'); pruef('Fahrplanauskunft' in l.p.inner_text('#meldung'), 'sagt warum'); l.zu()
    w = Welt(); w.weit = True; l = Lauf(br, w); plane(l, 2, False); l.p.click('#los'); l.p.wait_for_selector('#plan h2:visible'); pruef(not w.bahn, 'ausgeschaltet heißt keine Abfrage')
    # 8. Späterer Beginn
    l.p.click('#zurueck'); l.p.click('label[for=wann1]'); l.p.fill('#wann', '2031-05-17T20:15'); l.bild('10-spaeter'); l.p.click('#los'); l.p.wait_for_selector('#plan h2:visible'); pruef('17. Mai 2031' in json.loads(w.ki[-1]['messages'][0]['content'])['beginn'], 'KI kennt den Beginn'); pruef(l.p.inner_text('#planB').startswith('Samstag, 17. Mai, 20:15'), 'Beginn im Plan'); l.p.click('#zurueck')
    n = len(w.ki); l.p.fill('#wann', '2020-01-01T10:00'); l.p.click('#los'); pruef('Vergangenheit' in l.p.inner_text('#meldung') and len(w.ki) == n, 'Vergangenes wird abgelehnt')
    l.p.fill('#dauerH', '99'); l.p.press('#dauerH', 'Tab'); pruef(l.js('E.dauer') == 600, 'Dauer begrenzt'); l.zu()
    # 9. OpenAI und Darstellung
    w = Welt(); l = Lauf(br, w, geheim=''); l.p.click('#zuEinst'); l.p.fill('#schluesselO', 'sk-openai-9876'); l.p.click('label[for=d_dunkel]'); pruef(l.js("document.documentElement.dataset.design") == 'dunkel', 'dunkel sofort'); l.bild('11-einst-dunkel'); l.p.click('#fertig'); l.p.wait_for_timeout(50)
    pruef(l.js('GEHEIMO') == 'sk-openai-9876' and l.js('GEHEIM') == '' and l.js('E.modell').startswith('gpt-'), 'eigener Platz, Modell passt zum Schlüssel'); l.ort(dict(lat=S[0], lon=S[1])); l.p.click('#los'); l.p.wait_for_selector('#plan h2:visible'); pruef(l.p.inner_text('#planT') == 'Mit GPT' and not w.ki, 'Plan nur über OpenAI'); l.bild('12-plan-dunkel'); l.p.click('#startTour'); l.ruhe(); l.ort(l.pos); l.p.click('#mehr'); l.ruhe()
    pruef('Hier spricht GPT' in l.p.inner_text('#text') and l.p.get_attribute('#text a', 'href') == 'https://example.org/a', 'erzählt mit Quelle'); pruef(w.openai[-1]['tools'][0]['type'] == 'web_search', 'Websuche'); l.bild('13-tour-dunkel')
    w.openai_fehler = (429, '{"error":{"code":"insufficient_quota","message":"x"}}'); l.p.click('#mehr'); l.ruhe(); pruef('Guthaben' in l.p.inner_text('#text'), 'leeres Guthaben erkannt'); l.p.reload(); pruef(l.js("document.documentElement.dataset.design") == 'dunkel', 'dunkel gemerkt'); pruef('9876' not in l.js('JSON.stringify(localStorage)'), 'OpenAI-Schlüssel nicht im Webspeicher'); l.zu()
    l = Lauf(br, Welt()); pruef(l.js("document.documentElement.dataset.design") == 'hell', 'folgt dem Gerät'); l.js('sfNacht(true)'); pruef(l.js("document.documentElement.dataset.design") == 'dunkel', 'Gerät schaltet um'); l.zu(); br.close()
print(f'Alles grün, {OK} Prüfungen')
