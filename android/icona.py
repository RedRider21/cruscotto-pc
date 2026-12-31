#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 RedRider21
"""Disegna l'icona una volta sola e la scrive per il PC (icona.svg) e per Android (vettori adattivi)."""
import math
import os

QUI = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(QUI, "app", "src", "main", "res")
FONDO, C = "#10161d", 54  # tela 108x108, parte sempre visibile: cerchio di raggio 33


def punto(gradi, r):
    a = math.radians(gradi)
    return f"{C + r * math.cos(a):.2f},{C + r * math.sin(a):.2f}"


# (tracciato, colore, spessore): il quadrante, il battito, i tre PC collegati
TRATTI = []
for i in range(10):
    da = 142 + i * 25.8
    col = "#00c9a0" if i < 6 else "#fbb315" if i < 8 else "#ff6b2c"
    TRATTI.append((f"M{punto(da, 28)} A28,28 0 0 1 {punto(da + 20.5, 28)}", col, 6))
TRATTI.append(("M35,54 L44,54 L49,40 L57,66 L62,49 L65,54 L73,54", "#ffffff", 3.8))
TRATTI.append(("M44,78 L64,78", "#5b6b7a", 2))
PUNTI = [(44, 78, 3.6, "#00c9a0"), (54, 78, 4.6, "#ffffff"), (64, 78, 3.6, "#ff6b2c")]


def svg():
    t = "".join(f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{s}" stroke-linecap="{"butt" if s == 6 else "round"}" stroke-linejoin="round"/>' for d, c, s in TRATTI)
    p = "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>' for x, y, r, c in PUNTI)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="16 16 76 76"><rect x="16" y="16" width="76" height="76" rx="17" fill="{FONDO}"/>{t}{p}</svg>\n'


def vettore(tinta=None):
    r = ['<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">']
    for d, c, s in TRATTI:
        r.append(f'  <path android:pathData="{d}" android:strokeColor="{tinta or c}" android:strokeWidth="{s}" android:strokeLineCap="{"butt" if s == 6 else "round"}" android:strokeLineJoin="round"/>')
    for x, y, q, c in PUNTI:
        r.append(f'  <path android:pathData="M{x - q},{y} a{q},{q} 0 1 0 {2 * q},0 a{q},{q} 0 1 0 {-2 * q},0" android:fillColor="{tinta or c}"/>')
    return "\n".join(r + ["</vector>", ""])


def scrivi(percorso, testo):
    with open(percorso, "w") as f:
        f.write(testo)


scrivi(os.path.join(QUI, "..", "icona.svg"), svg())
scrivi(os.path.join(RES, "drawable", "icona_davanti.xml"), vettore())
scrivi(os.path.join(RES, "drawable", "icona_sagoma.xml"), vettore("#ffffff"))
scrivi(os.path.join(RES, "mipmap-anydpi-v26", "icona.xml"), """<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
  <background android:drawable="@color/fondo"/>
  <foreground android:drawable="@drawable/icona_davanti"/>
  <monochrome android:drawable="@drawable/icona_sagoma"/>
</adaptive-icon>
""")
scrivi(os.path.join(RES, "values", "colori.xml"), f'<resources><color name="fondo">{FONDO}</color></resources>\n')
