// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 RedRider21
package it.locale.cruscotto;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;

/** Un PC seguito dal vivo mentre l'app è aperta: si ricollega da solo e passa i dati alla pagina. */
final class Remoto implements Runnable {
    interface Padrone {
        void invia(String funzione, JSONObject dati);
        JSONObject statoIniziale(JSONObject pc) throws JSONException;
    }

    final JSONObject pc;
    private final String id;
    private final Padrone padrone;
    private final Collegamento canale;
    private final ExecutorService scrittore = Executors.newSingleThreadExecutor();
    private volatile boolean fine;

    Remoto(JSONObject pc, Risorse risorse, Padrone padrone) {
        this.pc = pc;
        this.padrone = padrone;
        id = pc.optString("id");
        canale = new Collegamento(risorse, pc);
        new Thread(this, "ssh " + id).start();
    }

    void comando(JSONObject c) {
        byte[] b = (c + "\n").getBytes(StandardCharsets.UTF_8);
        try {
            scrittore.execute(() -> {
                try {
                    canale.scrivi(b);
                } catch (IOException e) {
                    // collegamento caduto: al prossimo riceve lo stato aggiornato
                }
            });
        } catch (RejectedExecutionException e) {
            // già fermato
        }
    }

    void ferma() {
        fine = true;
        scrittore.execute(canale::chiudi);
        scrittore.shutdown();
        synchronized (this) { notifyAll(); }
    }

    synchronized void accetta(String impronta) {
        canale.impronte.accetta(impronta);
        notifyAll();
    }

    private void manda(String funzione, String... coppie) throws JSONException {
        if (fine) return;
        JSONObject o = new JSONObject().put("id", id);
        for (int i = 0; i < coppie.length; i += 2) o.put(coppie[i], coppie[i + 1]);
        padrone.invia(funzione, o);
    }

    @Override public void run() {
        long attesa = 5;
        try {
            while (!fine) {
                manda("statoPc", "stato", "collegamento", "testo", "");
                boolean[] ricevuti = {false};
                Collegamento.Guasto g = canale.esegui(padrone.statoIniziale(pc), m -> {
                    if (fine) return false;
                    JSONObject dati = m.optJSONObject("dati"), dettaglio = m.optJSONObject("dettaglio");
                    if (dati != null) {
                        ricevuti[0] = true;
                        padrone.invia("dati", new JSONObject().put("id", id).put("d", dati));
                    } else if (dettaglio != null) {
                        padrone.invia("dettaglio", dettaglio.put("id", id));
                    }
                    return true;
                });
                if (g == null) return;
                byte[] k = canale.impronte.daConfermare;
                manda("statoPc", "stato", "errore", "testo", g.testo);
                if (k != null) manda("impronta", "tipo", Impronte.tipo(k), "impronta", Impronte.impronta(k));
                attesa = ricevuti[0] ? 5 : Math.min(60, attesa * 2);
                synchronized (this) {
                    if (k != null) while (!fine && canale.impronte.daConfermare != null) wait();
                    else if (!fine) wait(attesa * 1000);
                }
            }
        } catch (JSONException e) {
            throw new IllegalStateException(e);
        } catch (InterruptedException e) {
            // chiusura del programma
        }
    }
}
