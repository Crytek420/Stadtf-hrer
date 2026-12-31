package de.stadtfuehrer.app;
import android.content.Context;
import android.media.*;
import android.os.*;
import android.speech.tts.*;
import java.util.Locale;

/** Vorlesen mit der Sprachausgabe des Handys. Musik wird dabei leiser. */
class Stimme extends UtteranceProgressListener implements TextToSpeech.OnInitListener {
  interface Hoerer { void fertig(int id); void meldung(String t); }
  private final TextToSpeech tts; private final Hoerer h; private final AudioManager am; private final Handler ui = new Handler(Looper.getMainLooper());
  private int stand; private int warteId; private String warteText; private float warteTempo; // stand: 0 startet, 1 bereit, -1 geht nicht
  private final AudioManager.OnAudioFocusChangeListener fokus = new AudioManager.OnAudioFocusChangeListener() { public void onAudioFocusChange(int f) { } };
  private final Runnable loslassen = new Runnable() { public void run() { am.abandonAudioFocus(fokus); } };
  Stimme(Context c, Hoerer h) { this.h = h; am = (AudioManager) c.getSystemService(Context.AUDIO_SERVICE); tts = new TextToSpeech(c.getApplicationContext(), this); }

  @Override public void onInit(final int s) { ui.post(new Runnable() { public void run() {
    stand = s == TextToSpeech.SUCCESS ? 1 : -1;
    if (stand == 1) { int r = tts.setLanguage(Locale.GERMANY); if (r < 0) h.meldung("Deinem Handy fehlt die deutsche Stimme. Lade sie in den Android-Einstellungen unter Sprachausgabe."); tts.setOnUtteranceProgressListener(Stimme.this);
      tts.setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build()); }
    else h.meldung("Auf diesem Handy ist keine Sprachausgabe aktiv. Texte erscheinen nur auf dem Bildschirm.");
    if (warteText != null) { String t = warteText; warteText = null; sprich(warteId, t, warteTempo); }
  } }); }
  void sprich(int id, String text, float tempo) {
    if (stand == 0) { warteId = id; warteText = text; warteTempo = tempo; return; }
    if (stand < 0) { h.fertig(id); return; }
    ui.removeCallbacks(loslassen); am.requestAudioFocus(fokus, AudioManager.STREAM_MUSIC, AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK); tts.setSpeechRate(tempo);
    if (text.length() > 3900) text = text.substring(0, 3900);
    if (tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "" + id) != TextToSpeech.SUCCESS) h.fertig(id);
  }
  void still() { warteText = null; if (stand == 1) tts.stop(); ui.postDelayed(loslassen, 300); }
  void zu() { ui.removeCallbacks(loslassen); loslassen.run(); tts.shutdown(); }
  private void ende(String id) { ui.removeCallbacks(loslassen); ui.postDelayed(loslassen, 900); try { h.fertig(Integer.parseInt(id)); } catch (NumberFormatException e) { } }
  @Override public void onStart(String id) { }
  @Override public void onDone(String id) { ende(id); }
  @Override public void onError(String id) { ende(id); }
}
