package de.stadtfuehrer.app;
import android.Manifest;
import android.app.Activity;
import android.content.*;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.location.Location;
import android.net.Uri;
import android.net.http.HttpResponseCache;
import android.os.*;
import android.speech.RecognizerIntent;
import android.view.*;
import android.webkit.*;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.*;
import org.json.*;

/** Zeigt die Seite aus assets/www und gibt ihr, was ein Browser im Hintergrund nicht kann: Standort, Internet, Stimme, Schlüsselablage. */
public class MainActivity extends Activity implements Ortung.Hoerer, Stimme.Hoerer, Ohr.Hoerer {
  static final String HEIM = "https://localhost/"; static final int R_ORT = 1, R_NOTIZ = 2, A_MIKRO = 3, R_MIKRO = 4;
  static final Set<String> ZIELE = new HashSet<String>(Arrays.asList("api.anthropic.com", "api.openai.com", "api.transitous.org", "overpass-api.de", "overpass.private.coffee", "routing.openstreetmap.de", "nominatim.openstreetmap.org"));
  private WebView web; private Ortung ortung; private Stimme stimme; private Tresor tresor; private Ohr ohr; private String kennung; private boolean sichtbar, willOrt, gefragt;
  private final ExecutorService netz = Executors.newFixedThreadPool(6); private final Handler ui = new Handler(Looper.getMainLooper());
  private final StringBuilder schlange = new StringBuilder(); private boolean gestellt; private volatile boolean zu;

  @SuppressWarnings({"deprecation"}) @Override protected void onCreate(Bundle b) {
    super.onCreate(b); String v = "1"; try { v = getPackageManager().getPackageInfo(getPackageName(), 0).versionName; } catch (Exception e) { }
    kennung = "Stadtfuehrer/" + v + " (Android; +https://github.com/Crytek420/Stadtf-hrer)";
    try { if (HttpResponseCache.getInstalled() == null) HttpResponseCache.install(new File(getCacheDir(), "karten"), 80L * 1024 * 1024); } catch (Exception e) { }
    tresor = new Tresor(this); ortung = new Ortung(this, this); stimme = new Stimme(this, this); ohr = new Ohr(this, this); setVolumeControlStream(android.media.AudioManager.STREAM_MUSIC);
    TourDienst.beiEnde = new Runnable() { public void run() { js("sfEnde()"); } };
    web = new WebView(this); web.setBackgroundColor(getResources().getColor(R.color.grund)); web.setOverScrollMode(View.OVER_SCROLL_NEVER); setContentView(web);
    WebSettings s = web.getSettings(); s.setJavaScriptEnabled(true); s.setDomStorageEnabled(true); s.setAllowFileAccess(false); s.setAllowContentAccess(false);
    web.addJavascriptInterface(new Bruecke(), "SF");
    web.setWebViewClient(new WebViewClient() {
      @Override public WebResourceResponse shouldInterceptRequest(WebView w, WebResourceRequest r) {
        Uri u = r.getUrl(); String host = u.getHost();
        if ("localhost".equals(host)) return datei(u.getPath()); if ("tile.openstreetmap.org".equals(host) && "https".equals(u.getScheme())) return kachel(u.toString());
        return leer(403);
      }
      @Override public boolean shouldOverrideUrlLoading(WebView w, String u) { if (u.startsWith(HEIM)) return false; if (u.startsWith("https://")) try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(u))); } catch (Exception e) { } return true; }
      /** Android hat die Anzeige beendet (Speicher knapp): neu aufbauen statt abstürzen. Die Tour ist gespeichert. */
      public boolean onRenderProcessGone(WebView w, RenderProcessGoneDetail d) { zu = true; ((ViewGroup) w.getParent()).removeView(w); w.destroy(); web = null; ui.post(new Runnable() { public void run() { recreate(); } }); return true; }
    });
    web.loadUrl(HEIM + "index.html");
  }
  private static WebResourceResponse leer(int code) { return new WebResourceResponse("text/plain", "utf-8", code, "Nein", new HashMap<String, String>(), new ByteArrayInputStream(new byte[0])); }
  private WebResourceResponse datei(String p) {
    if (p == null || p.contains("..")) return leer(404); if (p.equals("/")) p = "/index.html";
    String t = p.endsWith(".html") ? "text/html" : p.endsWith(".js") ? "text/javascript" : p.endsWith(".css") ? "text/css" : p.endsWith(".woff2") ? "font/woff2" : p.endsWith(".png") ? "image/png" : "application/octet-stream";
    try { return new WebResourceResponse(t, t.startsWith("text") ? "utf-8" : null, getAssets().open("www" + p)); } catch (IOException e) { return leer(404); }
  }
  /** Kartenbilder mit eigener Kennung und Zwischenspeicher, so verlangt es OpenStreetMap */
  private WebResourceResponse kachel(String u) {
    try { HttpURLConnection c = (HttpURLConnection) new URL(u).openConnection(); c.setRequestProperty("User-Agent", kennung); c.setConnectTimeout(10000); c.setReadTimeout(15000);
      if (c.getResponseCode() != 200) { c.disconnect(); return leer(404); } return new WebResourceResponse("image/png", null, c.getInputStream()); } catch (Exception e) { return leer(404); }
  }

  // ---------- Zur Seite
  private void js(String c) { synchronized (schlange) { schlange.append(c).append(";\n"); if (gestellt) return; gestellt = true; } ui.post(new Runnable() { public void run() { String s; synchronized (schlange) { s = schlange.toString(); schlange.setLength(0); gestellt = false; } if (!zu && web != null) web.evaluateJavascript(s, null); } }); }
  private static String q(String t) { return JSONObject.quote(t == null ? "" : t).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"); }
  @Override public void ort(Location l) {
    try { JSONObject o = new JSONObject(); o.put("lat", l.getLatitude()); o.put("lon", l.getLongitude()); o.put("acc", l.hasAccuracy() ? l.getAccuracy() : 50); o.put("speed", l.hasSpeed() ? l.getSpeed() : 0); o.put("bearing", l.hasBearing() ? (Object) (double) l.getBearing() : JSONObject.NULL); js("window.sfOrt&&sfOrt(" + o + ")"); } catch (JSONException e) { }
  }
  @Override public void takt() { js("window.sfTakt&&sfTakt()"); }
  @Override public void fertig(int id) { js("sfSprach(" + id + ")"); }
  @Override public void meldung(String t) { js("window.sfMeldung&&sfMeldung(" + q(t) + ")"); }

  // ---------- Leben: ohne Tour ruht der Standort, sobald die App nicht zu sehen ist
  @Override protected void onStart() { super.onStart(); sichtbar = true; if (willOrt && darf()) orten(); }
  @Override protected void onStop() { super.onStop(); sichtbar = false; ohr.weg(); gehoert("weg", ""); if (!TourDienst.soll) ortung.stopp(); HttpResponseCache c = HttpResponseCache.getInstalled(); if (c != null) c.flush(); }
  @Override protected void onDestroy() { zu = true; TourDienst.beiEnde = null; TourDienst.stopp(this); ortung.stopp(); ohr.weg(); stimme.zu(); netz.shutdownNow(); if (web != null) { web.destroy(); web = null; } super.onDestroy(); }
  @Override public void onBackPressed() { if (web == null) { finish(); return; } web.evaluateJavascript("window.sfZurueck?sfZurueck():false", new ValueCallback<String>() { public void onReceiveValue(String v) { if (!"true".equals(v)) moveTaskToBack(true); } }); }

  /** Die WebView meldet der Seite immer „hell“, weil das App-Thema hell ist. Deshalb sagen wir ihr selbst, was im Handy eingestellt ist. */
  static boolean nacht(Configuration c) { return (c.uiMode & Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES; }
  @Override public void onConfigurationChanged(Configuration c) { super.onConfigurationChanged(c); js("window.sfNacht&&sfNacht(" + nacht(c) + ")"); }

  // ---------- Rechte und Standort
  private boolean darf() { return checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED; }
  private void orten() {
    willOrt = true; if (!darf()) { if (!gefragt) { gefragt = true; requestPermissions(new String[]{Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION}, R_ORT); } else ortFehler("Der genaue Standort ist nicht freigegeben. Erlaube ihn in den Android-Einstellungen der App."); return; }
    try { if (!ortung.start()) ortFehler("Der Standort ist im Handy ausgeschaltet."); } catch (Exception e) { ortFehler("Der Standort lässt sich nicht abfragen."); }
  }
  private void ortFehler(String t) { js("window.sfOrtFehler&&sfOrtFehler(" + q(t) + ")"); }
  @Override public void onRequestPermissionsResult(int rq, String[] p, int[] g) { if (rq == R_MIKRO) { if (g.length > 0 && g[0] == PackageManager.PERMISSION_GRANTED) hoere(); else gehoert("fehler", g.length == 0 ? "" : "Ohne Mikrofon kann ich dich nicht hören. Du kannst schreiben oder es in den Android-Einstellungen der App erlauben."); } if (rq == R_ORT) { if (darf()) orten(); else { gefragt = g.length > 0; ortFehler("Ohne genauen Standort kann ich nicht mitlaufen. Du kannst ihn in den Android-Einstellungen der App erlauben."); } } }
  @Override protected void onActivityResult(int rq, int rs, Intent d) { if (rq != A_MIKRO) return; ArrayList<String> l = rs == RESULT_OK && d != null ? d.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS) : null; gehoert(l == null || l.isEmpty() ? "nichts" : "text", l == null || l.isEmpty() ? "" : l.get(0)); }
  @Override public void gehoert(String art, String t) { js("window.sfHoer&&sfHoer(" + q(art) + "," + q(t) + ")"); }
  /** Zuhören ohne Fenster. Fehlt der Dienst dafür, kommt das Eingabefenster von Android. */
  private void hoere() {
    if (!sichtbar) return;
    if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) { requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, R_MIKRO); return; }
    if (Ohr.da(this)) try { ohr.hoere(); return; } catch (Exception e) { ohr.weg(); }
    try { startActivityForResult(new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM).putExtra(RecognizerIntent.EXTRA_LANGUAGE, "de-DE"), A_MIKRO); } catch (Exception e) { gehoert("fehler", "Dieses Handy hat keine Spracheingabe. Du kannst schreiben."); }
  }

  // ---------- Internet, unabhängig von der Seite, damit es im Hintergrund weiterläuft
  private void http(int id, String methode, String url, String kopf, String inhalt) {
    int status = 0; String text = ""; HttpURLConnection c = null;
    try {
      URL u = new URL(url); if (!"https".equals(u.getProtocol()) || !(ZIELE.contains(u.getHost()) || u.getHost().matches("[a-z-]+\\.wikipedia\\.org"))) throw new IOException("Adresse nicht erlaubt");
      c = (HttpURLConnection) u.openConnection(); c.setRequestMethod(methode); c.setConnectTimeout(15000); c.setReadTimeout(150000); c.setInstanceFollowRedirects(false); c.setUseCaches(false); c.setRequestProperty("User-Agent", kennung);
      JSONObject k = new JSONObject(kopf); for (Iterator<String> i = k.keys(); i.hasNext(); ) { String n = i.next(); c.setRequestProperty(n, k.getString(n)); }
      if ("POST".equals(methode)) { byte[] b = inhalt.getBytes(StandardCharsets.UTF_8); c.setDoOutput(true); c.setFixedLengthStreamingMode(b.length); OutputStream o = c.getOutputStream(); o.write(b); o.close(); }
      int st = c.getResponseCode(); InputStream in = st >= 400 ? c.getErrorStream() : c.getInputStream();
      if (in != null) { ByteArrayOutputStream o = new ByteArrayOutputStream(); byte[] b = new byte[16384]; int n; while ((n = in.read(b)) > 0) { o.write(b, 0, n); if (o.size() > 20000000) throw new IOException("zu groß"); } text = new String(o.toByteArray(), StandardCharsets.UTF_8); }
      status = st;
    } catch (Exception e) { status = 0; text = String.valueOf(e.getMessage()); } finally { if (c != null) c.disconnect(); }
    if (!zu) js("sfHttp(" + id + "," + status + "," + q(text) + ")");
  }

  class Bruecke {
    @JavascriptInterface public void http(final int id, final String m, final String u, final String k, final String b) { try { netz.execute(new Runnable() { public void run() { MainActivity.this.http(id, m, u, k, b); } }); } catch (RejectedExecutionException e) { } }
    @JavascriptInterface public String geheimLies(String wer) { return tresor.lies(wer); }
    @JavascriptInterface public boolean nacht() { return MainActivity.nacht(getResources().getConfiguration()); }
    @JavascriptInterface public void grund(final boolean dunkel) { ui.post(new Runnable() { public void run() { if (web != null) web.setBackgroundColor(dunkel ? 0xff1b1913 : 0xfffffdf6); } }); }
    @JavascriptInterface public void geheimSchreib(String wer, String s) { if (!tresor.schreib(wer, s)) meldung("Der Schlüssel ließ sich nicht speichern."); }
    @JavascriptInterface public void orten() { ui.post(new Runnable() { public void run() { if (sichtbar || TourDienst.soll) MainActivity.this.orten(); else willOrt = true; } }); }
    @JavascriptInterface public void tour(final String t) { ui.post(new Runnable() { public void run() {
      if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission("android.permission.POST_NOTIFICATIONS") != PackageManager.PERMISSION_GRANTED && darf()) requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, R_NOTIZ);
      if (darf()) try { TourDienst.start(MainActivity.this, t); } catch (Exception e) { meldung("Die Tour läuft nur, solange die App offen ist."); } } }); }
    @JavascriptInterface public void tourEnde() { ui.post(new Runnable() { public void run() { TourDienst.stopp(MainActivity.this); if (!sichtbar) ortung.stopp(); } }); }
    @JavascriptInterface public void notiz(final String t) { ui.post(new Runnable() { public void run() { TourDienst.notiz(MainActivity.this, t); } }); }
    @JavascriptInterface public void sprich(final int id, final String t, final double tempo) { ui.post(new Runnable() { public void run() { stimme.sprich(id, t, (float) tempo); } }); }
    @JavascriptInterface public String stimmen() { return stimme.liste(); }
    @JavascriptInterface public void stimme(final String n) { ui.post(new Runnable() { public void run() { stimme.stimme(n); } }); }
    @JavascriptInterface public void still() { ui.post(new Runnable() { public void run() { stimme.still(); } }); }
    @JavascriptInterface public void hoere() { ui.post(new Runnable() { public void run() { MainActivity.this.hoere(); } }); }
    @JavascriptInterface public void hoerAuf() { ui.post(new Runnable() { public void run() { ohr.weg(); } }); }
  }
}
