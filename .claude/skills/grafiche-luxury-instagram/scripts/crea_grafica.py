#!/usr/bin/env python3
"""
Grafiche luxury per Instagram — motore di composizione.

  python3 crea_grafica.py config.json            # una o piu' grafiche
  python3 crea_grafica.py config.json --anteprima  # aggiunge un'anteprima piccola da controllare

Il file di configurazione e' un oggetto JSON o una lista di oggetti (vedi
../esempi/). Per ogni grafica:
  1. prepara la foto (ritaglio sul formato, punto focale, color grading,
     nitidezza, upscaling LANCZOS fino alla risoluzione finale);
  2. compone la tipografia in HTML/CSS con i font inclusi nella skill;
  3. la fotografa con Chromium (Playwright) a densita' 2x;
  4. salva JPEG qualita' 95 (+ PNG se richiesto).
"""
import hashlib, json, math, subprocess, sys, tempfile, html as htmlmod
from pathlib import Path
from PIL import Image, ImageEnhance, ImageFilter, ImageOps, ImageChops

SKILL = Path(__file__).resolve().parent.parent
FONTS = SKILL / "fonts"
RENDER_JS = Path(__file__).resolve().parent / "render.mjs"

FORMATI = {                       # larghezza x altezza in pixel CSS (Instagram)
    "story":   (1080, 1920),      # 9:16 storie e reel
    "post":    (1080, 1350),      # 4:5  feed verticale (il piu' efficace)
    "square":  (1080, 1080),      # 1:1
    "grid":    (1080, 1440),      # 3:4  come appare nella griglia del profilo
    "landscape": (1080, 566),     # 1.91:1
}

PALETTE = {   # colore principale, gradiente oro, ombra
    "oro":       ("#e2c48a", ["#f6e7c1", "#d9b77a", "#b8904f", "#ecd59f"]),
    "champagne": ("#efdcb8", ["#fbf1dc", "#ead3a8", "#cfb07a", "#f4e3c0"]),
    "avorio":    ("#f5efe4", ["#ffffff", "#f5efe4", "#e6dccb", "#fbf7f0"]),
    "rosa-oro":  ("#e8b9a0", ["#f7dccd", "#e4ae93", "#c4876b", "#f0c9b4"]),
    "bordeaux":  ("#7a1f2b", ["#9b2c3a", "#7a1f2b", "#5c1520", "#8e2634"]),
}

SCRIPT_FONTS = {"pinyon": "Pinyon Script", "greatvibes": "Great Vibes", "allura": "Allura",
                "italianno": "Italianno", "doulaise": "Monsieur La Doulaise", "parisienne": "Parisienne"}
CAPS_FONTS = {"cinzel": "Cinzel", "cormorant": "Cormorant Garamond", "playfair": "Playfair Display",
              "cinzel-decorative": "Cinzel Decorative", "montserrat": "Montserrat"}

# Zone coperte dall'interfaccia di Instagram nelle storie (px su 1920)
STORY_SAFE_TOP, STORY_SAFE_BOTTOM = 250, 330


# ----------------------------------------------------------------- foto
def ritaglia(img, W, H, focus=(0.5, 0.5), zoom=1.0):
    """Ritaglio cover sul rapporto W:H centrato sul punto focale (0-1)."""
    iw, ih = img.size
    target = W / H
    if iw / ih > target:
        ch, cw = ih, ih * target
    else:
        cw, ch = iw, iw / target
    cw, ch = cw / zoom, ch / zoom
    fx, fy = focus
    x = min(max(fx * iw - cw / 2, 0), iw - cw)
    y = min(max(fy * ih - ch / 2, 0), ih - ch)
    return img.crop((round(x), round(y), round(x + cw), round(y + ch)))


def curva_s(img, forza):
    """Contrasto morbido a S (ombre profonde, alte luci setose)."""
    lut = []
    for i in range(256):
        x = i / 255
        s = x - forza * math.sin(2 * math.pi * x) / (2 * math.pi)
        lut.append(max(0, min(255, round(s * 255))))
    return img.point(lut * 3)


def tonalita(img, r=1.0, g=1.0, b=1.0):
    R, G, B = img.split()
    R = R.point(lambda v: min(255, v * r)); G = G.point(lambda v: min(255, v * g)); B = B.point(lambda v: min(255, v * b))
    return Image.merge("RGB", (R, G, B))


def vignetta(img, forza=0.35):
    w, h = img.size
    m = Image.radial_gradient("L").resize((w, h), Image.LANCZOS)   # 0 centro -> 255 bordi
    m = m.point(lambda v: int(255 - forza * 255 * (v / 255) ** 1.8))
    nero = Image.new("RGB", (w, h), (0, 0, 0))
    return Image.composite(img, nero, m)


GRADING = {
    # nome: (luminosita', contrasto S, saturazione, (r,g,b), vignetta, nitidezza)
    "luxury-caldo": (1.00, 0.22, 1.06, (1.04, 1.00, 0.92), 0.38, 1.0),
    "naturale":     (1.02, 0.12, 1.03, (1.00, 1.00, 1.00), 0.18, 0.8),
    "moody":        (0.92, 0.30, 0.95, (1.03, 0.99, 0.93), 0.50, 1.0),
    "natale":       (0.98, 0.25, 1.10, (1.05, 0.99, 0.90), 0.45, 1.0),
    "chiaro":       (1.08, 0.08, 1.00, (1.02, 1.00, 0.97), 0.10, 0.8),
    "nessuno":      None,
}


CACHE_AI = Path.home() / ".cache" / "grafiche-luxury" / "upscale"


def migliora_risoluzione(img, fattore, cfg):
    """Upscaling AI (Real-ESRGAN) quando la foto va ingrandita parecchio.
    upscale_ai: "auto" (default, se ingrandimento > 1.4x) | true | false"""
    modo = cfg.get("upscale_ai", "auto")
    if modo is False or (modo == "auto" and fattore <= 1.4):
        return img
    try:
        import torch  # noqa: F401
    except ImportError:
        print("  (upscale AI saltato: installa torch CPU, vedi SKILL.md)", file=sys.stderr)
        return img
    chiave = hashlib.sha1(img.tobytes()).hexdigest()[:16]
    f = min(4, max(2, math.ceil(fattore)))
    cache = CACHE_AI / f"{chiave}-x{f}.png"
    if cache.exists():
        return Image.open(cache).convert("RGB")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from upscale_ai import upscale
    print(f"  upscaling AI x{f} di {img.size[0]}x{img.size[1]} (qualche minuto su CPU)...", file=sys.stderr)
    big = upscale(img, f)
    CACHE_AI.mkdir(parents=True, exist_ok=True)
    big.save(cache)
    return big


def prepara_foto(cfg, W, H, scala, out):
    img = ImageOps.exif_transpose(Image.open(cfg["foto"])).convert("RGB")
    img = ritaglia(img, W, H, tuple(cfg.get("focus", (0.5, 0.5))), cfg.get("zoom", 1.0))
    sorgente = img.size
    finale = (W * scala, H * scala)
    img = migliora_risoluzione(img, finale[0] / sorgente[0], cfg)
    img = img.resize(finale, Image.LANCZOS)
    g = GRADING[cfg.get("grading", "luxury-caldo")]
    if g:
        lum, s, sat, rgb, vig, sharp = g
        img = ImageEnhance.Brightness(img).enhance(lum * cfg.get("luminosita", 1.0))
        img = curva_s(img, s)
        img = ImageEnhance.Color(img).enhance(sat)
        img = tonalita(img, *rgb)
        if vig:
            img = vignetta(img, vig * cfg.get("vignetta", 1.0))
        # nitidezza proporzionata all'ingrandimento, per un look "HD" senza aloni
        up = finale[0] / sorgente[0]
        raggio = 1.2 if up < 1.5 else 1.8 if up < 2.5 else 2.4
        img = img.filter(ImageFilter.UnsharpMask(radius=raggio, percent=int(70 * sharp), threshold=2))
    img.save(out, quality=97, subsampling=0)
    return sorgente, finale


# ----------------------------------------------------------------- HTML
STELLA = ('<svg viewBox="0 0 40 40" class="stella"><path d="M20 0 C21.2 13 27 18.8 40 20 '
          'C27 21.2 21.2 27 20 40 C18.8 27 13 21.2 0 20 C13 18.8 18.8 13 20 0Z" fill="url(#oro)"/></svg>')
ROMBO = '<svg viewBox="0 0 40 40" class="stella"><path d="M20 4 L32 20 L20 36 L8 20Z" fill="none" stroke="url(#oro)" stroke-width="2.5"/><path d="M20 13 L25 20 L20 27 L15 20Z" fill="url(#oro)"/></svg>'
PUNTO = '<svg viewBox="0 0 40 40" class="stella"><circle cx="20" cy="20" r="5" fill="url(#oro)"/></svg>'


def blocco_testo(cfg):
    t = []
    e = lambda k: htmlmod.escape(cfg[k]).replace("\\n", "<br>").replace("\n", "<br>")
    if cfg.get("sopratitolo"):  t.append(f'<div class="caps fit">{e("sopratitolo")}</div>')
    if cfg.get("titolo"):       t.append(f'<div class="script fit">{e("titolo")}</div>')
    if cfg.get("titolo_serif"): t.append(f'<div class="serif fit">{e("titolo_serif")}</div>')
    div = cfg.get("divisore", "stella")
    if div != "nessuno":
        icona = {"stella": STELLA, "rombo": ROMBO, "punto": PUNTO, "linea": ""}[div]
        t.append(f'<div class="divisore"><span class="l sx"></span>{icona}<span class="l dx"></span></div>')
    if cfg.get("sottotitolo"):  t.append(f'<div class="sotto">{e("sottotitolo")}</div>')
    if cfg.get("dettagli"):     t.append(f'<div class="dettagli">{e("dettagli")}</div>')
    if cfg.get("cta"):          t.append(f'<div class="cta"><span>{e("cta")}</span></div>')
    return "\n".join(t)


def costruisci_html(cfg, W, H, foto_uri):
    pal_nome = cfg.get("palette", "oro")
    base, grad = PALETTE[pal_nome]
    scuro = pal_nome == "bordeaux"
    script = SCRIPT_FONTS[cfg.get("font_script", "pinyon")]
    caps = CAPS_FONTS[cfg.get("font_caps", "cinzel")]
    pos = cfg.get("posizione", "alto")
    story = cfg.get("formato", "story") == "story"
    pad_top = STORY_SAFE_TOP if story else round(H * 0.075)
    pad_bot = STORY_SAFE_BOTTOM if story else round(H * 0.075)
    if "margine_alto" in cfg: pad_top = cfg["margine_alto"]
    if "margine_basso" in cfg: pad_bot = cfg["margine_basso"]
    justify = {"alto": "flex-start", "centro": "center", "basso": "flex-end"}[pos]
    s = cfg.get("dimensione", 1.0)            # moltiplicatore globale del testo
    sc = W / 1080
    velo = cfg.get("velo", 0.55)              # intensita' dell'ombreggiatura dietro il testo
    if pos == "alto":
        scrim = f"linear-gradient(180deg, rgba(10,6,3,{velo}) 0%, rgba(10,6,3,{velo*0.55}) 22%, rgba(10,6,3,0) 45%)"
    elif pos == "basso":
        scrim = f"linear-gradient(0deg, rgba(10,6,3,{velo*1.1}) 0%, rgba(10,6,3,{velo*0.6}) 25%, rgba(10,6,3,0) 52%)"
    else:
        scrim = f"radial-gradient(ellipse 75% 38% at 50% 50%, rgba(10,6,3,{velo}) 0%, rgba(10,6,3,0) 100%)"
    if scuro: scrim = "none"
    cornice = ""
    if cfg.get("cornice"):
        m = round(34 * sc)
        cornice = f'<div class="cornice" style="inset:{m}px"></div><div class="cornice" style="inset:{m+9}px;opacity:.45"></div>'
    logo = ""
    if cfg.get("logo"):
        logo = f'<img class="logo" src="{Path(cfg["logo"]).resolve().as_uri()}">'
    firma = f'<div class="firma">{htmlmod.escape(cfg["firma"])}</div>' if cfg.get("firma") else ""
    ombra = "none" if scuro else "drop-shadow(0 2px 6px rgba(0,0,0,.55)) drop-shadow(0 0 22px rgba(0,0,0,.35))"
    glow = "" if scuro else f"drop-shadow(0 0 {round(18*sc)}px rgba(255,214,150,{cfg.get('bagliore', 0.22)}))"
    f = lambda n: (FONTS / n).as_uri()
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:"Cinzel";src:url({f("Cinzel-VF.ttf")});font-weight:400 900}}
@font-face{{font-family:"Cinzel Decorative";src:url({f("CinzelDecorative-Regular.ttf")})}}
@font-face{{font-family:"Cormorant Garamond";src:url({f("CormorantGaramond-VF.ttf")});font-weight:300 700}}
@font-face{{font-family:"Cormorant Garamond";src:url({f("CormorantGaramond-Italic-VF.ttf")});font-style:italic;font-weight:300 700}}
@font-face{{font-family:"Playfair Display";src:url({f("PlayfairDisplay-VF.ttf")});font-weight:400 900}}
@font-face{{font-family:"Montserrat";src:url({f("Montserrat-VF.ttf")});font-weight:100 900}}
@font-face{{font-family:"Pinyon Script";src:url({f("PinyonScript-Regular.ttf")})}}
@font-face{{font-family:"Great Vibes";src:url({f("GreatVibes-Regular.ttf")})}}
@font-face{{font-family:"Allura";src:url({f("Allura-Regular.ttf")})}}
@font-face{{font-family:"Italianno";src:url({f("Italianno-Regular.ttf")})}}
@font-face{{font-family:"Monsieur La Doulaise";src:url({f("MonsieurLaDoulaise-Regular.ttf")})}}
@font-face{{font-family:"Parisienne";src:url({f("Parisienne-Regular.ttf")})}}
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:{W}px;height:{H}px;overflow:hidden;background:#000}}
.tela{{position:relative;width:{W}px;height:{H}px;background:url({foto_uri}) center/cover no-repeat}}
.velo{{position:absolute;inset:0}}
.cornice{{position:absolute;border:{max(1,round(1.4*sc))}px solid {base};opacity:.8;pointer-events:none}}
.testo{{position:absolute;left:0;right:0;top:{pad_top}px;bottom:{pad_bot}px;display:flex;flex-direction:column;
  align-items:center;justify-content:{justify};text-align:center;padding:0 {round(70*sc)}px;
  filter:{ombra} {glow}}}
.oro{{background:linear-gradient(170deg,{grad[0]} 0%,{grad[1]} 38%,{grad[2]} 62%,{grad[3]} 100%);
  -webkit-background-clip:text;background-clip:text;color:transparent}}
.caps{{font-family:"{caps}";font-weight:{cfg.get("peso_caps", 400)};font-size:{round(64*s*sc)}px;letter-spacing:.16em;
  text-transform:uppercase;line-height:1.1;margin-right:-.16em}}
.script{{font-family:"{script}";font-size:{round(165*s*sc*cfg.get("dimensione_titolo",1))}px;line-height:1.12;
  margin-top:{round(14*sc)}px;padding:0 .12em .08em;white-space:nowrap}}
.serif{{font-family:"Cormorant Garamond";font-style:italic;font-weight:500;font-size:{round(96*s*sc)}px;line-height:1.05}}
.divisore{{display:flex;align-items:center;gap:{round(14*sc)}px;margin:{round(20*sc)}px 0 {round(18*sc)}px;width:{round(500*sc*s)}px}}
.divisore .l{{flex:1;height:{max(1,round(1.6*sc))}px}}
.divisore .sx{{background:linear-gradient(90deg,transparent,{base})}}
.divisore .dx{{background:linear-gradient(270deg,transparent,{base})}}
.stella{{width:{round(30*sc*s)}px;height:{round(30*sc*s)}px;flex:none}}
.sotto{{font-family:"Cormorant Garamond";font-style:italic;font-weight:400;font-size:{round(44*s*sc)}px;line-height:1.3;
  color:{"#f5ecdc" if not scuro else base};max-width:{round(860*sc)}px}}
.dettagli{{font-family:"{caps}";font-size:{round(26*s*sc)}px;letter-spacing:.32em;text-transform:uppercase;margin-top:{round(18*sc)}px;
  color:{base};margin-right:-.32em;line-height:1.7}}
.cta{{margin-top:{round(34*sc)}px}}
.cta span{{display:inline-block;font-family:"{caps}";font-size:{round(24*s*sc)}px;letter-spacing:.3em;text-transform:uppercase;
  color:{base};border:{max(1,round(1.4*sc))}px solid {base};padding:{round(16*sc)}px {round(34*sc)}px {round(15*sc)}px {round(40*sc)}px}}
.firma{{position:absolute;left:0;right:0;bottom:{round(pad_bot*0.45 if story else (64*sc if cfg.get("cornice") else 40*sc))}px;text-align:center;
  font-family:"{caps}";font-size:{round(22*sc)}px;letter-spacing:.35em;color:{base};opacity:.9;margin-right:-.35em;
  filter:drop-shadow(0 1px 4px rgba(0,0,0,.6))}}
.logo{{position:absolute;left:50%;transform:translateX(-50%);top:{round(pad_top*0.35)}px;height:{round(90*sc)}px}}
</style></head><body><div class="tela">
<svg width="0" height="0" style="position:absolute"><defs><linearGradient id="oro" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="{grad[0]}"/><stop offset=".45" stop-color="{grad[1]}"/><stop offset=".75" stop-color="{grad[2]}"/>
<stop offset="1" stop-color="{grad[3]}"/></linearGradient></defs></svg>
<div class="velo"></div>{cornice}{logo}
<div class="testo">{blocco_testo(cfg)}</div>{firma}
</div><script>
document.querySelectorAll('.caps,.script,.serif').forEach(el=>el.classList.add('oro'));
// velo adattivo: ombreggia esattamente la zona occupata dal testo
function velo(){{
  if({'true' if scrim == 'none' else 'false'})return;
  const kids=[...document.querySelectorAll('.testo > *')];if(!kids.length)return;
  const t=Math.min(...kids.map(k=>k.getBoundingClientRect().top)),b=Math.max(...kids.map(k=>k.getBoundingClientRect().bottom));
  const v={velo},Hh={H},m=Hh*0.12,pos='{pos}';
  const pc=x=>(Math.max(0,Math.min(Hh,x))/Hh*100).toFixed(1)+'%';
  const c=a=>`rgba(10,6,3,${{(v*a).toFixed(3)}})`;
  let bg;
  if(pos==='alto') bg=`linear-gradient(180deg,${{c(1)}} 0%,${{c(.85)}} ${{pc(b)}},${{c(0)}} ${{pc(b+m*1.6)}})`;
  else if(pos==='basso') bg=`linear-gradient(0deg,${{c(1.1)}} 0%,${{c(.9)}} ${{pc(Hh-t)}},${{c(0)}} ${{pc(Hh-t+m*1.6)}})`;
  else bg=`linear-gradient(180deg,${{c(0)}} ${{pc(t-m*1.4)}},${{c(.9)}} ${{pc(t)}},${{c(.9)}} ${{pc(b)}},${{c(0)}} ${{pc(b+m*1.4)}})`;
  document.querySelector('.velo').style.background=bg;
}}
// adatta i titoli alla larghezza disponibile
const max={W - round(140*sc)};
function fit(){{document.querySelectorAll('.fit').forEach(el=>{{
  el.style.display='inline-block';let fs=parseFloat(getComputedStyle(el).fontSize);
  while(el.getBoundingClientRect().width>max&&fs>10){{fs-=2;el.style.fontSize=fs+'px';}}
  el.style.display='block';
}});}}
document.fonts.ready.then(()=>{{fit();velo();window.__pronto=true;}});
</script></body></html>"""


# ----------------------------------------------------------------- main
def crea(cfg, base_dir, anteprima):
    for k in ("foto", "logo"):
        if cfg.get(k) and not Path(cfg[k]).is_absolute():
            cfg[k] = str((base_dir / cfg[k]).resolve())
    formato = cfg.get("formato", "story")
    W, H = FORMATI[formato]
    scala = cfg.get("scala", 2)
    out = Path(cfg.get("output", f"{Path(cfg['foto']).stem}-{formato}.jpg"))
    if not out.is_absolute():
        out = (base_dir / out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        foto = Path(tmp) / "foto.jpg"
        sorg, fin = prepara_foto(cfg, W, H, scala, foto)
        page = Path(tmp) / "grafica.html"
        page.write_text(costruisci_html(cfg, W, H, foto.as_uri()), encoding="utf-8")
        png = Path(tmp) / "out.png"
        subprocess.run(["node", str(RENDER_JS), str(page), str(png), str(W), str(H), str(scala)], check=True)
        img = Image.open(png).convert("RGB")
        img.save(out, quality=95, subsampling=0, optimize=True, dpi=(300, 300))
        if cfg.get("png"):
            img.save(out.with_suffix(".png"))
        if anteprima:
            p = img.copy(); p.thumbnail((540, 960), Image.LANCZOS)
            p.save(out.with_name(out.stem + "-anteprima.jpg"), quality=88)
    avviso = ""
    if sorg[0] < W * scala / 2.2 and cfg.get("upscale_ai", "auto") is False:
        avviso = f"  ATTENZIONE: la foto ritagliata e' solo {sorg[0]}px di larghezza, ingrandita {fin[0]/sorg[0]:.1f}x: chiedi l'originale a piena risoluzione."
    print(f"OK {out}  ({fin[0]}x{fin[1]}, ritaglio sorgente {sorg[0]}x{sorg[1]}){avviso}")
    return out


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    path = Path(sys.argv[1]).resolve()
    dati = json.loads(path.read_text(encoding="utf-8"))
    comuni = {}
    if isinstance(dati, dict) and "grafiche" in dati:
        comuni, dati = dati.get("comune", {}), dati["grafiche"]
    for cfg in (dati if isinstance(dati, list) else [dati]):
        crea({**comuni, **cfg}, path.parent, "--anteprima" in sys.argv)


if __name__ == "__main__":
    main()
