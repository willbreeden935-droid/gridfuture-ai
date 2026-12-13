# Deployment

## Where it runs

| Piece | Host | Cost | How it updates |
|---|---|---|---|
| Public website (all pages, precomputed data) | GitHub Pages, https://willbreeden935-droid.github.io/gridfuture-ai/ | $0 | `.github/workflows/pages.yml` publishes `web/` on every push to `main` |
| Live API (custom simulations, non-precomputed views, `/api/v1/*`) | Render free web service, https://gridfuture-ai.onrender.com | $0 | Render redeploys on push to `main` (Docker) |
| Keep-alive ping | GitHub Actions cron every 10 minutes | $0 (public repo) | `.github/workflows/keepalive.yml` |
| Tests | GitHub Actions | $0 | `.github/workflows/tests.yml` on every push |

The Pages site reads JSON from `web/sapi/`. Anything not precomputed is fetched from Render (CORS allows only the Pages origin). A toast tells visitors when the live engine is waking up.

## Local development

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt pytest ruff
gunzip -k data/gridfuture.duckdb.gz
python -m gridfuture.api            # http://127.0.0.1:8050  (owner mode: API docs at /api/docs)
python -m pytest -q tests            # tests
python -I scripts/build_static.py web/sapi   # rebuild the precomputed JSON for GitHub Pages
```

## Updating the large-load data
1. Edit `data/largeload/ercot_inventory.json` (every project needs at least one evidence entry; tests enforce the schema).
2. Add a dated entry to `data/largeload/revisions.json` with the project's previous stage under `before`.
3. Run the tests and `scripts/build_static.py`, then commit and push.

## Maintenance notes
- GitHub disables scheduled workflows after 60 days without repository activity; any commit re-enables them.
- Render's free instance has 512 MB RAM; the large-load model adds a few MB.
- Operating cost today: $0/month. Optional always-on Render instance: $7-25/month (not purchased).
