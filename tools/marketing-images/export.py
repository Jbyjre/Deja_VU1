#!/usr/bin/env python3
"""Turns the raw pictures in tools/marketing-images/out/ into the files the repository serves.

Run it from the repository root after shots.js, printer_screens.py and compose/render.js:

    python3 tools/marketing-images/export.py            # product page, README pictures, link previews
    python3 tools/marketing-images/export.py --library DIR   # every picture at 1920 x 1080 for posting (a folder outside the repo)

It needs Pillow. It never touches a file it was not asked to write and stops with a plain message when an input is missing.
"""
import os
import sys

try:
    from PIL import Image
except ImportError:
    sys.exit('This needs Pillow: python3 -m pip install pillow')

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.path.join(os.path.dirname(__file__), 'out')
SHOTS = os.path.join(OUT, 'shots')
IMG = os.path.join(OUT, 'img')

# The pictures the README uses (compose/photos.js names).
README_SET = ['hero', 'colour-checker', 'print-watch', 'ai-design', 'ai-code', 'printer-screen', 'screen-video', 'slicer', 'layer-check', 'tested']


# The printer screen's looks on the product page: the picture printer_screens.py makes, and the name the page uses.
LOOKS = {
    'enhanced-home-printing': 'enhanced', 'dashboard-home-printing': 'dashboard', 'halo-home-printing': 'halo',
    'daylight-home-printing': 'daylight', 'timer-home-printing': 'timer', 'big-home-printing': 'big', 'twin-home-printing': 'twin',
    'dots-home-printing': 'dots', 'night-home-printing': 'night', 'contrast-home-printing': 'contrast',
    'my-blueprint-home-printing': 'my-blueprint', 'my-ember-home-printing': 'my-ember', 'my-neon-home-printing': 'my-neon',
    'my-sunset-home-printing': 'my-sunset', 'my-sky-home-printing': 'my-sky', 'my-carbon-home-printing': 'my-carbon'}


def need(path):
    if not os.path.exists(path):
        sys.exit('Missing ' + os.path.relpath(path, ROOT) + '. Run the step that makes it first (see tools/marketing-images/README.md).')
    return path


def save_jpeg(image, relative, quality=88):
    path = os.path.join(ROOT, relative)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    image.convert('RGB').save(path, quality=quality, subsampling=0, optimize=True)
    print('wrote', relative, image.size, round(os.path.getsize(path) / 1024), 'KB')


def save_png(image, relative):
    path = os.path.join(ROOT, relative)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    image.save(path, optimize=True)
    print('wrote', relative, image.size, round(os.path.getsize(path) / 1024), 'KB')


def shot(name):
    return Image.open(need(os.path.join(SHOTS, name + '.png'))).convert('RGB')


def crop_css(image, left, top, width, height, scale=2):
    """Cuts a box given in CSS points out of a picture taken at 2x."""
    return image.crop((left * scale, top * scale, (left + width) * scale, (top + height) * scale))


def fit(image, width):
    return image if image.width <= width else image.resize((width, round(image.height * width / image.width)), Image.LANCZOS)


def product_page():
    """The app screens frontend/welcome.html loads."""
    save_jpeg(fit(shot('twin-light'), 1600), 'frontend/img/app-twin.jpg', 82)
    save_jpeg(fit(shot('slicer-light'), 1600), 'frontend/img/app-slicer.jpg', 82)
    save_jpeg(crop_css(shot('mine-light'), 460, 262, 960, 572), 'frontend/img/ai-code.jpg', 86)


def real_photos():
    """Photos of the real printer for the product page, from docs/img/u1/."""
    photos = os.path.join(ROOT, 'docs', 'img', 'u1')
    for source, name, box, width in (
            ('strand', 'u1-strand', None, 1280),
            ('screen', 'u1-screen', None, 2000),
            ('screen-video', 'u1-screen-video', (0, 190, 1036, 890), 2000),
            ('checker-on-printer', 'u1-checker-fit', None, 2000)):
        image = Image.open(need(os.path.join(photos, source + '.jpg'))).convert('RGB')
        save_jpeg(fit(image.crop(box) if box else image, width), 'frontend/img/' + name + '.jpg', 82)
    source = os.path.join(os.path.dirname(__file__), 'src')
    save_jpeg(fit(Image.open(need(os.path.join(source, 'spools.jpg'))).convert('RGB'), 1400), 'frontend/img/spools.jpg', 82)
    chat = Image.open(need(os.path.join(source, 'part-chat.jpg'))).convert('RGB')
    save_jpeg(chat.crop((300, 248, 1012, 686)).resize((1424, 876), Image.LANCZOS), 'frontend/img/ai-part.jpg', 88)


def screen_looks():
    for picture, name in LOOKS.items():
        path = os.path.join(ROOT, 'frontend', 'img', 'looks', name + '.webp')
        os.makedirs(os.path.dirname(path), exist_ok=True)
        image = Image.open(need(os.path.join(OUT, 'screens', picture + '.png'))).convert('RGB')
        image.resize((840, 560), Image.LANCZOS).save(path, quality=82, method=6)
    print('wrote', len(LOOKS), 'pictures of the printer screen to frontend/img/looks/')


def readme_and_previews():
    for name in README_SET:
        save_jpeg(Image.open(need(os.path.join(IMG, name + '.png'))), 'docs/img/marketing/' + name + '.jpg', 90)
    for name, target in (('social-card', 'frontend/img/social-card.png'), ('social-preview', 'docs/img/social-preview-1280x640.png')):
        save_png(Image.open(need(os.path.join(IMG, name + '.png'))).convert('RGB'), target)


def library(folder):
    """Every picture at 1920 x 1080 for posting. The two link-preview cards stay PNG at their own sizes."""
    os.makedirs(folder, exist_ok=True)
    count = 0
    for file in sorted(os.listdir(IMG)):
        name, ext = os.path.splitext(file)
        if ext != '.png':
            continue
        image = Image.open(os.path.join(IMG, file)).convert('RGB')
        if name in ('social-card', 'social-preview'):
            image.save(os.path.join(folder, name + '.png'), optimize=True)
        elif name.endswith('@1.2x'):
            image.save(os.path.join(folder, name[:-5] + '.jpg'), quality=92, subsampling=0, optimize=True)
        else:
            continue
        count += 1
    print('wrote', count, 'pictures to', folder)


if __name__ == '__main__':
    if '--library' in sys.argv:
        library(sys.argv[sys.argv.index('--library') + 1])
    else:
        # One part alone: --only pictures (README and link cards), page, photos or looks.
        parts = {'page': product_page, 'photos': real_photos, 'looks': screen_looks, 'pictures': readme_and_previews}
        only = sys.argv[sys.argv.index('--only') + 1].split(',') if '--only' in sys.argv else list(parts)
        for name in only:
            if name not in parts:
                sys.exit('No part is called ' + name + '. The parts are ' + ', '.join(parts) + '.')
            parts[name]()
