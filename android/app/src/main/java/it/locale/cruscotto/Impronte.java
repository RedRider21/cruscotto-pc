// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 RedRider21
package it.locale.cruscotto;

import android.content.SharedPreferences;
import android.util.Base64;

import com.jcraft.jsch.HostKey;
import com.jcraft.jsch.HostKeyRepository;
import com.jcraft.jsch.JSchException;
import com.jcraft.jsch.UserInfo;

import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;

/** Identità di un PC: si accetta solo quella confermata a mano, e se cambia ci si ferma. */
final class Impronte implements HostKeyRepository {
    private final SharedPreferences archivio;
    private final String chi;
    volatile byte[] daConfermare;
    volatile boolean cambiata;

    Impronte(SharedPreferences archivio, String host, int porta) {
        this.archivio = archivio;
        this.chi = nome(host, porta);
    }

    static String nome(String host, int porta) {
        return "impronta:" + host + ":" + porta;
    }

    private byte[] nota() {
        String s = archivio.getString(chi, null);
        return s == null ? null : Base64.decode(s, Base64.NO_WRAP);
    }

    void accetta(String impronta) {
        byte[] k = daConfermare;
        if (k != null && impronta(k).equals(impronta)) {
            archivio.edit().putString(chi, Base64.encodeToString(k, Base64.NO_WRAP)).apply();
            daConfermare = null;
        }
    }

    static String tipo(byte[] k) {
        ByteBuffer b = ByteBuffer.wrap(k);
        byte[] t = new byte[Math.min(b.getInt(), b.remaining())];
        b.get(t);
        return new String(t, StandardCharsets.US_ASCII);
    }

    static String impronta(byte[] k) {
        try {
            return "SHA256:" + Base64.encodeToString(MessageDigest.getInstance("SHA-256").digest(k), Base64.NO_WRAP | Base64.NO_PADDING);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    @Override public int check(String host, byte[] k) {
        byte[] nota = nota();
        if (nota == null) {
            daConfermare = k.clone();
            return NOT_INCLUDED;
        }
        cambiata = !Arrays.equals(nota, k);
        return cambiata ? CHANGED : OK;
    }

    /** JSch la usa per chiedere al PC proprio il tipo di chiave già confermato. */
    @Override public HostKey[] getHostKey(String host, String tipo) {
        byte[] nota = nota();
        if (nota == null || (tipo != null && !tipo.equals(tipo(nota)))) return new HostKey[0];
        try {
            return new HostKey[]{new HostKey(host == null ? chi : host, nota)};
        } catch (JSchException e) {
            return new HostKey[0];
        }
    }

    @Override public HostKey[] getHostKey() { return getHostKey(null, null); }
    @Override public void add(HostKey k, UserInfo u) { }
    @Override public void remove(String host, String tipo) { }
    @Override public void remove(String host, String tipo, byte[] k) { }
    @Override public String getKnownHostsRepositoryID() { return "impronte confermate"; }
}
