# Wal Semantic

Generatore da wallpaper per Pywal16, selezionabile come alternativa a Colorz. Pywal continua a produrre `colors.json` (chiavi `color0…color15` in ordine numerico), gli OSC del terminale e i template installati. Il backend non modifica i template né le configurazioni delle applicazioni.

## Installazione

Requisiti: Python 3.11+, Pillow e Pywal16. Usa **lo stesso interprete Python del comando `wal`**, con accesso in scrittura alla directory `pywal/backends`. Su una Pywal16 di sistema la directory è normalmente scrivibile solo dall'amministratore; in alternativa installa Pywal16 e Pillow in un virtualenv e usa il suo `wal`.

```sh
python wal_semantic.py install
wal --backend  # deve includere semantic
wal --backend semantic -i /percorso/wallpaper.png
```

desktop theme manager scopre gli algoritmi tramite `wal --backend`: con lo stesso `wal`, `semantic` compare nel selettore. L'installazione copia un solo modulo, `semantic.py`, senza sovrascrivere backend estranei. Riesegui `install` dopo un aggiornamento di Pywal16 se il backend non è più presente. Se rigeneri la stessa immagine dopo un aggiornamento di Wal Semantic, rimuovi le sue vecchie voci `semantic` dalla directory `wal/schemes`: Pywal16 non include la versione dei backend nella chiave di cache.

L'opzione `-l` di Pywal produce un fondo chiaro. Il backend produce sempre 16 colori; accetta `--cols16` per compatibilità ma non applica i suoi metodi di ombreggiatura. Le opzioni Pywal di post-processing (`--saturate`, `--contrast`, `-b`) possono cambiare i colori dopo la generazione.

## Contratto

| Base | Variante ANSI brillante |
|---|---|
| `0`: fondo (`special.background`) | `8`: neutro attenuato |
| `1`: rosso, bell Kitty e link visitati Qt | `9`: urgenza |
| `2`: accento principale base | `10`: accento principale, Pywalfox dark / GTK / Waybar / SwayNC |
| `3`: ambra base | `11`: avviso |
| `4`: blu base, selezione/link Qt | `12`: blu brillante |
| `5`: accento alternativo base | `13`: accento alternativo, Pywalfox dark |
| `6`: ciano base | `14`: ciano brillante |
| `7`: neutro chiaro | `15`: testo e cursore (`special.foreground` / `special.cursor`) |

Gli slot `2/10` e `5/13` sono adattivi, non obbligatoriamente verdi e magenta. L'estrazione pesa i pixel visibili e raggruppa i colori in OKLab; l'assegnazione e la mappatura nel gamut sRGB sono deterministiche. I colori cromatici sono verificati contro il fondo opaco generato; non è una garanzia per wallpaper visibile attraverso trasparenze, per qualsiasi coppia testo/superficie o per i colori rielaborati dal consumer. In particolare il template Qt attuale usa `color4` sia per i link sia come sfondo selezionato con `foreground` sopra: sono due requisiti distinti.

### Ruoli oltre gli slot ANSI

```sh
python wal_semantic.py generate /percorso/wallpaper.png > palette.json
```

Il comando emette i 16 slot e, in `roles`, focus, successo, avviso, urgenza, i due accenti, l'evidenziato e la rampa WHEO di cinque tappe. `highlight` è una superficie neutra scelta per massimizzare il contrasto sullo sfondo mantenendo almeno 4.5 di contrasto per il testo in primo piano sopra di essa, pensata per lo sfondo del testo selezionato. Passa `--light` per la variante chiara. La rampa è generata come sequenza e non ricavata arbitrariamente dagli slot ANSI. Pywal16 esporta i soli slot pubblici: un adattatore HT può consumare `roles`; il backend non sostituisce da solo il mapping CSS già installato.

Per integrare il backend senza una seconda estrazione, imposta `WAL_SEMANTIC_ROLES_FILE` a un percorso in una directory privata e invoca Pywal16 con una cache nuova. `get()` scrive `{"version":1,"roles":{…}}` insieme alla generazione degli slot; nelle invocazioni normali la variabile è assente e non viene scritto alcun sidecar. Un cache hit Pywal non invoca il backend.

## Verifica

`python -m unittest -v` verifica l'algoritmo e, con Pywal16 installato, installa e invoca il backend su una copia temporanea di Pywal, senza modificare la configurazione utente.
