// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 RedRider21
package it.locale.cruscotto;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.HashSet;
import java.util.Set;
import java.util.regex.Pattern;

/** Accetta solo impostazioni note e nei limiti, come pulisci() di cruscotto.py. */
final class Impostazioni {
    private static final Object[][] NUMERI = {  // nome, valore di partenza, minimo, massimo
        {"intervallo", 3, 1, 30}, {"fluidita", 12, 0, 60}, {"cpu", 90, 10, 100}, {"ram", 90, 10, 100},
        {"temp", 85, 30, 110}, {"disco", 90, 10, 100}, {"swap", 80, 10, 100}, {"processo", 90, 10, 1600},
        {"minuti", 5, 1, 120}, {"invio", 10, 1, 1000}};
    private static final Pattern INDIRIZZO = Pattern.compile("[A-Za-z0-9_][A-Za-z0-9._-]*@[A-Za-z0-9][A-Za-z0-9.:_-]*");

    private Impostazioni() { }

    static JSONObject pulisci(JSONObject d) throws JSONException {
        JSONObject e = new JSONObject();
        e.put("tema", "chiaro".equals(d.optString("tema")) ? "chiaro" : "scuro");
        e.put("suono", d.optBoolean("suono", false));
        e.put("blocco", d.optBoolean("blocco", true));
        for (Object[] n : NUMERI) {
            int v = d.optInt((String) n[0], (int) n[1]);
            e.put((String) n[0], Math.max((int) n[2], Math.min((int) n[3], v)));
        }
        int g = d.optInt("guardia", 0);  // minuti fra i controlli ad app chiusa, 0 = spenti
        e.put("guardia", g == 10 || g == 15 || g == 30 || g == 60 ? g : 0);
        JSONArray pc = new JSONArray(), dati = d.optJSONArray("pc");
        Set<String> visti = new HashSet<>();
        for (int i = 0; dati != null && i < dati.length(); i++) {
            JSONObject p = pulisciPc(dati.optJSONObject(i));
            if (p != null && visti.add(p.getString("id"))) pc.put(p);
        }
        return e.put("pc", pc);
    }

    private static JSONObject pulisciPc(JSONObject v) throws JSONException {
        if (v == null) return null;
        String indirizzo = v.optString("indirizzo").trim(), nome = v.optString("nome").trim();
        if (!INDIRIZZO.matcher(indirizzo).matches()) return null;
        int porta = v.optInt("porta", 0);
        boolean propria = porta >= 1 && porta <= 65535;
        if (nome.isEmpty()) nome = indirizzo;
        return new JSONObject().put("id", indirizzo + "#" + (propria ? porta : ""))
            .put("nome", nome.substring(0, Math.min(40, nome.length()))).put("indirizzo", indirizzo)
            .put("porta", propria ? porta : JSONObject.NULL).put("processi", v.optBoolean("processi", false))
            .put("acceso", v.optBoolean("acceso", true));
    }
}
