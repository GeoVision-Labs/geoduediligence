"""
Extract and save the calibrated Legend symbol-to-style dictionary from
VMR Master Plan 2041_Part1_English.pdf into Output/newp1parcels/legend_styles.json.
"""

import json
import os
import fitz

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PDF_PATH = os.path.join(ROOT_DIR, "VMR Master Plan 2041_Part1_English.pdf")
OUT_JSON = os.path.join(ROOT_DIR, "Output", "newp1parcels", "legend_styles.json")


def extract_legend_styles(pdf_path: str = PDF_PATH, out_json: str = OUT_JSON) -> dict:
    doc = fitz.open(pdf_path)
    page = doc[0]

    drawings = [d for d in page.get_drawings() if d["rect"].x1 > 7000 and d["rect"].y0 > 1350]
    entries = {}

    for block in page.get_text("dict")["blocks"]:
        if block["type"] != 0:
            continue
        for line in block["lines"]:
            txt = "".join(s["text"] for s in line["spans"]).strip()
            bb = line["bbox"]
            if not txt or bb[0] <= 7040 or bb[1] <= 1400 or bb[1] >= 2920:
                continue
            # Filter symbol font glyphs
            if all(ch in "!#?cMLÆ³ÃE0123456789 " for ch in txt):
                continue

            cy = (bb[1] + bb[3]) / 2.0
            swatches = []
            seen = set()
            for d in drawings:
                r = d["rect"]
                if r.y0 - 6 <= cy <= r.y1 + 6 and r.x1 <= bb[0] + 10 and r.x0 >= bb[0] - 95:
                    stroke_rgb = tuple(round(c, 3) for c in d["color"]) if d.get("color") else None
                    fill_rgb = tuple(round(c, 3) for c in d["fill"]) if d.get("fill") else None
                    width_pt = round(float(d.get("width") or 0.0), 2)
                    dashes = d.get("dashes") or ""
                    sig = (stroke_rgb, fill_rgb, width_pt, dashes)
                    if sig not in seen:
                        seen.add(sig)
                        swatches.append({
                            "stroke_rgb_norm": list(stroke_rgb) if stroke_rgb else None,
                            "stroke_rgb_255": [int(round(c * 255)) for c in stroke_rgb] if stroke_rgb else None,
                            "fill_rgb_norm": list(fill_rgb) if fill_rgb else None,
                            "fill_rgb_255": [int(round(c * 255)) for c in fill_rgb] if fill_rgb else None,
                            "width_pt": width_pt,
                            "dashes": dashes,
                        })

            entries[txt] = {
                "bbox": [round(v, 1) for v in bb],
                "swatches": swatches,
            }

    payload = {
        "source_pdf": os.path.basename(pdf_path),
        "page_rect_pt": [page.rect.width, page.rect.height],
        "legend_count": len(entries),
        "entries": entries,
    }
    os.makedirs(os.path.dirname(out_json), exist_ok=True)
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    return payload


if __name__ == "__main__":
    res = extract_legend_styles()
    print(f"Saved {res['legend_count']} legend entries to {OUT_JSON}")
