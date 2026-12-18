#!/usr/bin/env python3
"""Build MetorS's static DMM mod source (dmm-source v1.0) plus a friend page.

Usage:
  python3 build_source.py --site-url https://NAME.github.io/REPO \
      --release-root /mnt/project-files/blackflash/v20/release --out /tmp/site [--draft]

--release-root holds the variant zips named in mods_config.json.
A mod is only built when its config has "cleared": true (shareable, permissions
sorted). --draft builds every mod anyway, for local checks only, never upload it.
"""
import argparse
import base64
import hashlib
import html
import json
import os
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from urllib.parse import quote, urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
GENERATED = ["dmm-source.json", "catalog.json", "links.json", "index.html", ".nojekyll", "mods", "files", "media"]


def sha256_size(path):
    h = hashlib.sha256()
    n = 0
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
            n += len(chunk)
    return h.hexdigest(), n


def enc(value):
    # encodeURIComponent equivalent (DMM expects percent-encoding, not "+")
    return quote(value, safe="-_.!~*'()")


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")



def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site-url", required=True, help="public HTTPS base URL of the site, no trailing slash")
    ap.add_argument("--release-root", default=[], action="append",
                    help="mod_id=folder holding that mod's variant zips (repeatable)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--config", default=os.path.join(HERE, "mods_config.json"))
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--updated-at", default=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    a = ap.parse_args()

    site = a.site_url.rstrip("/")
    parts = urlsplit(site)
    if parts.scheme != "https" or not parts.hostname:
        sys.exit("site URL must be public https")
    origin = f"https://{parts.hostname.lower()}" + (f":{parts.port}" if parts.port else "")
    roots = dict(r.split("=", 1) for r in a.release_root)

    cfg = json.load(open(a.config, encoding="utf-8"))
    # Only clear what this script generates; other folders under --out (browser tools) stay.
    os.makedirs(a.out, exist_ok=True)
    for name in GENERATED:
        target = os.path.join(a.out, name)
        if os.path.isdir(target):
            shutil.rmtree(target)
        elif os.path.exists(target):
            os.remove(target)

    descriptor_url = f"{site}/dmm-source.json"
    source_id = cfg["sourceId"]
    write_json(os.path.join(a.out, "dmm-source.json"), {
        "format": "dmm-source",
        "protocolVersion": "1.0",
        "sourceId": source_id,
        "name": cfg["name"],
        "gameId": "deadlock",
        "description": cfg["description"],
        "iconUrl": "./media/icon.png",
        "homepageUrl": f"{site}/",
        "catalog": {"kind": "static", "indexUrl": "./catalog.json"},
        "networkOrigins": {"api": [origin], "downloads": [origin], "media": [origin]},
    })
    os.makedirs(os.path.join(a.out, "media"), exist_ok=True)
    shutil.copy(os.path.join(HERE, "media", "icon.png"), os.path.join(a.out, "media", "icon.png"))

    items, page_mods = [], []
    for mod in cfg["mods"]:
        if not mod.get("cleared") and not a.draft:
            print(f"SKIP {mod['id']}: not cleared for sharing")
            continue
        rel = mod["release"]
        src_dir = roots.get(mod["id"]) or sys.exit(f"--release-root {mod['id']}=FOLDER missing")
        files_rel = f"files/{rel['filesDir']}"
        os.makedirs(os.path.join(a.out, files_rel))
        artifacts, components, links = [], [], []
        for v in rel["variants"]:
            src = os.path.join(src_dir, v["filename"])
            with zipfile.ZipFile(src) as z:
                names = [i.filename for i in z.infolist() if not i.is_dir()]
                bad = z.testzip()
            if bad or names != [v["vpkPath"]]:
                sys.exit(f"{src}: zip must hold exactly {v['vpkPath']} (has {names}, bad={bad})")
            dst = os.path.join(a.out, files_rel, v["filename"])
            shutil.copyfile(src, dst)
            digest, size = sha256_size(dst)
            artifacts.append({
                "id": v["artifactId"], "filename": v["filename"], "format": "zip",
                "download": {"url": f"../{files_rel}/{v['filename']}"},
                "size": size, "hashes": {"sha256": digest},
            })
            components.append({"id": v["id"], "label": v["label"],
                               "files": [{"artifactId": v["artifactId"], "path": v["vpkPath"]}]})
            install = ("deadlock-mod-manager://sources/install?url=" + enc(descriptor_url)
                       + "&source=" + enc(source_id) + "&listing=" + enc(mod["id"])
                       + "&artifact=" + enc(v["artifactId"]))
            links.append({"label": v["label"], "install": install, "default": v.get("default", False),
                          "zip": f"./{files_rel}/{v['filename']}", "size": size, "sha256": digest})
        if len(rel["variants"]) == 1:
            installation = {"mode": "manual"}
        else:
            defaults = [v["id"] for v in rel["variants"] if v.get("default")]
            installation = {
                "mode": "components",
                "components": components,
                "requiredComponents": [],
                "choiceGroups": [{
                    "id": "variant", "label": rel["choiceLabel"], "minSelections": 1, "maxSelections": 1,
                    "componentIds": [v["id"] for v in rel["variants"]], "defaultComponentIds": defaults,
                }],
            }
        img_rel = f"media/{mod['image']}"
        shutil.copy(os.path.join(HERE, "media", mod["image"]), os.path.join(a.out, img_rel))
        for key in ("headerVideo", "headerPoster"):
            if (mod.get("special") or {}).get(key):
                shutil.copy(os.path.join(HERE, "media", mod["special"][key]), os.path.join(a.out, "media", mod["special"][key]))
        description = open(os.path.join(HERE, "descriptions", mod["descriptionFile"]), encoding="utf-8").read().strip()
        for v, l in zip(rel["variants"], links):
            # Plain VPK for drag-and-drop onto stable DMM.
            vname = v["vpkPath"].rsplit("/", 1)[-1]
            with zipfile.ZipFile(os.path.join(src_dir, v["filename"])) as z:
                data = z.read(v["vpkPath"])
            with open(os.path.join(a.out, files_rel, vname), "wb") as f:
                f.write(data)
            l["vpk"] = f"./{files_rel}/{vname}"
            l["vpkSize"] = len(data)
            l["vpkSha256"] = hashlib.sha256(data).hexdigest()
        detail = {
            "id": mod["id"], "title": mod["title"], "availability": "available", "isNsfw": mod["isNsfw"],
            "description": description, "descriptionFormat": "markdown", "author": mod.get("author", cfg["author"]),
            "contentType": mod["contentType"], "tags": mod["tags"], "images": [f"../{img_rel}"],
            "homepageUrl": f"{site}/#{mod['id']}", "updatedAt": a.updated_at,
            "release": {
                "id": rel["id"], "contentRevision": rel["contentRevision"], "version": rel["version"],
                "publishedAt": a.updated_at, "changelog": rel["changelog"],
                "artifacts": artifacts, "installation": installation,
            },
        }
        if mod.get("hero"):
            detail["hero"] = mod["hero"]
        write_json(os.path.join(a.out, "mods", f"{mod['id']}.json"), detail)
        items.append({"id": mod["id"], "title": mod["title"], "availability": "available",
                      "isNsfw": mod["isNsfw"], "author": mod.get("author", cfg["author"]), "contentType": mod["contentType"],
                      "tags": mod["tags"], "detailUrl": f"./mods/{mod['id']}.json"})
        page_mods.append({"mod": mod, "img": img_rel, "links": links, "version": rel["version"]})

    snapshot = "snap-" + hashlib.sha256(json.dumps(items, sort_keys=True).encode()
                                        + json.dumps([m["links"] for m in page_mods], sort_keys=True).encode()).hexdigest()[:16]
    write_json(os.path.join(a.out, "catalog.json"), {"snapshotId": snapshot, "items": items})
    open(os.path.join(a.out, ".nojekyll"), "w").close()

    add_link = "deadlock-mod-manager://sources/add?url=" + enc(descriptor_url)
    write_page(os.path.join(a.out, "index.html"), cfg, descriptor_url, add_link, page_mods)
    write_json(os.path.join(a.out, "links.json"), {
        "descriptor": descriptor_url, "addSource": add_link,
        "mods": {m["mod"]["id"]: m["links"] for m in page_mods},
    })
    print(json.dumps({"descriptor": descriptor_url, "origin": origin, "snapshot": snapshot,
                      "mods": [m["mod"]["id"] for m in page_mods]}, indent=2))


def write_page(path, cfg, descriptor_url, add_link, page_mods):
    e = html.escape
    cards = []
    for m in page_mods:
        mod = m["mod"]
        btns = "\n".join(
            f'<a class="btn" href="{e(l["install"])}">Install {e(l["label"])}</a>'
            for l in m["links"])
        zips = "\n".join(
            f'<a class="btn{" primary" if l["default"] or len(m["links"]) == 1 else ""}" href="{e(l["vpk"])}" download>Download {e(l["label"].split(":")[0])} .vpk ({l["vpkSize"] / 1e6:.1f} MB)</a>'
            for l in m["links"])
        desc = open(os.path.join(HERE, "descriptions", mod["descriptionFile"]), encoding="utf-8").read()
        intro = "</p><p>".join(e(x) for x in desc.strip().split("\n\n")[:2]).replace("**", "")
        sp = mod.get("special") or {}
        if sp.get("headerVideo"):
            header = (f'<div class="hero-media"><video src="./media/{e(sp["headerVideo"])}" poster="./media/{e(sp.get("headerPoster", mod["image"]))}" '
                      f'autoplay loop muted playsinline></video>'
                      + (f'<span class="credit">{e(sp["credit"])}</span>' if sp.get("credit") else "") + '</div>')
        else:
            header = f'<img src="./{e(m["img"])}" alt="{e(mod["title"])}" style="object-position: {e(mod.get("imageFocus", "center"))}">'
        if sp.get("glowTitle"):
            gt = sp["glowTitle"]
            font_b64 = base64.b64encode(open(os.path.join(HERE, "media", "fonts", gt["font"]), "rb").read()).decode()
            title_html = (f'<style>@font-face {{ font-family: "GlowTitle"; src: url(data:font/woff2;base64,{font_b64}) format("woff2"); font-display: block; }}</style>'
                          f'<h2 class="glow-h2">{e(gt.get("text", mod["title"]))}</h2>'
                          f'<div class="ver glow-ver">{e(m["version"])}</div>')
        else:
            title_html = f'<h2>{e(mod["title"])} <span class="ver">{e(m["version"])}</span></h2>'
        cards.append(f"""
<section class="card{' special' if sp else ''}" id="{e(mod['id'])}">
  {header}
  <div class="body">
    {title_html}
    <p>{intro}</p>
    {'<p class="hint">Pick one version. Only enable one at a time.</p>' if len(m["links"]) > 1 else ''}
    <h3>Install (normal DMM)</h3>
    <div class="btns">{zips}</div>
    <p class="small">Drag the .vpk onto the DMM window, type a name and press <b>Add</b>.</p>
    <h3>One click (DMM Nightly, or 2.4 and newer)</h3>
    <div class="btns">{btns}</div>
  </div>
</section>""")
    # Browser tools hosted next to the source (folders under docs/ that this script never rewrites).
    tools_html = "".join(f"""
<section class="card" id="tool-{e(tl['id'])}">
  <div class="body">
    <h2>{e(tl['title'])} <span class="ver">tool</span></h2>
    <p>{e(tl['text'])}</p>
    <div class="btns"><a class="btn primary" href="./{e(tl['path'])}">Open {e(tl['title'])}</a></div>
  </div>
</section>""" for tl in cfg.get("tools", []))
    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(cfg['name'])}</title>
<link rel="icon" href="./media/icon.png">
<style>
:root {{ color-scheme: dark; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font: 16px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; background: #0d0b0d; color: #eee; }}
main {{ max-width: 860px; margin: 0 auto; padding: 32px 20px 60px; }}
header {{ display: flex; gap: 16px; align-items: center; }}
header img {{ width: 64px; height: 64px; border-radius: 12px; }}
h1 {{ margin: 0; font-size: 28px; }}
.steps {{ background: #1a1517; border: 1px solid #3a2226; border-radius: 12px; padding: 16px 20px; margin: 24px 0; }}
.steps ol {{ margin: 8px 0 0; padding-left: 20px; }}
.btn {{ display: inline-block; padding: 10px 16px; margin: 4px 6px 4px 0; border-radius: 8px; background: #2a2226;
  color: #fff; text-decoration: none; border: 1px solid #55333a; font-weight: 600; }}
.btn:hover {{ background: #3a2a30; }}
.btn.primary {{ background: #c8182a; border-color: #e0303f; }}
.btn.primary:hover {{ background: #e0303f; }}
.card {{ background: #161214; border: 1px solid #2e2427; border-radius: 14px; overflow: hidden; margin-top: 24px; }}
.card img {{ display: block; width: 100%; max-height: 360px; object-fit: cover; }}
.card .body {{ padding: 18px 20px; }}
.card h2 {{ margin: 0 0 6px; }}
.ver {{ font-size: 14px; color: #c99; font-weight: 500; }}
.hint {{ color: #ccc; margin: 8px 0 4px; }}
h3 {{ font-size: 15px; margin: 16px 0 4px; color: #f2c4c8; }}
.card.special {{ border: 2px solid #ff7417; box-shadow: 0 0 0 4px #2a0a03, 0 0 28px rgba(255, 116, 23, .35); }}
.hero-media {{ position: relative; }}
.hero-media video {{ display: block; width: 100%; aspect-ratio: 16 / 9; object-fit: cover; background: #000; }}
.hero-media .credit {{ position: absolute; right: 10px; top: 8px; font-size: 12px; color: #fff; background: rgba(0,0,0,.6); padding: 2px 8px; border-radius: 6px; }}
.card .glow-h2 {{ margin: 6px 0 0; text-align: center; font: 400 clamp(48px, 11vw, 92px)/1.05 "GlowTitle", Impact, sans-serif;
  letter-spacing: .06em; color: #ffb066; animation: kpulse 3.2s ease-in-out infinite; }}
@keyframes kpulse {{
  0%, 100% {{ text-shadow: 0 0 4px rgba(255, 140, 40, .55), 0 0 14px rgba(255, 110, 20, .30); }}
  50% {{ text-shadow: 0 0 8px rgba(255, 160, 60, .95), 0 0 26px rgba(255, 116, 23, .75), 0 0 52px rgba(255, 90, 10, .45); }}
}}
@media (prefers-reduced-motion: reduce) {{ .card .glow-h2 {{ animation: none; text-shadow: 0 0 6px rgba(255, 140, 40, .7), 0 0 20px rgba(255, 110, 20, .45); }} }}
.glow-ver {{ margin: 0 0 6px; text-align: center; }}
.card.special .btn.primary {{ background: #ff7417; border-color: #ffc93a; color: #2a0a03; }}
.sr {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }}
.small {{ font-size: 13px; color: #aaa; }}
.small a, .steps a:not(.btn) {{ color: #ff8a95; }}
code {{ background: #241c1f; padding: 2px 6px; border-radius: 6px; word-break: break-all; }}
</style>
</head>
<body>
<main>
<header><img src="./media/icon.png" alt=""><div><h1>{e(cfg['name'])}</h1><div class="small">{e(cfg['description'])}</div></div></header>
<div class="steps">
  <strong>How to install</strong>
  <ol>
    <li>Get <a href="https://deadlockmods.app/">Deadlock Mod Manager</a> (DMM).</li>
    <li>Under the mod you want, press <b>Download</b> and drag the .vpk onto the DMM window. Type a name and press <b>Add</b>.</li>
    <li>Only enable one version of a mod at a time.</li>
  </ol>
  <p class="small">On DMM Nightly (or 2.4 and newer once it is out) you can instead <a href="{e(add_link)}">add For friends as a mod source</a> once and use the one-click buttons, and updates arrive automatically. If DMM asks, press <b>Add</b>. Manual: <b>Settings &gt; Mods &gt; Mod sources &gt; Add source</b>, paste <code>{e(descriptor_url)}</code>.</p>
</div>
{''.join(cards) if cards else '<section class="card"><div class="body"><h2>Mods coming soon</h2><p>Nothing here yet. Check back later.</p></div></section>'}
{tools_html}
</main>
</body>
</html>
"""
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)


if __name__ == "__main__":
    main()
