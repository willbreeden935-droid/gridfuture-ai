# API and credential setup

**Nothing is required to run the site or the large-load module.** Everything shown publicly uses public data with no keys. The credentials below unlock automated updates. Put them in `.env` (copy `.env.example`) on your own computer, or in GitHub repository secrets for scheduled jobs. Never put them in frontend JavaScript.

| Variable | Needed for | Free? | How to get it |
|---|---|---|---|
| `SEC_USER_AGENT` | SEC EDGAR APIs (filings, company facts). SEC asks automated clients to identify themselves as "Name email". | Yes | No registration; set it to your name and a contact email. Fair-access limit: 10 requests/second. https://www.sec.gov/search-filings/edgar-application-programming-interfaces |
| `EIA_API_KEY` | EIA Open Data API (direct EIA-930, forecasts) instead of the PUDL mirror | Yes | Register at https://www.eia.gov/opendata/register.php |
| `GRID_STATUS_API_KEY` | Grid Status hosted API (ISO load, queue data) | Free tier | https://www.gridstatus.io/api |
| `ERCOT_API_USERNAME`, `ERCOT_API_PASSWORD`, `ERCOT_API_SUBSCRIPTION_KEY` | ERCOT Public API (load, forecasts) | Yes | Register at https://apiexplorer.ercot.com/ |
| `CENSUS_API_KEY` | Census county economic indicators | Yes | https://api.census.gov/data/key_signup.html |
| `ANTHROPIC_API_KEY` | Optional: research assistant and document extraction on your own machine | Paid per use | https://console.anthropic.com/ |
| `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | Optional future Postgres store | Free tier | https://supabase.com/ |

No key is needed for: the Federal Register API (https://www.federalregister.gov/developers/documentation/api/v1), GDELT, PUDL's public S3 bucket, ERCOT document downloads, or Natural Earth.

## Optional paid integrations (not purchased)
- Render always-on instance (no cold starts): $7/month (0.5 CPU, 512 MB) or $25/month (1 CPU, 2 GB), render.com/pricing, checked 2026-12-13.
- Commercial data-centre databases (Cleanview paid plan, DC Byte, datacenterHawk): pricing not public.
- Anthropic API for document extraction: pay per token.
