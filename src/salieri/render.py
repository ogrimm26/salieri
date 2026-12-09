"""Score previews: MusicXML -> PNG pages via Verovio (phone-friendly)."""
from __future__ import annotations

from pathlib import Path

import cairosvg
import verovio


def render_pages(musicxml: str | Path, out_stem: str | Path | None = None,
                 width_px: int = 1400, scale: int = 40) -> list[Path]:
    musicxml = Path(musicxml)
    stem = Path(out_stem) if out_stem else musicxml.with_suffix("")
    tk = verovio.toolkit()
    tk.setOptions({"pageWidth": 2100, "pageHeight": 2970, "scale": scale,
                   "adjustPageHeight": True, "footer": "none"})
    if not tk.loadFile(str(musicxml)):
        raise RuntimeError(f"Verovio could not load {musicxml}")
    pages = []
    for i in range(1, tk.getPageCount() + 1):
        png = stem.parent / f"{stem.name}_p{i:02d}.png"
        cairosvg.svg2png(bytestring=tk.renderToSVG(i).encode(), write_to=str(png),
                         output_width=width_px, background_color="white")
        pages.append(png)
    return pages
