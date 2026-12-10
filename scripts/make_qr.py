"""The Masark install QR code, as a print-ready PNG card.

The code holds a fixed link, https://masark.weghtk.dpdns.org/get, which the backend answers with the Android app
(downloads/masark.apk). Publishing a new version only replaces that file, so printed codes never change.
    python scripts/make_qr.py [domain]
Writes downloads/qr-masark.png. Needs: pip install qrcode pillow"""
import sys
from pathlib import Path

import qrcode
from PIL import Image, ImageDraw, ImageFont
from qrcode.constants import ERROR_CORRECT_Q

ROOT = Path(__file__).resolve().parent.parent
DOMAIN = sys.argv[1] if len(sys.argv) > 1 else "masark.weghtk.dpdns.org"
BG = (8, 22, 26)          # Masark dark background
TEAL = (13, 148, 136)     # brand600
LIGHT = (111, 233, 214)   # brand300


def font(size: int, bold: bool = True):
    names = ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf") if bold else ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf")
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def main() -> None:
    link = f"https://{DOMAIN}/get"
    qr = qrcode.QRCode(error_correction=ERROR_CORRECT_Q, box_size=20, border=2)
    qr.add_data(link)
    qr.make(fit=True)
    code = qr.make_image(fill_color=(8, 40, 44), back_color="white").convert("RGB")
    # the app icon in the middle (error correction Q keeps the code readable)
    side = code.width // 5
    logo = Image.open(ROOT / "mobile" / "assets" / "icon" / "app_icon.png").convert("RGB").resize((side, side), Image.LANCZOS)
    pad = Image.new("RGB", (side + 24, side + 24), "white")
    pad.paste(logo, (12, 12))
    code.paste(pad, ((code.width - pad.width) // 2, (code.height - pad.height) // 2))

    w, h = code.width + 160, code.height + 420
    out = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(out)
    d.rounded_rectangle((40, 40, w - 40, 40 + code.height + 80), radius=48, fill="white")
    out.paste(code, (80, 80))
    y = 40 + code.height + 120
    for text, f, color in (("Masark", font(64), (255, 255, 255)),
                           ("Scan to install the app (Android)", font(36, False), LIGHT),
                           (link, font(30, False), (170, 200, 198))):
        tw = d.textlength(text, font=f)
        d.text(((w - tw) / 2, y), text, font=f, fill=color)
        y += f.size + 28
    d.rectangle((0, h - 14, w, h), fill=TEAL)
    path = ROOT / "downloads" / "qr-masark.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path, optimize=True)
    print("wrote", path, out.size, link)


if __name__ == "__main__":
    main()
