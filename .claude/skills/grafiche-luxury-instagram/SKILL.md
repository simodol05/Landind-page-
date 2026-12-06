---
name: grafiche-luxury-instagram
description: Crea grafiche luxury per Instagram (storie 9:16, post 4:5, quadrati) a partire dalle foto del B&B Il Rustico, con tipografia oro elegante, color grading caldo e alta definizione. Usala quando l'utente manda foto e chiede grafiche, storie, post o locandine per Instagram.
---

# Grafiche luxury per Instagram — Il Rustico

Riferimenti di stile approvati dall'utente: `riferimenti/` (guardali sempre prima di iniziare).

Due livelli:

1. **Tipografia sopra la foto reale** (stile `riferimenti/natale-christmas-edition-story.jpg`) — locale, gratis:
   `python3 scripts/crea_grafica.py config.json --anteprima` (esempio: `esempi/natale-story.json`).
   - Foto ritagliata sul formato con punto focale, grading (`luxury-caldo`, `natale`, `moody`, `naturale`, `chiaro`),
     upscaling AI Real-ESRGAN automatico se la foto e' piccola (`scripts/upscale_ai.py`, serve torch CPU:
     `pip install --break-system-packages torch --index-url https://download.pytorch.org/whl/cpu`).
   - Testo: `sopratitolo` (maiuscoletto spaziato), `titolo` (corsivo calligrafico), `titolo_serif`, `divisore`
     (stella/rombo/punto/linea), `sottotitolo`, `dettagli`, `cta`, `firma`, `cornice`, `palette`
     (oro/champagne/avorio/rosa-oro/bordeaux), `posizione` (alto/centro/basso).
   - Uscita 2x (es. 2160x3840) JPEG q95. Controlla sempre l'anteprima e correggi prima di consegnare.
   - Metti il testo su zone calme della foto; nelle storie evita i 250px in alto e 330px in basso.

2. **Scena ridipinta dall'AI** (stile `riferimenti/romantic-suite-poster.jpg`, `guida-privata-quadrato.jpg`:
   rose, lucine, ghirlande, icone, logo integrati) — richiede un modello di generazione immagini:
   `python3 scripts/ai_edit.py foto.jpg out.png --prompt "..." --formato story` (OpenAI GPT Image o Gemini;
   serve la chiave API salvata nell'ambiente), oppure Higgsfield (GPT Image 2.6 / Nano Banana Pro) se l'utente
   lo autorizza. Poi passa il risultato a `crea_grafica.py` con `grading: "nessuno"` per upscaling e consegna.
   Senza modello AI questo livello NON e' realizzabile: dillo all'utente invece di produrre imitazioni scadenti.

Font inclusi (licenza OFL) in `fonts/`.
