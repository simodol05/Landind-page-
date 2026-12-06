#!/usr/bin/env python3
"""
Ritocco AI della foto, come fa ChatGPT: il modello ridipinge l'immagine
(luci, decorazioni, atmosfera, eventuale testo) partendo dalla foto reale.

  python3 ai_edit.py foto.jpg uscita.png --prompt "..." [--formato story|post|square]
                     [--provider openai|gemini] [--modello NOME] [--riferimento altra.jpg]

Provider:
  openai  -> POST https://api.openai.com/v1/images/edits  (GPT Image, il motore di ChatGPT)
  gemini  -> Gemini image (Nano Banana) su generativelanguage.googleapis.com
La chiave API NON va mai scritta qui: in questo ambiente il proxy la inserisce
da solo (chiave salvata nelle impostazioni dell'ambiente). Fuori da qui usa le
variabili OPENAI_API_KEY / GEMINI_API_KEY.

L'uscita del modello e' ~1024x1536: crea_grafica.py la porta poi a 2160x3840
con l'upscaler Real-ESRGAN, quindi il risultato finale e' piu' definito di ChatGPT.
"""
import argparse, base64, json, os, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image, ImageOps

DIM_OPENAI = {"story": "1024x1536", "post": "1024x1536", "grid": "1024x1536", "square": "1024x1024", "landscape": "1536x1024"}
ASPECT = {"story": "9:16", "post": "4:5", "grid": "3:4", "square": "1:1", "landscape": "16:9"}
MODELLI_OPENAI = ["gpt-image-2", "gpt-image-1.5", "gpt-image-1"]

STILE_BASE = (
    "Keep the real room exactly as it is: same architecture, furniture, layout, materials, colors and camera angle; "
    "do not invent or remove furniture. Professional luxury hospitality photography, high-end interior magazine look, "
    "warm cinematic lighting, rich deep shadows, soft glow, crisp details, natural textures, photorealistic, "
    "no people, no watermark, no logos."
)


def _curl(args):
    r = subprocess.run(["curl", "-sS", "--max-time", "300"] + args, capture_output=True, text=True)
    if r.returncode:
        sys.exit("Errore di rete: " + r.stderr)
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        sys.exit("Risposta non valida: " + r.stdout[:500])


def _prepara(src, tmp, lato=1536):
    im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    im.thumbnail((lato, lato), Image.LANCZOS)
    p = Path(tmp) / (Path(src).stem + ".png")
    im.save(p)
    return p


def openai_edit(fotos, prompt, formato, modello, qualita="high"):
    chiave = os.environ.get("OPENAI_API_KEY", "sk-proxy-inserisce-la-chiave")
    with tempfile.TemporaryDirectory() as tmp:
        files = [_prepara(f, tmp) for f in fotos]
        for m in ([modello] if modello else MODELLI_OPENAI):
            args = ["https://api.openai.com/v1/images/edits", "-H", f"Authorization: Bearer {chiave}",
                    "--form-string", f"model={m}", "--form-string", f"prompt={prompt}",
                    "--form-string", f"size={DIM_OPENAI[formato]}", "--form-string", f"quality={qualita}",
                    "--form-string", "n=1"]
            if m == "gpt-image-1":
                args += ["--form-string", "input_fidelity=high"]
            for f in files:
                args += ["-F", f"image[]=@{f};type=image/png"]
            r = _curl(args)
            if "data" in r:
                print(f"  modello: {m}", file=sys.stderr)
                return base64.b64decode(r["data"][0]["b64_json"])
            err = r.get("error", {})
            print(f"  {m}: {err.get('message', r)}", file=sys.stderr)
            if err.get("code") not in ("model_not_found", "invalid_model") and "model" not in str(err.get("param", "")) \
                    and "does not exist" not in str(err.get("message", "")):
                break
    sys.exit("OpenAI non ha restituito immagini.")


def gemini_edit(fotos, prompt, formato, modello):
    chiave = os.environ.get("GEMINI_API_KEY", "proxy")
    modello = modello or "gemini-3-pro-image-preview"
    with tempfile.TemporaryDirectory() as tmp:
        parts = [{"text": prompt}]
        for f in fotos:
            p = _prepara(f, tmp, 2048)
            parts.append({"inline_data": {"mime_type": "image/png", "data": base64.b64encode(p.read_bytes()).decode()}})
        body = Path(tmp) / "body.json"
        body.write_text(json.dumps({"contents": [{"parts": parts}],
                                    "generationConfig": {"responseModalities": ["IMAGE"],
                                                         "imageConfig": {"aspectRatio": ASPECT[formato], "imageSize": "2K"}}}))
        r = _curl([f"https://generativelanguage.googleapis.com/v1beta/models/{modello}:generateContent",
                   "-H", f"x-goog-api-key: {chiave}", "-H", "Content-Type: application/json", "--data-binary", f"@{body}"])
    for c in r.get("candidates", []):
        for p in c.get("content", {}).get("parts", []):
            d = p.get("inline_data") or p.get("inlineData")
            if d:
                return base64.b64decode(d["data"])
    sys.exit("Gemini non ha restituito immagini: " + json.dumps(r)[:600])


def main():
    a = argparse.ArgumentParser()
    a.add_argument("foto"); a.add_argument("uscita")
    a.add_argument("--prompt", required=True)
    a.add_argument("--formato", default="story", choices=list(DIM_OPENAI))
    a.add_argument("--provider", default="openai", choices=["openai", "gemini"])
    a.add_argument("--modello"); a.add_argument("--qualita", default="high")
    a.add_argument("--riferimento", action="append", default=[], help="altre immagini (es. stile da imitare)")
    a.add_argument("--senza-stile-base", action="store_true")
    o = a.parse_args()
    prompt = o.prompt if o.senza_stile_base else f"{o.prompt}\n\n{STILE_BASE}"
    fotos = [o.foto] + o.riferimento
    dati = (openai_edit(fotos, prompt, o.formato, o.modello, o.qualita) if o.provider == "openai"
            else gemini_edit(fotos, prompt, o.formato, o.modello))
    Path(o.uscita).parent.mkdir(parents=True, exist_ok=True)
    Path(o.uscita).write_bytes(dati)
    print("OK", o.uscita, Image.open(o.uscita).size)


if __name__ == "__main__":
    main()
