# Cruscotto PC

Finestra che mostra in tempo reale lo stato del computer: riquadri numerati, mappa animata dei processi, indicatori.
Funziona tutto in locale: nessun server, nessuna porta aperta, nessun dato inviato fuori.

## Installazione e avvio

| Sistema | Come |
|---|---|
| Linux Mint, Ubuntu, Debian | `sudo apt install ./cruscotto-pc_VERSIONE_all.deb`, poi **Cruscotto PC** nel menu |
| Altre distribuzioni Linux | Estrarre lo zip e avviare `./avvia.sh`: se manca qualcosa, dice che cosa installare |
| Telefono Android 8 o successivo | Copiare `cruscotto-pc-VERSIONE.apk` sul telefono e aprirlo: vedi «Sul telefono» |
| Windows, macOS, iPhone | Non supportati |

Per togliere il pacchetto: `sudo apt remove cruscotto-pc`. `F11` mette e toglie lo schermo intero.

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
- **Batteria:** i collegamenti si chiudono quando l'app non è visibile, quindi **ad app chiusa non arrivano avvisi**.
- **Non c'è ancora:** mappa dei processi, stato del telefono stesso.

## Avvisi

Compaiono nella finestra, come notifica del desktop e, se attivato, con un suono. Il pulsante **Avvisi** li elenca tutti.

| Avviso | Quando |
|---|---|
| CPU, RAM, temperatura, disco, memoria di scambio | Oltre soglia per 3 letture di fila |
| Processo che non si ferma | Oltre il 90% di un core per 5 minuti (regolabile) |
| Disco che si riempie in fretta | Al ritmo attuale si esaurisce entro 2 ore |
| Invio continuo in rete | Oltre 10 MB/s per un minuto (regolabile) |
| Servizio di sistema in errore | Quando se ne aggiunge uno; quelli già in errore vanno solo nel registro |
| Disco di sistema in sola lettura, PC riavviato, PC non più collegato | Subito |

Gli avvisi funzionano mentre il cruscotto è aperto, anche ridotto a icona, e l'elenco si azzera alla chiusura. Non è un antivirus.

## Riquadri

| N. | Riquadro | Contenuto |
|---|---|---|
| 01 | Mappa dei processi | Un cerchio per processo (grandezza = RAM), linee verso chi l'ha avviato, impulsi su chi usa la CPU; la legenda mostra o nasconde i gruppi |
| 02 | Flusso dei dati | Traffico di rete e disco, frequenza grafica, scheda del processo selezionato |
| 03 | Chi consuma di più | Classifica per CPU o RAM, spazio sui dischi |
| 04 | Andamento | CPU e RAM, rete ricevuta e inviata |
| 05 | Temperatura CPU | Con soglia e valore critico |
| 06 | Processore e memoria | Ogni CPU logica, RAM, swap |
| 07 | Registro | Spie delle soglie, processi avviati e terminati, avvisi |

## Impostazioni

Tutte dal pulsante **Impostazioni**: frequenza di lettura, fluidità, soglie, notifiche, processi del nucleo, apertura all'accesso.
Si salvano in `~/.config/cruscotto-pc.json`.

Per consumare meno: fluidità 0 e lettura ogni 5 secondi.

## Limiti

- La CPU di ogni processo è in percentuale dell'intero PC, non di un solo core.
- La RAM di un processo comprende le parti condivise: la somma supera quella realmente usata.
- La rete conta solo le schede fisiche, per non contare due volte il traffico delle VPN.
- Della grafica integrata Intel si legge solo la frequenza.
- È un programma di sola lettura: non chiude processi.

## Struttura e prove

`android/` contiene l'app: riusa `raccolta.py` e `ui/`, copiati durante la costruzione. `android/costruisci.sh` crea l'APK in `pacchetti/` (servono Java 17, SDK Android 36 e Gradle 8.13). **`android/firma/` non è nel git e va conservata:** senza quella firma il telefono non accetta gli aggiornamenti. `android/icona.py` ridisegna l'icona per PC e telefono.

`raccolta.py` legge i dati (anche sui PC remoti), `cruscotto.py` apre la finestra e gestisce i collegamenti, `ui/` contiene l'interfaccia, `pacchetto.sh` crea `.deb` e zip in `pacchetti/`.

    python3 -W ignore prova.py          # finestra, dati, impostazioni (serve python3-psutil)
    python3 -W ignore prova_rete.py     # PC remoti, con un sostituto di ssh
    python3 -W ignore prova_avvisi.py   # anomalie simulate
    python3 android/prova_android.py    # app su un emulatore, con un vero server SSH (leggere le note nel file)

Le prove usano impostazioni a parte e non toccano quelle vere.
