"""Per-brush colour roles. Original colour constants and hex values still work."""
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Theme:
    background: str
    paper: str
    secondary: str
    accent: str
    highlight: str
    increase: str
    decrease: str
    track: str
    shade: str
    glow: str
    shadow: str


THEMES = {
    "cream": Theme("#FFF1D7", "#4B271C", "#67513C", "#137266", "#C15828",
                   "#0D735A", "#B13627", "#E4C09F", "#FFF5DB", "#FFE1A6", "#C7E6CF"),
    "classic": Theme("#06070F", "#F4F4FF", "#ABA9C6", "#915DFF", "#B69AFF",
                     "#64F0D0", "#FF957D", "#34344C", "#191634", "#452784", "#132A4E"),
    "espresso": Theme("#181311", "#FFF5E3", "#CABFB0", "#E99C48", "#FFCC80",
                      "#73E1C1", "#FF9179", "#514136", "#2C201B", "#653813", "#163533"),
    "ocean": Theme("#071725", "#EFF7FF", "#AEC5D9", "#428AFF", "#82BEFF",
                   "#5AE5CE", "#FF9E72", "#254660", "#0F2A43", "#133F78", "#103E45"),
    "festival": Theme("#660D20", "#FFF7DF", "#F4CAB9", "#F7B541", "#FFE390",
                      "#86EACC", "#FFA989", "#A7353A", "#861424", "#E84223", "#B11924"),
    "ember": Theme("#071321", "#FFF7E7", "#B4C8D5", "#FFAE51", "#FFDB98",
                   "#65E7CE", "#FF907A", "#364B60", "#10283B", "#623F24", "#135562"),
}


def get_theme(name):
    if not isinstance(name, str) or name not in THEMES:
        raise ValueError("theme 可选 " + "、".join(THEMES))
    return THEMES[name]


@lru_cache(maxsize=len(THEMES))
def replacements(name):
    """Map the stock colour tokens; leave unrelated custom illustration colours alone."""
    t = get_theme(name)
    if name == "classic":
        return {}
    base = THEMES["classic"]
    colours = {v: getattr(t, k) for k, v in vars(base).items()}
    colours.update({
        "#070812": t.background, "#DBDAF4": t.paper, "#CDBAFF": t.highlight,
        "#9A80F8": t.accent, "#C8B9FA": t.highlight, "#857FB4": t.secondary,
        "#191929": t.shade, "#111323": t.shade, "#27194A": t.glow,
        "#101328": t.shade, "#875BEA": t.accent, "#2E206C": t.glow,
    })
    return colours
