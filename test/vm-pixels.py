"""Check the unmodified QEMU framebuffer, including the position of the clock and prompt."""
from pathlib import Path
import math
import sys

from PIL import Image, ImageChops


def read(name):
    image = Image.open(Path('out') / (name + '.png'))
    if image.size != (1920, 1080):
        raise ValueError(f'{name}: expected Full HD, got {image.size}')
    return image.convert('RGB')


def pattern(image):
    # A change in brightness is expected. Ignore the center (clock, account and password).
    image = image.resize((48, 27))
    values = [v for y in range(3, 24) for x in range(48)
              if x < 13 or x >= 35 for v in image.getpixel((x, y))]
    mean = sum(values) / len(values)
    norm = math.sqrt(sum((v - mean) ** 2 for v in values))
    return [(v - mean) / (norm or 1) for v in values]


def background(name, mode):
    image = read(name)
    ref = Image.open(f'wallpaper/bonpland-{mode}.jpg')
    score = sum(a * b for a, b in zip(pattern(ref), pattern(image)))
    print(name, 'wallpaper correlation', round(score, 3))
    if score < 0.90:
        raise ValueError(f'{name}: wrong wallpaper or blank screen')
    return image


def check(stage, mode):
    background(stage + '-gdm', 'dark')
    background(stage + '-gdm-password', 'dark')
    for scheme in [mode] if mode else ['light', 'dark']:
        prefix = scheme if not mode else stage
        clock = background(prefix + '-clock', scheme)
        prompt = background(prefix + '-password', scheme)
        for image in (clock, prompt):
            upper = image.crop((560, 60, 1360, 355)).convert('L')
            white = sum(upper.histogram()[240:])
            print(prefix, 'bright pixels above', white)
            if white < 3000:
                raise ValueError(f'{prefix}: no large clock near the top')
        diff = ImageChops.difference(clock, prompt).crop((650, 680, 1270, 1070))
        changed = sum(diff.convert('L').histogram()[45:])
        print(prefix, 'changed pixels below', changed)
        if changed < 1000:
            raise ValueError(f'{prefix}: no change at password prompt near the bottom')


if __name__ == '__main__':
    check(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
