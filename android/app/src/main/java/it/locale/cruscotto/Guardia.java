// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 RedRider21
package it.locale.cruscotto;

import android.app.AlarmManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ServiceInfo;
import android.net.ConnectivityManager;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;
import android.os.SystemClock;
import android.util.Log;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.text.DateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

/** Controlla i PC ad app chiusa: ogni tanto si collega, prende tre letture, si scollega e avvisa se qualcosa non va. */
public class Guardia extends Service {
    private static final String FISSA = "servizio", AVVISI = "avvisi", RIENTRI = "rientri", TUTTI = "*";
    private static final int LETTURE = 3;
    private static volatile Guardia attiva;
    static volatile boolean appInUso;  // finestra aperta e sbloccata: ci pensano già i collegamenti dal vivo
    private final ExecutorService giri = Executors.newSingleThreadExecutor();
    private Risorse risorse;
    private NotificationManager notifiche;

    /** Sveglia periodica, accensione del telefono e aggiornamento dell'app. */
    public static class Sveglia extends BroadcastReceiver {
        @Override public void onReceive(Context c, Intent i) {
            Guardia g = attiva;
            if (g != null) g.controlla(); else avvia(c, true);
        }
    }

    static int minuti(Context c) { return Risorse.di(c).config().optInt("guardia"); }

    /** Avvia o ferma il servizio secondo le impostazioni. */
    static void allinea(Context c) { avvia(c, false); }

    private static void avvia(Context c, boolean subito) {
        Intent i = new Intent(c, Guardia.class).putExtra("subito", subito);
        if (minuti(c) == 0) {
            c.stopService(i);
            return;
        }
        try {
            c.startForegroundService(i);
        } catch (IllegalStateException e) {  // Android può vietarlo in sottofondo: si riprova alla prossima sveglia
            Log.w("Guardia", "avvio rimandato", e);
            programma(c);
        }
    }

    private static PendingIntent sveglia(Context c) {
        return PendingIntent.getBroadcast(c, 0, new Intent(c, Sveglia.class), PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    private static void programma(Context c) {
        c.getSystemService(AlarmManager.class).setAndAllowWhileIdle(AlarmManager.ELAPSED_REALTIME_WAKEUP,
            SystemClock.elapsedRealtime() + minuti(c) * 60_000L, sveglia(c));
    }

    @Override public IBinder onBind(Intent i) { return null; }

    @Override public void onCreate() {
        super.onCreate();
        risorse = Risorse.di(this);
        notifiche = getSystemService(NotificationManager.class);
        canale(FISSA, "Controllo attivo", NotificationManager.IMPORTANCE_MIN, "Mostra che il controllo ad app chiusa è in funzione");
        canale(AVVISI, "Avvisi dai PC", NotificationManager.IMPORTANCE_HIGH, "Problemi trovati sui PC controllati");
        canale(RIENTRI, "Problemi rientrati", NotificationManager.IMPORTANCE_LOW, "Aggiorna senza suono gli avvisi già dati");
        attiva = this;
    }

    private void canale(String id, String nome, int importanza, String testo) {
        NotificationChannel n = new NotificationChannel(id, nome, importanza);
        n.setDescription(testo);
        n.setShowBadge(id.equals(AVVISI));
        notifiche.createNotificationChannel(n);
    }

    @Override public int onStartCommand(Intent i, int f, int id) {
        Notification n = fissa("Controllo ogni " + minuti(this) + " minuti");
        if (Build.VERSION.SDK_INT >= 34) startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE); else startForeground(1, n);
        if (minuti(this) == 0) {
            stopSelf();
        } else {
            programma(this);
            if (i != null && i.getBooleanExtra("subito", false)) controlla();
        }
        return START_STICKY;
    }

    @Override public void onDestroy() {
        attiva = null;
        getSystemService(AlarmManager.class).cancel(sveglia(this));
        giri.shutdownNow();
        super.onDestroy();
    }

    // ---- notifiche ----

    private Notification.Builder base(String canale) {
        Intent i = new Intent(this, Principale.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK).putExtra("avvisi", !canale.equals(FISSA));
        return new Notification.Builder(this, canale).setSmallIcon(R.drawable.icona_sagoma).setColor(0xff00c9a0)
            .setContentIntent(PendingIntent.getActivity(this, canale.equals(FISSA) ? 1 : 2, i, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT));
    }

    private Notification fissa(String testo) {
        return base(FISSA).setContentTitle("Cruscotto PC").setContentText(testo).setOngoing(true).build();
    }

    private void notifica(String etichetta, String canale, String titolo, String testo) {
        Notification coperta = base(canale).setContentTitle("Cruscotto PC").setContentText("Avviso da un PC").build();
        notifiche.notify(etichetta, 2, base(canale).setContentTitle(titolo).setContentText(testo).setStyle(new Notification.BigTextStyle().bigText(testo))
            .setAutoCancel(true).setVisibility(Notification.VISIBILITY_PRIVATE).setPublicVersion(coperta).build());
    }

    private static String ora() { return DateFormat.getTimeInstance(DateFormat.SHORT, Locale.ITALY).format(new Date()); }

    // ---- giro di controllo ----

    void controlla() {
        PowerManager.WakeLock w = getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "cruscotto:controllo");
        w.setReferenceCounted(false);
        w.acquire(120_000);
        giri.execute(() -> {
            try {
                String esito = giro();
                if (esito != null) notifiche.notify(1, fissa(esito));
            } catch (Exception e) {
                Log.e("Guardia", "controllo non riuscito", e);
            } finally {
                if (attiva == this) programma(this);
                w.release();
            }
        });
    }

    private static final class Esito {
        JSONObject pc;
        final List<JSONObject> letture = new ArrayList<>();
        Collegamento.Guasto guasto;
        boolean muto() { return letture.isEmpty() && guasto != null && guasto.tipo.equals("rete"); }
    }

    private String giro() throws Exception {
        if (appInUso) return null;
        JSONObject config = risorse.config();
        JSONArray pc = config.getJSONArray("pc");
        if (pc.length() == 0) return "Nessun PC da controllare";
        if (senzaRete()) return "Telefono senza rete alle " + ora();
        ExecutorService gruppo = Executors.newFixedThreadPool(Math.min(6, pc.length()));
        List<Future<Esito>> attese = new ArrayList<>();
        for (int i = 0; i < pc.length(); i++) {
            JSONObject p = pc.getJSONObject(i);
            attese.add(gruppo.submit(() -> visita(p)));
        }
        List<Esito> esiti = new ArrayList<>();
        try {
            for (Future<Esito> a : attese) esiti.add(a.get());
        } finally {
            gruppo.shutdownNow();
        }
        if (appInUso) return null;  // aperta nel frattempo
        if (senzaRete()) return "Telefono senza rete alle " + ora();  // caduta durante il controllo
        return valuta(config, esiti);
    }

    private boolean senzaRete() { return getSystemService(ConnectivityManager.class).getActiveNetwork() == null; }

    private Esito visita(JSONObject pc) throws Exception {
        Esito e = new Esito();
        e.pc = pc;
        JSONObject stato = new JSONObject().put("intervallo", 2).put("pausa", false).put("processi", false);
        ScheduledExecutorService limite = Executors.newSingleThreadScheduledExecutor();
        try {
            for (int prova = 0; prova < 2; prova++) {  // un solo tentativo fallito può essere un inciampo della rete
                e.letture.clear();
                Collegamento c = new Collegamento(risorse, pc);
                boolean[] scaduto = {false};
                Future<?> f = limite.schedule(() -> { scaduto[0] = true; c.chiudi(); }, 30, TimeUnit.SECONDS);
                e.guasto = c.esegui(stato, m -> {
                    if (m.optJSONObject("dati") != null) e.letture.add(m.getJSONObject("dati"));
                    return e.letture.size() < LETTURE;
                });
                f.cancel(false);
                if (e.letture.size() == LETTURE) e.guasto = null;
                else {
                    e.letture.clear();
                    if (scaduto[0] || e.guasto == null) e.guasto = new Collegamento.Guasto("rete", "Non risponde in tempo");
                }
                if (!e.muto()) break;
                if (prova == 0) Thread.sleep(10_000);
            }
        } finally {
            limite.shutdownNow();
        }
        return e;
    }

    // ---- valutazione: ogni problema avvisa una volta sola, finché non rientra ----

    private String valuta(JSONObject config, List<Esito> esiti) throws JSONException {
        SharedPreferences a = risorse.archivio;
        JSONObject stati = new JSONObject(a.getString("guardia", "{}"));
        JSONArray registro = new JSONArray(a.getString("registro", "[]"));
        Set<String> noti = new HashSet<>();
        noti.add(TUTTI);
        int muti = 0, conProblemi = 0;
        for (Esito e : esiti) {
            noti.add(e.pc.getString("id"));
            if (e.muto()) muti++;
        }
        for (Iterator<String> i = stati.keys(); i.hasNext(); ) if (!noti.contains(i.next())) i.remove();

        // Se non risponde nessuno, di solito il problema è il telefono: un avviso solo, non uno per PC.
        boolean isolato = esiti.size() > 1 && muti == esiti.size();
        Map<String, String> generale = new LinkedHashMap<>();
        if (isolato) generale.put("rete", "Nessun PC risponde: il telefono potrebbe essere fuori dalla rete o con la VPN spenta");
        JSONObject statoTutti = stato(stati, TUTTI);
        confronta(TUTTI, "Rete", statoTutti, generale, registro);

        for (Esito e : esiti) {
            String id = e.pc.getString("id"), nome = e.pc.getString("nome");
            JSONObject s = stato(stati, id);
            Map<String, String> ora = new LinkedHashMap<>();
            if (!e.letture.isEmpty()) {
                misure(config, e.letture, ora);
                novita(id, nome, s, e.letture.get(LETTURE - 1), registro);
                confronta(id, nome, s, ora, registro);
            } else if (!e.guasto.tipo.equals("conferma") && !isolato) {
                JSONObject attivi = s.getJSONObject("attivi");  // senza letture nuove, i problemi già noti restano aperti
                for (Iterator<String> i = attivi.keys(); i.hasNext(); ) { String k = i.next(); ora.put(k, attivi.getString(k)); }
                if (!e.muto()) ora.put(e.guasto.tipo, e.guasto.testo);
                else if (e.pc.getBoolean("acceso")) ora.put("rete", e.guasto.testo + (esiti.size() == 1 ? ". Controlla anche che il telefono sia in rete o nella VPN" : ""));
                confronta(id, nome, s, ora, registro);
            }
            if (s.getJSONObject("attivi").length() > 0) conProblemi++;
        }
        while (registro.length() > 100) registro.remove(0);
        a.edit().putString("guardia", stati.toString()).putString("registro", registro.toString()).putLong("ultimo", System.currentTimeMillis()).apply();
        return "Alle " + ora() + ": " + (isolato ? "nessun PC risponde" : conProblemi > 0 ? conProblemi + " PC con avvisi su " + esiti.size()
            : muti > 0 ? muti + " PC spenti o fuori rete su " + esiti.size() : esiti.size() == 1 ? "PC nella norma" : esiti.size() + " PC nella norma");
    }

    private static JSONObject stato(JSONObject stati, String id) throws JSONException {
        if (!stati.has(id)) stati.put(id, new JSONObject().put("attivi", new JSONObject()));
        return stati.getJSONObject(id);
    }

    /** Come nella finestra: vale solo ciò che supera la soglia in tutte e tre le letture. */
    private static void misure(JSONObject c, List<JSONObject> letture, Map<String, String> ora) throws JSONException {
        double cpu = 1e9, ram = 1e9, temp = 1e9, swap = 1e9;
        for (JSONObject d : letture) {
            JSONObject r = d.getJSONObject("ram"), t = d.optJSONObject("temp");
            cpu = Math.min(cpu, d.getJSONObject("cpu").getDouble("perc"));
            ram = Math.min(ram, r.getDouble("perc"));
            temp = Math.min(temp, t == null ? 0 : t.getDouble("gradi"));
            swap = Math.min(swap, r.getDouble("swapTotale") > 0 ? r.getDouble("swap") / r.getDouble("swapTotale") * 100 : 0);
        }
        oltre(ora, c, "cpu", cpu, "CPU", "%");
        oltre(ora, c, "ram", ram, "RAM", "%");
        oltre(ora, c, "temp", temp, "Temperatura", "°C");
        oltre(ora, c, "swap", swap, "Memoria di scambio", "%");
        JSONObject d = letture.get(letture.size() - 1);
        JSONArray dischi = d.getJSONArray("dischi");
        for (int i = 0; i < dischi.length(); i++) {
            JSONObject q = dischi.getJSONObject(i);
            if (q.getDouble("perc") >= c.getInt("disco"))
                ora.put("disco" + q.getString("punto"), String.format(Locale.ITALY, "Disco %s pieno al %.0f%%, liberi %.1f GB", q.getString("punto"), q.getDouble("perc"), q.getDouble("libero") / 1073741824));
        }
        if (d.optBoolean("solaLettura")) ora.put("ro", "Il disco di sistema è in sola lettura: possibile guasto del disco");
    }

    private static void oltre(Map<String, String> ora, JSONObject c, String k, double v, String nome, String unita) throws JSONException {
        if (v >= c.getInt(k)) ora.put(k, String.format(Locale.ITALY, "%s a %.0f%s, soglia %d%s", nome, v, unita, c.getInt(k), unita));
    }

    /** Fatti che non «rientrano»: riavvii e servizi andati in errore dall'ultimo controllo. */
    private void novita(String id, String nome, JSONObject s, JSONObject d, JSONArray registro) throws JSONException {
        double avvio = d.getDouble("avvio");
        if (s.has("avvio") && avvio - s.getDouble("avvio") > 60) segnala(id, nome, "riavvio", "Il PC è stato riavviato", registro, true);
        s.put("avvio", avvio);
        JSONArray guasti = d.optJSONArray("guasti");
        if (guasti == null) return;
        String prima = s.has("guasti") ? s.getJSONArray("guasti").toString() : null;
        for (int i = 0; prima != null && i < guasti.length(); i++)
            if (!prima.contains(JSONObject.quote(guasti.getString(i)))) segnala(id, nome, "servizio " + guasti.getString(i), "Servizio in errore: " + guasti.getString(i), registro, true);
        s.put("guasti", guasti);
    }

    private void confronta(String id, String nome, JSONObject s, Map<String, String> ora, JSONArray registro) throws JSONException {
        JSONObject attivi = s.getJSONObject("attivi"), nuovi = new JSONObject();
        for (Map.Entry<String, String> v : ora.entrySet()) {
            boolean gia = attivi.has(v.getKey());
            nuovi.put(v.getKey(), gia ? attivi.getString(v.getKey()) : v.getValue());
            if (!gia) segnala(id, nome, v.getKey(), v.getValue(), registro, false);
        }
        for (Iterator<String> i = attivi.keys(); i.hasNext(); ) {
            String k = i.next();
            if (ora.containsKey(k)) continue;
            notifica(id + "|" + k, RIENTRI, nome + ": rientrato", "Alle " + ora() + " · " + attivi.getString(k));
            for (int j = registro.length() - 1; j >= 0; j--) {
                JSONObject r = registro.getJSONObject(j);
                if (r.getString("id").equals(id) && r.getString("k").equals(k)) { r.put("fine", System.currentTimeMillis() / 1000.0); break; }
            }
        }
        s.put("attivi", nuovi);
    }

    private void segnala(String id, String nome, String k, String testo, JSONArray registro, boolean concluso) throws JSONException {
        double t = System.currentTimeMillis() / 1000.0;
        notifica(id + "|" + k, AVVISI, nome, testo);
        registro.put(new JSONObject().put("t", t).put("id", id).put("pc", nome).put("k", k).put("testo", testo).put("fine", concluso ? t : JSONObject.NULL));
    }
}
