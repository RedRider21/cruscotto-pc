// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 RedRider21
package it.locale.cruscotto;

import android.app.Activity;
import android.Manifest;
import android.annotation.SuppressLint;
import android.app.KeyguardManager;
import android.app.NotificationManager;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.graphics.Insets;
import android.hardware.biometrics.BiometricManager;
import android.hardware.biometrics.BiometricPrompt;
import android.media.AudioManager;
import android.media.ToneGenerator;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.CancellationSignal;
import android.os.PowerManager;
import android.os.SystemClock;
import android.provider.Settings;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.Map;
import java.util.Set;

/** Finestra a tutto schermo con la stessa interfaccia del PC. I collegamenti vivono solo mentre l'app è visibile e sbloccata. */
public class Principale extends Activity implements Remoto.Padrone {
    private static final long TOLLERANZA = 60_000;  // rientrando entro un minuto non si richiede lo sblocco
    private static final int CREDENZIALI = 1;
    private WebView vista;
    private SharedPreferences archivio;
    private JSONObject config;
    private Risorse risorse;
    private final Map<String, Remoto> remoti = new HashMap<>();
    private boolean pronta, visibile, sbloccata, richiesta, pausa, mostraAvvisi;
    private long uscita;

    @Override protected void onCreate(Bundle stato) {
        super.onCreate(stato);
        risorse = Risorse.di(this);
        archivio = risorse.archivio;
        config = risorse.config();
        mostraAvvisi = getIntent().getBooleanExtra("avvisi", false);
        Guardia.allinea(this);
        if ((getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0) WebView.setWebContentsDebuggingEnabled(true);
        if (Build.VERSION.SDK_INT >= 33) setRecentsScreenshotEnabled(false);
        vista = new WebView(this);
        vista.setBackgroundColor(getColor(R.color.fondo));
        vista.setOverScrollMode(View.OVER_SCROLL_NEVER);
        vista.getSettings().setJavaScriptEnabled(true);
        vista.getSettings().setAllowContentAccess(false);
        vista.getSettings().setTextZoom(100);
        vista.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) { return true; }
        });
        vista.addJavascriptInterface(new Ponte(), "Android");
        setContentView(vista);
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            // A schermo intero Android non fa spazio alla tastiera da solo.
            vista.getRootView().setOnApplyWindowInsetsListener((v, i) -> {
                Insets t = i.getInsets(WindowInsets.Type.ime());
                findViewById(android.R.id.content).setPadding(0, 0, 0, t.bottom);
                return v.onApplyWindowInsets(i);
            });
        }
        schermoIntero();
        vista.loadUrl("file:///android_asset/ui/index.html");
    }

    @SuppressWarnings("deprecation")
    private void schermoIntero() {
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController c = getWindow().getDecorView().getWindowInsetsController();
            if (c == null) return;
            c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            c.hide(WindowInsets.Type.systemBars());
        } else {
            getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                | View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION);
        }
    }

    @Override public void onWindowFocusChanged(boolean attiva) {
        super.onWindowFocusChanged(attiva);
        if (attiva) schermoIntero();
    }

    @Override protected void onStart() {
        super.onStart();
        visibile = true;
        vista.onResume();
        if (pronta) mandaConfig();  // permessi e ultimo controllo possono essere cambiati
        if (sbloccata && config.optBoolean("blocco") && SystemClock.elapsedRealtime() - uscita > TOLLERANZA) sbloccata = false;
        aggiorna();
    }

    @Override protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        mostraAvvisi = i.getBooleanExtra("avvisi", false);
        if (visibile && sbloccata) mandaRegistro();
    }

    @Override protected void onStop() {
        super.onStop();
        visibile = Guardia.appInUso = false;
        uscita = SystemClock.elapsedRealtime();
        fermaTutti();
        vista.onPause();
    }

    @Override protected void onDestroy() {
        fermaTutti();
        vista.destroy();
        super.onDestroy();
    }

    @Override public void onBackPressed() {
        vista.evaluateJavascript("indietro()", r -> { if (!"true".equals(r)) moveTaskToBack(true); });
    }

    // ---- sblocco ----

    private boolean telefonoProtetto() { return getSystemService(KeyguardManager.class).isDeviceSecure(); }

    private void aggiorna() {
        if (!pronta || !visibile) return;
        if (!sbloccata && config.optBoolean("blocco") && telefonoProtetto()) {
            chiama("sblocco('chiesto')");
            chiediSblocco();
            return;
        }
        sbloccata = true;
        Guardia.appInUso = true;
        chiama("sblocco('ok')");
        allinea();
        mandaRegistro();
    }

    @SuppressWarnings("deprecation")
    private void chiediSblocco() {
        if (richiesta) return;
        richiesta = true;
        String titolo = "Sblocca Cruscotto PC";
        if (Build.VERSION.SDK_INT >= 30) {
            new BiometricPrompt.Builder(this).setTitle(titolo)
                .setAllowedAuthenticators(BiometricManager.Authenticators.BIOMETRIC_STRONG | BiometricManager.Authenticators.DEVICE_CREDENTIAL)
                .build().authenticate(new CancellationSignal(), getMainExecutor(), new BiometricPrompt.AuthenticationCallback() {
                    @Override public void onAuthenticationSucceeded(BiometricPrompt.AuthenticationResult r) { esito(true); }
                    @Override public void onAuthenticationError(int codice, CharSequence testo) { esito(false); }
                });
        } else {
            startActivityForResult(getSystemService(KeyguardManager.class).createConfirmDeviceCredentialIntent(titolo, null), CREDENZIALI);
        }
    }

    @Override protected void onActivityResult(int codice, int esito, Intent dati) {
        super.onActivityResult(codice, esito, dati);
        if (codice == CREDENZIALI) esito(esito == RESULT_OK);
    }

    private void esito(boolean bene) {
        richiesta = false;
        if (bene) {
            sbloccata = true;
            uscita = SystemClock.elapsedRealtime();
            aggiorna();
        } else {
            chiama("sblocco('no')");
        }
    }

    // ---- collegamenti ----

    private void allinea() {
        if (!visibile || !sbloccata) return;
        Map<String, JSONObject> voluti = new HashMap<>();
        JSONArray pc = config.optJSONArray("pc");
        for (int i = 0; i < pc.length(); i++) voluti.put(pc.optJSONObject(i).optString("id"), pc.optJSONObject(i));
        for (Iterator<Map.Entry<String, Remoto>> i = remoti.entrySet().iterator(); i.hasNext(); ) {
            Map.Entry<String, Remoto> r = i.next();
            JSONObject v = voluti.get(r.getKey());
            if (v == null || v.optBoolean("processi") != r.getValue().pc.optBoolean("processi")) {
                r.getValue().ferma();
                i.remove();
            }
        }
        for (Map.Entry<String, JSONObject> v : voluti.entrySet())
            if (!remoti.containsKey(v.getKey())) remoti.put(v.getKey(), new Remoto(v.getValue(), risorse, this));
    }

    private void fermaTutti() {
        for (Remoto r : remoti.values()) r.ferma();
        remoti.clear();
    }

    private void aTutti(JSONObject comando) { for (Remoto r : remoti.values()) r.comando(comando); }

    @Override public void invia(String funzione, JSONObject dati) { chiama(funzione + "(" + dati + ")"); }

    private void chiama(String codice) {
        runOnUiThread(() -> { if (!isDestroyed()) vista.evaluateJavascript(codice, null); });
    }

    @Override public JSONObject statoIniziale(JSONObject pc) throws JSONException {
        return new JSONObject().put("intervallo", config.getInt("intervallo")).put("pausa", pausa).put("processi", pc.getBoolean("processi"));
    }

    // ---- messaggi dalla pagina ----

    private void mandaConfig() {
        try {
            invia("impostazioni", new JSONObject(config.toString()).put("senzaLocale", true).put("protetto", telefonoProtetto())
                .put("notifichePermesse", getSystemService(NotificationManager.class).areNotificationsEnabled())
                .put("batteriaLibera", getSystemService(PowerManager.class).isIgnoringBatteryOptimizations(getPackageName()))
                .put("ultimoControllo", archivio.getLong("ultimo", 0)));
        } catch (JSONException e) {
            throw new IllegalStateException(e);
        }
    }

    /** Gli avvisi arrivati ad app chiusa entrano nell'elenco «Avvisi». */
    private void mandaRegistro() {
        chiama("avvisiArrivati(" + archivio.getString("registro", "[]") + "," + mostraAvvisi + ")");
        mostraAvvisi = false;
    }

    @SuppressLint("BatteryLife")  // l'app non passa dal Play Store, e senza questa esclusione i controlli si diradano
    private void chiediPermessi() {
        if (!getSystemService(NotificationManager.class).areNotificationsEnabled()) {
            if (Build.VERSION.SDK_INT >= 33 && !archivio.getBoolean("chieste", false)) {
                archivio.edit().putBoolean("chieste", true).apply();
                requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1);
            } else {
                startActivity(new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, getPackageName()));
            }
        } else if (!getSystemService(PowerManager.class).isIgnoringBatteryOptimizations(getPackageName())) {
            startActivity(new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:" + getPackageName())));
        }
    }

    @Override public void onRequestPermissionsResult(int codice, String[] nomi, int[] esiti) {
        super.onRequestPermissionsResult(codice, nomi, esiti);
        mandaConfig();
        if (esiti.length > 0 && esiti[0] == PackageManager.PERMISSION_GRANTED) chiediPermessi();  // poi la batteria
    }

    private void salva(JSONObject dati) throws JSONException {
        Set<String> prima = nomiImpronte(config);
        int guardia = config.getInt("guardia");
        config = Impostazioni.pulisci(dati);
        prima.removeAll(nomiImpronte(config));
        SharedPreferences.Editor e = archivio.edit().putString("config", config.toString());
        for (String n : prima) e.remove(n);  // PC tolto: si dimentica anche la sua identità
        e.apply();
        if (config.getInt("guardia") != guardia) Guardia.allinea(this);
        allinea();
        aTutti(new JSONObject().put("intervallo", config.getInt("intervallo")));
        mandaConfig();
    }

    private static Set<String> nomiImpronte(JSONObject c) {
        Set<String> n = new HashSet<>();
        JSONArray pc = c.optJSONArray("pc");
        for (int i = 0; i < pc.length(); i++) {
            String a = pc.optJSONObject(i).optString("indirizzo");
            n.add(Impronte.nome(a.substring(a.indexOf('@') + 1), pc.optJSONObject(i).optInt("porta", 22)));
        }
        return n;
    }

    private void messaggio(JSONObject m) throws Exception {
        JSONObject dati = m.optJSONObject("dati");
        switch (m.optString("azione")) {
            case "pronto":
                pronta = true;
                mandaConfig();
                aggiorna();
                break;
            case "chiudi":
                finishAndRemoveTask();  // gli avvisi ad app chiusa, se attivi, continuano
                break;
            case "sblocca":
                aggiorna();
                break;
            case "salva":
                if (sbloccata && dati != null) salva(dati);
                break;
            case "pausa":
                pausa = m.optBoolean("dati");
                aTutti(new JSONObject().put("pausa", pausa));
                break;
            case "dettaglio":
                Remoto r = dati == null ? null : remoti.get(dati.optString("id"));
                if (r != null) r.comando(new JSONObject().put("dettaglio", dati.getInt("pid")));
                break;
            case "accetta":
                Remoto q = dati == null ? null : remoti.get(dati.optString("id"));
                if (q != null) q.accetta(dati.optString("impronta"));
                break;
            case "avviso":
                if (config.optBoolean("suono")) {
                    ToneGenerator t = new ToneGenerator(AudioManager.STREAM_NOTIFICATION, 80);
                    t.startTone(ToneGenerator.TONE_PROP_BEEP2, 250);
                    vista.postDelayed(t::release, 500);
                }
                break;
            case "chiave":
                invia("chiave", new JSONObject().put("riga", risorse.chiave().riga()));
                break;
            case "permessi":
                chiediPermessi();
                break;
            case "copia":
                getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("Cruscotto PC", m.optString("dati")));
                break;
            case "condividi":
                startActivity(Intent.createChooser(new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, m.optString("dati")), null));
                break;
            default:
        }
    }

    private final class Ponte {
        @JavascriptInterface public void manda(String testo) {
            runOnUiThread(() -> {
                try {
                    messaggio(new JSONObject(testo));
                } catch (Exception e) {
                    chiama("nonSalvato(" + JSONObject.quote(String.valueOf(e.getMessage())) + ")");
                }
            });
        }
    }
}
