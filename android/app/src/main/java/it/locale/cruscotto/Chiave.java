// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 RedRider21
package it.locale.cruscotto;

import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;

import com.jcraft.jsch.Identity;

import java.io.ByteArrayOutputStream;
import java.math.BigInteger;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPairGenerator;
import java.security.KeyStore;
import java.security.PrivateKey;
import java.security.Signature;
import java.security.interfaces.ECPublicKey;
import java.security.spec.ECGenParameterSpec;
import java.util.Arrays;

/** Chiave SSH del telefono: nasce nel portachiavi di Android e la parte privata non ne può uscire. */
final class Chiave implements Identity {
    private static final String NOME = "ssh", TIPO = "ecdsa-sha2-nistp256";
    private final PrivateKey privata;
    private final byte[] pubblica;

    Chiave() throws GeneralSecurityException, java.io.IOException {
        KeyStore k = KeyStore.getInstance("AndroidKeyStore");
        k.load(null);
        if (!k.containsAlias(NOME)) {
            KeyPairGenerator g = KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_EC, "AndroidKeyStore");
            g.initialize(new KeyGenParameterSpec.Builder(NOME, KeyProperties.PURPOSE_SIGN)
                .setAlgorithmParameterSpec(new ECGenParameterSpec("secp256r1"))
                .setDigests(KeyProperties.DIGEST_SHA256).build());
            g.generateKeyPair();
        }
        privata = (PrivateKey) k.getKey(NOME, null);
        ECPublicKey p = (ECPublicKey) k.getCertificate(NOME).getPublicKey();
        ByteArrayOutputStream punto = new ByteArrayOutputStream();
        punto.write(4);
        punto.write(a32(p.getW().getAffineX()));
        punto.write(a32(p.getW().getAffineY()));
        pubblica = unisci(testo(TIPO), testo("nistp256"), punto.toByteArray());
    }

    /** La riga da aggiungere ad authorized_keys. «restrict» vieta inoltri di porte e terminale. */
    String riga() {
        return "restrict " + TIPO + " " + Base64.encodeToString(pubblica, Base64.NO_WRAP) + " cruscotto-pc-telefono";
    }

    private static byte[] testo(String s) {
        return s.getBytes(StandardCharsets.US_ASCII);
    }

    private static byte[] a32(BigInteger n) {
        byte[] b = n.toByteArray(), e = new byte[32];
        int q = Math.min(32, b.length);
        System.arraycopy(b, b.length - q, e, 32 - q, q);
        return e;
    }

    /** Campi nel formato di SSH: lunghezza su 4 byte, poi il contenuto. */
    private static byte[] unisci(byte[]... campi) {
        int n = 0;
        for (byte[] c : campi) n += 4 + c.length;
        ByteBuffer b = ByteBuffer.allocate(n);
        for (byte[] c : campi) b.putInt(c.length).put(c);
        return b.array();
    }

    @Override public byte[] getSignature(byte[] dati) {
        try {
            Signature s = Signature.getInstance("SHA256withECDSA");
            s.initSign(privata);
            s.update(dati);
            byte[] der = s.sign();  // SEQUENCE { INTEGER r, INTEGER s }: con P-256 le lunghezze stanno in un byte
            int fineR = 4 + der[3];
            byte[] r = Arrays.copyOfRange(der, 4, fineR), q = Arrays.copyOfRange(der, fineR + 2, fineR + 2 + der[fineR + 1]);
            return unisci(testo(TIPO), unisci(r, q));
        } catch (GeneralSecurityException e) {
            return null;
        }
    }

    @Override public byte[] getSignature(byte[] dati, String algoritmo) { return getSignature(dati); }
    @Override public byte[] getPublicKeyBlob() { return pubblica; }
    @Override public String getAlgName() { return TIPO; }
    @Override public String getName() { return "telefono"; }
    @Override public boolean setPassphrase(byte[] p) { return true; }
    @Override public boolean isEncrypted() { return false; }
    @Override public void clear() { }
}
