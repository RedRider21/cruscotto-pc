# Cruscotto PC

[Sito](https://redrider21.github.io/cruscotto-pc/) · [Download](https://github.com/RedRider21/cruscotto-pc/releases/latest)

![Cruscotto PC con dati inventati](docs/img/cruscotto.png)

Finestra che mostra in tempo reale lo stato del computer: riquadri numerati, mappa animata dei processi, indicatori.
Funziona tutto in locale: nessun server, nessuna porta aperta, nessun dato inviato fuori.

## Installazione e avvio

| Sistema | Come |
|---|---|
| Linux Mint, Ubuntu, Debian | `sudo apt install ./cruscotto-pc_VERSIONE_all.deb`, poi **Cruscotto PC** nel menu |
| Altre distribuzioni Linux | Estrarre lo zip e avviare `./avvia.sh`: se manca qualcosa, dice che cosa installare |
| Telefono Android 8 o successivo | Copiare `cruscotto-pc-VERSIONE.apk` sul telefono e aprirlo: vedi «Sul telefono» |
| Windows, macOS, iPhone | Non supportati |

La finestra usa GTK 4, o GTK 3 sui sistemi che non lo hanno. Il pacchetto installa, dove esistono, le librerie più nuove per entrambi (WebKitGTK 6.0 e 4.1). Con entrambi installati si sceglie da **Impostazioni → Grafica della finestra**: il cruscotto si riavvia da solo.

Per togliere il pacchetto: `sudo apt remove cruscotto-pc`. `F11` mette e toglie lo schermo intero; **✕ Chiudi**, in alto a destra, chiude il programma.

### Se non si apre

Quando manca qualcosa compare una finestra con il motivo e il comando per rimediare. Per vederlo nel terminale: `cruscotto-pc` (o `./avvia.sh`).

## Più PC

Il menu **PC** in alto sceglie quale computer guardare; **Tutti i PC** li mostra insieme. Si aggiungono da **Gestisci PC**.

Il cruscotto si collega via SSH con chiave, in sola lettura e senza installare nulla: sul PC controllato servono solo Linux, Python 3 e il servizio SSH. Preparazione, una volta per PC, dal computer con il cruscotto:

    ssh-keygen -t ed25519        # solo se non hai già una chiave
    ssh-copy-id utente@indirizzo # la prima volta conferma l'impronta del PC

Se la chiave ha una frase segreta, va caricata nell'agente SSH della sessione (`ssh-add`).

- **Rete locale:** basta l'indirizzo del PC.
- **Internet:** usare una VPN come Tailscale o WireGuard e l'indirizzo che assegna. Meglio non aprire SSH sul router.
- **Processi:** si vedono solo se la casella è attiva. Mostrano che cosa fa chi usa il PC: attivarla sui propri, o con l'accordo dell'interessato. Per i PC di lavoro valgono lo Statuto dei lavoratori (art. 4) e il GDPR.

## Sul telefono

L'app controlla dal telefono i PC e i server Linux, via SSH e in sola lettura. Il cruscotto sul PC può restare spento. All'installazione Android chiede di consentire le app di origine sconosciuta: è normale, non viene dal Play Store.

1. **Autorizzare il telefono:** il pulsante **Chiave** mostra un comando, da eseguire una volta su ogni PC da controllare.
2. **Aggiungere il PC** da **Gestisci PC**: nome, `utente@indirizzo` e porta, se non è la 22.
3. **Confermare l'identità:** al primo collegamento l'app mostra l'impronta del PC e il comando per confrontarla. Se in seguito cambia, l'app si ferma e avverte.

- **Chiave:** nasce nel portachiavi di Android e la parte segreta non può uscirne. Se si perde il telefono, togliere da `~/.ssh/authorized_keys` di ogni PC la riga che finisce con `cruscotto-pc-telefono`.
- **Sola lettura:** è l'app a non modificare nulla. La chiave però permette di eseguire comandi con quell'utente: per i server conviene un utente apposito, senza privilegi.
- **Blocco:** l'app si apre con impronta o PIN del telefono, e lo richiede dopo un minuto fuori dall'app. Si toglie dalle Impostazioni.
- **Chiudere:** il pulsante **✕ Chiudi** chiude l'app; gli avvisi ad app chiusa, se attivi, continuano.
- **Batteria:** i collegamenti dal vivo si chiudono quando l'app non è visibile.
- **Mappa dei processi:** compare se per quel PC è attiva la casella «Processi». Si anima solo quando è sullo schermo; **Ingrandisci** la porta a tutto schermo.
- **Non c'è ancora:** stato del telefono stesso, storico di 24 ore e 7 giorni.

### Avvisi ad app chiusa

Si attivano con il pulsante **Attiva** sopra l'elenco dei PC, oppure da **Impostazioni**: ogni 10, 15, 30 o 60 minuti. Android chiede due permessi: notifiche ed esclusione dal risparmio energetico.

A ogni controllo il telefono si collega, prende tre letture e si scollega: pochi secondi per PC. Resta visibile una notifica silenziosa con l'esito dell'ultimo controllo, obbligatoria per Android.

- **Che cosa controlla:** CPU, RAM, temperatura, disco e memoria di scambio con le stesse soglie dell'app; disco in sola lettura, servizi in errore, riavvii, identità cambiata, PC che non risponde.
- **Che cosa no:** singoli processi, invio continuo in rete e disco che si riempie in fretta, che richiedono l'app aperta.
- **Una volta sola:** ogni problema avvisa quando comincia; quando rientra, la notifica si aggiorna senza suono. Tutti restano nell'elenco **Avvisi**.
- **PC che si spengono:** in **Gestisci PC** togliere «Sempre acceso», altrimenti ogni spegnimento genera un avviso.
- **Telefono fuori rete o VPN spenta:** senza rete il controllo si salta. Se non risponde nessun PC arriva un solo avviso. Con Tailscale, la VPN deve restare accesa.
- **Ritardi:** l'intervallo è indicativo. Con il telefono fermo Android rinvia i controlli per risparmiare batteria: quelli «ogni 10 minuti» possono arrivare dopo 17. Alcune marche (Samsung, Xiaomi…) chiudono le app in sottofondo: escluderla anche dalle loro impostazioni della batteria.
- **Blocco:** il controllo funziona anche con l'app bloccata, perché usa la chiave senza chiedere il PIN. A schermo bloccato la notifica può nascondere i dettagli, secondo le impostazioni del telefono.

## Avvisi

Compaiono nella finestra, come notifica del desktop e, se attivato, con un suono. Il pulsante **Avvisi** li elenca tutti.

| Avviso | Quando |
|---|---|
| CPU, RAM, temperatura, disco, memoria di scambio | Oltre soglia per 3 letture di fila |
| Processo che non si ferma | Oltre il 90% di un core per 5 minuti (regolabile) |
| Disco che si riempie in fretta | Al ritmo attuale si esaurisce entro 2 ore |
| Invio continuo in rete | Oltre 10 MB/s per un minuto (regolabile) |
| Servizio di sistema in errore | Quando se ne aggiunge uno; quelli già in errore vanno solo nel registro |
| Disco che sta per guastarsi, settori danneggiati, errori del file system | Subito |
| Disco di sistema in sola lettura, PC riavviato, PC non più collegato | Subito |

Sul PC gli avvisi funzionano mentre il cruscotto è aperto, anche ridotto a icona, e l'elenco si azzera alla chiusura. Non è un antivirus.

## Riquadri

| N. | Riquadro | Contenuto |
|---|---|---|
| 01 | Mappa dei processi | Un cerchio per processo (grandezza = RAM), linee verso chi l'ha avviato, impulsi su chi usa la CPU; la legenda mostra o nasconde i gruppi |
| 02 | Flusso dei dati | Traffico di rete e disco, frequenza grafica, scheda del processo selezionato |
| 03 | Chi consuma di più | Classifica per CPU, RAM, disco o rete; spazio sui dischi |
| 04 | Andamento | CPU e RAM, rete ricevuta e inviata: dal vivo, 24 ore o 7 giorni |
| 05 | Temperatura CPU | Con soglia e valore critico |
| 06 | Processore e memoria | Ogni CPU logica, RAM, swap |
| 07 | Registro | Spie delle soglie, processi avviati e terminati, avvisi, nuove porte TCP aperte verso fuori |
| 08 | Sicurezza | Porte aperte verso fuori, chi è collegato, collegamenti con Internet e programma che li usa |
| 09 | Salute | Dischi (SMART), errori del file system, attese, aggiornamenti, container Docker e Podman, batteria |

- **Attese:** quanto tempo, negli ultimi 10 secondi, qualche programma è rimasto fermo ad aspettare CPU, memoria o disco. Spiega la lentezza meglio delle percentuali d'uso. Alcuni sistemi non la misurano, tra cui Raspberry Pi OS.
- **Salute dei dischi:** richiede permessi di amministratore. La legge ogni 30 minuti un piccolo servizio installato dal pacchetto (`cruscotto-pc-dischi.timer`, con `smartmontools`), che non modifica nulla. Sui PC senza il pacchetto risulta «n.d.»; le schede SD non forniscono questi dati.
- **24 ore e 7 giorni:** una media al minuto in `~/.local/share/cruscotto-pc/storico.sqlite`, solo mentre il cruscotto è aperto, anche ridotto a icona. Per il resto il grafico resta vuoto: per averlo continuo, attivare «Apri all'accesso al PC».
- **Porte aperte verso fuori:** il programma è in ascolto per altri computer; firewall e router possono comunque bloccarle. ⚠ segnala chi è entrato da Internet.
- **Aggiornamenti:** si contano ogni 6 ore con una simulazione di `apt`, senza scaricare né installare.

Accanto alle percentuali di RAM, memoria di scambio e dischi c'è il valore, usato e totale; accanto a quella della CPU, la frequenza.

## Impostazioni

Tutte dal pulsante **Impostazioni**: frequenza di lettura, fluidità, soglie, notifiche, processi del nucleo, apertura all'accesso.
Si salvano in `~/.config/cruscotto-pc.json`.

Con la finestra ridotta a icona non si disegna nulla: restano solo letture e avvisi. Sui PC controllati più lenti la lettura rallenta da sola, per non occupare più di un decimo di una CPU.

Per consumare meno: fluidità 0 e lettura ogni 5 secondi. Con GTK 4 le animazioni costano circa il doppio che con GTK 3 (misurato su Mint 21.3, GTK 4.6); a fluidità 0 la differenza è minima.

## Limiti

- Sui PC controllati serve Python 3.5 o più recente.
- La CPU di ogni processo è in percentuale dell'intero PC, non di un solo core.
- La RAM di un processo comprende le parti condivise: la somma supera quella realmente usata.
- La rete conta solo le schede fisiche, per non contare due volte il traffico delle VPN.
- Della grafica integrata Intel si legge solo la frequenza.
- Disco e rete per processo si vedono solo per i programmi del proprio utente. La rete conta solo il traffico TCP: non i video via QUIC (UDP).
- Riquadro Sicurezza: persone, programmi e collegamenti compaiono solo se per quel PC è attiva la casella «Processi».
- È un programma di sola lettura: non chiude processi.

## Struttura e prove

`android/` contiene l'app: riusa `raccolta.py` e `ui/`, copiati durante la costruzione. `android/costruisci.sh` crea l'APK in `pacchetti/` (servono Java 17, SDK Android 36 e Gradle 8.13, cercati anche in `~/Android`). **`android/firma/` non è nel git e va conservata:** senza quella firma il telefono non accetta gli aggiornamenti. `android/icona.py` ridisegna l'icona per PC e telefono.

`raccolta.py` legge i dati (anche sui PC remoti), `cruscotto.py` apre la finestra e gestisce i collegamenti, `storico.py` conserva l'andamento, `salute-dischi.py` legge i dischi da amministratore, `grafica.py` sceglie fra GTK 4 e GTK 3, `ui/` contiene l'interfaccia, `pacchetto.sh` crea `.deb` e zip in `pacchetti/`, `docs/` è il sito (`docs/schermate.py` ne rifà le schermate con dati inventati).

    python3 -W ignore prova.py          # finestra, dati, impostazioni (serve python3-psutil)
    python3 -W ignore prova_rete.py     # PC remoti, con un sostituto di ssh
    python3 -W ignore prova_avvisi.py   # anomalie simulate
    python3 prova_dati.py               # lettura dei dati e storico, senza finestra
    python3 android/prova_android.py    # app su un emulatore, con un vero server SSH (leggere le note nel file)
    python3 android/prova_guardia.py    # avvisi ad app chiusa, stesso emulatore

Con `CRUSCOTTO_GTK=3` o `CRUSCOTTO_GTK=4` davanti al comando si forza la grafica: serve per provarle entrambe, o se una non si apre.

Le prove usano impostazioni a parte e non toccano quelle vere.

## Licenza

AGPL-3.0-or-later, Copyright (C) 2026 RedRider21: testo completo in `LICENSE`.
L'app Android comprende [JSch](https://github.com/mwiede/jsch) (licenza BSD) e [Bouncy Castle](https://www.bouncycastle.org/) (licenza MIT).
