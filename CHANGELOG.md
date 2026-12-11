# Changelog

## 1.0.1 — December 2026

- Public live demo: `render.yaml` + `Dockerfile.demo` deploy the dashboard to Render's free plan in one click.
- Public demo mode (`OMNICHAIN_PUBLIC_DEMO=1`): email, WhatsApp, sign-in setup, imports, backups and retraining are off, and a notice tells visitors the data is made up and resets on its own.
- `omnichain-dashboard --host` to choose the address to listen on (for servers).

## 1.0.0 — December 2026 (first complete release)

**For new users**
- Welcome screen asks your role (owner, warehouse, sales, buyer) and shows a short menu for it; "Show all pages" opens everything.
- "Start here" page with common questions and the next step to try.
- Every page opens with a one-line tip on what it is for and how to use it (can be turned off).
- Full Hindi mode, including the explanations the server writes (weekly plan, live sales, claims, product classes, unusual sales).

**Daily operations**
- Customer orders and returns, live sales from shop billing (API keys), stock transfers between hubs, cycle counts with a second-person approval, write-offs.
- Weekly purchase plan that fits a budget, supplier claims (short, late, too warm), delivery times learned from real trucks.
- ABC-XYZ product classes with per-class stock targets, unusual-sales alerts, and forecasts for brand-new products borrowed from a similar one.

**Scale and speed**
- Demo data in three sizes (`omnichain-reset --size small|medium|large`, up to 200 products, 10 hubs, 16 suppliers).
- Training scales to large data (successive halving, early stopping, sampled forests): about 2 minutes for ~140k rows.
- One forecast pass for every product, cached until sales change; dashboard refresh after a bill in about 0.25 s.
- Backups above 20 MB are compressed.

**Repository**
- MIT license, notices for the bundled fonts and QR libraries, and an ignore list that keeps your data, passwords, API keys and backups out of the repository.
- Tests and lint run automatically on every push (Ubuntu with Python 3.11 and 3.12, Windows with 3.12).
- README with quick start, badges and new screenshots.

**Earlier rounds (0.x)**
- MCP server with 20 tools, dashboard with route map, warehouse pick routes, expiry clearance, what-if scenarios, business-rule settings, user roles, alerts, reports and backups.
