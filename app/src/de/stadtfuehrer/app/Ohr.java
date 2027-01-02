package de.stadtfuehrer.app;
import android.content.*;
import android.os.*;
import android.speech.*;
import java.util.ArrayList;

/** Hört einmal zu und liefert den erkannten Text. Ohne Fenster, damit ein Gespräch möglich ist. Alles läuft im Hauptfaden. */
class Ohr implements RecognitionListener {
  /** art: bereit, teil, text, nichts, fehler */
  interface Hoerer { void gehoert(String art, String text); }
  private final Context c; private final Hoerer h; private final Handler ui = new Handler(Looper.getMainLooper()); private SpeechRecognizer r; private boolean an; private int versuche;
  Ohr(Context c, Hoerer h) { this.c = c; this.h = h; }
  static boolean da(Context c) { return SpeechRecognizer.isRecognitionAvailable(c); }

  void hoere() { versuche = 0; los(); }
  private void los() {
    weg(); an = true; r = SpeechRecognizer.createSpeechRecognizer(c); r.setRecognitionListener(this);
    r.startListening(new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM).putExtra(RecognizerIntent.EXTRA_LANGUAGE, "de-DE").putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
      .putExtra(RecognizerIntent.EXTRA_CALLING_PACKAGE, c.getPackageName()).putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 2000L).putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_POSSIBLY_COMPLETE_SILENCE_LENGTH_MILLIS, 2000L));
  }
  /** Aufhören, ohne etwas zu melden */
  void weg() { an = false; if (r != null) { try { r.cancel(); r.destroy(); } catch (Exception e) { } r = null; } }
  private static String bester(Bundle b) { ArrayList<String> l = b == null ? null : b.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION); return l == null || l.isEmpty() || l.get(0) == null ? "" : l.get(0).trim(); }
  private void ende(final String art, final String text) { if (!an) return; an = false; ui.post(new Runnable() { public void run() { if (!an) weg(); } }); h.gehoert(art, text); }

  @Override public void onReadyForSpeech(Bundle b) { if (an) h.gehoert("bereit", ""); }
  @Override public void onPartialResults(Bundle b) { String t = bester(b); if (an && !t.isEmpty()) h.gehoert("teil", t); }
  @Override public void onResults(Bundle b) { String t = bester(b); ende(t.isEmpty() ? "nichts" : "text", t); }
  @Override public void onError(int f) {
    if (!an) return;
    if ((f == SpeechRecognizer.ERROR_RECOGNIZER_BUSY || f == SpeechRecognizer.ERROR_CLIENT) && versuche++ < 2) { weg(); an = true; ui.postDelayed(new Runnable() { public void run() { if (an) los(); } }, 400); return; }
    if (f == SpeechRecognizer.ERROR_NO_MATCH || f == SpeechRecognizer.ERROR_SPEECH_TIMEOUT) ende("nichts", "");
    else if (f == SpeechRecognizer.ERROR_NETWORK || f == SpeechRecognizer.ERROR_NETWORK_TIMEOUT || f == SpeechRecognizer.ERROR_SERVER) ende("fehler", "Die Spracherkennung hat kein Internet.");
    else if (f == SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS) ende("fehler", "Die Spracherkennung darf das Mikrofon nicht benutzen.");
    else if (f == 12 || f == 13) ende("fehler", "Deiner Spracherkennung fehlt Deutsch. Lade es in den Android-Einstellungen bei der Spracheingabe.");
    else ende("fehler", "Die Spracherkennung klappt gerade nicht (" + f + ").");
  }
  @Override public void onBeginningOfSpeech() { }
  @Override public void onRmsChanged(float v) { }
  @Override public void onBufferReceived(byte[] b) { }
  @Override public void onEndOfSpeech() { }
  @Override public void onEvent(int t, Bundle b) { }
}
