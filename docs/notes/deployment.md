# Publishing the page (prepared, not done)

2026-12-09. Nothing has been deployed. The page is static: `npm run build` in `web/` writes everything to `web/dist/`, and any static host can serve that folder. There is no server code, no database, no secret and no request to another site.

## Decide before publishing

- **NSO's terms of reuse are not checked** ([data_sources.md](../data_sources.md)). The price histories of all 22 units are in a public file of the built site.
- The map boundaries are under the Open Database License, which asks for attribution and share-alike. Read it.
- The event notes are still marked as proposed text.
- The page does not update itself. After NSO publishes November it still says "not scored": the export cannot score yet, and it refuses a newer price table.
- If the GitHub repository is public, the price file is already readable there, deployed or not.

## Base path

The default is `./`: links are relative, so the build works from any folder. A host that needs an absolute path sets `BASE_PATH` before the build:

```powershell
$env:BASE_PATH = "/trade-shock-monitor-mongolia/"
npm run build
npm run preview                # keep the variable set, or the preview looks for the files in the wrong place
Remove-Item Env:BASE_PATH
```

(In Git Bash a value starting with `/` is rewritten into a Windows path. Use PowerShell, or set `MSYS_NO_PATHCONV=1`.)

## Cloudflare Pages

Connect the Git repository in the Cloudflare dashboard and set:

| setting | value |
| --- | --- |
| Root directory | `web` |
| Build command | `npm run build` |
| Build output directory | `dist` |
| Environment variables | none needed |

- Leave `BASE_PATH` unset: the site is served from the root of its own address.
- Vite needs Node `^20.19.0` or `>=22.12.0`. The build image's default was 22.23.4 when checked (2026-12-09, [build image page](https://developers.cloudflare.com/pages/configuration/build-image/)). If it changes, set the variable `NODE_VERSION`.
- Connecting a repository normally deploys on every push. Connect it only when you want that.

## GitHub Pages

[.github/workflows/pages.yml](../../.github/workflows/pages.yml) is ready and **off**. It has no push trigger, and both jobs are skipped unless the repository variable `PAGES_ENABLED` is `true`. The three steps to switch it on are at the top of the file. It builds with `BASE_PATH` taken from the Pages settings.

## What has and has not been checked

- Checked on this machine: a copy holding only the files Git tracks (plus the new files of this change that Git does not ignore) installs with `npm ci` and builds; the build with a sub-folder base path loads its data, map and cards in a browser.
- Not checked: the workflow has never run, and no Cloudflare build has been tried. The action versions are the newest releases listed on 2026-12-09.
- `data/raw/` and `data/clean/` are not in Git, and the build does not need them: it reads only `web/public/`.
