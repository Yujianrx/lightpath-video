"""Small random-access cache for the Blender performance library."""
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile
import skia

FRAMES=44
ACTIONS=("idle","right","left","wonder","happy")
PACK=Path(__file__).resolve().parents[1]/"assets/creamcat.zip"

@lru_cache(maxsize=1)
def _clips():
    with ZipFile(PACK) as archive:
        return tuple(archive.read(f"{n:03d}.webp") for n in range(FRAMES*len(ACTIONS)))


@lru_cache(maxsize=3)
def _image(n):
    image=skia.Image.MakeFromEncoded(_clips()[n])
    if image is None:
        raise ValueError(f"奶油猫动作帧损坏 {n}")
    return image


def performance(n, events, span):
    """Fit idle loops into the gaps. Action peaks stay aligned with narration."""
    start=0
    for middle,name in sorted(events):
        left=max(start,round(middle)-FRAMES//2)
        if n<left:
            break
        if n<left+FRAMES:
            return ACTIONS.index(name)*FRAMES+n-left
        start=left+FRAMES
    else:
        left=max(span,start+1)
    gap=left-start
    loops=max(1,round(gap/FRAMES))
    return round((n-start)*loops*FRAMES/gap)%FRAMES if gap>23 else 0


def draw(d,x,y,width,index):
    """Anchor at the centre of the eyes. No runtime 3D renderer needed."""
    img=_image(index)
    rect=skia.Rect.MakeXYWH(x-width*.5,y-width*.39,width,width)
    d.c.drawImageRect(img,rect,skia.SamplingOptions(skia.FilterMode.kLinear),d.pen("#FFFFFF"))
