package it.locale.cruscotto;

import com.jcraft.jsch.ChannelExec;
import com.jcraft.jsch.JSch;
import com.jcraft.jsch.Session;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;

/** Un PC controllato via SSH. Non installa nulla: invia raccolta.py e lo esegue in memoria. */
final class Remoto implements Runnable {
    interface Padrone {
        void invia(String funzione, JSONObject dati);
        Impronte impronte(String host, int porta);
        Chiave chiave() throws Exception;
        byte[] programma() throws IOException;
        JSONObject statoIniziale(JSONObject pc) throws JSONException;
    }

    private static final int MAX_RIGA = 8 * 1024 * 1024;
    final JSONObject pc;
    private final String id, utente, host;
    private final int porta;
    private final Padrone padrone;
    private final Impronte impronte;
    private final ExecutorService scrittore = Executors.newSingleThreadExecutor();
    private volatile boolean fine;
    private volatile Session sessione;
    private volatile OutputStream uscita;

    static {
        // Le versioni «jce» richiedono una Java più recente di quella di Android.
        JSch.setConfig("xdh", "com.jcraft.jsch.bc.XDH");
        JSch.setConfig("ssh-ed25519", "com.jcraft.jsch.bc.SignatureEd25519");
        JSch.setConfig("ssh-ed448", "com.jcraft.jsch.bc.SignatureEd448");
    }

    Remoto(JSONObject pc, Padrone padrone) {
        this.pc = pc;
        this.padrone = padrone;
        id = pc.optString("id");
        String indirizzo = pc.optString("indirizzo");
        utente = indirizzo.substring(0, indirizzo.indexOf('@'));
        host = indirizzo.substring(indirizzo.indexOf('@') + 1);
        porta = pc.optInt("porta", 22);
        impronte = padrone.impronte(host, porta);
        new Thread(this, "ssh " + id).start();
    }

    String nomeImpronta() { return Impronte.nome(host, porta); }

    void comando(JSONObject c) {
        byte[] b = (c + "\n").getBytes(StandardCharsets.UTF_8);
        try {
            scrittore.execute(() -> {
                OutputStream u = uscita;
                try {
                    if (u != null) { u.write(b); u.flush(); }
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
        scrittore.execute(() -> { Session s = sessione; if (s != null) s.disconnect(); });
        scrittore.shutdown();
        synchronized (this) { notifyAll(); }
    }

    synchronized void accetta(String impronta) {
        impronte.accetta(impronta);
        notifyAll();
    }

    private void manda(String funzione, String... coppie) {
        if (fine) return;
        try {
            JSONObject o = new JSONObject().put("id", id);
            for (int i = 0; i < coppie.length; i += 2) o.put(coppie[i], coppie[i + 1]);
            padrone.invia(funzione, o);
        } catch (JSONException e) {
            throw new IllegalStateException(e);
        }
    }

    @Override public void run() {
        long attesa = 5;
        while (!fine) {
            manda("statoPc", "stato", "collegamento", "testo", "");
            ByteArrayOutputStream errori = new ByteArrayOutputStream() {
                @Override public synchronized void write(byte[] b, int da, int n) { if (count < 20000) super.write(b, da, n); }
                @Override public synchronized void write(int b) { if (count < 20000) super.write(b); }
            };
            boolean[] ricevuti = {false};
            String motivo = "";
            try {
                collega(errori, ricevuti);
            } catch (Exception e) {
                motivo = String.valueOf(e.getMessage() == null ? e : e.getMessage()) + (e.getCause() == null ? "" : " " + e.getCause());
            } finally {
                uscita = null;
                Session s = sessione;
                if (s != null) s.disconnect();
                sessione = null;
            }
            byte[] k = impronte.daConfermare;
            manda("statoPc", "stato", "errore", "testo", k != null ? "Primo collegamento: conferma l'identità del PC" : spiega(motivo + "\n" + errori));
            if (k != null) manda("impronta", "tipo", Impronte.tipo(k), "impronta", Impronte.impronta(k));
            attesa = ricevuti[0] ? 5 : Math.min(60, attesa * 2);
            synchronized (this) {
                try {
                    if (k != null) while (!fine && impronte.daConfermare != null) wait();
                    else if (!fine) wait(attesa * 1000);
                } catch (InterruptedException e) {
                    return;
                }
            }
        }
    }

    private void collega(OutputStream errori, boolean[] ricevuti) throws Exception {
        impronte.cambiata = false;
        JSch j = new JSch();
        j.setHostKeyRepository(impronte);
        j.addIdentity(padrone.chiave(), null);
        Session s = j.getSession(utente, host, porta);
        s.setConfig("StrictHostKeyChecking", "yes");
        s.setConfig("PreferredAuthentications", "publickey");
        s.setServerAliveInterval(10000);
        s.setServerAliveCountMax(2);
        s.setDaemonThread(true);
        sessione = s;
        if (fine) return;
        s.connect(10000);
        byte[] codice = padrone.programma();
        ChannelExec c = (ChannelExec) s.openChannel("exec");
        c.setCommand("python3 -c 'import sys;exec(compile(sys.stdin.buffer.read(" + codice.length + "),\"raccolta\",\"exec\"))'");
        c.setErrStream(errori);
        InputStream entrata = c.getInputStream();
        OutputStream u = c.getOutputStream();
        c.connect(10000);
        u.write(codice);
        u.write((padrone.statoIniziale(pc) + "\n").getBytes(StandardCharsets.UTF_8));
        u.flush();
        uscita = u;
        ByteArrayOutputStream riga = new ByteArrayOutputStream();
        byte[] b = new byte[32768];
        for (int n; !fine && (n = entrata.read(b)) >= 0; ) {
            int da = 0;
            for (int i = 0; i < n; i++) {
                if (b[i] != '\n') continue;
                riga.write(b, da, i - da);
                da = i + 1;
                JSONObject m = new JSONObject(riga.toString("UTF-8"));
                riga.reset();
                JSONObject dati = m.optJSONObject("dati"), dettaglio = m.optJSONObject("dettaglio");
                if (fine) return;
                if (dati != null) {
                    ricevuti[0] = true;
                    padrone.invia("dati", new JSONObject().put("id", id).put("d", dati));
                } else if (dettaglio != null) {
                    padrone.invia("dettaglio", dettaglio.put("id", id));
                }
            }
            riga.write(b, da, n - da);
            if (riga.size() > MAX_RIGA) throw new IOException("Risposta troppo lunga");
        }
    }

    /** Trasforma l'errore in un'indicazione utile. */
    private String spiega(String errore) {
        if (impronte.cambiata) return "ATTENZIONE: l'identità del PC è cambiata. Non collegarti finché non sai perché. Se il cambio è voluto, togli il PC e aggiungilo di nuovo";
        String e = errore.toLowerCase(Locale.ROOT);
        if (e.contains("auth fail") || e.contains("auth cancel") || e.contains("too many authentication")) return "Chiave non accettata: aggiungila sul PC, da «Chiave»";
        if (e.contains("unknownhost") || e.contains("unable to resolve")) return "Nome del PC non trovato in rete";
        if (e.contains("refused")) return "Il PC risponde, ma SSH non è attivo";
        if (e.contains("python3")) return "Sul PC manca Python 3";
        if (e.matches("(?s).*(timeout|timed out|no route|unreachable|not established).*")) return "Non raggiungibile: spento o fuori rete";
        String[] r = errore.trim().split("\n");
        String ultima = r[r.length - 1].trim();
        return ultima.isEmpty() ? "Collegamento interrotto" : ultima.substring(0, Math.min(160, ultima.length()));
    }
}
