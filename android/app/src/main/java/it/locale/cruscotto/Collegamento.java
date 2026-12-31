// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 RedRider21
package it.locale.cruscotto;

import com.jcraft.jsch.ChannelExec;
import com.jcraft.jsch.JSch;
import com.jcraft.jsch.Session;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

/** Un collegamento SSH a un PC: invia raccolta.py, lo esegue in memoria e legge le risposte. Non installa nulla. */
final class Collegamento {
    interface Lettore { boolean riceve(JSONObject messaggio) throws Exception; }  // false: basta così

    static final class Guasto {
        final String tipo, testo;  // tipo: conferma, identita, rete, controllo
        Guasto(String tipo, String testo) { this.tipo = tipo; this.testo = testo; }
    }

    private static final int MAX_RIGA = 8 * 1024 * 1024;
    final Impronte impronte;
    private final Risorse risorse;
    private final String utente, host;
    private final int porta;
    private final ByteArrayOutputStream errori = new ByteArrayOutputStream() {
        @Override public synchronized void write(byte[] b, int da, int n) { if (count < 20000) super.write(b, da, n); }
        @Override public synchronized void write(int b) { if (count < 20000) super.write(b); }
    };
    private volatile boolean chiuso;
    private volatile Session sessione;
    private volatile OutputStream uscita;

    static {
        // Le versioni «jce» richiedono una Java più recente di quella di Android.
        JSch.setConfig("xdh", "com.jcraft.jsch.bc.XDH");
        JSch.setConfig("ssh-ed25519", "com.jcraft.jsch.bc.SignatureEd25519");
        JSch.setConfig("ssh-ed448", "com.jcraft.jsch.bc.SignatureEd448");
    }

    Collegamento(Risorse risorse, JSONObject pc) {
        this.risorse = risorse;
        String indirizzo = pc.optString("indirizzo");
        utente = indirizzo.substring(0, indirizzo.indexOf('@'));
        host = indirizzo.substring(indirizzo.indexOf('@') + 1);
        porta = pc.optInt("porta", 22);
        impronte = new Impronte(risorse.archivio, host, porta);
    }

    /** Resta qui finché il collegamento regge o il lettore dice basta. Null se è finito senza errori. */
    Guasto esegui(JSONObject stato, Lettore lettore) {
        String motivo = "";
        errori.reset();
        try {
            if (leggi(stato, lettore)) return null;
        } catch (Exception e) {
            motivo = (e.getMessage() == null ? e.toString() : e.getMessage()) + (e.getCause() == null ? "" : " " + e.getCause());
        } finally {
            uscita = null;
            Session s = sessione;
            if (s != null) s.disconnect();
            sessione = null;
        }
        return spiega(motivo + "\n" + errori);
    }

    private boolean leggi(JSONObject stato, Lettore lettore) throws Exception {
        impronte.cambiata = false;
        JSch j = new JSch();
        j.setHostKeyRepository(impronte);
        j.addIdentity(risorse.chiave(), null);
        Session s = j.getSession(utente, host, porta);
        s.setConfig("StrictHostKeyChecking", "yes");
        s.setConfig("PreferredAuthentications", "publickey");
        s.setServerAliveInterval(10000);
        s.setServerAliveCountMax(2);
        s.setDaemonThread(true);
        sessione = s;
        if (chiuso) return true;
        s.connect(10000);
        byte[] codice = risorse.programma();
        ChannelExec c = (ChannelExec) s.openChannel("exec");
        c.setCommand("python3 -c 'import sys;exec(compile(sys.stdin.buffer.read(" + codice.length + "),\"raccolta\",\"exec\"))'");
        c.setErrStream(errori);
        InputStream entrata = c.getInputStream();
        OutputStream u = c.getOutputStream();
        c.connect(10000);
        u.write(codice);
        u.write((stato + "\n").getBytes(StandardCharsets.UTF_8));
        u.flush();
        uscita = u;
        ByteArrayOutputStream riga = new ByteArrayOutputStream();
        byte[] b = new byte[32768];
        for (int n; (n = entrata.read(b)) >= 0; ) {
            int da = 0;
            for (int i = 0; i < n; i++) {
                if (b[i] != '\n') continue;
                riga.write(b, da, i - da);
                da = i + 1;
                if (chiuso || !lettore.riceve(new JSONObject(riga.toString("UTF-8")))) return true;
                riga.reset();
            }
            riga.write(b, da, n - da);
            if (riga.size() > MAX_RIGA) throw new IOException("Risposta troppo lunga");
        }
        return chiuso;
    }

    void scrivi(byte[] b) throws IOException {
        OutputStream u = uscita;
        if (u != null) { u.write(b); u.flush(); }
    }

    /** Non va chiamato dal filo dell'interfaccia: usa la rete. */
    void chiudi() {
        chiuso = true;
        Session s = sessione;
        if (s != null) s.disconnect();
    }

    /** Trasforma l'errore in un'indicazione utile. */
    private Guasto spiega(String errore) {
        if (impronte.daConfermare != null) return new Guasto("conferma", "Primo collegamento: conferma l'identità del PC");
        if (impronte.cambiata) return new Guasto("identita", "ATTENZIONE: l'identità del PC è cambiata. Non collegarti finché non sai perché. Se il cambio è voluto, togli il PC e aggiungilo di nuovo");
        String e = errore.toLowerCase(Locale.ROOT);
        if (e.contains("auth fail") || e.contains("auth cancel") || e.contains("too many authentication")) return new Guasto("controllo", "Chiave non accettata: aggiungila sul PC, da «Chiave»");
        if (e.contains("unknownhost") || e.contains("unable to resolve")) return new Guasto("rete", "Nome del PC non trovato in rete");
        if (e.contains("refused")) return new Guasto("rete", "Il PC risponde, ma SSH non è attivo");
        if (e.contains("python3")) return new Guasto("controllo", "Sul PC manca Python 3");
        if (e.matches("(?s).*(timeout|timed out|no route|unreachable|not established).*")) return new Guasto("rete", "Non raggiungibile: spento o fuori rete");
        String[] r = errore.trim().split("\n");
        String ultima = r[r.length - 1].trim();
        return new Guasto("rete", ultima.isEmpty() ? "Collegamento interrotto" : ultima.substring(0, Math.min(160, ultima.length())));
    }
}
