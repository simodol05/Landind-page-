#!/usr/bin/env python3
"""
Upscaling AI (Real-ESRGAN x4plus) su CPU, senza dipendenze oltre a torch e Pillow.

  python3 upscale_ai.py input.jpg output.png [--scala 2|3|4]

Il modello (67 MB) viene scaricato la prima volta in ~/.cache/grafiche-luxury/.
torch CPU si installa con:
  pip install --break-system-packages torch --index-url https://download.pytorch.org/whl/cpu
L'immagine viene elaborata a tasselli con sovrapposizione, quindi la memoria
resta bassa anche con foto grandi. Uscita: x4 nativo, poi ridotto con LANCZOS
alla scala richiesta (default 2), che e' piu' naturale di un x4 pieno.
"""
import sys, urllib.request
from pathlib import Path
import numpy as np
from PIL import Image

URL = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth"
CACHE = Path.home() / ".cache" / "grafiche-luxury" / "RealESRGAN_x4plus.pth"


def _rete():
    import torch
    from torch import nn
    import torch.nn.functional as F

    class RDB(nn.Module):
        def __init__(s, nf=64, gc=32):
            super().__init__()
            s.conv1 = nn.Conv2d(nf, gc, 3, 1, 1); s.conv2 = nn.Conv2d(nf + gc, gc, 3, 1, 1)
            s.conv3 = nn.Conv2d(nf + 2 * gc, gc, 3, 1, 1); s.conv4 = nn.Conv2d(nf + 3 * gc, gc, 3, 1, 1)
            s.conv5 = nn.Conv2d(nf + 4 * gc, nf, 3, 1, 1); s.lrelu = nn.LeakyReLU(0.2, True)

        def forward(s, x):
            x1 = s.lrelu(s.conv1(x)); x2 = s.lrelu(s.conv2(torch.cat((x, x1), 1)))
            x3 = s.lrelu(s.conv3(torch.cat((x, x1, x2), 1))); x4 = s.lrelu(s.conv4(torch.cat((x, x1, x2, x3), 1)))
            return s.conv5(torch.cat((x, x1, x2, x3, x4), 1)) * 0.2 + x

    class RRDB(nn.Module):
        def __init__(s, nf=64):
            super().__init__(); s.rdb1, s.rdb2, s.rdb3 = RDB(nf), RDB(nf), RDB(nf)

        def forward(s, x):
            return s.rdb3(s.rdb2(s.rdb1(x))) * 0.2 + x

    class RRDBNet(nn.Module):
        def __init__(s, nf=64, nb=23):
            super().__init__()
            s.conv_first = nn.Conv2d(3, nf, 3, 1, 1)
            s.body = nn.Sequential(*[RRDB(nf) for _ in range(nb)])
            s.conv_body = nn.Conv2d(nf, nf, 3, 1, 1)
            s.conv_up1 = nn.Conv2d(nf, nf, 3, 1, 1); s.conv_up2 = nn.Conv2d(nf, nf, 3, 1, 1)
            s.conv_hr = nn.Conv2d(nf, nf, 3, 1, 1); s.conv_last = nn.Conv2d(nf, 3, 3, 1, 1)
            s.lrelu = nn.LeakyReLU(0.2, True)

        def forward(s, x):
            f = s.conv_first(x); f = f + s.conv_body(s.body(f))
            f = s.lrelu(s.conv_up1(F.interpolate(f, scale_factor=2, mode="nearest")))
            f = s.lrelu(s.conv_up2(F.interpolate(f, scale_factor=2, mode="nearest")))
            return s.conv_last(s.lrelu(s.conv_hr(f)))

    if not CACHE.exists():
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        print("Scarico il modello Real-ESRGAN (67 MB)...", file=sys.stderr)
        urllib.request.urlretrieve(URL, CACHE)
    net = RRDBNet()
    sd = torch.load(CACHE, map_location="cpu", weights_only=True)
    net.load_state_dict(sd.get("params_ema", sd.get("params", sd)), strict=True)
    return net.eval(), torch


def upscale(img: Image.Image, scala: float = 2, tile: int = 256, pad: int = 12) -> Image.Image:
    net, torch = _rete()
    torch.set_num_threads(max(1, torch.get_num_threads()))
    arr = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    h, w, _ = arr.shape
    out = np.zeros((h * 4, w * 4, 3), dtype=np.float32)
    x_in = torch.from_numpy(arr).permute(2, 0, 1).unsqueeze(0)
    with torch.inference_mode():
        for y0 in range(0, h, tile):
            for x0 in range(0, w, tile):
                y1, x1 = min(y0 + tile, h), min(x0 + tile, w)
                ya, xa = max(y0 - pad, 0), max(x0 - pad, 0)
                yb, xb = min(y1 + pad, h), min(x1 + pad, w)
                r = net(x_in[:, :, ya:yb, xa:xb]).clamp_(0, 1)[0].permute(1, 2, 0).numpy()
                out[y0 * 4:y1 * 4, x0 * 4:x1 * 4] = r[(y0 - ya) * 4:(y0 - ya) * 4 + (y1 - y0) * 4,
                                                      (x0 - xa) * 4:(x0 - xa) * 4 + (x1 - x0) * 4]
    big = Image.fromarray((out * 255 + 0.5).astype(np.uint8))
    if scala != 4:
        big = big.resize((round(w * scala), round(h * scala)), Image.LANCZOS)
    return big


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    s = float(sys.argv[sys.argv.index("--scala") + 1]) if "--scala" in sys.argv else 2
    upscale(Image.open(sys.argv[1]), s).save(sys.argv[2])
    print("OK", sys.argv[2])
