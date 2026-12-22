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

# The pictures the README uses (compose/scenes.js names).
README_SET = ['hero', 'colour-checker', 'print-watch', 'ai-design', 'ai-code', 'printer-screen', 'screen-video', 'slicer', 'twin', 'layer-check', 'tested']


# Four of the printer screen's ten looks, for the product page.
LOOKS = ['enhanced', 'dashboard', 'halo', 'daylight']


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


def product_page():
    """The pictures frontend/welcome.html loads. Same names and shapes as before, so the page's markup keeps working."""
    twin = shot('twin-light')                                  # 2880 x 1800
    box = (10, 0, 2870, 1800)                                  # 2860 x 1800 is the 2732 x 1720 shape
    save_jpeg(twin.crop(box).resize((2732, 1720), Image.LANCZOS), 'frontend/img/printer.jpg', 86)
    slicer = shot('slicer-light')
    save_png(crop_css(slicer, 37, 0, 1366, 900).resize((1366, 900), Image.LANCZOS), 'frontend/img/workspace.png')


def real_photos():
    """Photos from the printer for the product page, cut from docs/img/u1/ to one shape."""
    for name, box in (('heads', None), ('camera', (300, 0, 1486, 667)), ('app-connected', None)):
        image = Image.open(need(os.path.join(ROOT, 'docs', 'img', 'u1', name + '.jpg'))).convert('RGB')
        image = image.crop(box) if box else image
        save_jpeg(image.resize((960, 540), Image.LANCZOS), 'frontend/img/u1-' + name + '.jpg', 82)


def big_features():
    """The product page's pictures of the big features: real photos cut to size, the AI's own work and the screen's looks."""
    photos = os.path.join(ROOT, 'docs', 'img', 'u1')
    for source, name, box, size in (
            ('screen', 'u1-screen', None, None),
            ('screen-video', 'u1-screen-video', (0, 190, 1036, 890), None),
            ('strand', 'u1-strand', None, (1280, 720)),
            ('checker-on-printer', 'u1-checker-fit', None, None),
            ('checker-build', 'u1-checker-build', None, None),
            ('checker-reading', 'u1-checker-red', None, None)):
        image = Image.open(need(os.path.join(photos, source + '.jpg'))).convert('RGB')
        image = image.crop(box) if box else image
        save_jpeg(image.resize(size, Image.LANCZOS) if size else image, 'frontend/img/' + name + '.jpg', 84)
    chat = Image.open(need(os.path.join(os.path.dirname(__file__), 'src', 'part-chat.jpg'))).convert('RGB')
    save_jpeg(chat.crop((300, 248, 1012, 686)).resize((1424, 876), Image.LANCZOS), 'frontend/img/ai-part.jpg', 88)
    save_jpeg(chat.crop((1382, 118, 1908, 808)).resize((1052, 1380), Image.LANCZOS), 'frontend/img/ai-part-chat.jpg', 88)
    save_jpeg(crop_css(shot('mine-light'), 460, 262, 960, 572), 'frontend/img/ai-code.jpg', 86)
    looks = Image.new('RGB', (960, 1320), (236, 240, 246))
    for i, look in enumerate(LOOKS):
        tile = Image.open(need(os.path.join(OUT, 'screens', look + '-home-printing.png'))).convert('RGB').resize((960, 640), Image.LANCZOS)
        tile = tile.resize((470, 313), Image.LANCZOS)
        looks.paste(tile, ((i % 2) * 490, (i // 2) * 333))
    save_jpeg(looks.crop((0, 0, 960, 646)), 'frontend/img/screen-looks.jpg', 90)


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
        product_page()
        real_photos()
        big_features()
        readme_and_previews()
