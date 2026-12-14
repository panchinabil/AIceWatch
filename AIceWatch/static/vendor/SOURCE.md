# Vendored front-end files

AIceWatch serves these files itself, so its pages work without internet access. They were downloaded on 2026-12-14 from the URLs that FastHTML and MonsterUI use by default. FastHTML loads surreal and css-scope-inline from their `main` branches; the URLs below name the commits whose files match the copies here. The licence texts are in `licenses/`.

| File | Source | Licence |
|---|---|---|
| `htmx.js` | https://cdn.jsdelivr.net/npm/htmx.org@2.0.7/dist/htmx.js | 0BSD |
| `fasthtml.js` | https://cdn.jsdelivr.net/gh/answerdotai/fasthtml-js@1.0.13/fasthtml.js | Apache-2.0 |
| `surreal.js` | https://cdn.jsdelivr.net/gh/answerdotai/surreal@9f7f7d9042a7a662ba3c065880fda9e33687734d/surreal.js | MIT |
| `css-scope-inline.js` | https://cdn.jsdelivr.net/gh/gnat/css-scope-inline@222dbbbf69314819b1616b0929fb4dc79a54eaa4/script.js | MIT |
| `franken-ui-core.min.css` | https://cdn.jsdelivr.net/npm/franken-ui@2.0.0/dist/css/core.min.css | MIT |
| `franken-ui-core.iife.js` | https://cdn.jsdelivr.net/npm/franken-ui@2.0.0/dist/js/core.iife.js | MIT |
| `franken-ui-icon.iife.js` | https://cdn.jsdelivr.net/npm/franken-ui@2.0.0/dist/js/icon.iife.js | MIT; the icons are Lucide, ISC |
| `tailwindcss-3.4.17.js` | https://cdn.tailwindcss.com/3.4.17 | MIT |
| `fonts/` | Google Fonts: Inter (400, 500, 600), JetBrains Mono (400, 500), Space Grotesk (500, 600) | SIL OFL 1.1 |

`fonts/fonts.css` is the Google Fonts stylesheet with its font URLs pointed at the local `.woff2` files.

SHA-256:

```
3a46c92f8cfde6fbd1db4852f094b304188e52c8069a4f2f7a37f49108ab1775  htmx.js
17f60186771eea73bc396fbf053c0dbab9c29b2b3689d469f82f7d7ce15f0e67  fasthtml.js
3004aaedc8924c1090e75d72e2617e7cbffea7b43d595b112629d10fb2f2e253  surreal.js
6284948097093c3c3df1630d64cc6e309c9386ebcad6e8039c5d09f82c5656a6  css-scope-inline.js
d4e7df4e1b133ca61d5936a600c86bf2ebc3596830d9114ed09e226f505b7756  franken-ui-core.min.css
dc8f1eb8ffeeecb8d391b40831a4ba51b22e2fc2c6821d54ade4aaebedf7365f  franken-ui-core.iife.js
0f7736749d70c738320fb3a5524cf6c2065b85ee5a7a85b2ec8d578f17ce8b96  franken-ui-icon.iife.js
176e894661aa9cdc9a5cba6c720044cbbf7b8bd80d1c9a142a7c24b1b6c50d15  tailwindcss-3.4.17.js
```
