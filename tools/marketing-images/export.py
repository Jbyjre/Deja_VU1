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

# The pictures the guides and the forum entry use by name (compose/photos.js). The README shows the photos and app windows themselves.
README_SET = ['hero', 'print-watch', 'printer-screen', 'layer-check']


# The printer screen's looks on the product page: the picture printer_screens.py makes, and the name the page uses.
LOOKS = {
    'enhanced-home-printing': 'enhanced', 'dashboard-home-printing': 'dashboard',
    'halo-home-printing': 'halo', 'daylight-home-printing': 'daylight',
    'timer-home-printing': 'timer', 'big-home-printing': 'big', 'twin-home-printing': 'twin',
    'dots-home-printing': 'dots', 'night-home-printing': 'night',
    'contrast-home-printing': 'contrast', 'my-blueprint-home-printing': 'my-blueprint',
    'my-ember-home-printing': 'my-ember', 'my-neon-home-printing': 'my-neon',
    'my-sunset-home-printing': 'my-sunset', 'my-sky-home-printing': 'my-sky',
    'my-carbon-home-printing': 'my-carbon'
}

# The printer screen's pages in the Custom UI card's animation (welcome-reel.js): the page's name, and the picture printer_screens.py makes.
REEL = {
    'home': 'enhanced-home-printing', 'files': 'enhanced-files', 'spool': 'enhanced-filament',
    'trouble': 'enhanced-error-message'
}


def need(path):
    if not os.path.exists(path):
        sys.exit('Missing ' + os.path.relpath(path, ROOT)
                 + '. Run the step that makes it first (see tools/marketing-images/README.md).')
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


def save_webp(image, relative, quality=82):
    path = os.path.join(ROOT, relative)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    image.save(path, quality=quality, method=6)
    print('wrote', relative, image.size, round(os.path.getsize(path) / 1024), 'KB')


def shot(name):
    return Image.open(need(os.path.join(SHOTS, name + '.png'))).convert('RGB')


def fit(image, width):
    return (image if image.width <= width else image.resize(
        (width, round(image.height * width / image.width)), Image.LANCZOS))


def product_page():
    """The app screens frontend/welcome.html loads."""
    save_jpeg(fit(shot('twin-light'), 1600), 'frontend/img/app-twin.jpg', 82)
    save_jpeg(fit(shot('slicer-light'), 1600), 'frontend/img/slicer-prepare.jpg', 82)
    save_jpeg(fit(shot('slicer-paint-light'), 1600), 'frontend/img/slicer-paint.jpg', 82)
    save_jpeg(fit(shot('mine-light'), 1600), 'frontend/img/ai-code.jpg', 82)
    # "It can change the app for you too": before and after
    for name in ('own-plain', 'own-orange'):
        save_webp(fit(shot(name), 1600), 'frontend/img/' + name + '.webp')
    # the pages the Custom UI card flips through
    for name, screen in REEL.items():
        source = os.path.join(OUT, 'screens', screen + '.png')
        save_webp(Image.open(need(source)).convert('RGB'), 'frontend/img/reel/' + name + '.webp')


def real_photos():
    """Photos of the real printer for the product page, from docs/img/u1/. Each one is shown whole."""
    photos = os.path.join(ROOT, 'docs', 'img', 'u1')
    for name, width in (('strand', 1600), ('ui-dark', 1500), ('ui-light', 1500), ('ui-temps', 1500),
                        ('checker-wired', 1800), ('checker-sensor', 720), ('checker-strand', 780),
                        ('checker-lit', 766), ('app-laptop', 1800), ('camera', 1600)):
        save_jpeg(fit(Image.open(need(os.path.join(photos, name + '.jpg'))).convert('RGB'), width),
                  'frontend/img/u1-' + name + '.jpg', 82)
    source = os.path.join(os.path.dirname(__file__), 'src')
    save_jpeg(fit(Image.open(need(os.path.join(source, 'spools.jpg'))).convert('RGB'), 1400),
              'frontend/img/spools.jpg', 82)
    save_jpeg(
        Image.open(need(os.path.join(source, 'part-chat.jpg'))).convert('RGB'),
        'frontend/img/ai-part.jpg', 86)


def screen_looks():
    for picture, name in LOOKS.items():
        path = os.path.join(ROOT, 'frontend', 'img', 'looks', name + '.webp')
        os.makedirs(os.path.dirname(path), exist_ok=True)
        image = Image.open(need(os.path.join(OUT, 'screens', picture + '.png'))).convert('RGB')
        image.resize((840, 560), Image.LANCZOS).save(path, quality=82, method=6)
    print('wrote', len(LOOKS), 'pictures of the printer screen to frontend/img/looks/')


def readme_and_previews():
    for name in README_SET:
        save_jpeg(Image.open(need(os.path.join(IMG, name + '.png'))),
                  'docs/img/marketing/' + name + '.jpg', 90)
    # bench-chart.js draws it
    save_jpeg(Image.open(need(os.path.join(ROOT, 'frontend', 'img', 'benchmark-card.png'))),
              'docs/img/marketing/benchmark.jpg', 92)
    for name, target in (('social-card', 'frontend/img/social-card.png'),
                         ('social-preview', 'docs/img/social-preview-1280x640.png')):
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
            image.save(
                os.path.join(folder, name[:-5] + '.jpg'), quality=92, subsampling=0, optimize=True
            )
        else:
            continue
        count += 1
    print('wrote', count, 'pictures to', folder)


if __name__ == '__main__':
    if '--library' in sys.argv:
        library(sys.argv[sys.argv.index('--library') + 1])
    else:
        # One part alone: --only pictures (README and link cards), page, photos or looks.
        parts = {
            'page': product_page, 'photos': real_photos, 'looks': screen_looks,
            'pictures': readme_and_previews
        }
        only = (sys.argv[sys.argv.index('--only')
                         + 1].split(',') if '--only' in sys.argv else list(parts))
        for name in only:
            if name not in parts:
                sys.exit('No part is called ' + name + '. The parts are ' + ', '.join(parts) + '.')
            parts[name]()
