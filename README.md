# MasterHandwriting.com

Static site, built with Python (no dependencies), hosted on GitHub Pages from `docs/`.

## Everyday workflow
1. Edit content in `content/guides/`, `data/products.json` or `data/site.json`.
2. `python3 build.py --serve`, then preview at http://localhost:8000
3. Commit and push. GitHub Pages publishes `docs/`.

## Adding a guide
Copy any file in `content/guides/`. The filename is the URL slug. JSON header, a line with `---`, then HTML.
Shortcodes: `[[product:id]]`, `[[products:id1,id2]]`, `[[printable:file.pdf]]`.

## Covers
Put cover images at `static/img/covers/<product-id>.jpg` (ids are in `data/products.json`).

## Free printables
`python3 tools/make_printables.py` regenerates the PDFs in `static/printables/`.

## One-time GitHub Pages setup
Settings > Pages > Deploy from branch > `main` / `docs`. Custom domain: masterhandwriting.com, then tick Enforce HTTPS.
DNS at your registrar: A records for @ to 185.199.108.153, 185.199.109.153, 185.199.110.153, 185.199.111.153, and CNAME `www` to `esey-m.github.io`.
