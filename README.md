# OmniChain Control Tower — Supply Chain MCP Server

[![tests](https://github.com/Arpit-Nikhil-Srivastava/omnichain-mcp/actions/workflows/tests.yml/badge.svg)](https://github.com/Arpit-Nikhil-Srivastava/omnichain-mcp/actions/workflows/tests.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![MCP](https://img.shields.io/badge/MCP-20%20tools-6f42c1)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Live demo](https://img.shields.io/badge/live%20demo-open%20dashboard-2ea44f)](https://omnichain-demo.onrender.com)

**▶ Live demo: [omnichain-demo.onrender.com](https://omnichain-demo.onrender.com)**. Click around the full dashboard with made-up data, no sign-up. (Free hosting: if nobody has visited for a while, the first load takes about a minute.)

An MCP (Model Context Protocol) server that gives an AI assistant such as Claude Desktop safe, structured access to a supply chain: supplier performance, cold-chain shipment logs, stock and expiry, warehouse picking, and purchase-order drafting that a human must approve.

The demo company is an Indian food and pharma distributor with two hubs (Nagpur, Gurugram), four suppliers and five products (yogurt, paneer, insulin, basmati rice, makhana). All data is synthetic and generated relative to today, so the planted problems are always live. Need a bigger test? `omnichain-reset --size medium` (60 products) or `--size large` (200 products, 10 hubs) builds a larger business with the same kinds of problems.

```text
You:     "Run the morning control-tower review and fix what needs fixing."
Claude:  get_control_tower_alerts      → 2 critical, 5 high
         audit_shipment_health SHP-501 → logger shows 150 min above 6 °C, peak 8.4 °C → QUARANTINE
         forecast_stockout_and_expiry  → makhana runs out in 2 days, supplier lead time is 5 → CRITICAL
         compare_suppliers_for_sku     → SUP-03 is the only approved makhana supplier
         optimize_batch_pick_route     → 108 m walk vs 124 m S-shape; ORD-904 short by 7 boxes
         draft_purchase_order          → draft saved, manager approval needed (nothing sent)
You:     omnichain-approve approve PO-DRAFT-... --by "Priya"
```

![OmniChain dashboard](docs/dashboard_today.png)

## Quick start

```powershell
git clone https://github.com/Arpit-Nikhil-Srivastava/omnichain-mcp.git
cd omnichain-mcp
py -3.12 -m venv .venv
.venv\Scripts\activate              # macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
omnichain-seed                      # demo business (5 products, 2 hubs)
omnichain-train                     # forecast model, about 20 seconds
omnichain-dashboard                 # opens http://127.0.0.1:8050
```

The first visit asks your role and shows a short menu for it; **Start here** explains the daily routine. To connect Claude Desktop, see [Connect to Claude Desktop](#connect-to-claude-desktop).

**Contents:** [What's inside](#whats-inside) · [Dashboard](#the-dashboard-for-people) · [Architecture](#architecture) · [Tools](#tools) · [Forecasting model](#the-demand-forecasting-model) · [Setup](#setup-on-windows-vs-code) · [Live sales API](#live-sales-api-for-shop-billing-systems) · [Limitations](#limitations)

## What's inside

| | |
|---|---|
| **20 MCP tools** | 19 read-only + 1 guarded write tool, with MCP `readOnlyHint` annotations; every call is logged |
| **2 resources** | `control-tower://alerts` (live ranked alerts) and `control-tower://catalogue` (master data and IDs) |
| **1 prompt** | `daily_briefing`, a ready-made morning review |
| **ML demand model** | A model tournament on 2 years of daily sales with festival effects: tuned gradient-boosted trees, random forest, extra trees and Poisson regression compete; the winner (or an average of the best) is chosen on earlier weeks and judged on later, unseen weeks. Adds an 80% forecast range, data-driven buffer advice and automatic retraining. Scales to 200 products × 10 hubs: successive halving, early stopping and row-sampled forests cut large training from 20+ minutes to under 3 |
| **Optimiser** | Exact shortest pick route (Held-Karp) with a "cold items last" rule |
| **Real-business ready** | Sign-in with roles (warehouse, sales, manager, director, admin), import your own data from Excel or CSV, a management view for owners, a live sales API for shop billing systems, and demo data in three sizes (`--size small / medium / large`) |
| **Day-to-day operations** | Customer orders (take, reserve, pick, dispatch) and returns, live sales, hub-to-hub transfers, stock counting on a phone, write-offs with approval, a weekly purchase plan within a budget, supplier claims, learned delivery times, ABC-XYZ product classes, unusual-sales alerts and forecasts for brand-new products |
| **Visual dashboard** | 29 pages for people: plain-language alerts, receiving trucks on a phone with QR scanning, order promising, what-if simulator, route map, per-hub forecasts and transfers, expiry clearance, warehouse map, supplier trends and monthly reviews, safe approvals with undo, forecast accuracy, activity log, daily report, editable business rules, alerts by desktop pop-up, email and WhatsApp, system health. Guided tour, Ctrl+K search, sortable tables with Excel export, hover meanings for jargon. English/Hindi, light/dark, works on phone, updates live |
| **232 tests** | Unit + end-to-end through the MCP protocol; run on a temp copy, never your real data |

## The dashboard (for people)

```powershell
omnichain-dashboard        # opens http://127.0.0.1:8050 in your browser
```

The AI talks to the MCP server; people use the dashboard. Both read the same data through the same code, so they always agree.

| Page | What it shows |
|---|---|
| **Dashboard** | Five status tiles, a *Needs attention* list with tabs (Act now, Today, Watch, Handled) where each row's ⋮ menu marks it **handled** (it returns tomorrow if the problem is still there) or **snoozes** it to a date, plus side panels for trucks on the road, orders awaiting approval and supplier performance |
| **Shipments** | Filter by on the road, needs attention or arrived. Temperature chart against the safe range, live route weather, what to do. **Record arrival**: count what came, accept it into a free bin of the right kind or keep it in quarantine (accepting a spoiled lot needs a written QA release). Ready-to-send messages to the supplier: late delivery, quality claim, missing units |
| **Route map** | Suppliers, hubs and trucks placed by latitude/longitude, coloured by temperature and lateness, live weather per route |
| **Stock & forecast** | Days of stock left per product, the model's 28-day forecast (switch between all hubs, Nagpur and Gurugram), how far to trust it, stock per hub with transfer suggestions (one click writes the instruction for the warehouse), batches that will expire unsold. **Create purchase order**: a person drafts an order with the same guardrails as the AI, seeing value, approval level and arrival date before saving |
| **What-if simulator** | Slider and presets (Diwali +60%, monsoon −20%…): which products run out and how much more must be ordered |
| **Expiry clearance** | Every batch that will expire before it sells, checked hub by hub, with the best way to save it: discount, move to the other hub, or donate. Shows ₹ saved; one click copies a task list for WhatsApp; each action can be marked done |
| **Warehouse picking** | Floor plan with the optimised walking route drawn in, distance saved vs S-shape, shortfalls. **Print pick list** (bin, batch, tick box, signatures) and **mark as picked**, which takes the units out of stock oldest-first and closes the orders |
| **Suppliers** | A/B/C grades with on-time, full-quantity and kept-cold rates, recent problems, a month-by-month chart with "getting better / worse", and a **Monthly review** to print or send to the supplier (that month vs the one before, what went wrong, what we ask) |
| **Purchase orders** | Orders drafted by the AI or by people, with the facts beside each one: stock now, daily sales, run-out date and whether the order arrives in time. The approver can change the quantity (same guardrails; approval level recalculated). Approve/Reject asks for confirmation, rejecting needs a reason, director-level orders need a director tick, and a decision can be undone for 2 minutes. Approved orders print as a purchase order or go to the supplier as a message. The AI has no tool for this step |
| **Activity log** | Timeline of every AI tool call (including refusals) and every human decision |
| **Daily report** | One printable page: open issues, POs waiting, what was handled and decided today, stock to clear, forecast accuracy. **Copy as message** for the team WhatsApp group |
| **Receive a truck** | Made for a phone. Scan the QR label on the delivery papers (or pick from trucks due), count with big +/− buttons, accept or quarantine, then scan the bin label to confirm where it went. Prints QR labels for incoming trucks and for every bin. Works over plain Wi-Fi: start with `omnichain-dashboard --lan`, then scan the QR shown on the page with a phone |
| **Promise an order** | A customer asks "200 units in Gurugram by Friday?": the answer (yes / yes with a transfer / only if ordered today / part / no), how it was worked out, the earliest date for everything, **Promise and save** (creates the customer order and sets the stock aside) and a ready reply to the customer |
| **Forecast accuracy** | Week by week, units sold vs our forecast vs a 28-day average, from a backtest on weeks the model never saw; per product a trust level and whether the forecast runs high or low. Live tracking saves each day's forecast and compares it with what sells |
| **Management view** | For owners and directors: sales last 30 days (vs previous and vs last year), stock value and days of stock, stock that may expire, products running out, supplier on-time & in-full and forecast error, sales and spend by month, and how much stock smarter buffers would free |
| **Import data** | Bring in your own hubs, bins, products, suppliers, prices, stock and sales from Excel (.xlsx) or CSV. Templates and "download current" for each; loose header matching ("Product Code" = sku_id); every row checked with problems listed by row before anything is written; a backup first, all rows in one transaction; the forecast retrains itself on new sales |
| **Start here** | For new users: a welcome asks your job (owner, warehouse, sales, buying, or everything), then this page shows your daily routine in order, the questions the tool answers for you, and a first-steps checklist. The menu shows only your pages (one click shows all), and every page opens with a short tip: what it is for and how to use it, in English and Hindi |
| **Customer orders** | Take an order (each line checked with order promising; a shortfall is refused unless taken as a back-order), see which open orders the hub can't cover right now, pick on Warehouse picking, dispatch with a vehicle number, print a delivery note, cancel with a reason. **Returns**: goods that can be sold again go back on a shelf as a batch; the rest are written off; a credit note is valued |
| **Live sales** | Bills arrive from shop billing systems through `POST /api/v1/sales` with an API key: stock leaves the hub first-expiring-first and today's sales update at once. Sales by hour, latest bills, products **selling faster than forecast** for the hours passed, and a built-in shop simulator for demos |
| **Transfers** | Suggested transfers with one-click **Send** (freshest batches leave; the sender keeps its oldest), stock on the road counted as arriving everywhere it matters, **Receive** at the other hub with original expiry dates; anything missing is written off as lost in transit |
| **Stock counts** | Cycle counts on a phone: A products, one aisle, 20 random batches or everything. Scan a bin label, type what is on the shelf; small differences are corrected at once, big ones wait for a different person (a manager). Count accuracy per count and overall |
| **Write-offs** | Damaged, expired, warm or lost stock: small write-offs at once, big ones need a manager; one click clears everything expired; shrinkage as a share of cost of goods sold |
| **Weekly purchase plan** | What to order this week for every product within the budget: most urgent and class A first, cut to minimum order or deferred when the money runs out, grouped by supplier with the date trucks *usually* arrive. One click makes the purchase-order drafts (approval as usual) |
| **Supplier claims** | Claims suggested from deliveries that came short, warm or late (with a per-day penalty), raised, sent as a ready email and settled or rejected; plus every supplier's promised vs real delivery time |
| **Product classes** | ABC-XYZ matrix: value moved and how steady sales are, with advice per box. Class A products get a higher in-stock target, class C a lower one |
| **Unusual sales** | Spikes and sales that stopped in the last 14 days (robust statistics, festivals labelled), with a likely reason; a spike can be marked as a one-off so the forecast ignores it |
| **New products** | Add a product and say which existing product it sells like (and how much): it gets a forecast from day one; after two weeks the scale is learned from its own sales |
| **Settings** | The business rules (approval limits, quarantine thresholds, discounts, transfer rules) with safe ranges. Changes apply live to Claude and are logged with the person's name. **Alerts**: desktop pop-ups and email (see below) |
| **System health** | One page that says whether everything works: database check, model age and accuracy, last backup, last AI action and refusals, errors in the last 24 h, email status, disk space and the speed of every page, each with what to do if it isn't OK. **Back up now** button |

**Alerts that reach people.** The dashboard is no use if nobody is looking at it, so it reaches out:

- **Desktop pop-ups**: turn them on from the bell. A Windows notification appears when a new *act now* issue or purchase order shows up, even if the tab is in the background; clicking it opens the right page.
- **WhatsApp** (Settings, Alerts): the same daily summary and instant alerts on WhatsApp, through the Meta WhatsApp Cloud API (a business number) or CallMeBot (free, for testing with your own phone). WhatsApp's API can't post into ordinary groups, so each person on the list gets the message.
- **Email** (Settings, Alerts): a daily summary at a time you choose (act now, today, orders waiting, stock to clear), and an instant email the first time each new *act now* issue appears. One-click presets for Gmail, Outlook and Zoho Mail, a **Send test email** button and a preview. The password stays in `data/email.json` on your computer and is never sent back to the browser or written to the log; use a Gmail *App Password*. Each issue is emailed once (again only if it returns after a week), handled issues are skipped, and failures show on Settings and System health instead of failing silently. For a computer that isn't always on, Windows Task Scheduler can run `python -m omnichain.services.notify --send-digest`.

**Fast and safe to leave running.**

- Every page answers in under 10 ms once warm (it was 110–570 ms): forecasts, the snapshot and plans are cached and the cache key includes the database's change marker, the rules, the drafts and the handled list, so an edit by a person, by Claude or by a script shows up on the very next request. Responses are gzip-compressed and the CSS/JS are cached by the browser until they change.
- SQLite runs in WAL mode with a busy timeout, so the dashboard, Claude and several people can read and write at once (a test fires 36 simultaneous requests). Small JSON files are written atomically with a lock, so two people saving together can't lose each other's change.
- **Automatic daily backup** of the database (SQLite's online backup, safe while in use), purchase orders, activity log, rules and alert settings into `backups/`, keeping the last 14. `python -m omnichain.backup list` / `restore <name>`; a restore first backs up the current state, and the reset command backs up before wiping.
- Unexpected errors are written to `data/errors.log` with the full trace, and the person sees a plain message instead of a blank page.

Switch **EN / हिं** and **light / dark** at the top. The page checks for changes every few seconds, pops up a notice when the AI drafts a purchase order, and shows a banner if it loses the server.

**Looks like the business software ops teams already use.** The layout follows Indian B2B panels such as Zoho Inventory and Shiprocket: a white top bar with the company, search, notifications and your initials; a light side menu grouped into Inbound, Inventory, Purchases and Reports; list pages with status tabs and counts, sortable tables, "Showing x of y" footers and a detail panel; "+ New purchase order" and "Download CSV" at the top right; a ⋮ menu on each row. Colour is kept for status tags only. Text is set in Hind (Indian Type Foundry), which covers English and Hindi with one design and is bundled so it works offline.

**Every message is ready to send.** Wherever a person would write to someone (a late truck, a quality claim, missing units, a transfer, an approved order, the daily update), the dashboard drafts it. Edit it, then copy it or open it in WhatsApp or email.

**Made for first-time users.** The first visit asks your job and trims the menu to your pages; every page opens with a short tip, and a 1-minute guided tour runs from the **?** button. **Ctrl + K** or **/** searches every product, shipment, batch, supplier, order and rule. Dotted words like *OTIF* or *FEFO* show their meaning on hover or keyboard focus. Every table sorts by clicking a column and downloads as a CSV that opens in Excel (₹ and Hindi intact). Everything works with the keyboard alone.

| First visit: pick your job | Start here: your daily routine |
|---|---|
| ![Welcome](docs/dashboard_welcome.png) | ![Start here](docs/dashboard_start.png) |
| **Weekly purchase plan within a budget** | **ABC-XYZ product classes** |
| ![Weekly plan](docs/dashboard_plan.png) | ![Product classes](docs/dashboard_classes.png) |
| **What-if: Diwali rush** | **Route map** |
| ![What-if](docs/dashboard_whatif.png) | ![Route map](docs/dashboard_map.png) |
| **Stock per hub and transfers** | **Warehouse route** |
| ![Stock](docs/dashboard_stock.png) | ![Warehouse](docs/dashboard_warehouse.png) |
| **Expiry clearance** | **Settings (business rules)** |
| ![Clearance](docs/dashboard_clearance.png) | ![Settings](docs/dashboard_settings.png) |

## Architecture

```mermaid
flowchart LR
    A[Claude Desktop / Cursor / MCP Inspector] -- "MCP (stdio or Streamable HTTP)" --> S

    subgraph S[OmniChain MCP server]
      R1[Resources: alerts, catalogue]
      T1[13 read-only tools]
      T2[draft_purchase_order<br/>guarded write]
    end

    S --> SVC[Services: suppliers · shipments · inventory · picking · procurement]
    SVC --> DB[(SQLite: 12 tables)]
    SVC --> ML[Demand model<br/>models/demand_model.joblib]
    SVC --> W[Open-Meteo API<br/>route weather]
    T2 --> D[drafts/PO-*.json]
    H[Human: dashboard or omnichain-approve] --> D
```

MCP code lives only in `server.py`. All logic is in plain Python functions under `services/`, which keeps it testable and reusable.

## Tools

| Tool | What it answers |
|---|---|
| `get_control_tower_alerts` | What needs attention today, ranked CRITICAL / HIGH / MEDIUM |
| `get_supplier_scorecard` | OTIF, on-time %, in-full %, fill rate, cold-chain compliance, grade A/B/C, recent failures, and a month-by-month trend (better / worse / steady) |
| `check_order_promise` | Can N units reach a hub by a date? Available-to-promise from hub stock, a transfer, or a new order, plus the earliest date for the full quantity |
| `compare_suppliers_for_sku` | Which approved supplier to buy from (70 % reliability, 30 % price) |
| `audit_shipment_health` | Is this shipment late or short? Did the cold chain break? Weather risk on the route? What to do? |
| `forecast_stockout_and_expiry` | When will we run out, what will expire unsold (FEFO), how much to reorder and from whom |
| `suggest_stock_transfers` | Which hub is about to run out while the other has spare, how much to move and which batches |
| `suggest_clearance_actions` | Which batches will expire unsold (hub by hub), and whether to discount, move or donate them, with ₹ saved |
| `get_business_rules` | The current approval limits, quarantine rules and other settings people chose (read-only) |
| `list_pending_orders` | Which orders are waiting to be picked, with their lines (optionally per hub) |
| `optimize_batch_pick_route` | FEFO allocation of order lines to bins + shortest walking route, shortfalls reported; no IDs = all pending orders |
| `list_purchase_order_drafts` | Drafts and their approval status |
| `get_forecast_model_info` | How the forecast works and how accurate it was in backtesting |
| `list_customer_orders` | Open and recent customer orders, which ones are late and what the hub can't cover now |
| `get_live_sales_today` | Today's bills from shop billing systems and products selling faster than forecast |
| `get_weekly_purchase_plan` | What to order this week within the budget, by supplier, most urgent and valuable first |
| `get_product_classes` | ABC-XYZ classes, advice and in-stock targets per product |
| `find_unusual_sales` | Sales spikes and products that stopped selling, with likely reasons |
| `get_supplier_delivery_times` | Promised vs real delivery times (average, 9-in-10, share late) |
| `draft_purchase_order` | **Write.** Saves a PO draft for human approval; never sends anything |

## How the logic works

**OTIF** = delivered on or before the expected date **and** received quantity ≥ ordered. Cold-chain compliance is reported separately, plus a "perfect delivery" rate that also requires no quarantine-level excursion.

**Cold chain.** Each cold shipment has data-logger readings every 30 minutes. The verdict is QUARANTINE if the shipment spent more than 60 minutes outside its range or went more than 2 °C past a limit, INSPECT for any shorter excursion, and OK otherwise. Quarantined inbound stock is **excluded** from the stock projection automatically. Both thresholds can be changed on the Settings page.

**Route weather.** For in-transit shipments, live conditions from Open-Meteo at origin, midpoint and destination, flagged for heat ≥ 35 °C, heavy rain or high wind. If the API is unreachable, the audit still returns, with the weather marked unavailable.

**Stock projection.** A day-by-day simulation over 60 days: inbound shipments land on their expected date, forecast demand is served from the batch that expires first, and whatever is left after a batch's expiry date counts as waste. Replenishment uses order-up-to logic: demand for the lead time plus a 7-day review period, plus safety stock, minus stock left when the order would arrive. It is rounded up to the supplier's MOQ and capped at what can sell before expiry.

**Stock transfers.** Network demand is split per hub (a `hub_demand_share` table). A hub with under 4 days of cover asks for stock; the other hub can give only what it holds above 7 days of its own demand, so a transfer never just moves the shortage. The freshest batches are sent (the sender keeps its oldest stock and sells it first) and chilled goods are flagged for a refrigerated truck.

**Expiry clearance.** Each hub is simulated on its own with FEFO (a batch in Nagpur can't serve Gurugram customers unless it is moved), giving the units of every batch still on the shelf at expiry. Three ways out are priced as extra revenue versus doing nothing: *move* to the other hub (simulated there too, net of any of its own stock pushed out), *discount* that batch (each 1% off lifts its sales by the price elasticity; units that would have sold at full price are counted at the discount too, so a discount is only suggested when it still pays), or *donate* what is left. Medicines are never discounted or donated; the option is a supplier return. Selling price = cost + gross margin (a setting).

**Business rules people can change.** Sixteen rules (approval limits, quarantine thresholds, review period, discounts, transfer and weather thresholds) live in one place with safe ranges and cross-checks (for example, the director limit can't exceed the AI's maximum). Overrides are saved to `data/settings.json` and read live by the MCP server, the dashboard and the CLI, so nobody restarts anything. Every change is logged with the person's name. The AI can read the rules (`get_business_rules`) but has no tool to change them.

**Audit trail.** Every MCP tool call, every refusal by a guardrail, every drafted PO and every human decision is appended to `data/activity.jsonl` and shown on the Activity page.

**Pick routing.** The warehouse model has parallel aisles with cross-aisles at the front and back, 2 m between racks and 4 m between aisles. Up to 10 stops are solved exactly with Held-Karp dynamic programming; the tests check it against brute force. Larger waves use nearest neighbour + 2-opt. Ambient stops come before cold-room stops so chilled goods spend the least time outside. Every route is compared with the S-shape route most warehouses use.

**Guardrails on `draft_purchase_order`:**
- The supplier must be approved for that SKU.
- Quantity must be between the supplier's MOQ and 10,000 units (a setting).
- Value must be ≤ ₹25 lakh (a setting).
- A written reason is required.
- No second pending draft is allowed for the same supplier and SKU.
- Drafts above ₹1 lakh (a setting) are marked for director approval.
- The tool warns if a perishable order is larger than what can sell before expiry.

Approval happens only on the dashboard's Purchase orders page or through the `omnichain-approve` CLI, neither of which the AI can reach. On the dashboard every decision is confirmed first, a rejection needs a reason, a director-level approval needs an explicit tick, and the same person can undo a decision for 2 minutes (logged as well).

## Sign-in and roles

Sign-in is off until someone makes the first admin account (Settings, People and sign-in). After that everyone signs in, every action is recorded under the person who did it, and each role can do only its own job:

| Role | Can |
|---|---|
| Warehouse | receive trucks, confirm picks, mark issues handled |
| Sales | + promise orders to customers |
| Manager | + draft and approve purchase orders up to the director limit, change buffers, retrain the forecast |
| Director | + approve orders above the director limit (checked by the server, not just a tick box) |
| Admin | + people, business rules, alerts, data import, backups |

Passwords are stored as salted PBKDF2-SHA256 hashes; sessions are signed, expiring cookies; five wrong passwords lock an account for 10 minutes. Locked out? `python -m omnichain.users reset-password <username>`. `python -m omnichain.users turn-off --yes` switches sign-in off again.

## The demand forecasting model

| | |
|---|---|
| Candidates | Gradient-boosted trees with a Poisson loss (6 settings of learning rate, tree size and number of trees), random forest, extra trees, Poisson regression (one-hot product and weekday + numeric features); plus averages of the best 2 and 3 |
| Features | day of week, weekend, day-of-year (sin/cos), Diwali / Holi / Navratri windows and days-until, sales lags of 28/35/42/364 days, 28-day rolling mean/std (lagged) |
| Horizon | 28 days, direct (every lag ≥ 28 days, so no predictions are fed back in) |
| Choosing | On 3 earlier 4-week windows (validation): pick the single model or average with the lowest WAPE; route a product to its own best model only if it is 10%+ better for it |
| Reporting | On the 3 latest 4-week windows, which played no part in the choice (test) |
| Range | Quantile gradient-boosted trees for the 10th and 90th percentile: an 80% "likely range" per day |
| Buffers | Per product, the spread of the forecast's error over (lead time + days between orders) on the test weeks × the z-score of the target in-stock rate (Settings) = suggested buffer |
| Upkeep | Retrains by itself in the background when there are 7+ days of new sales, or with "Retrain now"; about 20 seconds |

Test-week results from a run on 10 Dec 2026 (numbers shift slightly with the date you seed on):

| Method | WAPE (daily) |
|---|---|
| Gradient-boosted trees (tuned) | 33.5 % |
| **Chosen on validation: average of extra trees + boosted trees + Poisson regression** | **33.7 %** |
| Extra trees | 34.3 % |
| Random forest | 34.4 % |
| Poisson regression | 34.8 % |
| 28-day moving average | 39.2 % |
| Seasonal naive (same weekday last week) | 48.2 % |

The chosen model cuts daily error by 14 % against the moving average, and at the weekly level (what an order depends on) the error is about 6 % against 19 %. Daily sales are generated with deliberate noise (negative binomial), so roughly 30 % daily WAPE is the floor any model can reach on this data; the tournament mostly makes the result robust rather than dramatically lower. The likely range held the actual sales on about 77 % of test days (aim 80 %).

The buffer advice is the practical win: it suggests raising paneer (40 → 68) and makhana (45 → 66), whose forecasts are less certain, and lowering rice (100 → 61) and yogurt (60 → 41), freeing about ₹1 lakh of stock overall at the same 95 % in-stock target.

### Training at scale (60–200 products)

Above 20,000 training rows the tournament switches to a scalable mode, the way big catalogues are trained in practice:

| Technique | What it does |
|---|---|
| Successive halving | All 6 boosted-tree settings are scored on one validation window; only the best half are fitted on the others |
| Early stopping | Boosted trees stop adding trees once a held-out 10% stops improving |
| Row-sampled forests | Each forest tree grows on at most 20,000 sampled rows (bagging on subsamples) |
| Batch prediction | All products are forecast in one pass, cached until the sales history or the model change |
| Incremental refresh | Each product has its own change fingerprint: a live bill for 2 products recalculates only those 2, not all 200 |

On the large demo business (200 products, 10 hubs, 139,000 training rows, a 2-core machine) training takes **about 2 minutes**; the full method had not finished after 20 minutes. Accuracy stays the same: on the medium business the scalable mode scored 35.0 % test-week WAPE against 35.0 % for the full method, in half the time. With many slow-moving products the gain over a 28-day average is smaller (about 5–7 %) than on the 5 fast movers; the honest backtest shows this. After a live bill the dashboard's alerts refresh in about 0.25 s at 200 products (2.4 s before the incremental refresh).

![Backtest](docs/backtest.png)

If the model hasn't been trained, the tools fall back to the moving average and say so in their output.

## Setup on Windows (VS Code)

You need Python 3.11+ (3.12 recommended). Node.js is optional; it's only needed for MCP Inspector.

```powershell
git clone https://github.com/Arpit-Nikhil-Srivastava/omnichain-mcp.git
cd omnichain-mcp
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1          # if blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
python -m pip install --upgrade pip
pip install -e ".[dev]"

omnichain-seed                      # build data\omnichain.db
omnichain-train --plot              # train + backtest -> models\ (takes a few seconds)
pytest                              # 232 tests
omnichain-dashboard                 # visual dashboard in your browser
python examples\demo_walkthrough.py # full demo through MCP, no Claude needed
```

In VS Code, pick the `.venv` interpreter (Ctrl+Shift+P → *Python: Select Interpreter*). The Testing panel picks up the tests, and the Run panel has launch configs for seed, train, the HTTP server and the demo.

### Inspect the tools in a browser

```powershell
npx @modelcontextprotocol/inspector .venv\Scripts\omnichain-mcp.exe
```

### Connect to Claude Desktop

Add the server to Claude Desktop's config file (adjust the paths to your folder; see `claude_desktop_config.example.json`). On older versions it opens from **Settings → Developer → Edit Config** (`%APPDATA%\Claude\claude_desktop_config.json`). Newer Windows versions keep it at `%LOCALAPPDATA%\Claude-Data\<package-id>\claude_desktop_config.json`; add the `mcpServers` block next to the existing settings there.

```json
{
  "mcpServers": {
    "omnichain-control-tower": {
      "command": "C:\\path\\to\\omnichain-mcp\\.venv\\Scripts\\omnichain-mcp.exe",
      "args": [],
      "env": { "OMNICHAIN_HOME": "C:\\path\\to\\omnichain-mcp" }
    }
  }
}
```

Restart Claude Desktop fully. If closing the window leaves it running in the background, end it with `Get-Process *claude* | Stop-Process -Force`. Then check **+ → Plugins → Connectors** for `omnichain-control-tower` and try:

> Check the control tower alerts. Audit any shipment with a cold-chain problem, check stockout risk for the products flagged, plan the pick route for all pending orders, and draft purchase orders for anything critical.

Or pick the **daily_briefing** prompt from the + menu.

### Other ways to run

```powershell
omnichain-mcp --transport streamable-http        # http://127.0.0.1:8000/mcp
docker build -t omnichain-mcp . ; docker run -p 8000:8000 omnichain-mcp
```

#### Public live demo (Render, free)

`render.yaml` and `Dockerfile.demo` put the dashboard online: on [render.com](https://render.com) choose **New → Blueprint** and pick this repository. The image has the demo data and a trained model built in, with "today" fixed to the build date, so every restart starts from the same clean demo. With `OMNICHAIN_PUBLIC_DEMO=1`, sending email or WhatsApp, sign-in setup, imports, backups and retraining are turned off and a notice says so. On the free plan the demo sleeps after 15 minutes without visitors and takes about a minute to wake up.

#### Reset to clean demo data

```powershell
python -m omnichain.reset                  # small: 5 products, 2 hubs (the hand-made scenarios)
python -m omnichain.reset --size medium    # 60 products, 5 hubs
python -m omnichain.reset --size large     # 200 products, 10 hubs, about 145,000 days of product sales
```

Bigger sizes keep every hand-made scenario and add a generated food & grocery catalogue (74 everyday items in regular, premium and economy versions) with realistic long-tail demand, seasons, festivals, eight more hubs and twelve more suppliers. Archives all PO drafts, the activity log and any changed rules (nothing is deleted), regenerates the data relative to today and retrains the model. See [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) for a 1-minute and a 5-minute walkthrough.

## Live sales API (for shop billing systems)

An admin creates a key on the **Live sales** page (shown once, stored only as a salted hash). Each bill:

```bash
curl -X POST http://127.0.0.1:8050/api/v1/sales \
  -H "Authorization: Bearer oc_live_..." -H "Content-Type: application/json" \
  -d '{"bill_id": "NGP-000123", "hub": "Central-Hub", "lines": [{"sku_id": "SKU-GRAIN-04", "qty": 2}]}'
```

A list of up to 100 bills is accepted too. A bill sent twice is counted once (bill + product). Forecasts are made from complete days only, so today's partial sales don't disturb them; the Live sales page compares them with the forecast for the hours passed instead.

## Settings (environment variables)

| Variable | Default | Use |
|---|---|---|
| `OMNICHAIN_HOME` | project folder | where `data/`, `drafts/`, `models/` live |
| `OMNICHAIN_DB` | `<home>/data/omnichain.db` | point at another database |
| `OMNICHAIN_TODAY` | real date | freeze "today" (YYYY-MM-DD) for a repeatable demo |
| `OMNICHAIN_OFFLINE` | unset | `1` skips weather calls |

Business rules (approval limits, quarantine thresholds, discounts…) are changed on the dashboard's **Settings** page; their defaults and the warehouse layout are in `src/omnichain/config.py`.

## Project structure

```text
omnichain-mcp/
├── src/omnichain/
│   ├── server.py            MCP server: tools, resources, prompt (only MCP code)
│   ├── config.py            paths + business thresholds
│   ├── db.py                SQLite schema (26 tables, foreign keys, CHECK constraints)
│   ├── seed.py              synthetic data with planted scenarios
│   ├── seed_scale.py        medium / large demo businesses (60 or 200 products)
│   ├── calendar_india.py    festival dates (shared by data generator and model)
│   ├── approve.py           human approval CLI
│   ├── reset.py             one-command reset to clean demo data (backs up first)
│   ├── backup.py            daily backups, list, restore
│   ├── cache.py             shared cache keyed on data changes
│   ├── safe_io.py           atomic, locked JSON writes
│   ├── dashboard/           web dashboard: app.py, ops_api.py, humanize.py, static/ (HTML, CSS, app.js, ops.js)
│   ├── forecasting/         features.py · models.py (candidates) · train.py (tournament) · predict.py · hubs.py · accuracy.py · auto.py (retraining)
│   └── services/            suppliers · shipments · weather · inventory · transfers · clearance · picking · procurement · settings · activity · alerts · tasks · receiving · notify (email) · whatsapp · promise · users (sign-in) · importer · management · health · custorders · returns · pos (live sales) · transfer_runs · counts · writeoffs · weekly_plan · claims · leadtimes · classes · anomalies · newproducts
├── tests/                   232 tests (temp DB, frozen date, mocked weather)
├── examples/demo_walkthrough.py
├── docs/                    screenshots, backtest chart, demo script
├── .github/workflows/       tests + lint on every push (Ubuntu and Windows)
├── CHANGELOG.md             what changed in each version
├── LICENSE                  MIT
├── THIRD_PARTY_NOTICES.md   bundled fonts and QR libraries
├── Dockerfile               MCP server over HTTP
├── Dockerfile.demo          public dashboard demo (with render.yaml)
└── pyproject.toml
```

## Design decisions

- **Per-hub demand is forecast top-down.** The model forecasts the network (more data, steadier); each hub gets the share of sales it actually served over the last 12 weeks (recent weeks weigh more). Tested on the last 12 weeks, it cut the hub-level error for insulin from 17% to 3% (its demand moved towards Gurugram), and stays close to the plan where nothing changed.
- **Promises are available-to-promise, not just stock on hand.** Open customer orders, the regular customers' forecast sales and the hub's buffer are taken out first, so promising one big customer never quietly empties the shelf for everyone else.

- **OTIF includes "in full".** It needs received vs ordered quantity, so shipments record both.
- **A supplier–SKU catalogue.** It prevents nonsense POs and holds price, MOQ and lead time per supplier.
- **Velocity and safety stock live on the SKU, not on each batch.** Demand comes from the trained model, not a fixed number.
- **Time-series logger readings instead of a single peak value.** This is what makes the "minutes outside range" rule possible.
- **Real route optimisation with a measured saving.** Distance is calculated and compared against a baseline.
- **Tests run on a temporary database with a frozen date.** Running tests never wipes your data.
- **Built on MCP Python SDK 2.x (`MCPServer`).** Tools carry read-only/write annotations.

## Limitations

- All data is synthetic. Model accuracy reflects the generator, not a real business. The point is the pipeline: features, honest backtest, baselines, fallback.
- The live sales API is plain HTTP on your own computer; put it behind https before exposing it to the internet.
- Replenishment is planned network-wide (both hubs together); the hub-by-hub view is used for transfers and expiry clearance.
- The clearance discount model uses one price elasticity for all products, a simplification you can tune on Settings.
- Email alerts and the daily backup run while the dashboard is running (or from Task Scheduler); there is no separate always-on service.
- With `--lan` and sign-in off, anyone on the same Wi-Fi can open the dashboard: turn on sign-in first. Camera scanning needs https or localhost, so over Wi-Fi the phone takes a photo of the QR code instead (same result).
- Sign-in is local to the dashboard (no single sign-on); the MCP server trusts the local Claude Desktop that starts it.
- Weather uses current conditions at three points, not a forecast along the actual road route.
- The pick-route tool is read-only: it doesn't reserve stock or change order status.

## License

MIT, see [LICENSE](LICENSE). Bundled fonts and QR libraries keep their own licenses: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). All company names, people and numbers in the demo data are made up.
