# Il Rustico — Romantic Suite & Sauna
### Landing page dei servizi extra

Catalogo digitale da inviare agli ospiti nella chat Airbnb dopo la prenotazione.
La pagina **non contiene pagamenti, checkout o prenotazioni**: mostra le proposte
e invita l'ospite a tornare nella chat Airbnb per comunicare quale desidera.

---

## Come pubblicarla online (gratis)

### Indirizzo attuale — Cloudflare

Il sito e' pubblicato su Cloudflare all'indirizzo
**https://ilrusticosuite.it** (la guida privata e' in **https://ilrusticosuite.it/guida/**).
`www.ilrusticosuite.it` rimanda al dominio principale. Resta attivo anche
l'indirizzo tecnico https://ilrustico-servizi-extra.slholding00.workers.dev

Il vecchio indirizzo Netlify (`ilrustico-servizi-extra.netlify.app`) non e' piu'
attivo: e' stato sospeso per esaurimento dei crediti gratuiti.

Come funziona: un piccolo Worker (`cloudflare/worker.js`) serve i file
statici, che sono salvati in Workers KV. Per ripubblicare dopo una modifica:

```bash
CLOUDFLARE_ACCOUNT_ID=... CLOUDFLARE_API_TOKEN=... bash tools/pubblica-cloudflare.sh
```

Lo script carica in KV tutti i file pubblici (esclusi `foto-originali`,
`tools`, `cloudflare`, README e configurazioni) e poi esegue `wrangler deploy`.

### Opzione A — Netlify, un tocco solo (funziona anche da iPhone e iPad)

[![Pubblica su Netlify](https://www.netlify.com/img/deploy/button.svg)](https://app.netlify.com/start/deploy?repository=https://github.com/simodol05/Landind-page-)

Tocca il bottone qui sopra: Netlify apre la procedura con il repository gia'
selezionato. Devi solo accedere con GitHub, autorizzare l'accesso e premere
**Deploy**. Dopo circa 30 secondi ottieni un link tipo
`https://nome-a-caso.netlify.app`: quello e' il link da incollare in Airbnb.

Il link diretto, se il bottone non fosse toccabile:
`https://app.netlify.com/start/deploy?repository=https://github.com/simodol05/Landind-page-`

Per un indirizzo piu' bello: **Site configuration → Change site name**, per
esempio `il-rustico-servizi`.

Da questo momento ogni modifica al repository viene ripubblicata da sola e il
link resta lo stesso.

> Esiste anche **app.netlify.com/drop**, dove si trascina la cartella: comodo da
> computer, ma da iPad non si puo' trascinare, quindi usa il bottone qui sopra.

### Opzione B — GitHub Pages (automatica a ogni modifica)

1. Nel repository apri **Settings → Pages**.
2. Alla voce *Source* scegli **GitHub Actions**.
3. Fatto: a ogni push il sito si ripubblica da solo
   (vedi `.github/workflows/pubblica.yml`).

Il link sara' `https://<tuo-utente>.github.io/<nome-repository>/`.

> Il repository non aveva ancora nessun ramo: il ramo di lavoro
> `claude/il-rustico-landing-page-ngmudy` e' diventato il ramo predefinito.
> Se piu' avanti lo rinomini in `main`, la pubblicazione automatica continua a
> funzionare: il workflow ascolta entrambi i nomi.

### Opzione C — qualsiasi altro hosting statico

Carica il contenuto della cartella cosi' com'e'. Non serve nessun build,
nessun database, nessun server: sono solo file statici.

L'ospite apre il link **senza creare account**, da iPhone, iPad, Android o computer.

---

## Il link Airbnb (solo nella versione narrativa)

La vetrina non ha pulsanti. Se usi `versione-completa.html`, apri
`assets/js/completa.js` e modifica la prima riga utile:

```js
const AIRBNB_URL = "";
```

- **Lasciandola vuota**: il bottone finale resta una targhetta non cliccabile e
  sotto compare la spiegazione "Apri l'app o il sito Airbnb e scrivimi nella chat
  della tua prenotazione". La pagina funziona perfettamente cosi'.
- **Inserendo un link** (per esempio la conversazione Airbnb):

  ```js
  const AIRBNB_URL = "https://www.airbnb.it/messaging/thread/123456789";
  ```

  il bottone "Scrivimi su Airbnb" diventa un vero collegamento che si apre in una
  nuova scheda.

---

## Le due versioni

| File | Cos'e' |
|---|---|
| `index.html` | **La vetrina.** Una sola facciata: la camera resta ferma sullo sfondo, i petali scendono, i quattro riquadri scorrono sopra. Nessun pulsante, nessun testo di contorno. E' la pagina che viene pubblicata. |
| `versione-completa.html` | La versione narrativa precedente, con introduzione, invito finale a scrivere in chat Airbnb e piè di pagina. Conservata se dovesse servire. |

## Contenuti della vetrina

| Riquadro | Prezzo |
|---|---|
| Essenza d'Amore | **€39** |
| Momento d'Amore (in evidenza) | **€79** |
| Sogno d'Amore (l'esperienza completa) | **€109** |
| Il Dolce Risveglio | incluso nel pacchetto Sogno d'Amore €109 |
| Buongiorno dal Rustico (proposta indipendente) | **€24,90** |

## Struttura dei file

```
index.html                    la vetrina
versione-completa.html        la versione narrativa precedente
assets/css/vetrina.css        grafica della vetrina
assets/css/completa.css       grafica della versione narrativa
assets/css/fonts.css          dichiarazioni dei caratteri
assets/fonts/                 caratteri ospitati localmente
assets/js/vetrina.js          petali, parallasse, entrata in scena
assets/js/completa.js         link Airbnb della versione narrativa
assets/img/                   fotografie ottimizzate (WebP + JPEG)
foto-originali/               le fotografie originali, non toccare
tools/build-images.py         rigenera le immagini ottimizzate
```

## Come cambiare o aggiungere una fotografia

1. Metti la nuova foto in `foto-originali/`.
2. Apri `tools/build-images.py` e aggiungi una voce nel dizionario `ASSETS`
   indicando file di partenza, ritaglio e larghezze desiderate.
3. Lancia `python3 tools/build-images.py`.
4. Richiama il nuovo nome dentro la pagina.

## Note tecniche

- Nessuna dipendenza esterna: la pagina funziona anche offline una volta caricata.
- Nessun pulsante, nessun modulo, nessun collegamento in uscita nella vetrina.
- Le animazioni si fermano a scheda nascosta e rispettano l'impostazione
  di sistema "riduci le animazioni".
- Caratteri ospitati localmente: nessun dato dell'ospite viene inviato a terze parti.
- Immagini in WebP con fallback JPEG, caricamento differito, dimensioni dichiarate.
- Contrasto dei testi verificato secondo WCAG 2.1 livello AA.
- Rispetta l'impostazione di sistema "riduci le animazioni".

---

## Guida Privata (cartella `guida/`)

Guida ai dintorni da mandare agli ospiti: colazione, aperitivo, pranzo, cena e
cosa visitare, con un pulsante "Apri la mappa" per ogni posto.

- Pagina web: `guida/index.html` → online all'indirizzo del sito + `/guida/`
- PDF da mandare su WhatsApp: `guida/Il-Rustico-Guida-Privata.pdf`
