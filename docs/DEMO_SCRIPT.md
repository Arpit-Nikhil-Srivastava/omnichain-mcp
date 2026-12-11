# OmniChain demo script

## Before you start (2 minutes)

1. Open VS Code in the project folder and run:
   ```powershell
   python -m omnichain.reset
   omnichain-dashboard
   ```
2. Open Claude Desktop. Check **+ → Plugins → Connectors → omnichain-control-tower** is on.
3. Put the dashboard on the left half of the screen and Claude Desktop on the right (**Win + ←**, **Win + →**). Zoom the dashboard to 80% (**Ctrl + −** twice).

---

## The 1-minute version (recruiters, friends, a quick LinkedIn video)

| Do | Say |
|---|---|
| Show the **Today** page | "This is a control tower for a food and pharma distributor. It watches suppliers, chilled shipments, stock and warehouse orders, and explains problems in plain English." |
| Point at the red **yogurt** alert | "This yogurt shipment got too warm in the truck, so the system says keep it aside and claim from the supplier." |
| In Claude, type: *Check the control tower alerts and draft purchase orders for anything critical.* | "An AI assistant works on the same data through 10 tools I built. It finds the problem and drafts a purchase order." |
| Dashboard → **Purchase orders** → **Approve** | "But the AI can't spend money. Only a person can approve the order, here." |
| Leave the dashboard open while Claude works | "The page updates live and pops up when the AI drafts an order." |
| In Claude, ask: *Which PO drafts are approved, and who approved them?* | "The AI can read my decision, but it can never make it. AI does the work, a human keeps control." |

---

## The 5-minute version (PM interviews, FIC review)

**1. The problem (Today page), 30 sec**
"Supply chain teams juggle supplier reliability, cold-chain breaks, expiring stock and picking. The data is spread across systems, so problems are found late. I built one place where both a person and an AI assistant can see and act on all of it."

**2. Cold chain (Shipments → SHP-501), 45 sec**
- Point at the temperature chart: "Safe range is 2 to 6 °C. It hit 8.4 °C for 150 minutes."
- "The rule: more than 60 minutes outside, or 2 °C over the limit, means quarantine. A 30-minute blip, like the paneer below, only needs a quality check."
- "Live weather on the route was normal, so it was the truck's cooling, not the weather."

**3. Forecasting (Stock & forecast → Makhana), 60 sec**
- "Grey is real sales; teal after Today is my trained model's forecast. It learns weekly patterns and festivals like Diwali and Navratri."
- "In backtesting it's about 12% more accurate than a simple 28-day average, and much better around festivals."
- "Makhana runs out in 2 days but the only supplier needs 5. The system flags that the gap can't be closed by ordering alone."
- Open yogurt: "Batch BAT-101 will expire before it sells, about ₹15,000 of waste. That's a markdown decision for today."

**4. Warehouse (Warehouse picking), 45 sec**
- "The route is mathematically optimal for this layout: 108 m, about 13% shorter than the S-route most warehouses walk."
- "Chilled aisles are picked last so cold items spend the least time outside."
- Untick Hotel Raj Palace: "Hold the order we can't fill and the walk drops to 80 m."

**4b. What-if and transfers, 45 sec**
- What-if simulator → click **Diwali rush +60%**: "Four of five products would be at risk and we'd need about ₹11 lakh more stock. Planners see that before the festival, not after."
- Stock & forecast → Fresh Paneer → *Stock in each hub*: "Gurugram has no paneer while Nagpur has spare. Before ordering more, the system suggests moving 37 units in a refrigerated truck."

**4c. Expiry clearance and rules, 45 sec**
- Expiry clearance: "About 59 cases of yogurt will expire before they sell, worth about ₹62,000. The system checks each hub separately and prices three options: 30% off in Nagpur, move 14 cases from Gurugram to Nagpur, and donate the 5 that can't be saved. Together that saves about ₹39,000." Click **Copy task list**: "One click gives the warehouse a WhatsApp-ready list."
- Settings: "These are the AI's guardrails: approval limits, quarantine rules, discounts. People change them, with a safe range and their name in the log. The AI can read them but can't change them." (Optional: set *Quarantine after this long too warm* to 200 minutes, save, and show that the SHP-501 card changes from quarantine to inspect. Then press *Reset all to defaults*.)

**4d. People do the work here too, 45 sec**
- Today: click **Handled** on the late yogurt shipment, type "Called transporter, arriving tomorrow". "The issue leaves the list, but comes back tomorrow if the truck still hasn't arrived, so nothing is forgotten."
- Shipments → SHP-501 → **Raise quality claim**: "The message to the supplier is already written, with the logger numbers. One click to WhatsApp."
- Shipments → SHP-505 → **Record arrival**, 118 units: "It goes straight into a free cold-room bin as a new batch, and the forecast updates."
- Purchase orders: point at the facts row. "The approver sees stock, daily sales and whether this order arrives in time. For makhana it arrives a day late, so the screen says so."

**4f. Sales and the warehouse floor, 60 sec**
- **Promise an order**: Basmati rice, 100 units, Gurugram, in 4 days. "A salesperson asks before saying yes. Gurugram has 35 free; the rest comes from Nagpur's spare stock. Promise and save sets it aside and it appears on the pick list." Then try 300: "Only part by that date, and here is the earliest date for all of it, with a reply to the customer ready."
- **Receive a truck** (on a phone if you can, `omnichain-dashboard --lan`): scan or pick SHP-505, count 118, scan the bin. "The warehouse lead does this at the dock, not at a desk."
- **Suppliers**: point at "Getting worse" on Western Agro and open **Monthly review**. "This is the supplier call, prepared."
- **Forecast accuracy**: "Our weekly forecast is off by about 10%, the simple average by 19%. Per product it says whether to trust it and whether it runs low."

**4g. Ready for a real business, 60 sec**
- **Management view**: "The owner's page: sales, stock value, what may expire, supplier service, forecast error. And smarter buffers would free about ₹1 lakh of stock."
- **Forecast accuracy → How the forecast is made**: "Nine algorithms and settings compete; the choice is made on earlier weeks and judged on later ones it never saw. It retrains itself when new sales come in."
- **Stock & forecast → Paneer**: point at the shaded likely range and the suggested buffer. "It says raise paneer's buffer from 40 to 68, because its forecast is less certain."
- **Import data**: "A real distributor uploads their Excel: products, suppliers, prices, stock, sales. Every row is checked first, and a backup is made."
- **Settings → People and sign-in**: "Turn on sign-in, give the warehouse lead a Warehouse role: he can receive trucks but can't approve orders. A manager can't approve above ₹1 lakh; only a director can."

**4e. It reaches people and keeps itself healthy, 30 sec**
- Click the bell → **Turn on desktop pop-ups** (allow it once). "If Claude drafts an order or a new critical issue appears, a Windows pop-up shows even if nobody is looking at this tab."
- Settings → Alerts → **Preview daily email**: "Every morning at 8:30 the team gets this in their inbox, and each new critical issue is emailed once. The password never leaves this computer."
- Reports → **System health**: "Database, model, backups, the AI's last action, errors, speed. Every page answers in under 10 ms, it backs itself up daily, and if something breaks it says what to do."

**5. The AI with guardrails (Claude + Purchase orders), 90 sec**
- In Claude: *Check the control tower alerts and draft purchase orders for anything critical.*
- "The AI reads alerts, compares suppliers on reliability and price, sizes the order, and drafts it with a reason."
- Approve it on the dashboard. A confirm window appears; for the makhana order you must tick "director authority". Show the **Undo** button in the pop-up.
- In Claude: *Draft another purchase order for 167 Roasted Makhana from SUP-03.* It gets refused.
- "Guardrails: it can't order from an unapproved supplier, can't exceed limits, can't double-order, and can't approve anything. Orders above ₹1 lakh need a director."

- Open the **Activity log**: "Every tool the AI used, every refusal, every human decision, with time and name. That's the audit trail a real company would need."

**6. Close, 15 sec**
"AI handles the analysis and paperwork in seconds. People keep the decisions. That's the product principle I designed around."

---

### 4h. Running the business day to day (round 13, 2 minutes)

1. **Dashboard → Operations strip**: open orders, transfers on the road, approvals waiting, unusual sales, claims to raise, bills today.
2. **Live sales → Start shop simulator**: bills arrive every 4 seconds; stock and today's sales update; products selling faster than forecast are flagged.
3. **Weekly purchase plan**: everything that needs ordering, fitted into the budget (most urgent and class A first) → *Create purchase-order drafts*.
4. **Product classes**: click the AX box: the most valuable, steady products get a 98% in-stock target.
5. **Stock counts → Start a count → One aisle**: type a different number: small differences are fixed at once, big ones wait for a manager.
6. **Supplier claims**: short and warm deliveries become money to claim, with a ready email.
7. Say: "With `python -m omnichain.reset --size large` the same tool runs 200 products across 10 hubs; training takes about 2 minutes."

## Questions you may get

**Why MCP?** It's a standard way for any AI assistant to discover and use tools safely. I write the tools once and Claude, Cursor or a custom agent can use them. The read-only tools are labelled so the client knows which actions are safe.

**Is the data real?** No, it's synthetic but realistic: two years of daily sales with festival effects, six months of supplier history, and temperature logs every 30 minutes. The point is the pipeline. Swapping in real ERP or warehouse data only changes the data layer.

**How do you know the forecast is good?** Rolling backtest: the model is trained only on data before each forecast date and compared with two simple baselines on what actually sold. The metric is WAPE, which handles low-volume days better than MAPE.

**What went wrong while building it?** During testing, the AI itself noticed it could approve the same order twice, because approved orders weren't counted as incoming stock. I fixed it so approved POs count as stock on the way and duplicates are blocked, and added tests so it can't come back.

**What would you build next?** Sign-in with real manager and director roles, per-product price elasticity learned from past promotions, a faster-supplier option for emergencies, and WhatsApp alerts next to the email and desktop alerts it already has.

**How would a new user learn it?** A one-minute tour starts on the first visit, Ctrl + K finds anything, and dotted words like OTIF or FEFO explain themselves on hover.

**Who are the users and what are the success metrics?** Control-tower analyst, warehouse lead, procurement manager. Metrics: OTIF %, ₹ of stock wasted, days out of stock, metres walked per order, and time from alert to decision.

**Can non-English users use it?** Yes: one click switches the whole dashboard, including the plain-language alerts and actions, to Hindi.
