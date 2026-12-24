"""
The JPEG reader that the first-layer camera check uses (backend/jpeg_reader.py), against small fixtures whose
reference pixels came from a full-featured JPEG library (tests/fixtures/camera/*.rgb.z). Standard library only.
"""

import os
import random
import sys
import unittest
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "backend"))

import jpeg_reader

FIXTURES = os.path.join(HERE, "fixtures", "camera")
SIZES = {
    "blocks_444": (96, 64), "blocks_422_restart": (97, 65), "blocks_420": (128, 96),
    "grey_restart": (65, 47)
}
# (x as a fraction, y as a fraction, the colour painted there): the middles of the four solid blocks.
BLOCKS = [(0.25, 0.25, (200, 32, 40)), (0.75, 0.25, (30, 110, 200)), (0.25, 0.75, (236, 196, 24)),
          (0.75, 0.75, (40, 160, 90))]


def read(name):
    with open(os.path.join(FIXTURES, name), "rb") as f:
        return f.read()


def without_tables(data):
    """The JPEG with its Huffman table segments (DHT) taken out, as some camera streams send it."""
    out, pos = bytearray(data[:2]), 2
    while data[pos + 1] != 0xDA:
        length = (data[pos + 2] << 8) | data[pos + 3]
        if data[pos + 1] != 0xC4:
            out += data[pos:pos + 2 + length]
        pos += 2 + length
    return bytes(out + data[pos:])


class Decoding(unittest.TestCase):
    def test_full_size_matches_a_reference_decoder(self):
        for name, size in SIZES.items():
            with self.subTest(name=name):
                picture = jpeg_reader.decode(read(name + ".jpg"))
                self.assertEqual((picture.width, picture.height), size)
                got = picture.rgb()
                want = zlib.decompress(read(name + ".rgb.z"))
                self.assertEqual(len(got), len(want))
                mean = sum(abs(a - b) for a, b in zip(got, want)) / len(want)
                # The reference smooths the half-size colour channels at full size and this reader repeats them,
                # which only shows along colour edges: wherever the picture is flat the two agree closely.
                self.assertLess(mean, 4.0)
                width, height = size
                flat = 0
                for y in range(3, height - 3, 4):
                    for x in range(3, width - 3, 4):
                        around = [want[((y + dy) * width + x + dx) * 3 + c] for dy in (-3, 0, 3)
                                  for dx in (-3, 0, 3) for c in (0, 1, 2)]
                        if all(max(around[c::3]) - min(around[c::3]) < 6 for c in (0, 1, 2)):
                            flat += 1
                            got_pixel = picture.pixel(x, y)
                            want_pixel = want[(y * width + x) * 3:(y * width + x) * 3 + 3]
                            for a, b in zip(got_pixel, want_pixel):
                                self.assertLessEqual(abs(a - b), 5,
                                                     (name, x, y, got_pixel, tuple(want_pixel)))
                self.assertGreater(flat, 10)
                # A camera that leaves the decoding tables out means the standard ones: the picture reads the same.
                self.assertEqual(jpeg_reader.decode(without_tables(read(name + ".jpg"))).rgb(), got)

    def test_smaller_sizes_keep_the_colours(self):
        for name in ("blocks_444", "blocks_422_restart", "blocks_420"):
            full_w, full_h = SIZES[name]
            for scale in (2, 4, 8):
                with self.subTest(name=name, scale=scale):
                    picture = jpeg_reader.decode(read(name + ".jpg"), scale)
                    self.assertEqual((picture.width, picture.height),
                                     ((full_w + scale - 1) // scale, (full_h + scale - 1) // scale))
                    self.assertEqual(picture.full, (full_w, full_h))
                    for fx, fy, colour in BLOCKS:
                        got = picture.pixel(int(fx * picture.width), int(fy * picture.height))
                        for a, b in zip(got, colour):
                            self.assertLess(abs(a - b), 14, (got, colour))

    def test_a_grey_picture_is_grey(self):
        picture = jpeg_reader.decode(read("grey_restart.jpg"))
        for x, y in ((3, 3), (30, 20), (60, 40)):
            r, g, b = picture.pixel(x, y)
            self.assertEqual((r, g), (g, b))


class Refusals(unittest.TestCase):
    def test_a_progressive_picture_is_refused_in_words(self):
        with self.assertRaises(ValueError) as caught:
            jpeg_reader.decode(read("progressive.jpg"))
        self.assertIn("progressive", str(caught.exception).lower())

    def test_things_that_are_not_a_jpeg(self):
        for junk in (b"", b"hello", b"\x89PNG\r\n\x1a\n" + bytes(40), b"\xff\xd8",
                     b"\xff\xd8\xff\xd9"):
            with self.subTest(junk=junk[:8]):
                with self.assertRaises(ValueError):
                    jpeg_reader.decode(junk)

    def test_a_picture_that_claims_to_be_enormous_is_refused_before_any_work(self):
        data = bytearray(read("blocks_444.jpg"))
        frame = data.find(b"\xff\xc0")
        self.assertGreater(frame, 0)
        data[frame + 5:frame + 9] = b"\xff\xff\xff\xff"  # height and width
        with self.assertRaises(ValueError):
            jpeg_reader.decode(bytes(data))

    def test_damaged_files_only_ever_raise_a_plain_error(self):
        rng = random.Random(5)
        seeds = [read(name + ".jpg") for name in SIZES]
        for _ in range(1500):
            data = bytearray(rng.choice(seeds))
            if rng.random() < 0.5:
                data = data[:rng.randrange(len(data))]
            else:
                for _ in range(rng.randint(1, 6)):
                    data[rng.randrange(len(data))] = rng.randrange(256)
            try:
                jpeg_reader.decode(bytes(data), rng.choice((1, 2, 4, 8)))
            except ValueError:
                pass


if __name__ == "__main__":
    unittest.main()
