package de.stadtfuehrer.app;
import android.content.Context;
import android.location.*;
import android.os.*;

/** Standort über GPS, mit dem Netzwerk als Ersatz, solange kein GPS da ist. Alle 5 Sekunden kommt zusätzlich ein Takt. */
class Ortung implements LocationListener {
  interface Hoerer { void ort(Location l); void takt(); }
  private final LocationManager lm; private final Hoerer h; private final Handler ui = new Handler(Looper.getMainLooper());
  private boolean an; private long letztesGps;
  private final Runnable takt = new Runnable() { public void run() { if (!an) return; h.takt(); ui.postDelayed(this, 5000); } };
  Ortung(Context c, Hoerer h) { lm = (LocationManager) c.getApplicationContext().getSystemService(Context.LOCATION_SERVICE); this.h = h; }

  boolean aktiv() { return an; }
  /** false, wenn der Standort im Handy ausgeschaltet ist */
  boolean start() throws SecurityException {
    boolean gps = lm.isProviderEnabled(LocationManager.GPS_PROVIDER), netz = false;
    try { netz = lm.getAllProviders().contains(LocationManager.NETWORK_PROVIDER) && lm.isProviderEnabled(LocationManager.NETWORK_PROVIDER); } catch (Exception e) { }
    if (an) return gps || netz;
    if (lm.getAllProviders().contains(LocationManager.GPS_PROVIDER)) lm.requestLocationUpdates(LocationManager.GPS_PROVIDER, 3000, 0, this, Looper.getMainLooper());
    if (lm.getAllProviders().contains(LocationManager.NETWORK_PROVIDER)) lm.requestLocationUpdates(LocationManager.NETWORK_PROVIDER, 5000, 0, this, Looper.getMainLooper());
    an = true; ui.postDelayed(takt, 5000); return gps || netz;
  }
  void stopp() { if (!an) return; an = false; ui.removeCallbacks(takt); try { lm.removeUpdates(this); } catch (Exception e) { } }

  @Override public void onLocationChanged(Location l) {
    long j = SystemClock.elapsedRealtime();
    if (LocationManager.GPS_PROVIDER.equals(l.getProvider())) letztesGps = j; else if (letztesGps > 0 && j - letztesGps < 15000) return;
    if (l.hasAccuracy() && l.getAccuracy() > 2000 || j - l.getElapsedRealtimeNanos() / 1000000 > 30000) return;
    h.ort(l);
  }
  @Override public void onStatusChanged(String p, int s, Bundle b) { }
  @Override public void onProviderEnabled(String p) { }
  @Override public void onProviderDisabled(String p) { }
}
