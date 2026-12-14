"""Media tools for the marketing agents (MARKETING-BUILD-PLAN.md "Creative standard"). Free and local only.

- logo_colors: brand colours picked from the logo (owner can edit them).
- branded(): a clean branded template image per company: the company's colours, its logo with safe margins, the headline in
  the company font if one was uploaded. Sizes: feed 1080x1350, Shorts/Reels/Stories 1080x1920, YouTube 1920x1080, square 1080x1080.
  No logo on Reddit (it looks spammy there).
- assemble(): a simple video from still images with captions, intro and outro, through the ffmpeg bundled by imageio-ffmpeg.
- Asset priority (enforced by the agents in steps 3-4): owner photos/videos -> licensed free stock (license recorded) -> branded
  templates -> local AI generation (only after the owner approves a model download).
Not included until the owner says yes: stock-photo search (Pexels/Unsplash/Pixabay need free accounts and API keys), Piper voices
and local image models (model downloads)."""
import io, json, shutil, subprocess, tempfile
from pathlib import Path

SIZES = {'feed': (1080, 1350), 'vertical': (1080, 1920), 'youtube': (1920, 1080), 'square': (1080, 1080)}
FORMAT_OF = {'instagram': 'feed', 'facebook': 'feed', 'linkedin': 'square', 'x': 'youtube', 'reddit': 'youtube', 'youtube': 'youtube'}
NO_LOGO = {'reddit'}

def _pil():
    from PIL import Image, ImageDraw, ImageFont
    return Image, ImageDraw, ImageFont

def logo_colors(data, n=4):
    """Main colours of the logo, ignoring transparent, near-white and near-black pixels. Returns ['#rrggbb', ...]."""
    Image, _, _ = _pil()
    im = Image.open(io.BytesIO(data)).convert('RGBA'); im.thumbnail((200, 200))
    px = [p[:3] for p in im.getdata() if p[3] > 200 and not (min(p[:3]) > 200 and max(p[:3]) - min(p[:3]) < 40) and not (max(p[:3]) < 25)]   # skip pale backgrounds and black
    if not px: return []
    q = Image.new('RGB', (len(px), 1)); q.putdata(px)
    pal = q.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
    counts = sorted(pal.getcolors(), reverse=True); flat = pal.getpalette()
    out = []
    for cnt, idx in counts:
        r, g, b = flat[idx * 3: idx * 3 + 3]
        if all(abs(r - int(h[1:3], 16)) + abs(g - int(h[3:5], 16)) + abs(b - int(h[5:7], 16)) > 60 for h in out): out.append('#%02x%02x%02x' % (r, g, b))
        if len(out) >= n: break
    return out

def _font(path, size):
    _, _, ImageFont = _pil()
    for p in ([path] if path else []) + ['C:/Windows/Fonts/segoeui.ttf', 'C:/Windows/Fonts/arial.ttf']:
        try: return ImageFont.truetype(str(p), size)
        except Exception: continue
    return ImageFont.load_default()

def _wrap(draw, text, font, width):
    words, lines, cur = text.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if draw.textlength(t, font=font) <= width: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines

def branded(company, headline, platform='instagram', fmt='', logo_path='', photo_path='', font_path='', sub=''):
    """PNG bytes of a branded template. company: dict with name and colors."""
    Image, ImageDraw, _ = _pil()
    W, H = SIZES[fmt or FORMAT_OF.get(platform, 'feed')]
    cols = [x for x in (company.get('colors') or []) if isinstance(x, str) and len(x) == 7] or ['#1f2a44', '#f2a65a']
    dark = [x for x in cols if _dark(x)]
    bg = max(dark, key=_sat) if dark else '#1f2a44'                 # text sits on the strongest dark brand colour
    accent = next((x for x in sorted(cols, key=_sat, reverse=True) if x != bg), '#ffffff')
    im = Image.new('RGB', (W, H), bg); d = ImageDraw.Draw(im)
    m = int(min(W, H) * 0.07)                                     # safe margin
    if photo_path:
        ph = Image.open(photo_path).convert('RGB'); ph = ph.resize((W, int(ph.height * W / ph.width))) if ph.width else ph
        top = ph.crop((0, max(0, (ph.height - int(H * .55)) // 2), W, max(0, (ph.height - int(H * .55)) // 2) + int(H * .55)))
        im.paste(top, (0, 0))
    y0 = int(H * .58) if photo_path else int(H * .30)
    d.rectangle([m, y0 - int(m * .5), m + int(W * .12), y0 - int(m * .5) + 10], fill=accent)
    f = _font(font_path, int(min(W, H) * .075)); fs = _font(font_path, int(min(W, H) * .035))
    y = y0
    for line in _wrap(d, headline, f, W - 2 * m)[:5]:
        d.text((m, y), line, font=f, fill='#ffffff' if _dark(bg) else '#1b1b1b'); y += int(f.size * 1.2)
    if sub:
        for line in _wrap(d, sub, fs, W - 2 * m)[:3]:
            d.text((m, y + 10), line, font=fs, fill='#ecebf7' if _dark(bg) else '#444444'); y += int(fs.size * 1.35)
    if logo_path and platform not in NO_LOGO:
        lg = Image.open(logo_path).convert('RGBA'); s = int(min(W, H) * .13); lg.thumbnail((s, s))
        pad = int(s * .18); x0, y0 = W - m - lg.width - 2 * pad, H - m - lg.height - 2 * pad     # logo on a rounded white tile inside the safe margin
        corner = lg.getpixel((0, 0)); tile = '#%02x%02x%02x' % corner[:3] if corner[3] > 200 else '#ffffff'     # match an opaque logo background
        d.rounded_rectangle([x0, y0, x0 + lg.width + 2 * pad, y0 + lg.height + 2 * pad], radius=pad, fill=tile)
        im.paste(lg, (x0 + pad, y0 + pad), lg)
    out = io.BytesIO(); im.save(out, 'PNG', optimize=True); return out.getvalue()

def thumb(path, size=160):
    """Small PNG data URL of an image file (logos and photos in the dashboard). '' when Pillow is missing."""
    import base64
    try:
        Image, _, _ = _pil()
        im = Image.open(path); im.thumbnail((size, size)); out = io.BytesIO(); im.save(out, 'PNG')
        return 'data:image/png;base64,' + base64.b64encode(out.getvalue()).decode()
    except Exception: return ''

def _sat(hexcol):
    r, g, b = (int(hexcol[i:i + 2], 16) for i in (1, 3, 5)); return max(r, g, b) - min(r, g, b)

def _dark(hexcol):
    r, g, b = (int(hexcol[i:i + 2], 16) for i in (1, 3, 5)); return (r * 299 + g * 587 + b * 114) / 1000 < 150

def ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception: return shutil.which('ffmpeg') or ''

def assemble(frames, out_path, seconds=3.0, fmt='vertical'):
    """Video from PNG frames (bytes), each shown `seconds`. Captions are already in the frames (branded()). Returns the path."""
    exe = ffmpeg()
    if not exe: raise RuntimeError('ffmpeg is not available (imageio-ffmpeg not installed)')
    W, H = SIZES[fmt]
    with tempfile.TemporaryDirectory() as tmp:
        lst = []
        for i, fr in enumerate(frames):
            p = Path(tmp) / f'f{i:03d}.png'; p.write_bytes(fr); lst.append(f"file '{p.as_posix()}'\nduration {seconds}")
        lst.append(f"file '{(Path(tmp) / f'f{len(frames) - 1:03d}.png').as_posix()}'")
        (Path(tmp) / 'list.txt').write_text('\n'.join(lst), encoding='utf8')
        cmd = [exe, '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', str(Path(tmp) / 'list.txt'), '-vf',
               f'scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,format=yuv420p', '-r', '30', '-c:v', 'libx264', '-movflags', '+faststart', str(out_path)]
        subprocess.run(cmd, check=True, timeout=300, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    return Path(out_path)
