// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 RedRider21
package it.locale.cruscotto;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

/** Ciò che serve sia alla finestra sia al controllo ad app chiusa. */
final class Risorse {
    private static Risorse unica;
    final SharedPreferences archivio;
    private final Context app;
    private Chiave chiave;
    private byte[] programma;

    private Risorse(Context c) {
        app = c.getApplicationContext();
        archivio = app.getSharedPreferences("cruscotto", Context.MODE_PRIVATE);
    }

    static synchronized Risorse di(Context c) {
        if (unica == null) unica = new Risorse(c);
        return unica;
    }

    JSONObject config() {
        try {
            return Impostazioni.pulisci(new JSONObject(archivio.getString("config", "{}")));
        } catch (JSONException e) {
            throw new IllegalStateException(e);
        }
    }

    synchronized Chiave chiave() throws Exception {
        if (chiave == null) chiave = new Chiave();
        return chiave;
    }

    /** raccolta.py più la chiamata che la avvia sul PC remoto. */
    synchronized byte[] programma() throws IOException {
        if (programma == null) {
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            try (InputStream f = app.getAssets().open("raccolta.py")) {
                byte[] b = new byte[16384];
                for (int n; (n = f.read(b)) >= 0; ) o.write(b, 0, n);
            }
            o.write("\nagente()\n".getBytes(StandardCharsets.UTF_8));
            programma = o.toByteArray();
        }
        return programma;
    }
}
