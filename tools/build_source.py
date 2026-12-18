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
import hashlib
import html
import json
import os
import shutil
import uuid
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

CATEGORY = {"skins": "Skins", "gameplay": "Gameplay Modifications", "hud": "HUD", "models": "Model Replacement",
            "music": "Music", "maps": "Maps", "ability-sounds": "Abilities", "weapon-sounds": "Weapons",
            "voice-lines": "VOs", "kill-sounds": "Killsounds", "killstreak-music": "Killstreak Music",
            "other": "Other/Misc"}
FIXED_TIME = (2026, 1, 1, 0, 0, 0)


def make_bundle(dst, src_zip, vpk_path, mod, variant, author, description, image_url, page_url, multi):
    """DMM 'Open export file' bundle (deadlock-mod-interchange v1), works on stable DMM 2.3."""
    short = variant["label"].split(":")[0]
    name = f"{mod['title']} ({short})" if multi else mod["title"]
    local_id = "local-" + str(uuid.uuid5(uuid.NAMESPACE_URL, f"metors-mods/{mod['id']}/{variant['id']}"))
    folder = "".join(ch for ch in name if ch not in '<>:"/\\|?*').strip() + " - DMM bundle"
    with zipfile.ZipFile(src_zip) as z:
        vpk = z.read(vpk_path)
    file_rel = f"files/0001-{mod['id']}/{vpk_path}"
    manifest = {
        "format": "deadlock-mod-interchange", "version": 1, "createdAt": "2026-01-01T00:00:00Z",
        "source": {"manager": author}, "contents": ["mods"],
        "mods": [{
            "key": f"local:{mod['id']}-{variant['id']}", "name": name, "enabled": True, "order": 0,
            "origin": {"provider": "local", "localId": local_id},
            "author": author, "description": description,
            "category": CATEGORY.get(mod["contentType"], "Other/Misc"),
            "hero": mod["hero"].replace("-", " ").title() if mod.get("hero") else None,
            "thumbnailUrl": image_url, "link": page_url, "nsfw": mod["isNsfw"],
            "files": [{"name": vpk_path.rsplit("/", 1)[-1], "path": file_rel,
                       "sha256": hashlib.sha256(vpk).hexdigest(), "size": len(vpk), "selected": True}],
        }],
        "profiles": [], "crosshairs": [], "warnings": [],
    }
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr(zipfile.ZipInfo(f"{folder}/mod-interchange.json", FIXED_TIME),
                   json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", zipfile.ZIP_DEFLATED)
        z.writestr(zipfile.ZipInfo(f"{folder}/{file_rel}", FIXED_TIME), vpk, zipfile.ZIP_DEFLATED)
    return folder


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
        description = open(os.path.join(HERE, "descriptions", mod["descriptionFile"]), encoding="utf-8").read().strip()
        author = mod.get("author", cfg["author"])
        for v, l in zip(rel["variants"], links):
            bname = v["filename"][:-4] + "_dmm_bundle.zip"
            bdst = os.path.join(a.out, files_rel, bname)
            l["bundleFolder"] = make_bundle(bdst, os.path.join(src_dir, v["filename"]), v["vpkPath"], mod, v, author,
                                            description, f"{site}/{img_rel}", f"{site}/#{mod['id']}",
                                            len(rel["variants"]) > 1)
            l["bundle"] = f"./{files_rel}/{bname}"
            l["bundleSize"] = os.path.getsize(bdst)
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
            f'<a class="btn{" primary" if l["default"] or len(m["links"]) == 1 else ""}" href="{e(l["install"])}">Install {e(l["label"])}</a>'
            for l in m["links"])
        zips = "\n".join(
            f'<a class="btn" href="{e(l["bundle"])}">Download {e(l["label"].split(":")[0])} ({l["bundleSize"] / 1e6:.1f} MB)</a>'
            for l in m["links"])
        desc = open(os.path.join(HERE, "descriptions", mod["descriptionFile"]), encoding="utf-8").read()
        intro = "</p><p>".join(e(x) for x in desc.strip().split("\n\n")[:2]).replace("**", "")
        cards.append(f"""
<section class="card" id="{e(mod['id'])}">
  <img src="./{e(m['img'])}" alt="{e(mod['title'])}" style="object-position: {e(mod.get('imageFocus', 'center'))}">
  <div class="body">
    <h2>{e(mod['title'])} <span class="ver">{e(m['version'])}</span></h2>
    <p>{intro}</p>
    {'<p class="hint">Pick one version. Only enable one at a time.</p>' if len(m["links"]) > 1 else ''}
    <h3>DMM Nightly or 2.4+: one click</h3>
    <div class="btns">{btns}</div>
    <h3>Normal (stable) DMM</h3>
    <div class="btns">{zips}</div>
    <p class="small">Unzip the download. In DMM go to <b>My Mods</b>, open the <b>Add mods</b> menu, choose <b>Open export file…</b> and pick <code>mod-interchange.json</code> inside the unzipped folder, then press Import.</p>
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
    <li>Get <a href="https://deadlockmods.app/">Deadlock Mod Manager</a> and open it once. One-click installs and automatic updates need DMM 2.4 or newer. Until 2.4 is out, switch DMM to the Nightly channel (<b>Settings &gt; Application &gt; Update Channel &gt; Nightly</b>, restart DMM), or use the <b>Normal DMM</b> download under each mod instead.</li>
    <li>Add the mod source (one time only, updates then come in by themselves):<br><a class="btn primary" href="{e(add_link)}">Add {e(cfg['name'])} to DMM</a><br>Your browser asks to open Deadlock Mod Manager; allow it, then press <b>Add</b> in DMM.</li>
    <li>Click an <b>Install</b> button below. DMM downloads and installs it.</li>
  </ol>
  <p class="small">Buttons do nothing? In DMM open <b>Settings &gt; Mods &gt; Mod sources &gt; Add source</b> and paste <code>{e(descriptor_url)}</code>, then pick {e(cfg['name'])} in the Mods store.</p>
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
