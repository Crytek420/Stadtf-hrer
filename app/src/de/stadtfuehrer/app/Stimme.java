package de.stadtfuehrer.app;
import android.content.Context;
import android.media.*;
import android.os.*;
import android.speech.tts.*;
import java.util.*;
import org.json.*;

/** Vorlesen mit der Sprachausgabe des Handys. Musik wird dabei leiser. */
class Stimme extends UtteranceProgressListener implements TextToSpeech.OnInitListener {
  interface Hoerer { void fertig(int id); void meldung(String t); }
  private final TextToSpeech tts; private final Hoerer h; private final AudioManager am; private final Handler ui = new Handler(Looper.getMainLooper());
  private int stand; private String wunsch = ""; private Voice norm; private int jetztId; private String jetztText; private boolean ersatz; private int warteId; private String warteText; private float warteTempo; // stand: 0 startet, 1 bereit, -1 geht nicht
  private final AudioManager.OnAudioFocusChangeListener fokus = new AudioManager.OnAudioFocusChangeListener() { public void onAudioFocusChange(int f) { } };
  private final Runnable loslassen = new Runnable() { public void run() { am.abandonAudioFocus(fokus); } };
  Stimme(Context c, Hoerer h) { this.h = h; am = (AudioManager) c.getSystemService(Context.AUDIO_SERVICE); tts = new TextToSpeech(c.getApplicationContext(), this); }

  @Override public void onInit(final int s) { ui.post(new Runnable() { public void run() {
    stand = s == TextToSpeech.SUCCESS ? 1 : -1;
    if (stand == 1) { int r = tts.setLanguage(Locale.GERMANY); if (r < 0) h.meldung("Deinem Handy fehlt die deutsche Stimme. Lade sie in den Android-Einstellungen unter Sprachausgabe."); try { norm = tts.getVoice(); } catch (Exception e) { } waehle(); tts.setOnUtteranceProgressListener(Stimme.this);
      tts.setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build()); }
    else h.meldung("Auf diesem Handy ist keine Sprachausgabe aktiv. Texte erscheinen nur auf dem Bildschirm.");
    if (warteText != null) { String t = warteText; warteText = null; sprich(warteId, t, warteTempo); }
  } }); }
  /** Alle deutschen Stimmen, die sofort sprechen können, die besten zuerst */
  private List<Voice> deutsche() {
    List<Voice> l = new ArrayList<Voice>(); if (stand != 1) return l;
    try { Set<Voice> alle = tts.getVoices(); if (alle != null) for (Voice v : alle) if (v != null && v.getLocale() != null && ("de".equals(v.getLocale().getLanguage()) || "deu".equals(v.getLocale().getLanguage())) && !(v.getFeatures() != null && v.getFeatures().contains(TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED))) l.add(v); } catch (Exception e) { }
    Collections.sort(l, new Comparator<Voice>() { public int compare(Voice a, Voice b) { if (a.getQuality() != b.getQuality()) return b.getQuality() - a.getQuality(); if (a.isNetworkConnectionRequired() != b.isNetworkConnectionRequired()) return a.isNetworkConnectionRequired() ? -1 : 1; return a.getName().compareTo(b.getName()); } });
    return l;
  }
  String liste() {
    JSONArray a = new JSONArray(); try { for (Voice v : deutsche()) a.put(new JSONObject().put("id", v.getName()).put("guete", v.getQuality()).put("netz", v.isNetworkConnectionRequired()).put("land", v.getLocale().getCountry())); } catch (JSONException e) { } return a.toString();
  }
  void stimme(String name) { wunsch = name == null ? "" : name; waehle(); }
  /** Gewünschte Stimme, sonst die beste. Ist die Voreinstellung des Handys genauso gut, bleibt sie. */
  private void waehle() {
    if (stand != 1) return; List<Voice> l = deutsche(); Voice g = null; for (Voice v : l) if (v.getName().equals(wunsch)) g = v;
    if (g == null && !l.isEmpty() && (norm == null || l.get(0).getQuality() > norm.getQuality())) g = l.get(0);
    if (g == null) g = norm; try { if (g != null) tts.setVoice(g); } catch (Exception e) { }
  }
  /** Online-Stimme ohne Netz: denselben Satz mit einer Stimme sprechen, die auf dem Handy liegt */
  private boolean rette(int id) {
    if (id != jetztId || ersatz || jetztText == null) return false; Voice o = null;
    try { if (tts.getVoice() == null || !tts.getVoice().isNetworkConnectionRequired()) return false; } catch (Exception e) { return false; }
    for (Voice v : deutsche()) if (!v.isNetworkConnectionRequired()) { o = v; break; } if (o == null) return false;
    ersatz = true; tts.setVoice(o); boolean ok = tts.speak(jetztText, TextToSpeech.QUEUE_FLUSH, null, "" + id) == TextToSpeech.SUCCESS; waehle(); return ok;
  }
  void sprich(int id, String text, float tempo) {
    if (stand == 0) { warteId = id; warteText = text; warteTempo = tempo; return; }
    if (stand < 0) { h.fertig(id); return; }
    ui.removeCallbacks(loslassen); am.requestAudioFocus(fokus, AudioManager.STREAM_MUSIC, AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK); tts.setSpeechRate(tempo);
    if (text.length() > 3900) text = text.substring(0, 3900);
    jetztId = id; jetztText = text; ersatz = false;
    if (tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "" + id) != TextToSpeech.SUCCESS) h.fertig(id);
  }
  void still() { warteText = null; jetztText = null; if (stand == 1) tts.stop(); ui.postDelayed(loslassen, 300); }
  void zu() { ui.removeCallbacks(loslassen); loslassen.run(); tts.shutdown(); }
  private void ende(String id) { ui.removeCallbacks(loslassen); ui.postDelayed(loslassen, 900); try { h.fertig(Integer.parseInt(id)); } catch (NumberFormatException e) { } }
  @Override public void onStart(String id) { }
  @Override public void onDone(String id) { ende(id); }
  @Override public void onError(final String id) { ui.post(new Runnable() { public void run() { int n = -1; try { n = Integer.parseInt(id); } catch (NumberFormatException e) { } if (!rette(n)) ende(id); } }); }
}
