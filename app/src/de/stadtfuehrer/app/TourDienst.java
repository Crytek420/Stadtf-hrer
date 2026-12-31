package de.stadtfuehrer.app;
import android.app.*;
import android.content.*;
import android.os.*;

/** Hält die App während einer Tour wach, auch mit ausgeschaltetem Bildschirm. Zeigt dafür die vorgeschriebene Benachrichtigung. */
public class TourDienst extends Service {
  static final String ENDE = "ende", TEXT = "text"; static final int NR = 1; static volatile Runnable beiEnde; static volatile boolean soll;
  private PowerManager.WakeLock wach;

  static void start(Context c, String text) {
    soll = true; Intent i = new Intent(c, TourDienst.class).putExtra(TEXT, text);
    if (Build.VERSION.SDK_INT >= 26) try { Context.class.getMethod("startForegroundService", Intent.class).invoke(c, i); return; } catch (Exception e) { }
    c.startService(i);
  }
  static void stopp(Context c) { soll = false; c.stopService(new Intent(c, TourDienst.class)); }
  static void notiz(Context c, String text) { if (soll) ((NotificationManager) c.getSystemService(NOTIFICATION_SERVICE)).notify(NR, bau(c, text)); }

  @SuppressWarnings("deprecation") private static Notification bau(Context c, String text) {
    Notification.Builder b = null;
    if (Build.VERSION.SDK_INT >= 26) try {
      Class<?> k = Class.forName("android.app.NotificationChannel"); Object kanal = k.getConstructor(String.class, CharSequence.class, int.class).newInstance("tour", "Laufende Tour", 2);
      NotificationManager.class.getMethod("createNotificationChannel", k).invoke(c.getSystemService(NOTIFICATION_SERVICE), kanal);
      b = Notification.Builder.class.getConstructor(Context.class, String.class).newInstance(c, "tour");
    } catch (Exception e) { }
    if (b == null) b = new Notification.Builder(c);
    PendingIntent auf = PendingIntent.getActivity(c, 0, new Intent(c, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    PendingIntent zu = PendingIntent.getService(c, 1, new Intent(c, TourDienst.class).setAction(ENDE), PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    return b.setSmallIcon(R.drawable.nadel).setContentTitle("Stadtführer").setContentText(text).setContentIntent(auf).setOngoing(true).setOnlyAlertOnce(true).setShowWhen(false).setColor(0xff12448f).addAction(0, "Tour beenden", zu).build();
  }
  @Override public int onStartCommand(Intent i, int f, int id) {
    if (i != null && ENDE.equals(i.getAction())) { Runnable r = beiEnde; schluss(); if (r != null) r.run(); return START_NOT_STICKY; }
    String t = i == null ? null : i.getStringExtra(TEXT);
    try { startForeground(NR, bau(this, t == null ? "Tour läuft" : t)); } catch (RuntimeException e) { stopSelf(); return START_NOT_STICKY; }
    if (!soll) { schluss(); return START_NOT_STICKY; }
    if (wach == null) { wach = ((PowerManager) getSystemService(POWER_SERVICE)).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "stadtfuehrer:tour"); wach.setReferenceCounted(false); wach.acquire(12 * 3600 * 1000L); }
    return START_NOT_STICKY;
  }
  private void schluss() { soll = false; stopForeground(true); stopSelf(); }
  /** App aus der Übersicht gewischt: Dann gibt es keine Oberfläche mehr, also auch keine Tour. */
  @Override public void onTaskRemoved(Intent i) { schluss(); }
  @Override public void onDestroy() { if (wach != null && wach.isHeld()) wach.release(); super.onDestroy(); }
  @Override public IBinder onBind(Intent i) { return null; }
}
