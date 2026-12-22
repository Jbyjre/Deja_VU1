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
README_SET = ['hero', 'needs-you', 'layer-check', 'finish', 'twin', 'confirm', 'slicer', 'errors', 'screen', 'tested', 'privacy']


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
    save_jpeg(shot('overview-light').resize((1440, 900), Image.LANCZOS), 'frontend/img/overview.jpg', 86)
    save_jpeg(crop_css(shot('fleet-light'), 84, 100, 1048, 594), 'frontend/img/fleet.jpg', 86)       # 2096 x 1188
    save_jpeg(shot('phone-printer-light'), 'frontend/img/phone.jpg', 88)                              # 780 x 1688
    save_jpeg(shot('twin-card-light').resize((1412, 1946), Image.LANCZOS), 'frontend/img/twin.jpg', 86)
    save_jpeg(crop_css(shot('readings-tall-light'), 0, 0, 1010, 940).resize((1412, 1316), Image.LANCZOS),
              'frontend/img/readings.jpg', 86)


def real_photos():
    """Photos from the printer for the product page, cut from docs/img/u1/ to one shape."""
    for name, box in (('heads', None), ('camera', (300, 0, 1486, 667)), ('app-connected', None)):
        image = Image.open(need(os.path.join(ROOT, 'docs', 'img', 'u1', name + '.jpg'))).convert('RGB')
        image = image.crop(box) if box else image
        save_jpeg(image.resize((960, 540), Image.LANCZOS), 'frontend/img/u1-' + name + '.jpg', 82)


def layer_check():
    """The First layer check card for the product page: the headline, the picture and the two heads."""
    save_jpeg(crop_css(shot('layer-light'), 0, 0, 672, 552), 'frontend/img/layer-check.jpg', 88)


def finish_print():
    """The Print only the rest window for the product page."""
    image = shot('finish-light')
    save_jpeg(image, 'frontend/img/finish.jpg', 88)


def printer_screen():
    """The screen app's pages for the product page, drawn by printer_screens.py at twice the touchscreen's size."""
    for scene, name in (('home-printing', 'screen-home'), ('error-message', 'screen-error'), ('filament', 'screen-filament')):
        save_jpeg(Image.open(need(os.path.join(OUT, 'screens', 'enhanced-' + scene + '.png'))), 'frontend/img/' + name + '.jpg', 90)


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
        layer_check()
        finish_print()
        printer_screen()
        real_photos()
        readme_and_previews()
