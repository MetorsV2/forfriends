# For friends

MetorS's own Deadlock mods, installable and updatable straight from
[Deadlock Mod Manager](https://deadlockmods.app/) (DMM).

Friends: open https://metorsv2.github.io/For-friends/ and follow the steps there.

## Layout

- `docs/` is the published site (GitHub Pages, `main` branch, `/docs` folder):
  `dmm-source.json` (DMM source descriptor), `catalog.json`, `mods/*.json`,
  `files/<mod>/<version>/*.zip`, `media/`, and `index.html` (friend page with
  the add-source and install buttons).
- `tools/` holds the generator. Never edit `docs/` by hand; rebuild it:

```sh
python3 tools/build_source.py --site-url https://metorsv2.github.io/For-friends \
  --release-root black-flash=/path/to/zips --out docs
```

A mod is only published when it has `"cleared": true` in `tools/mods_config.json`.
Keep source, listing, artifact and component IDs stable. Change `contentRevision`
whenever a mod's files change so DMM offers the update.
