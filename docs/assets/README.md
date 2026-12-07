# Brand assets

What the README banners are made of, so everything we publish looks like the app.

## Logo
Two eyes: a white eye that looks, and a Zellige eye that plays (the play button). The files are in
`frontend/public/img/`:

| File | Use it on |
|---|---|
| `logo.svg` | light backgrounds (dark eye) |
| `logo-dark.svg` | dark backgrounds (white eye) |
| `favicon.svg` | the browser tab (the mark on a graphite square) |

The wordmark is **choufly** in Readex Pro Regular and **Ad** in Readex Pro SemiBold, letter spacing -0.02 em.

## Colors
| Name | Hex | Use |
|---|---|---|
| Graphite | `#0F1011` | dark background, text on light |
| Jasmine | `#F6F7F2` | light background, text on dark |
| Zellige | `#1FC7B0` | the accent: the playing eye, buttons, highlights |
| Zellige deep | `#12917F` | the accent on light backgrounds (readable text) |
| Muted (dark / light) | `#A9ADB0` / `#5C6157` | secondary text |

They come from the app's CSS variables (`frontend/src/styles/`: `--graphite`, `--jasmine`, `--zellige`,
`--zellige-deep`).

## Font
[Readex Pro](https://fonts.google.com/specimen/Readex+Pro) (Latin and Arabic), SIL Open Font License.

## The README banners
`banner-dark.svg` and `banner-light.svg`: GitHub shows the one matching the reader's theme (`<picture>` in the
README). The background stars are the 8-pointed star of Tunisian zellige tiles.

They are made by `make_banner.py`, which turns the text into shapes so GitHub shows Readex Pro (an SVG shown as an
image can't load a web font). To change the tagline or the colors, edit `banner()` in it and run it again (the
command is at the top of the file).

## Badges
The badges at the top of the README ([shields.io](https://shields.io)) are quiet greys from the app's dark theme:
`labelColor=1A1C1E`, color `2D3034`, and the soft Zellige `4FC1B1` only on the small logos. Solid Zellige blocks
were too loud next to the banner.
