# 2026-11-20 Math/PDF vector rasterization fix

- For TikZ, tikz-cd, and math with TikZ, rasterize vector PDF at a target width of 3072–4096 pixels before tight cropping. Avoid enlarging a 250–800px raster to 85% of the blackboard.
- Inline math and TikZ retain TeX physical width in PDF points for font-size-aware layout. Actual bitmap width is no longer mistaken for typographic width.
- Add TeX-based fallback for unsupported math containing `\colorbox`, `\fcolorbox`, `cases`, `tabular`, or `kbordermatrix`. Keep correctly parsed MathML `cases` unchanged.
- Prefer native signed Quartz PDF helper inside the macOS app; include cropping of alpha bounds directly in the helper. For manual conversion, use optional Pillow if locally present, with a pure-Python fallback and no added mandatory dependency.
- Preserve table layout/ruled table functionality.
- Demo distribution contains only `how_to_use` and `linear_algebra_lecture`. The special matroid manuscript and its .sty/.bib never ship in these ZIPs.
- Verified source in `Mac`/`Manual`/`Demo` is identical for convert.py, controls.js and style.css. For PNG output the `pdftocairo` renderer or signed macOS helper is strongly recommended; `sips` can be low-resolution.
- macOS SwiftUI compilation and App Sandbox behavior remain unverified outside macOS.
