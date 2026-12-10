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

## Vercel

[vercel.json](../../vercel.json) at the repository root is ready. Nothing is linked or deployed. Import the repository in the Vercel dashboard and leave every setting at its default, including Root Directory (the repository root): the file sets them.

| setting | value in `vercel.json` |
| --- | --- |
| Framework | `vite` |
| Install command | `npm ci --prefix web` (the locked versions) |
| Build command | `npm run build --prefix web` (type check, then build) |
| Output directory | `web/dist` |
| Environment variables | none needed |

- It is one static site, not a "services" project. Vercel's import suggested a Python service with every request routed to it, because `requirements.txt` sits at the root. That Python is the offline pipeline that writes the JSON. It serves no requests, so that config would have published nothing. If a backend is ever added, revisit this.
- Leave `BASE_PATH` unset, as for Cloudflare.
- Vercel reads the Node version from `engines` in `web/package.json`.
- The page has one view and no client-side router, so no rewrite is needed.
- Importing the repository normally deploys every push to the default branch, and creates a public preview URL for every other branch. Import it only when the questions above are settled.
- `tests/test_repo_setup.py` checks that the file still builds only `web/` and has no rewrites, services or functions.

## GitHub Pages

[.github/workflows/pages.yml](../../.github/workflows/pages.yml) is ready and **off**. It has no push trigger, and both jobs are skipped unless the repository variable `PAGES_ENABLED` is `true`. The three steps to switch it on are at the top of the file. It builds with `BASE_PATH` taken from the Pages settings.

## What has and has not been checked

- Checked on this machine: a copy holding only the files Git tracks (plus the new files of this change that Git does not ignore) installs with `npm ci` and builds; the build with a sub-folder base path loads its data, map and cards in a browser.
- Not checked: the workflow has never run, and no Cloudflare build has been tried. The action versions are the newest releases listed on 2026-12-09.
- `data/raw/` and `data/clean/` are not in Git, and the build does not need them: it reads only `web/public/`.
