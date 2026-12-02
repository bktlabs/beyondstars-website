# Credits and licences

## Night-sky imagery

`assets/img/sky-*.webp` and `assets/img/sky-*.jpg` are **original, procedurally generated
images** created for this website by `tools/generate_sky.py` (a deterministic NumPy/SciPy
renderer: individually placed stars, faint unresolved starlight and irregular dust lanes, fading
to exact #000000 on every edge). No photographs or third-party imagery are used, so no
attribution is required and there are no licence restrictions on commercial use.

`assets/img/og-image.jpg` (the social-media preview) is rendered from the same imagery and the
fonts below by `tools/make_brand_assets.py`.

All images are re-encoded with Pillow and carry no EXIF, XMP or text metadata.

## Fonts

Both fonts are self-hosted (no requests to font services). They were subsetted to Latin
characters and converted to WOFF2 with fontTools, which the licence permits; neither has
Reserved Font Names.

| Font | Authors | Licence | Source |
| --- | --- | --- | --- |
| Cormorant Garamond (roman and italic, weights 300–500) | The Cormorant Project Authors (Christian Thalmann, Catharsis Fonts) | SIL Open Font License 1.1 — [docs/licenses/OFL-Cormorant-Garamond.txt](docs/licenses/OFL-Cormorant-Garamond.txt) | <https://github.com/CatharsisFonts/Cormorant> |
| Jost (weights 300–500) | The Jost Project Authors (Owen Earl, indestructible type*) | SIL Open Font License 1.1 — [docs/licenses/OFL-Jost.txt](docs/licenses/OFL-Jost.txt) | <https://github.com/indestructible-type/Jost> |

The OFL does not require a visible credit on the website.

## Software

No third-party code is shipped with the website. The development tools in `tools/` use Python
packages (NumPy, SciPy, Pillow, fontTools, Playwright) that are installed locally and are not part
of the deployed site.
