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
  * coded gardens ("code" in gardens.json):
      - plant.html from scripts/site/plant.html + the plant-data JSON:
        name, description and wiki link per language (scripts/site/plants.json),
        and the seven growth stages: the AR app's own files
        (site/<slug>/assets/gardens/, made by scripts/plant_stages.py)
      - print.html from scripts/site/print.html + sticker.webp (print art)
  * root index.html from scripts/site/root-index.html: one card per coded garden
    (author's photo on the closed face, the plant render on the opened face,
    both linking through to /<slug>/plant.html — note the AR intro page is
    still /<slug>/) plus 10 "planting soon" placeholders and the inline
    cards-data JSON (slug, names, code salt/hash/iter — never the code)
  * shared files copied to the site root: garden.css, garden.js, plant-view.js,
    cards/*.webp, vendor/three/**
"""
import argparse
import hashlib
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
        <a class="card__face card__face--plant card__link" href="/{slug}/plant.html" tabindex="-1" aria-hidden="true" inert>
          <img class="card__plant" src="/cards/{slug}-plant-7.webp" width="640" height="896" alt="" loading="lazy" decoding="async">
          <span class="card__meta">
            <span class="card__name" data-card-name data-en="{esc(name['en'])}" data-ru="{esc(name['ru'])}">{esc(name['en'])}</span>
            <span class="card__go"><span data-i18n="cardOpen">Open</span> <span class="arrow" aria-hidden="true">&#8594;</span></span>
          </span>
        </a>
      </div>
      <span class="sr-only" data-card-locked data-i18n="cardLocked">Locked card &#8212; enter its sticker code to open it.</span>
    </li>"""


def plant_details_html(plant):
    """Collapsed <details> with the plant's Wikipedia blurb (filled by garden.js)."""
    w = plant["wiki"]["en"]
    return (
        '    <details class="about">\n'
        '      <summary data-i18n="aboutPlant">About this plant</summary>\n'
        '      <div class="about__body">\n'
        f'        <p data-plant-desc>{esc(plant["desc"]["en"])}</p>\n'
        f'        <p><a class="link" data-plant-wiki href="{esc(w["url"])}" hreflang="en" lang="en" target="_blank" rel="noopener noreferrer">'
        f'{esc(w["label"])} <span aria-hidden="true">&#8599;</span></a></p>\n'
        '      </div>\n'
        '    </details>'
    )


def plant_data_tag(plant_data):
    return ('<script type="application/json" id="plant-data">'
            + json_inline(plant_data) + '</script>')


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

    # shared site-root files (+ a short content hash so browsers pick up edits)
    digest = hashlib.md5()
    for name in ("garden.css", "garden.js", "plant-view.js"):
        shutil.copyfile(SRC / name, out / name)
        digest.update((SRC / name).read_bytes())
    asset_v = digest.hexdigest()[:8]
    for folder in ("cards", "vendor"):
        if (out / folder).exists():
            shutil.rmtree(out / folder)
        shutil.copytree(SRC / folder, out / folder)

    weekly_tpl = (SRC / "welcome-weekly.html").read_text(encoding="utf-8")
    plain_tpl = (SRC / "welcome.html").read_text(encoding="utf-8")
    plant_tpl = (SRC / "plant.html").read_text(encoding="utf-8")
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

        # coded gardens: plant data and the AR app's growth stages
        plant = plants.get(slug) if (welcome and g.get("code")) else None
        plant_data = None
        if plant:
            asset = growth_cfg(g)["ASSET"]
            stages = [asset.replace("{nn}", f"{n:02d}") for n in range(1, 8)]
            if preview:
                shutil.copytree(ROOT / g["dir"] / "src" / "assets" / "gardens",
                                gdir / "assets" / "gardens", dirs_exist_ok=True)
            missing = [s for s in stages if not (gdir / s.split("?")[0]).is_file()]
            if missing:
                raise SystemExit(f"build_site: {slug} has no {missing[0]} "
                                 f"(run python scripts/plant_stages.py {slug})")
            plant_data = {
                "name": plant["name"],
                "desc": plant["desc"],
                "wiki": plant["wiki"],
                "stages": stages,
            }
            if "turn" in plant:
                plant_data["turn"] = plant["turn"]

        if welcome:
            cfg = growth_cfg(g)
            extra = {"PLANT_DETAILS": "", "PLANT_DATA_TAG": ""}
            if plant_data:
                extra = {
                    "PLANT_DETAILS": plant_details_html(plant),
                    "PLANT_DATA_TAG": plant_data_tag(plant_data),
                }
            (gdir / "index.html").write_text(fill(
                weekly_tpl if welcome == "weekly" else plain_tpl,
                {"TITLE": esc(title), "SLUG": slug, "V": asset_v, **cfg, **extra},
            ), encoding="utf-8")

            if plant_data:
                # the card's page: wiki description + 3D growth + print button
                (gdir / "print.html").write_text(fill(print_tpl, {
                    "TITLE": esc(title), "SLUG": slug, "V": asset_v,
                    "STICKER_ALT": esc(f"{title} sticker — Gardenia Automata"),
                }), encoding="utf-8")
                shutil.copyfile(SRC / "print" / f"{slug}.webp", gdir / "sticker.webp")

                (gdir / "plant.html").write_text(fill(plant_tpl, {
                    "PLANT_NAME_EN": esc(plant["name"]["en"]),
                    "PLANT_DESC_EN": esc(plant["desc"]["en"]),
                    "WIKI_URL_EN": esc(plant["wiki"]["en"]["url"]),
                    "WIKI_LABEL_EN": esc(plant["wiki"]["en"]["label"]),
                    "PLANT_DATA": json_inline(plant_data),
                    "TITLE": esc(title), "SLUG": slug, "V": asset_v,
                }), encoding="utf-8")

                cards.append(card_html(g, plant))
                cards_data.append({
                    "slug": slug,
                    "name": plant["name"],
                    "salt": g["code"]["salt"],
                    "hash": g["code"]["hash"],
                    "iter": g["code"].get("iter", 200000),
                })

    root_tpl = (SRC / "root-index.html").read_text(encoding="utf-8")
    root_html = root_tpl.replace("{{V}}", asset_v).replace("{{CARDS}}", "\n".join(cards + [soon_html()]))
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
