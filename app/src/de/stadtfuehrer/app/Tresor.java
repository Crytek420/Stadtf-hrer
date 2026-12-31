package de.stadtfuehrer.app;
import android.content.*;
import android.security.keystore.*;
import android.util.Base64;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import javax.crypto.*;
import javax.crypto.spec.GCMParameterSpec;

/** Legt den API-Schlüssel verschlüsselt ab. Der Hauptschlüssel dazu liegt im Android-Keystore und verlässt das Handy nie. */
class Tresor {
  private final SharedPreferences p; Tresor(Context c) { p = c.getSharedPreferences("tresor", Context.MODE_PRIVATE); }
  private SecretKey haupt() throws Exception {
    KeyStore k = KeyStore.getInstance("AndroidKeyStore"); k.load(null); SecretKey s = (SecretKey) k.getKey("sf", null); if (s != null) return s;
    KeyGenerator g = KeyGenerator.getInstance("AES", "AndroidKeyStore"); g.init(new KeyGenParameterSpec.Builder("sf", KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT).setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build()); return g.generateKey();
  }
  synchronized boolean schreib(String t) {
    if (t == null || t.isEmpty()) { p.edit().clear().commit(); return true; }
    try { Cipher c = Cipher.getInstance("AES/GCM/NoPadding"); c.init(Cipher.ENCRYPT_MODE, haupt()); byte[] d = c.doFinal(t.getBytes(StandardCharsets.UTF_8));
      return p.edit().putString("iv", Base64.encodeToString(c.getIV(), Base64.NO_WRAP)).putString("d", Base64.encodeToString(d, Base64.NO_WRAP)).commit(); } catch (Exception e) { return false; }
  }
  synchronized String lies() {
    String iv = p.getString("iv", null), d = p.getString("d", null); if (iv == null || d == null) return "";
    try { Cipher c = Cipher.getInstance("AES/GCM/NoPadding"); c.init(Cipher.DECRYPT_MODE, haupt(), new GCMParameterSpec(128, Base64.decode(iv, 0))); return new String(c.doFinal(Base64.decode(d, 0)), StandardCharsets.UTF_8); } catch (Exception e) { return ""; }
  }
}
