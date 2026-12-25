"""Encode the transparent PNG frames with the Lightpath Python environment."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo

import skia


def encode(path):
    image = skia.Image.open(str(path))
    if image is None or (image.width(), image.height()) != (488, 488) or image.isOpaque():
        raise ValueError(f"Expected a transparent 488 × 488 PNG frame: {path}")
    data = image.encodeToData(skia.kWEBP, 92)
    if data is None:
        raise ValueError(f"WebP encoding failed for {path}")
    encoded = bytes(data)
    result = skia.Image.MakeFromEncoded(encoded)
    if result is None or (result.width(), result.height()) != (488, 488) or result.isOpaque():
        raise ValueError(f"WebP frame validation failed for {path}")
    return encoded


def main():
    base = Path(__file__).resolve().parent / "build"
    dest = base / "creamcat.zip"
    tmp = dest.with_suffix(".zip.tmp")
    try:
        with ZipFile(tmp, "w") as archive:
            for n in range(220):
                frame = encode(base / "poses" / f"{n:03}.png")
                archive.writestr(ZipInfo(f"{n:03}.webp"), frame)
        tmp.replace(dest)
    finally:
        tmp.unlink(missing_ok=True)
    print(dest)


if __name__ == "__main__":
    main()
