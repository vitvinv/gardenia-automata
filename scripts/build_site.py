#!/usr/bin/env python3
"""Assemble the garden site pages from the templates in scripts/site/.

    python scripts/build_site.py --site site              # CI: site/ already holds <slug>/ dist output
    python scripts/build_site.py --preview tmp/site-preview   # local: no npm builds needed

What it does (this replaces the sed templating that used to live in deploy.yml):

  * every garden in gardens.json with a welcome page:
      - the built AR app (site/<slug>/index.html) is renamed to app.html
      - the intro page is written to index.html from scripts/site/welcome-weekly.html
        ("welcome": "weekly") or scripts/site/welcome.html ("welcome": true)
      - placeholders {{TITLE}} {{SLUG}} {{MODE}} {{COUNT}} {{ASSET}} come from the
        registry and the garden's growth-config.json
  * coded gardens ("code" in gardens.json — user entered it from the sticker):
      - plant block placeholders {{PLANT_NAME_EN}} {{PLANT_DESC_EN}} {{WIKI_*}}
        and the plant-data JSON from scripts/site/plants.json
      - print.html from scripts/site/print.html, grow.mp4 / grow-poster.webp,
        sticker.webp, plant.glb (the garden's own GLB, copied for the 3D card)
  * root index.html from scripts/site/root-index.html: one card per coded garden
    (photo face + 3D face link) plus 10 "planting soon" placeholders, and the
    inline cards-data JSON (slug, names, code salt/hash/iter — never the code)
  * shared files copied to the site root: garden.css, garden.js, plant-card.js,
    cards/*.webp, vendor/three/**
"""
import argparse
import html
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scripts" / "site"
PLACEHOLDER_CARDS = 10

STUB_APP = """<!doctype html>
<html lang="en"><meta charset="utf-8"><title>{title} — AR app (preview)</title>
<body style="margin:0;font:16px system-ui;display:grid;place-items:center;height:100vh;background:#111;color:#fff">
<h1 style="font-size:20px;font-weight:500">app.html placeholder (preview)</h1>
</body></html>
"""


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def fill(template, values):
    out = template
    for k, v in values.items():
        out = out.replace("{{" + k + "}}", str(v))
    return out


def esc(text):
    return html.escape(str(text), quote=True)


def json_inline(obj):
    """JSON for an inline <script type="application/json"> block."""
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def growth_cfg(g):
    cfg = ROOT / g["dir"] / "src" / "growth-config.json"
    data = read_json(cfg) if cfg.is_file() else {}
    return {
        "MODE": data.get("mode", "none"),
        "COUNT": data.get("count", 1),
        "ASSET": data.get("asset", "assets/gardens/garden_stage_{nn}.glb"),
    }


def card_html(g, plant):
    slug = g["slug"]
    name = plant["name"]
    return f"""    <li class="card" data-slug="{slug}">
      <div class="card__inner">
        <div class="card__face card__face--photo" aria-hidden="true">
          <img src="/cards/{slug}.webp" width="640" height="960" alt="" loading="lazy" decoding="async">
        </div>
        <a class="card__face card__face--plant card__link" href="/{slug}/" tabindex="-1" aria-hidden="true" inert>
          <span class="card__view" data-card-view aria-hidden="true"></span>
          <span class="card__meta">
            <span class="card__name" data-card-name data-en="{esc(name['en'])}" data-ru="{esc(name['ru'])}">{esc(name['en'])}</span>
            <span class="card__go" aria-hidden="true">&#8594;</span>
          </span>
          <span class="sr-only">&#8212; <span data-i18n="cardOpen">Open the plant page</span></span>
        </a>
      </div>
      <span class="sr-only" data-card-locked data-i18n="cardLocked">Locked card &#8212; enter its sticker code to open it.</span>
    </li>"""


def soon_html():
    return "\n".join(
        """    <li class="card card--soon">
      <span class="card__mark" aria-hidden="true">&#x2698;&#xFE0E;</span>
      <span class="card__soon" lang="en">planting soon</span>
    </li>"""
        for _ in range(PLACEHOLDER_CARDS)
    )


def build(out, preview):
    gardens = read_json(ROOT / "gardens.json")["gardens"]
    plants = read_json(SRC / "plants.json")

    out.mkdir(parents=True, exist_ok=True)

    # shared site-root files
    for name in ("garden.css", "garden.js", "plant-card.js"):
        shutil.copyfile(SRC / name, out / name)
    if (out / "cards").exists():
        shutil.rmtree(out / "cards")
    shutil.copytree(SRC / "cards", out / "cards")
    if (out / "vendor").exists():
        shutil.rmtree(out / "vendor")
    shutil.copytree(SRC / "vendor", out / "vendor")

    weekly_tpl = (SRC / "welcome-weekly.html").read_text(encoding="utf-8")
    plain_tpl = (SRC / "welcome.html").read_text(encoding="utf-8")
    print_tpl = (SRC / "print.html").read_text(encoding="utf-8")

    cards, cards_data = [], []

    for g in gardens:
        slug, title, welcome = g["slug"], g.get("title", g["slug"]), g.get("welcome", False)
        gdir = out / slug

        if preview:
            gdir.mkdir(parents=True, exist_ok=True)
            (gdir / "app.html").write_text(STUB_APP.format(title=esc(title)), encoding="utf-8")
        elif welcome:
            idx, app = gdir / "index.html", gdir / "app.html"
            if idx.is_file():
                if app.exists():
                    app.unlink()
                idx.rename(app)
            elif not app.is_file():
                raise SystemExit(f"build_site: {idx} missing — copy the garden dist before running")

        if welcome:
            cfg = growth_cfg(g)
            if g.get("code") and slug in plants:
                plant = plants[slug]
                out_gdir = gdir
                # media for the plant page / print page / 3D card
                shutil.copyfile(SRC / "media" / plant["grow"], out_gdir / "grow.mp4")
                shutil.copyfile(SRC / "media" / plant["poster"], out_gdir / "grow-poster.webp")
                shutil.copyfile(SRC / "print" / f"{slug}.webp", out_gdir / "sticker.webp")
                glb = ROOT / g["dir"] / "src" / "assets" / "plants" / f"{slug}.glb"
                shutil.copyfile(glb, out_gdir / "plant.glb")

                plant_data = {k: plant[k] for k in ("name", "desc", "wiki")}
                page = fill(weekly_tpl, {
                    "TITLE": esc(title), "SLUG": slug, **cfg,
                    "PLANT_NAME_EN": esc(plant["name"]["en"]),
                    "PLANT_DESC_EN": esc(plant["desc"]["en"]),
                    "WIKI_URL_EN": esc(plant["wiki"]["en"]["url"]),
                    "WIKI_LABEL_EN": esc(plant["wiki"]["en"]["label"]),
                    "PLANT_DATA": json_inline(plant_data),
                })
                (gdir / "index.html").write_text(page, encoding="utf-8")

                (gdir / "print.html").write_text(fill(print_tpl, {
                    "TITLE": esc(title), "SLUG": slug,
                    "STICKER_ALT": esc(f"{title} sticker — Gardenia Automata"),
                }), encoding="utf-8")

                cards.append(card_html(g, plant))
                cards_data.append({
                    "slug": slug,
                    "name": plant["name"],
                    "salt": g["code"]["salt"],
                    "hash": g["code"]["hash"],
                    "iter": g["code"].get("iter", 200000),
                })
            elif welcome == "weekly":
                raise SystemExit(f"build_site: {slug} has \"welcome\": \"weekly\" but no code/plants entry")
            else:
                # legacy intro page (thesunkenblimp): untouched template, only the two placeholders
                (gdir / "index.html").write_text(fill(plain_tpl, {
                    "TITLE": esc(title), "SLUG": slug, **cfg,
                }), encoding="utf-8")

    root_tpl = (SRC / "root-index.html").read_text(encoding="utf-8")
    root_html = root_tpl.replace("{{CARDS}}", "\n".join(cards + [soon_html()]))
    root_html = root_html.replace("{{CARDS_DATA}}", json_inline(cards_data))
    (out / "index.html").write_text(root_html, encoding="utf-8")
    print(f"build_site: {len(cards)} card(s), {PLACEHOLDER_CARDS} placeholders, "
          f"{len(list(out.glob('*/index.html')))} intro page(s) -> {out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    where = ap.add_mutually_exclusive_group(required=True)
    where.add_argument("--site", metavar="DIR", help="CI: directory that already holds <slug>/ dist output")
    where.add_argument("--preview", metavar="DIR", help="local preview: rendered without npm builds")
    args = ap.parse_args()
    if args.site:
        build(Path(args.site).resolve(), preview=False)
    else:
        out = Path(args.preview)
        if out.exists():
            # empty the directory but keep it (a preview server may have it as its cwd)
            for child in out.iterdir():
                if child.is_dir():
                    shutil.rmtree(child)
                else:
                    child.unlink()
        build(out.resolve(), preview=True)


if __name__ == "__main__":
    main()