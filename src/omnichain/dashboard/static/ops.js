/* OmniChain, round 13: day-to-day operations pages.
   Customer orders & returns, live sales, transfers, stock counts, write-offs,
   weekly purchase plan, supplier claims, product classes (ABC-XYZ), unusual sales
   and new products. Uses the helpers in app.js (api, post, modal, toast, t, ...). */

Object.assign(I18N.en, {

  "wp.why": "runs out in {d} days; {u} units left when a truck arrives", "wp.whyLater": "{u} units left when a truck arrives",
  "wp.deferWhy": "needs {n}; {l} of the budget is left", "wp.warn": "{n} product(s) that will run out before a truck can arrive did not fit the budget. Raise the budget or approve them separately.",
  "wp.rule": "Order of priority: urgency (critical, then high), then product class (A, B, C), then days until stockout. Lines that don't fit are cut to the minimum order, or deferred.",
  "lv.rule": "Selling fast = at least {r}× the forecast for the part of the day that has passed (shops open {o}:00–{c}:00) and at least {m} units.",
  "cl.whyShort": "{n} of {o} units missing", "cl.whyLate": "{d} day(s) late: {p}% of the delivery's value", "cl.whyWarm": "the logger shows the lot got too warm",
  "cl.v.reliable": "reliable", "cl.v.sometimes": "sometimes late", "cl.v.often": "often late",
  "cl.ltExplain": "Learned from deliveries in the last 180 days, dispatch to arrival. “9 in 10 within” = 9 of 10 trucks arrived within this many days.",
  "pc.rules": "A = first 80% of value moved in 26 weeks, B = next 15%, C = the rest. X: weekly sales vary by up to 25% of the average, Y: up to 50%, Z: more, or no sales in many weeks.",
  "pc.adv.AX": "Most valuable and steady: automate reordering, keep tight buffers.", "pc.adv.AY": "Valuable, some swings: review the forecast every week.",
  "pc.adv.AZ": "Valuable but erratic: talk to the biggest customers, plan with them.", "pc.adv.BX": "Steady: automate reordering.",
  "pc.adv.BY": "Normal care: the weekly plan is enough.", "pc.adv.BZ": "Erratic: keep a little more buffer, or order to customer demand.",
  "pc.adv.CX": "Low value, steady: order in bigger, less frequent lots.", "pc.adv.CY": "Low value: review monthly.",
  "pc.adv.CZ": "Low value and erratic: order only against customer orders, or consider delisting.",
  "un.why.spike": "One big order, a local event, or a typing mistake?", "un.why.spike_fest": "Festival shopping",
  "un.why.stopped": "Empty shelf, delisted, or the billing feed stopped?", "un.why.stopped_empty": "No stock left: these are lost sales.",
  "un.why.stopped_stock": "Stock is there, so it isn't an empty shelf: check the listing and the billing feed.",
  "un.method": "Each of the last {d} days vs the {b} days before it (weekday pattern removed), using the median and a robust spread; flagged when {z}+ spreads above normal, or {s}+ days with no sales for a product that normally sells 2.5+ a day.",
  "nav.custorders": "Customer orders", "nav.live": "Live sales", "nav.transfers": "Transfers", "nav.counts": "Stock counts",
  "nav.writeoffs": "Write-offs", "nav.plan": "Weekly purchase plan", "nav.claims": "Supplier claims",
  "nav.classes": "Product classes", "nav.unusual": "Unusual sales", "nav.newprod": "New products", "grp.planning": "Planning",
  "page.custorders": "Customer orders", "page.live": "Live sales", "page.transfers": "Transfers between hubs", "page.counts": "Stock counts",
  "page.writeoffs": "Write-offs", "page.plan": "Weekly purchase plan", "page.claims": "Supplier claims",
  "page.classes": "Product classes (ABC-XYZ)", "page.unusual": "Unusual sales", "page.newprod": "New products",
  "st.on": "On", "st.off": "Off", "st.g.operations": "Day-to-day operations",
  "r.USE_CLASS_SERVICE_LEVELS": "Different in-stock targets for A, B and C products", "r.USE_CLASS_SERVICE_LEVELS.h": "Protect the products that matter most: A products get a higher target, C products a lower one (Product classes page).",
  "r.CLASS_A_EXTRA_PCT": "A products: raise the target by", "r.CLASS_A_EXTRA_PCT.h": "Added to the in-stock target for the most valuable products.",
  "r.CLASS_C_LESS_PCT": "C products: lower the target by", "r.CLASS_C_LESS_PCT.h": "Taken off the target for the least valuable products, which frees money.",
  "r.PLAN_WITH_REAL_LEAD_TIMES": "Buffers also cover late trucks", "r.PLAN_WITH_REAL_LEAD_TIMES.h": "Uses how much each supplier's real delivery times vary, learned from past deliveries.",
  "r.WEEKLY_BUDGET_INR": "Weekly purchase budget", "r.WEEKLY_BUDGET_INR.h": "The weekly purchase plan fits its orders into this amount, most urgent first.",
  "r.COUNT_AUTO_ACCEPT_INR": "Count differences fixed at once up to", "r.COUNT_AUTO_ACCEPT_INR.h": "A stock count difference worth more than this waits for a manager.",
  "r.WRITEOFF_APPROVAL_INR": "Write-offs need a manager above", "r.WRITEOFF_APPROVAL_INR.h": "Smaller write-offs are done at once; bigger ones wait for a manager's approval.",
  "r.LATE_PENALTY_PCT_PER_DAY": "Late-delivery penalty per day", "r.LATE_PENALTY_PCT_PER_DAY.h": "Supplier claims for late trucks: this share of the delivery's value per day late (at most 10%).",
  "r.UNUSUAL_SALES_Z": "Unusual sales sensitivity", "r.UNUSUAL_SALES_Z.h": "Lower finds more unusual days; higher only the extreme ones. 4 is a good start.",
  "op.by": "by {n}", "op.all": "All", "op.hub": "Hub", "op.product": "Product", "op.qty": "Units", "op.customer": "Customer", "op.status": "Status",
  "op.value": "Value", "op.date": "Date", "op.when": "When", "op.who": "Who", "op.reason": "Reason", "op.note": "Note (optional)", "op.save": "Save",
  "op.none": "Nothing here yet.", "op.open": "Open", "op.saved": "Saved", "op.noRole": "Your role can't do this.",
  "op.strip": "Operations", "op.s.orders": "Customer orders open", "op.s.late": "{n} late", "op.s.dispatch": "{n} ready to dispatch",
  "op.s.road": "Transfers on the road", "op.s.approvals": "Waiting for a manager", "op.s.unusual": "Unusual sales days",
  "op.s.claims": "Claims to raise", "op.s.bills": "Bills today", "op.s.size": "{p} products · {h} hubs",
  // customer orders
  "co.tab.open": "Open", "co.tab.shipped": "Shipped", "co.tab.returns": "Returns", "co.new": "New order", "co.ret": "Record a return",
  "co.k.open": "Open orders", "co.k.value": "Open value", "co.k.late": "Late", "co.k.short": "Can't ship now",
  "co.th.order": "Order", "co.th.need": "Needed by", "co.th.lines": "Products", "co.s.PENDING": "To pick", "co.s.PICKED": "Picked",
  "co.s.SHIPPED": "Shipped", "co.short": "short {n}", "co.late": "late", "co.pick": "Pick", "co.dispatch": "Dispatch", "co.cancel": "Cancel",
  "co.note": "Delivery note", "co.vehicle": "Vehicle number (optional)", "co.dispatched": "Dispatched {o}", "co.cancelWhy": "Why is it cancelled?",
  "co.cancelled": "{o} cancelled", "co.need": "Needed by", "co.addLine": "Add a product", "co.lines": "Products and units",
  "co.made": "Order {o} saved. Stock is reserved for it.", "co.backorder": "Take it anyway as a back-order (the shortfall is recorded)",
  "co.howTitle": "How an order moves", "co.how": "To pick → picked on Warehouse picking → dispatched here. Open orders reserve their stock in order promising.",
  "co.dnTitle": "Delivery note {o}", "co.signature": "Received in good condition (name, signature, date)",
  "rt.reason.DAMAGED": "Damaged", "rt.reason.EXPIRED": "Expired", "rt.reason.WRONG_ITEM": "Wrong item", "rt.reason.NOT_NEEDED": "Not needed",
  "rt.reason.QUALITY": "Quality problem", "rt.reason.TEMPERATURE": "Arrived warm", "rt.resell": "Can be sold again", "rt.writeoff": "Write off",
  "rt.order": "Order number (optional)", "rt.expiry": "Expiry on the pack (optional)", "rt.made": "Return {r} recorded: credit {v}",
  "rt.k.units": "Units returned (90 days)", "rt.k.credit": "Credit notes", "rt.k.resold": "Back on the shelf", "rt.th.cond": "Goes to",
  // live sales
  "lv.k.bills": "Bills today", "lv.k.units": "Units sold", "lv.k.value": "Sales today", "lv.k.short": "Couldn't sell (no stock)",
  "lv.k.day": "Shop day passed", "lv.closed": "Closed", "lv.closedH": "Bills now are compared with the whole day's forecast", "lv.fast": "Selling faster than forecast", "lv.fastH": "{u} sold so far vs about {e} expected by now ({r}×). Check stock and order today if needed.",
  "lv.byHour": "Units sold by hour", "lv.products": "Products sold today", "lv.th.fc": "Forecast today", "lv.th.exp": "Expected by now",
  "lv.feed": "Latest bills", "lv.sim": "Start shop simulator", "lv.simStop": "Stop simulator", "lv.simH": "For demos: sends a few random bills every 4 seconds, as if shops were selling.",
  "lv.connect": "Connect a billing system", "lv.connectH": "A shop's billing software can send each bill here the moment it is printed. Stock and today's sales update at once.",
  "lv.keys": "API keys", "lv.newKey": "Create a key", "lv.keyName": "Name (the shop or system using it)", "lv.keyShown": "Copy this key now. It won't be shown again.",
  "lv.keyOff": "Turn off", "lv.lastUsed": "last used {t}", "lv.never": "never used", "lv.empty": "No bills yet today. Start the shop simulator or connect a billing system.",
  "lv.adminOnly": "An admin creates API keys.",
  // transfers
  "tf.sug": "Suggested transfers", "tf.sugH": "A hub running low gets spare stock from another hub; the sending hub keeps enough for itself.",
  "tf.send": "Send", "tf.road": "On the road", "tf.receive": "Receive", "tf.history": "Recent transfers", "tf.new": "New transfer",
  "tf.from": "From hub", "tf.to": "To hub", "tf.sent": "{id} sent: {q} units, arrives {d}", "tf.got": "Received {id}", "tf.arrives": "arrives {d}",
  "tf.cold": "Needs a refrigerated truck", "tf.received": "How many units arrived?", "tf.missingH": "Anything missing is written off as lost in transit.",
  "tf.coverNow": "{h} has {n} days of stock", "tf.after": "after: {n} days", "tf.noneSug": "No hub needs stock from another right now.",
  "tf.s.IN_TRANSIT": "On the road", "tf.s.RECEIVED": "Received", "tf.lateC": "late",
  // counts
  "cn.start": "Start a count", "cn.scope.A": "A products (most valuable)", "cn.scope.aisle": "One aisle", "cn.scope.random": "20 random batches",
  "cn.scope.all": "Everything in the hub", "cn.aisle": "Aisle number", "cn.list": "Counts", "cn.accuracy": "Count accuracy",
  "cn.accH": "Batches whose count matched the books. 98%+ is good.", "cn.progress": "{c} of {n} counted", "cn.bin": "Bin", "cn.books": "Books say",
  "cn.counted": "Counted", "cn.diff": "Difference", "cn.s.TODO": "To count", "cn.s.MATCH": "Matches", "cn.s.ADJUSTED": "Corrected",
  "cn.s.NEEDS_APPROVAL": "Needs a manager", "cn.s.REJECTED": "Recount", "cn.accept": "Accept", "cn.recount": "Recount", "cn.close": "Close the count",
  "cn.scan": "Scan a bin label", "cn.how": "Walk the list bin by bin. Type what is on the shelf; small differences (up to {v}) are corrected at once, bigger ones wait for a manager.",
  "cn.back": "All counts", "cn.closed": "Closed", "cn.notOnList": "Bin {b} has nothing on this count.",
  // write-offs
  "wo.k.month": "Written off this month", "wo.k.shrink": "Shrinkage", "wo.k.shrinkH": "of the cost of goods sold this month",
  "wo.k.pending": "Waiting for a manager", "wo.k.expired": "Expired on the shelf", "wo.new": "Write off stock", "wo.expiredAll": "Write off all expired",
  "wo.batch": "Batch (scan or type, e.g. BAT-108)", "wo.r.DAMAGED": "Damaged", "wo.r.EXPIRED": "Expired", "wo.r.TEMPERATURE": "Got too warm",
  "wo.r.LOST": "Lost / missing", "wo.r.QUALITY": "Quality problem", "wo.r.RETURNED": "Customer return", "wo.approve": "Approve", "wo.reject": "Reject",
  "wo.done": "Written off: {v}", "wo.waiting": "Sent for approval: {v} is above {l}", "wo.s.PENDING": "Waiting", "wo.s.DONE": "Done", "wo.s.REJECTED": "Rejected",
  "wo.byReason": "This month by reason", "wo.history": "Write-offs (90 days)",
  // weekly plan
  "wp.budget": "Budget this week", "wp.recalc": "Recalculate", "wp.k.planned": "Planned", "wp.k.needed": "Everything suggested would cost",
  "wp.k.lines": "Products to order", "wp.k.deferred": "Deferred", "wp.create": "Create purchase-order drafts", "wp.created": "{n} drafts created. They wait for approval on Purchase orders.",
  "wp.arrives": "usually arrives {d}", "wp.promised": "promised {p} days, really about {r}", "wp.cut": "cut to minimum order (was {q})",
  "wp.deferredT": "Deferred to next week", "wp.skipped": "Already waiting for approval", "wp.empty": "Nothing needs ordering this week.",
  "wp.th.class": "Class", "wp.th.why": "Why",
  // claims
  "cl.k.sug": "Could be claimed (90 days)", "cl.k.sugN": "from {n} deliveries", "cl.k.open": "Claimed, not yet paid", "cl.k.got": "Recovered this year",
  "cl.sugT": "Suggested claims", "cl.raise": "Raise claim", "cl.claims": "Claims", "cl.sent": "Mark sent", "cl.settle": "Settled",
  "cl.rejectB": "Rejected", "cl.amountGot": "Amount the supplier credited (₹)", "cl.kind.SHORT": "Short delivery", "cl.kind.TEMPERATURE": "Got too warm",
  "cl.kind.LATE": "Late delivery", "cl.kind.DAMAGED": "Damaged", "cl.s.OPEN": "Open", "cl.s.SENT": "Sent", "cl.s.SETTLED": "Settled", "cl.s.REJECTED": "Rejected",
  "cl.email": "Claim email", "cl.raised": "Claim {c} raised", "cl.delivery": "Real delivery times (last 180 days)",
  "cl.th.promised": "Promised", "cl.th.avg": "Really, on average", "cl.th.p90": "9 in 10 within", "cl.th.late": "Late",
  "su.realTimes": "Promised {p} days · really {a} on average · 9 in 10 within {q} days · {l}% late",
  // classes
  "pc.intro": "A, B, C: how much value each product moves (A = the products making up 80% of value). X, Y, Z: how steady its weekly sales are. Click a box to see its products.",
  "pc.targets": "In-stock targets used for buffers", "pc.targetsOff": "Class targets are off: every product uses {v}%.", "pc.th.cv": "Weekly swing",
  "pc.th.class": "Class", "pc.th.value": "Value moved (26 weeks)", "pc.th.share": "Share", "pc.th.advice": "What to do", "pc.products": "{n} products", "pc.product1": "1 product",
  "pc.ofValue": "{v}% of value", "pc.clear": "Show all",
  // unusual
  "un.intro": "Each of the last {d} days is compared with the 4 weeks before it. Spikes teach the forecast the wrong thing; sales that stop often mean an empty shelf or a broken billing feed.",
  "un.spike": "Spike", "un.stopped": "Sales stopped", "un.festival": "Festival", "un.oneOff": "Treat as one-off", "un.undo": "Count it again",
  "un.oneOffDone": "The forecast now uses the normal value for that day", "un.units": "{u} sold vs about {n} normally", "un.stoppedT": "Nothing sold for {d} days (normally about {n} a day)",
  "un.k.spikes": "Spikes", "un.k.stopped": "Sales stopped", "un.none": "Nothing unusual in the last {d} days.", "un.isOneOff": "marked as one-off",
  "un.stock": "{n} in stock now",
  // new products
  "nw.intro": "A product with under 8 weeks of sales borrows the forecast of a similar product × a scale. After 2 weeks of sales the scale is learned; after 8 weeks and a retrain it gets its own forecast.",
  "nw.add": "Add a new product", "nw.like": "Set similar product", "nw.likeT": "Forecast {p} like…", "nw.scale": "Scale (%)", "nw.scaleH": "60 means it sells 60% as much.",
  "nw.days": "Days of sales", "nw.method": "Forecast", "nw.m.like_product": "borrowed", "nw.m.ml_model": "own model", "nw.m.moving_average_28d": "28-day average",
  "nw.m.none": "none yet", "nw.learned": "learned from its sales", "nw.set": "set by a person", "nw.perDay": "per day next week", "nw.suggest": "Similar: {x}",
  "nw.code": "Product code (e.g. SKU-GHEE-11)", "nw.name": "Name", "nw.cat": "Category", "nw.storage": "Storage", "nw.cold": "Cold", "nw.ambient": "Ambient",
  "nw.tmin": "Lowest °C", "nw.tmax": "Highest °C", "nw.shelf": "Shelf life (days)", "nw.safety": "Safety stock (units)", "nw.supplier": "Supplier",
  "nw.cost": "Cost per unit (₹)", "nw.moq": "Minimum order", "nw.lead": "Delivery time (days)", "nw.added": "{p} added", "nw.remove": "Stop borrowing",
  "nw.none": "Every product has enough history for its own forecast. Add a new product to see how a launch is forecast.",
});

Object.assign(I18N.hi, {

  "wp.why": "{d} दिन में ख़त्म; ट्रक आने तक {u} यूनिट बचेंगी", "wp.whyLater": "ट्रक आने तक {u} यूनिट बचेंगी",
  "wp.deferWhy": "{n} चाहिए; बजट में {l} बचा है", "wp.warn": "{n} प्रोडक्ट जो ट्रक आने से पहले ख़त्म होंगे, बजट में नहीं आए। बजट बढ़ाएँ या इन्हें अलग से मंज़ूर करें।",
  "wp.rule": "प्राथमिकता का क्रम: ज़रूरत (गंभीर, फिर ऊँची), फिर प्रोडक्ट श्रेणी (A, B, C), फिर ख़त्म होने तक के दिन। जो लाइन नहीं समाती, वह न्यूनतम ऑर्डर तक घटती है या टलती है।",
  "lv.rule": "तेज़ बिक्री = दिन के बीते हिस्से के अनुमान का कम से कम {r}× (दुकानें {o}:00–{c}:00 खुली) और कम से कम {m} यूनिट।",
  "cl.whyShort": "{o} में से {n} यूनिट कम", "cl.whyLate": "{d} दिन देर: डिलीवरी की क़ीमत का {p}%", "cl.whyWarm": "लॉगर दिखाता है कि माल ज़्यादा गर्म हुआ",
  "cl.v.reliable": "भरोसेमंद", "cl.v.sometimes": "कभी-कभी देर", "cl.v.often": "अक्सर देर",
  "cl.ltExplain": "पिछले 180 दिनों की डिलीवरी से सीखा, भेजने से पहुँचने तक। “10 में 9 इतने में” = 10 में से 9 ट्रक इतने दिनों में पहुँचे।",
  "pc.rules": "A = 26 हफ़्तों में चली क़ीमत का पहला 80%, B = अगला 15%, C = बाक़ी। X: हफ़्ते की बिक्री औसत से 25% तक बदलती है, Y: 50% तक, Z: उससे ज़्यादा, या कई हफ़्ते बिक्री नहीं।",
  "pc.adv.AX": "सबसे क़ीमती और स्थिर: दोबारा ऑर्डर अपने-आप करें, बफ़र कम रखें।", "pc.adv.AY": "क़ीमती, कुछ उतार-चढ़ाव: हर हफ़्ते अनुमान देखें।",
  "pc.adv.AZ": "क़ीमती पर बेतरतीब: सबसे बड़े ग्राहकों से बात करके योजना बनाएँ।", "pc.adv.BX": "स्थिर: दोबारा ऑर्डर अपने-आप करें।",
  "pc.adv.BY": "सामान्य ध्यान: साप्ताहिक योजना काफ़ी है।", "pc.adv.BZ": "बेतरतीब: थोड़ा ज़्यादा बफ़र रखें, या ग्राहक ऑर्डर पर मँगाएँ।",
  "pc.adv.CX": "कम क़ीमत, स्थिर: बड़े और कम बार ऑर्डर करें।", "pc.adv.CY": "कम क़ीमत: महीने में एक बार देखें।",
  "pc.adv.CZ": "कम क़ीमत और बेतरतीब: सिर्फ़ ग्राहक ऑर्डर पर मँगाएँ, या बंद करने पर सोचें।",
  "un.why.spike": "एक बड़ा ऑर्डर, कोई स्थानीय आयोजन, या टाइपिंग की ग़लती?", "un.why.spike_fest": "त्योहार की ख़रीदारी",
  "un.why.stopped": "ख़ाली शेल्फ़, प्रोडक्ट हटाया गया, या बिलिंग फ़ीड बंद?", "un.why.stopped_empty": "स्टॉक ख़त्म: ये खोई हुई बिक्री है।",
  "un.why.stopped_stock": "स्टॉक मौजूद है, तो शेल्फ़ ख़ाली नहीं: लिस्टिंग और बिलिंग फ़ीड जाँचें।",
  "un.method": "पिछले {d} दिनों का हर दिन उससे पहले के {b} दिनों से मिलाया (हफ़्ते के दिन का असर हटाकर), मीडियन और मज़बूत फैलाव से; सामान्य से {z}+ फैलाव ऊपर हो, या रोज़ 2.5+ बिकने वाला प्रोडक्ट {s}+ दिन न बिके, तो चिह्नित।",
  "nav.custorders": "ग्राहक ऑर्डर", "nav.live": "लाइव बिक्री", "nav.transfers": "ट्रांसफ़र", "nav.counts": "स्टॉक गिनती",
  "nav.writeoffs": "राइट-ऑफ़", "nav.plan": "साप्ताहिक ख़रीद योजना", "nav.claims": "सप्लायर क्लेम",
  "nav.classes": "प्रोडक्ट श्रेणियाँ", "nav.unusual": "असामान्य बिक्री", "nav.newprod": "नए प्रोडक्ट", "grp.planning": "योजना",
  "page.custorders": "ग्राहक ऑर्डर", "page.live": "लाइव बिक्री", "page.transfers": "हबों के बीच ट्रांसफ़र", "page.counts": "स्टॉक गिनती",
  "page.writeoffs": "राइट-ऑफ़", "page.plan": "साप्ताहिक ख़रीद योजना", "page.claims": "सप्लायर क्लेम",
  "page.classes": "प्रोडक्ट श्रेणियाँ (ABC-XYZ)", "page.unusual": "असामान्य बिक्री", "page.newprod": "नए प्रोडक्ट",
  "st.on": "चालू", "st.off": "बंद", "st.g.operations": "रोज़ का काम",
  "r.USE_CLASS_SERVICE_LEVELS": "A, B, C प्रोडक्ट के लिए अलग इन-स्टॉक लक्ष्य", "r.USE_CLASS_SERVICE_LEVELS.h": "सबसे ज़रूरी प्रोडक्ट बचाएँ: A का लक्ष्य ऊँचा, C का कम (प्रोडक्ट श्रेणियाँ पेज)।",
  "r.CLASS_A_EXTRA_PCT": "A प्रोडक्ट: लक्ष्य इतना बढ़ाएँ", "r.CLASS_A_EXTRA_PCT.h": "सबसे क़ीमती प्रोडक्ट के इन-स्टॉक लक्ष्य में जोड़ा जाता है।",
  "r.CLASS_C_LESS_PCT": "C प्रोडक्ट: लक्ष्य इतना घटाएँ", "r.CLASS_C_LESS_PCT.h": "सबसे कम क़ीमती प्रोडक्ट के लक्ष्य से घटाया जाता है, जिससे पैसा बचता है।",
  "r.PLAN_WITH_REAL_LEAD_TIMES": "बफ़र देर से आने वाले ट्रकों को भी ढके", "r.PLAN_WITH_REAL_LEAD_TIMES.h": "हर सप्लायर की असली डिलीवरी में कितना फ़र्क़ आता है, पिछली डिलीवरी से सीखा गया।",
  "r.WEEKLY_BUDGET_INR": "साप्ताहिक ख़रीद बजट", "r.WEEKLY_BUDGET_INR.h": "साप्ताहिक योजना अपने ऑर्डर इसी रक़म में रखती है, सबसे ज़रूरी पहले।",
  "r.COUNT_AUTO_ACCEPT_INR": "गिनती का फ़र्क़ तुरंत ठीक, इतने तक", "r.COUNT_AUTO_ACCEPT_INR.h": "इससे ज़्यादा क़ीमत का फ़र्क़ मैनेजर की मंज़ूरी का इंतज़ार करता है।",
  "r.WRITEOFF_APPROVAL_INR": "इससे ऊपर राइट-ऑफ़ पर मैनेजर चाहिए", "r.WRITEOFF_APPROVAL_INR.h": "छोटे राइट-ऑफ़ तुरंत होते हैं; बड़े मैनेजर की मंज़ूरी के बाद।",
  "r.LATE_PENALTY_PCT_PER_DAY": "देर से डिलीवरी का रोज़ का जुर्माना", "r.LATE_PENALTY_PCT_PER_DAY.h": "देर से आए ट्रक पर क्लेम: हर दिन की देरी पर डिलीवरी की क़ीमत का इतना हिस्सा (अधिकतम 10%)।",
  "r.UNUSUAL_SALES_Z": "असामान्य बिक्री की संवेदनशीलता", "r.UNUSUAL_SALES_Z.h": "कम रखने पर ज़्यादा दिन मिलते हैं; ज़्यादा रखने पर सिर्फ़ बहुत अलग दिन। 4 अच्छी शुरुआत है।",
  "op.by": "{n} द्वारा", "op.all": "सभी", "op.hub": "हब", "op.product": "प्रोडक्ट", "op.qty": "यूनिट", "op.customer": "ग्राहक", "op.status": "स्थिति",
  "op.value": "क़ीमत", "op.date": "तारीख़", "op.when": "कब", "op.who": "किसने", "op.reason": "कारण", "op.note": "नोट (वैकल्पिक)", "op.save": "सेव करें",
  "op.none": "अभी यहाँ कुछ नहीं है।", "op.open": "खोलें", "op.saved": "सेव हो गया", "op.noRole": "आपकी भूमिका यह नहीं कर सकती।",
  "op.strip": "रोज़ का काम", "op.s.orders": "खुले ग्राहक ऑर्डर", "op.s.late": "{n} देर से", "op.s.dispatch": "{n} भेजने को तैयार",
  "op.s.road": "रास्ते में ट्रांसफ़र", "op.s.approvals": "मैनेजर की मंज़ूरी बाक़ी", "op.s.unusual": "असामान्य बिक्री वाले दिन",
  "op.s.claims": "उठाने लायक़ क्लेम", "op.s.bills": "आज के बिल", "op.s.size": "{p} प्रोडक्ट · {h} हब",
  "co.tab.open": "खुले", "co.tab.shipped": "भेजे गए", "co.tab.returns": "वापसी", "co.new": "नया ऑर्डर", "co.ret": "वापसी दर्ज करें",
  "co.k.open": "खुले ऑर्डर", "co.k.value": "खुले ऑर्डर की क़ीमत", "co.k.late": "देर से", "co.k.short": "अभी नहीं भेज सकते",
  "co.th.order": "ऑर्डर", "co.th.need": "कब तक चाहिए", "co.th.lines": "प्रोडक्ट", "co.s.PENDING": "उठाना है", "co.s.PICKED": "उठा लिया",
  "co.s.SHIPPED": "भेज दिया", "co.short": "{n} कम", "co.late": "देर", "co.pick": "उठाएँ", "co.dispatch": "भेजें", "co.cancel": "रद्द करें",
  "co.note": "डिलीवरी नोट", "co.vehicle": "गाड़ी नंबर (वैकल्पिक)", "co.dispatched": "{o} भेज दिया", "co.cancelWhy": "ऑर्डर क्यों रद्द हुआ?",
  "co.cancelled": "{o} रद्द", "co.need": "कब तक चाहिए", "co.addLine": "प्रोडक्ट जोड़ें", "co.lines": "प्रोडक्ट और यूनिट",
  "co.made": "ऑर्डर {o} सेव हुआ। इसके लिए स्टॉक रिज़र्व है।", "co.backorder": "फिर भी बैक-ऑर्डर के रूप में लें (कमी दर्ज होगी)",
  "co.howTitle": "ऑर्डर कैसे आगे बढ़ता है", "co.how": "उठाना है → वेयरहाउस पिकिंग पर उठाया → यहाँ से भेजा। खुले ऑर्डर ऑर्डर-वादे में अपना स्टॉक रिज़र्व रखते हैं।",
  "co.dnTitle": "डिलीवरी नोट {o}", "co.signature": "सही हालत में मिला (नाम, हस्ताक्षर, तारीख़)",
  "rt.reason.DAMAGED": "टूटा-फूटा", "rt.reason.EXPIRED": "एक्सपायर", "rt.reason.WRONG_ITEM": "ग़लत सामान", "rt.reason.NOT_NEEDED": "ज़रूरत नहीं",
  "rt.reason.QUALITY": "क्वालिटी की समस्या", "rt.reason.TEMPERATURE": "गर्म पहुँचा", "rt.resell": "फिर बेचा जा सकता है", "rt.writeoff": "राइट-ऑफ़",
  "rt.order": "ऑर्डर नंबर (वैकल्पिक)", "rt.expiry": "पैक पर एक्सपायरी (वैकल्पिक)", "rt.made": "वापसी {r} दर्ज: क्रेडिट {v}",
  "rt.k.units": "लौटी यूनिट (90 दिन)", "rt.k.credit": "क्रेडिट नोट", "rt.k.resold": "वापस शेल्फ़ पर", "rt.th.cond": "कहाँ गया",
  "lv.k.bills": "आज के बिल", "lv.k.units": "बिकी यूनिट", "lv.k.value": "आज की बिक्री", "lv.k.short": "नहीं बिका (स्टॉक नहीं)",
  "lv.k.day": "दुकान का दिन बीता", "lv.closed": "बंद", "lv.closedH": "अभी के बिल पूरे दिन के अनुमान से मिलाए जाते हैं", "lv.fast": "अनुमान से तेज़ बिक रहा है", "lv.fastH": "अब तक {u} बिके, अनुमान था लगभग {e} ({r}×)। स्टॉक देखें और ज़रूरत हो तो आज ऑर्डर करें।",
  "lv.byHour": "घंटे के हिसाब से बिकी यूनिट", "lv.products": "आज बिके प्रोडक्ट", "lv.th.fc": "आज का अनुमान", "lv.th.exp": "अब तक अपेक्षित",
  "lv.feed": "ताज़ा बिल", "lv.sim": "दुकान सिम्युलेटर चालू करें", "lv.simStop": "सिम्युलेटर बंद करें", "lv.simH": "डेमो के लिए: हर 4 सेकंड कुछ रैंडम बिल भेजता है, जैसे दुकानें बेच रही हों।",
  "lv.connect": "बिलिंग सिस्टम जोड़ें", "lv.connectH": "दुकान का बिलिंग सॉफ़्टवेयर हर बिल छपते ही यहाँ भेज सकता है। स्टॉक और आज की बिक्री तुरंत बदलती है।",
  "lv.keys": "API कुंजियाँ", "lv.newKey": "कुंजी बनाएँ", "lv.keyName": "नाम (कौन सी दुकान या सिस्टम)", "lv.keyShown": "यह कुंजी अभी कॉपी करें। यह दोबारा नहीं दिखेगी।",
  "lv.keyOff": "बंद करें", "lv.lastUsed": "आख़िरी बार {t}", "lv.never": "कभी इस्तेमाल नहीं", "lv.empty": "आज अभी कोई बिल नहीं। सिम्युलेटर चालू करें या बिलिंग सिस्टम जोड़ें।",
  "lv.adminOnly": "API कुंजी एडमिन बनाते हैं।",
  "tf.sug": "सुझाए गए ट्रांसफ़र", "tf.sugH": "कम स्टॉक वाले हब को दूसरे हब का फ़ालतू स्टॉक मिलता है; भेजने वाला हब अपने लिए काफ़ी रखता है।",
  "tf.send": "भेजें", "tf.road": "रास्ते में", "tf.receive": "प्राप्त करें", "tf.history": "हाल के ट्रांसफ़र", "tf.new": "नया ट्रांसफ़र",
  "tf.from": "किस हब से", "tf.to": "किस हब को", "tf.sent": "{id} भेजा: {q} यूनिट, {d} पहुँचेगा", "tf.got": "{id} प्राप्त", "tf.arrives": "{d} पहुँचेगा",
  "tf.cold": "रेफ़्रिजरेटेड ट्रक चाहिए", "tf.received": "कितनी यूनिट पहुँचीं?", "tf.missingH": "जो कम है, वह रास्ते में खोया मानकर राइट-ऑफ़ होगा।",
  "tf.coverNow": "{h} में {n} दिन का स्टॉक", "tf.after": "बाद में: {n} दिन", "tf.noneSug": "अभी किसी हब को दूसरे हब से स्टॉक नहीं चाहिए।",
  "tf.s.IN_TRANSIT": "रास्ते में", "tf.s.RECEIVED": "प्राप्त", "tf.lateC": "देर",
  "cn.start": "गिनती शुरू करें", "cn.scope.A": "A प्रोडक्ट (सबसे क़ीमती)", "cn.scope.aisle": "एक गली", "cn.scope.random": "20 रैंडम बैच",
  "cn.scope.all": "हब का सब कुछ", "cn.aisle": "गली नंबर", "cn.list": "गिनतियाँ", "cn.accuracy": "गिनती की सटीकता",
  "cn.accH": "जिन बैच की गिनती किताबों से मिली। 98%+ अच्छा है।", "cn.progress": "{n} में से {c} गिने", "cn.bin": "बिन", "cn.books": "किताबों में",
  "cn.counted": "गिना", "cn.diff": "फ़र्क़", "cn.s.TODO": "गिनना है", "cn.s.MATCH": "मिलता है", "cn.s.ADJUSTED": "ठीक किया",
  "cn.s.NEEDS_APPROVAL": "मैनेजर चाहिए", "cn.s.REJECTED": "दोबारा गिनें", "cn.accept": "मानें", "cn.recount": "दोबारा गिनें", "cn.close": "गिनती बंद करें",
  "cn.scan": "बिन का लेबल स्कैन करें", "cn.how": "लिस्ट बिन-दर-बिन चलें। शेल्फ़ पर जो है वह लिखें; छोटे फ़र्क़ ({v} तक) तुरंत ठीक होते हैं, बड़े मैनेजर के पास जाते हैं।",
  "cn.back": "सभी गिनतियाँ", "cn.closed": "बंद", "cn.notOnList": "बिन {b} इस गिनती में नहीं है।",
  "wo.k.month": "इस महीने राइट-ऑफ़", "wo.k.shrink": "नुक़सान (श्रिंकेज)", "wo.k.shrinkH": "इस महीने बिके सामान की लागत का",
  "wo.k.pending": "मैनेजर की मंज़ूरी बाक़ी", "wo.k.expired": "शेल्फ़ पर एक्सपायर", "wo.new": "स्टॉक राइट-ऑफ़ करें", "wo.expiredAll": "सारा एक्सपायर्ड राइट-ऑफ़",
  "wo.batch": "बैच (स्कैन करें या लिखें, जैसे BAT-108)", "wo.r.DAMAGED": "टूटा-फूटा", "wo.r.EXPIRED": "एक्सपायर", "wo.r.TEMPERATURE": "ज़्यादा गर्म हुआ",
  "wo.r.LOST": "खोया / ग़ायब", "wo.r.QUALITY": "क्वालिटी की समस्या", "wo.r.RETURNED": "ग्राहक वापसी", "wo.approve": "मंज़ूर", "wo.reject": "अस्वीकार",
  "wo.done": "राइट-ऑफ़ हुआ: {v}", "wo.waiting": "मंज़ूरी के लिए भेजा: {v}, सीमा {l} से ज़्यादा", "wo.s.PENDING": "बाक़ी", "wo.s.DONE": "हो गया", "wo.s.REJECTED": "अस्वीकार",
  "wo.byReason": "इस महीने, कारण के हिसाब से", "wo.history": "राइट-ऑफ़ (90 दिन)",
  "wp.budget": "इस हफ़्ते का बजट", "wp.recalc": "फिर से गिनें", "wp.k.planned": "योजना में", "wp.k.needed": "सभी सुझाव की लागत",
  "wp.k.lines": "ऑर्डर करने वाले प्रोडक्ट", "wp.k.deferred": "अगले हफ़्ते", "wp.create": "ख़रीद ऑर्डर ड्राफ़्ट बनाएँ", "wp.created": "{n} ड्राफ़्ट बने। ये ख़रीद ऑर्डर पेज पर मंज़ूरी का इंतज़ार करेंगे।",
  "wp.arrives": "आम तौर पर {d} पहुँचता है", "wp.promised": "वादा {p} दिन, असल में लगभग {r}", "wp.cut": "न्यूनतम ऑर्डर तक घटाया (पहले {q})",
  "wp.deferredT": "अगले हफ़्ते पर टाला", "wp.skipped": "पहले से मंज़ूरी के इंतज़ार में", "wp.empty": "इस हफ़्ते कुछ ऑर्डर करने की ज़रूरत नहीं।",
  "wp.th.class": "श्रेणी", "wp.th.why": "क्यों",
  "cl.k.sug": "क्लेम किया जा सकता है (90 दिन)", "cl.k.sugN": "{n} डिलीवरी से", "cl.k.open": "क्लेम किया, अभी मिला नहीं", "cl.k.got": "इस साल वसूला",
  "cl.sugT": "सुझाए गए क्लेम", "cl.raise": "क्लेम उठाएँ", "cl.claims": "क्लेम", "cl.sent": "भेजा", "cl.settle": "निपटा",
  "cl.rejectB": "अस्वीकार", "cl.amountGot": "सप्लायर ने कितना क्रेडिट किया (₹)", "cl.kind.SHORT": "कम डिलीवरी", "cl.kind.TEMPERATURE": "ज़्यादा गर्म हुआ",
  "cl.kind.LATE": "देर से डिलीवरी", "cl.kind.DAMAGED": "टूटा-फूटा", "cl.s.OPEN": "खुला", "cl.s.SENT": "भेजा", "cl.s.SETTLED": "निपटा", "cl.s.REJECTED": "अस्वीकार",
  "cl.email": "क्लेम ईमेल", "cl.raised": "क्लेम {c} उठाया", "cl.delivery": "असली डिलीवरी समय (पिछले 180 दिन)",
  "cl.th.promised": "वादा", "cl.th.avg": "असल में, औसत", "cl.th.p90": "10 में 9 इतने में", "cl.th.late": "देर",
  "su.realTimes": "वादा {p} दिन · असल में औसत {a} · 10 में 9 {q} दिन में · {l}% देर से",
  "pc.intro": "A, B, C: हर प्रोडक्ट कितनी क़ीमत का माल चलाता है (A = वे प्रोडक्ट जो 80% क़ीमत बनाते हैं)। X, Y, Z: उसकी हफ़्ते की बिक्री कितनी स्थिर है। किसी डिब्बे पर क्लिक करके उसके प्रोडक्ट देखें।",
  "pc.targets": "बफ़र के लिए इन-स्टॉक लक्ष्य", "pc.targetsOff": "श्रेणी के लक्ष्य बंद हैं: हर प्रोडक्ट {v}% इस्तेमाल करता है।", "pc.th.cv": "हफ़्ते का उतार-चढ़ाव",
  "pc.th.class": "श्रेणी", "pc.th.value": "चला माल (26 हफ़्ते)", "pc.th.share": "हिस्सा", "pc.th.advice": "क्या करें", "pc.products": "{n} प्रोडक्ट", "pc.product1": "1 प्रोडक्ट",
  "pc.ofValue": "क़ीमत का {v}%", "pc.clear": "सब दिखाएँ",
  "un.intro": "पिछले {d} दिनों का हर दिन उससे पहले के 4 हफ़्तों से मिलाया जाता है। उछाल अनुमान को ग़लत सिखाते हैं; बिक्री रुकना अक्सर ख़ाली शेल्फ़ या बंद बिलिंग का मतलब है।",
  "un.spike": "उछाल", "un.stopped": "बिक्री रुकी", "un.festival": "त्योहार", "un.oneOff": "एक बार का मानें", "un.undo": "फिर से गिनें",
  "un.oneOffDone": "अब अनुमान उस दिन के लिए सामान्य मान इस्तेमाल करता है", "un.units": "{u} बिके, आम तौर पर लगभग {n}", "un.stoppedT": "{d} दिन से कुछ नहीं बिका (आम तौर पर रोज़ लगभग {n})",
  "un.k.spikes": "उछाल", "un.k.stopped": "बिक्री रुकी", "un.none": "पिछले {d} दिनों में कुछ असामान्य नहीं।", "un.isOneOff": "एक बार का माना गया",
  "un.stock": "अभी {n} स्टॉक में",
  "nw.intro": "8 हफ़्ते से कम बिक्री वाला प्रोडक्ट किसी मिलते-जुलते प्रोडक्ट का अनुमान × एक पैमाना लेता है। 2 हफ़्ते की बिक्री के बाद पैमाना सीखा जाता है; 8 हफ़्ते और दोबारा ट्रेनिंग के बाद उसका अपना अनुमान।",
  "nw.add": "नया प्रोडक्ट जोड़ें", "nw.like": "मिलता-जुलता प्रोडक्ट चुनें", "nw.likeT": "{p} का अनुमान इस जैसा…", "nw.scale": "पैमाना (%)", "nw.scaleH": "60 का मतलब यह 60% जितना बिकता है।",
  "nw.days": "बिक्री के दिन", "nw.method": "अनुमान", "nw.m.like_product": "उधार लिया", "nw.m.ml_model": "अपना मॉडल", "nw.m.moving_average_28d": "28 दिन का औसत",
  "nw.m.none": "अभी नहीं", "nw.learned": "उसकी बिक्री से सीखा", "nw.set": "किसी व्यक्ति ने तय किया", "nw.perDay": "अगले हफ़्ते रोज़", "nw.suggest": "मिलते-जुलते: {x}",
  "nw.code": "प्रोडक्ट कोड (जैसे SKU-GHEE-11)", "nw.name": "नाम", "nw.cat": "श्रेणी", "nw.storage": "भंडारण", "nw.cold": "ठंडा", "nw.ambient": "सामान्य",
  "nw.tmin": "न्यूनतम °C", "nw.tmax": "अधिकतम °C", "nw.shelf": "शेल्फ़ लाइफ़ (दिन)", "nw.safety": "सेफ़्टी स्टॉक (यूनिट)", "nw.supplier": "सप्लायर",
  "nw.cost": "प्रति यूनिट लागत (₹)", "nw.moq": "न्यूनतम ऑर्डर", "nw.lead": "डिलीवरी समय (दिन)", "nw.added": "{p} जोड़ा गया", "nw.remove": "उधार लेना बंद करें",
  "nw.none": "हर प्रोडक्ट के पास अपने अनुमान के लिए काफ़ी इतिहास है। लॉन्च का अनुमान देखने के लिए नया प्रोडक्ट जोड़ें।",
});

Object.assign(TABS, {
  custorders: renderCustOrders, live: renderLive, transfers: renderTransfers, counts: renderCounts, writeoffs: renderWriteoffs,
  plan: renderPlan, claims: renderClaims, classes: renderClasses, unusual: renderUnusual, newprod: renderNewProducts,
});
Object.assign(CRUMB, { custorders: "grp.sales", live: "grp.sales", transfers: "grp.plan", counts: "grp.plan", writeoffs: "grp.plan",
  plan: "grp.decide", claims: "grp.decide", classes: "grp.planning", unusual: "grp.planning", newprod: "grp.planning" });
window.NO_AUTO_RENDER = ["counts", "newprod", "plan", "live", "custorders"];

/* ------------------------------------------------------------------ */
/* Small shared pieces                                                 */
/* ------------------------------------------------------------------ */
const opsState = { co: "open", pcFilter: null, simTimer: null, liveTimer: null, wpBudget: null };
const chip = (cls, text) => `<span class="chip ${cls}">${esc(text)}</span>`;
const hubOpts = (hubs, sel) => hubs.map((h) => `<option value="${esc(h.hub_name)}" ${h.hub_name === sel ? "selected" : ""}>${esc(cityName(h.city))} (${esc(h.hub_name)})</option>`).join("");
const skuList = (id, products) => `<datalist id="${id}">${products.map((p) => `<option value="${esc(p.sku_id)}">${esc(p.sku_name)}</option>`).join("")}</datalist>`;
const field = (id, label, html) => `<label class="flabel" for="${id}">${label}</label>${html}`;
const rerender = () => TABS[state.tab]().then(() => afterRender(view()));
// Claim notes the server writes are kept in English (they go into the supplier's email);
// show them in the dashboard language. Notes typed by a person are shown as typed.
function claimNote(note) {
  return (note || "").split(" | ").map((part) => {
    let m = part.match(/^(\d+) of (\d+) units missing$/);
    if (m) return t("cl.whyShort", { n: m[1], o: m[2] });
    m = part.match(/^(\d+) day\(s\) late: ([\d.]+)% of the delivery's value$/);
    if (m) return t("cl.whyLate", { d: m[1], p: m[2] });
    return part === "logger shows the lot got too warm" ? t("cl.whyWarm") : part;
  }).join(" | ");
}
async function doPost(url, data, okMsg) {
  const r = await post(url, { by: me(), ...data });
  if (!r.ok) { toast(r.error, null, 7000); return null; }
  if (okMsg) toast(typeof okMsg === "function" ? okMsg(r.data) : okMsg, null, 5000);
  return r.data;
}
async function askName() {
  if (me()) return me();
  const v = await modal({ title: t("av.name"), body: nameField(), confirm: t("st.save"), submit: async (x) => (x.who ? null : t("st.nameNeeded")) });
  if (v && v.who) memory.set("omnichain-approver", v.who);
  return v && v.who;
}
let PRODUCTS = null;
async function products() {
  if (!PRODUCTS) PRODUCTS = (await api("/api/new-products")).all_products;
  return PRODUCTS;
}
const emptyCard = (msg) => `<div class="card empty">${msg}</div>`;

/* ------------------------------------------------------------------ */
/* Dashboard: operations strip; Suppliers: real delivery times          */
/* ------------------------------------------------------------------ */
TABS.today = async () => {
  await renderToday();
  let s;
  try { s = await api("/api/ops-summary"); } catch { return; }
  const box = document.createElement("div");
  box.className = "card ops-strip";
  const item = (tab, label, value, hint, warn) => `<button class="ops-item ${warn ? "warn" : ""}" data-link-tab="${tab}"><span class="v">${value}</span><span class="l">${label}</span>${hint ? `<span class="h">${hint}</span>` : ""}</button>`;
  box.innerHTML = `<div class="ops-head"><b>${t("op.strip")}</b><span class="muted">${t("op.s.size", { p: s.products, h: s.hubs.length })}</span></div><div class="ops-row">
    ${item("custorders", t("op.s.orders"), s.orders_open, [s.orders_late ? t("op.s.late", { n: s.orders_late }) : "", s.to_dispatch ? t("op.s.dispatch", { n: s.to_dispatch }) : ""].filter(Boolean).join(" · "), s.orders_late)}
    ${item("transfers", t("op.s.road"), s.transfers_on_road)}
    ${item("writeoffs", t("op.s.approvals"), s.approvals, "", s.approvals)}
    ${item("unusual", t("op.s.unusual"), s.unusual, "", s.unusual)}
    ${item("claims", t("op.s.claims"), s.claims, s.claims ? money(s.claims_inr) : "")}
    ${item("live", t("op.s.bills"), s.bills_today)}</div>`;
  const first = view().firstElementChild;
  if (first) first.after(box); else view().append(box);
  if (s.hubs.length > 2) $(".org-sub").textContent = `${cityName("Nagpur")} · ${cityName("Gurugram")} +${s.hubs.length - 2}`;
};
TABS.suppliers = async () => {
  await renderSuppliers();
  let d;
  try { d = await api("/api/delivery-times"); } catch { return; }
  d.suppliers.forEach((s) => {
    const card = $(`#sup-${CSS.escape(s.supplier_id)} .sup-actions`);
    if (!card) return;
    const p = document.createElement("div");
    p.className = "muted lt-line";
    p.innerHTML = `${icon("clock")}${t("su.realTimes", { p: s.promised_days, a: s.average_days, q: s.p90_days, l: s.late_pct })}`;
    card.before(p);
  });
};

/* ------------------------------------------------------------------ */
/* Customer orders and returns                                          */
/* ------------------------------------------------------------------ */
async function renderCustOrders() {
  const tab = opsState.co;
  actions(`${can("sales") ? `<button class="btn primary small" id="co-new">${icon("plus")}${t("co.new")}</button>` : ""}
    ${can("sales") ? `<button class="btn ghost small" id="co-ret">${t("co.ret")}</button>` : ""}`);
  const seg = `<div class="seg-tabs" id="co-seg">${["open", "shipped", "returns"].map((k) => `<button data-co="${k}" class="${k === tab ? "on" : ""}">${t("co.tab." + k)}</button>`).join("")}</div>`;
  const d = await api("/api/orders");
  if (tab === "returns") {
    const r = await api("/api/returns");
    view().innerHTML = `${seg}<div class="grid kpis three" style="margin-top:12px">
      ${kpi("", t("rt.k.units"), r.units, "")}${kpi("", t("rt.k.credit"), money(r.credit_inr), "")}${kpi("", t("rt.k.resold"), r.resold_units, "")}</div>
      ${r.items.length ? `<div class="card list" style="margin-top:14px"><div class="table-wrap"><table data-sortable data-export="returns"><thead><tr>
        <th>${t("op.date")}</th><th>${t("op.customer")}</th><th>${t("op.product")}</th><th class="num">${t("op.qty")}</th><th>${t("op.reason")}</th><th>${t("rt.th.cond")}</th><th class="num">${t("rt.k.credit")}</th></tr></thead>
        <tbody>${r.items.map((x) => `<tr><td>${niceTime(x.created_at)}</td><td>${esc(x.customer)}<span class="sub">${esc(x.order_id || "")}</span></td>
          <td>${esc(short(x.sku_name))}<span class="sub">${x.sku_id} · ${esc(x.hub_name)}</span></td><td class="num">${x.qty}</td><td>${t("rt.reason." + x.reason)}</td>
          <td>${x.condition === "RESELL" ? chip("good", x.batch_id || t("rt.resell")) : chip("bad", t("rt.writeoff"))}</td><td class="num">${inr(x.credit_inr)}</td></tr>`).join("")}</tbody></table></div></div>`
        : emptyCard(t("op.none"))}`;
  } else {
    const rows = d.orders.filter((o) => (tab === "open" ? o.status !== "SHIPPED" : o.status === "SHIPPED"));
    const shortN = d.orders.filter((o) => o.short_now.length).length;
    view().innerHTML = `${seg}
      <div class="grid kpis four" style="margin-top:12px">${kpi("", t("co.k.open"), d.counts.PENDING + d.counts.PICKED, "")}${kpi("", t("co.k.value"), money(d.open_value_inr), "")}
        ${kpi(d.late ? "high" : "", t("co.k.late"), d.late, "")}${kpi(shortN ? "high" : "", t("co.k.short"), shortN, "")}</div>
      <p class="muted al-hint">${t("co.how")}</p>
      ${rows.length ? `<div class="card list"><div class="table-wrap"><table data-sortable data-export="customer-orders"><thead><tr>
        <th>${t("co.th.order")}</th><th>${t("op.customer")}</th><th>${t("co.th.need")}</th><th>${t("co.th.lines")}</th><th class="num">${t("op.value")}</th><th>${t("op.status")}</th><th></th></tr></thead>
        <tbody>${rows.map((o) => `<tr><td><b style="font-weight:500">${o.order_id}</b><span class="sub">${niceDate(o.created_on)}${o.created_by ? " · " + esc(o.created_by) : ""}</span></td>
          <td>${esc(o.customer)}<span class="sub">${esc(o.hub_name)}</span></td><td>${o.need_by ? niceDate(o.need_by) : "—"}</td>
          <td>${o.lines.map((l) => `${l.quantity} × ${esc(short(l.sku_name))}`).join("<br>")}</td><td class="num" data-v="${o.value_inr}">${inr(o.value_inr)}</td>
          <td>${chip(o.status === "SHIPPED" ? "good" : o.status === "PICKED" ? "cold" : "neutral", t("co.s." + o.status))}
            ${o.late ? chip("bad", t("co.late")) : ""}${o.short_now.map((s) => chip("warn", `${short(s.sku_name)}: ${t("co.short", { n: s.short_by })}`)).join(" ")}
            ${o.vehicle ? `<span class="sub">${esc(o.vehicle)}</span>` : ""}</td>
          <td class="row-actions">${o.status === "PENDING" ? `<button class="btn ghost small" data-link-tab="warehouse">${t("co.pick")}</button>
            ${can("sales") ? `<button class="btn ghost small" data-cancel="${o.order_id}">${t("co.cancel")}</button>` : ""}` : ""}
            ${o.status === "PICKED" && can("picker") ? `<button class="btn primary small" data-dispatch="${o.order_id}">${t("co.dispatch")}</button>` : ""}
            ${o.status !== "PENDING" ? `<button class="btn ghost small" data-dn="${o.order_id}">${icon("print")}${t("co.note")}</button>` : ""}</td></tr>`).join("")}</tbody></table></div></div>`
        : emptyCard(t("op.none"))}`;
  }
  $$("#co-seg button").forEach((b) => b.addEventListener("click", () => { opsState.co = b.dataset.co; rerender(); }));
  $$("[data-dispatch]").forEach((b) => b.addEventListener("click", async () => {
    const v = await modal({ title: `${t("co.dispatch")} ${b.dataset.dispatch}`, body: `${field("m-vehicle", t("co.vehicle"), `<input id="m-vehicle" placeholder="MH 31 AB 1234">`)}${nameField()}`,
      confirm: t("co.dispatch"), submit: async (x) => { const r = await post(`/api/orders/${b.dataset.dispatch}/dispatch`, { by: x.who, vehicle: x.vehicle }); return r.ok ? null : r.error; } });
    if (v) { toast(t("co.dispatched", { o: b.dataset.dispatch })); rerender(); }
  }));
  $$("[data-cancel]").forEach((b) => b.addEventListener("click", async () => {
    const v = await modal({ title: `${t("co.cancel")} ${b.dataset.cancel}`, danger: true, body: `${field("m-reason", t("co.cancelWhy"), `<input id="m-reason">`)}${nameField()}`,
      confirm: t("co.cancel"), submit: async (x) => { const r = await post(`/api/orders/${b.dataset.cancel}/cancel`, { by: x.who, reason: x.reason }); return r.ok ? null : r.error; } });
    if (v) { toast(t("co.cancelled", { o: b.dataset.cancel })); rerender(); }
  }));
  $$("[data-dn]").forEach((b) => b.addEventListener("click", () => {
    const o = d.orders.find((x) => x.order_id === b.dataset.dn);
    printSheet(t("co.dnTitle", { o: o.order_id }), `<p><b>${esc(o.customer)}</b><br>${esc(o.hub_name)} · ${niceDate(o.created_on)}${o.vehicle ? " · " + esc(o.vehicle) : ""}</p>
      <table><thead><tr><th>${t("op.product")}</th><th>${t("op.qty")}</th></tr></thead><tbody>${o.lines.map((l) => `<tr><td>${esc(l.sku_name)} (${l.sku_id})</td><td>${l.quantity}</td></tr>`).join("")}</tbody></table>
      <p style="margin-top:40px">${t("co.signature")}: ______________________</p>`);
  }));
  const nb = $("#co-new"); if (nb) nb.addEventListener("click", () => newOrder(d));
  const rb = $("#co-ret"); if (rb) rb.addEventListener("click", () => newReturn(d));
}

async function newOrder(d) {
  const prods = await products();
  const today = new Date().toISOString().slice(0, 10);
  const line = (i) => `<div class="co-line"><input list="co-skus" id="m-sku${i}" placeholder="${t("op.product")}"><input type="number" id="m-qty${i}" min="1" placeholder="${t("op.qty")}"></div>`;
  let n = 1;
  const v = await modal({ title: t("co.new"), wide: true,
    body: `${field("m-cust", t("op.customer"), `<input id="m-cust" list="co-custs" autocomplete="off">`)}
      <datalist id="co-custs">${d.customers.map((c) => `<option value="${esc(c.name)}">${esc(c.city)}</option>`).join("")}</datalist>
      <div class="two-col">${field("m-hub", t("op.hub"), `<select id="m-hub">${hubOpts(d.hubs, d.hubs[0] && d.hubs[0].hub_name)}</select>`)}
      ${field("m-need", t("co.need"), `<input type="date" id="m-need" value="${addDays(today, 2)}">`)}</div>
      <label class="flabel">${t("co.lines")}</label><div id="co-lines">${line(0)}</div>${skuList("co-skus", prods)}
      <button type="button" class="btn ghost small" id="co-add">${icon("plus")}${t("co.addLine")}</button>
      ${field("m-note", t("op.note"), `<input id="m-note">`)}
      <label class="check-line" id="co-bo" hidden><input type="checkbox" class="cb" id="m-backorder"> ${t("co.backorder")}</label>${nameField()}`,
    confirm: t("op.save"),
    onOpen: (box) => {
      $("#m-cust", box).addEventListener("change", () => { const c = d.customers.find((x) => x.name === $("#m-cust", box).value); if (c) $("#m-hub", box).value = c.hub_name; });
      $("#co-add", box).addEventListener("click", () => { $("#co-lines", box).insertAdjacentHTML("beforeend", line(n)); n += 1; });
    },
    submit: async (x) => {
      const lines = [];
      for (let i = 0; i < n; i += 1) { const s = (x["sku" + i] || "").trim(), q = +x["qty" + i]; if (s) lines.push({ sku_id: s, qty: q }); }
      const r = await post("/api/orders", { customer: x.cust, hub: x.hub, need_by: x.need, lines, note: x.note, backorder: !!x.backorder, by: x.who });
      if (!r.ok) { if (/back-order/.test(r.error)) $("#co-bo").hidden = false; return r.error; }
      toast(t("co.made", { o: r.data.order_id }), null, 6000);
      return null;
    } });
  if (v) { opsState.co = "open"; rerender(); }
}

async function newReturn(d) {
  const prods = await products();
  const v = await modal({ title: t("co.ret"), wide: true,
    body: `${field("m-cust", t("op.customer"), `<input id="m-cust" list="co-custs">`)}<datalist id="co-custs">${d.customers.map((c) => `<option value="${esc(c.name)}"></option>`).join("")}</datalist>
      <div class="two-col">${field("m-hub", t("op.hub"), `<select id="m-hub">${hubOpts(d.hubs)}</select>`)}${field("m-order", t("rt.order"), `<input id="m-order" placeholder="ORD-1001">`)}</div>
      <div class="two-col">${field("m-sku", t("op.product"), `<input id="m-sku" list="rt-skus">`)}${skuList("rt-skus", prods)}${field("m-qty", t("op.qty"), `<input type="number" id="m-qty" min="1" value="1">`)}</div>
      ${field("m-reason", t("op.reason"), `<select id="m-reason">${["DAMAGED", "EXPIRED", "WRONG_ITEM", "NOT_NEEDED", "QUALITY", "TEMPERATURE"].map((r) => `<option value="${r}">${t("rt.reason." + r)}</option>`).join("")}</select>`)}
      <div class="radios"><label><input type="radio" name="cond" value="RESELL" checked> ${t("rt.resell")}</label><label><input type="radio" name="cond" value="WRITE_OFF"> ${t("rt.writeoff")}</label></div>
      ${field("m-expiry", t("rt.expiry"), `<input type="date" id="m-expiry">`)}${nameField()}`,
    confirm: t("op.save"),
    submit: async (x) => {
      const r = await post("/api/returns", { customer: x.cust, hub: x.hub, order_id: x.order, sku_id: x.sku, qty: +x.qty, reason: x.reason, condition: x.cond, expiry: x.expiry, by: x.who });
      if (!r.ok) return r.error;
      toast(t("rt.made", { r: r.data.return_id, v: inr(r.data.credit_inr) }), null, 6000);
      return null;
    } });
  if (v) { opsState.co = "returns"; rerender(); }
}

/* ------------------------------------------------------------------ */
/* Live sales                                                           */
/* ------------------------------------------------------------------ */
async function renderLive() {
  const d = await api("/api/live");
  const running = !!opsState.simTimer;
  actions(can("sales") ? `<button class="btn ${running ? "reject" : "primary"} small" id="lv-sim">${icon(running ? "block" : "play")}${t(running ? "lv.simStop" : "lv.sim")}</button>` : "");
  const sold = d.by_hour.map((v, h) => (v ? h : null)).filter((h) => h != null);
  const h0 = Math.min(d.open_hours[0], ...sold), h1 = Math.max(d.open_hours[1], ...sold);
  const hours = d.by_hour.slice(h0, h1 + 1).map((v, i) => ({ label: String(h0 + i), v }));
  view().innerHTML = `
    <div class="grid kpis">${kpi("", t("lv.k.bills"), d.bills, "")}${kpi("", t("lv.k.units"), d.units.toLocaleString("en-IN"), "")}
      ${kpi("", t("lv.k.value"), money(d.value_inr), "")}${kpi(d.short_units ? "high" : "", t("lv.k.short"), d.short_units, "")}${kpi("", t("lv.k.day"), d.shops_open ? d.day_passed_pct + "%" : t("lv.closed"), d.shops_open ? "" : t("lv.closedH"))}</div>
    ${d.fast.length ? `<div class="card" style="margin-top:14px"><h3>${icon("alert")}${t("lv.fast")}</h3><ul class="actions">${d.fast.map((p) => `<li class="clickable" data-link-tab="stock" data-link-id="${p.sku_id}">
      <b>${esc(short(p.sku_name))}</b>: ${t("lv.fastH", { u: p.units, e: p.expected_so_far, r: p.ratio })}</li>`).join("")}</ul><p class="muted al-hint">${t("lv.rule", { r: d.fast_ratio, o: d.open_hours[0], c: d.open_hours[1], m: d.fast_min_units })}</p></div>` : ""}
    ${d.bills ? `<div class="mg-two" style="margin-top:14px">
      <div class="card"><h3>${t("lv.byHour")}</h3>${barChart(hours, (v) => String(v))}</div>
      <div class="card"><h3>${t("lv.feed")}</h3><ul class="feed">${d.feed.map((f) => `<li><span class="num">${f.at}</span> <b>${f.qty} × ${esc(short(f.sku_name))}</b>
        <span class="muted">${esc(f.hub)} · ${esc(f.bill_id)}</span>${f.short ? chip("bad", t("co.short", { n: f.short })) : ""}</li>`).join("")}</ul></div></div>
      <div class="card list" style="margin-top:14px"><div class="table-wrap"><table data-sortable data-export="live-sales"><thead><tr><th>${t("op.product")}</th>
        <th class="num">${t("lv.k.units")}</th><th class="num">${t("lv.th.fc")}</th><th class="num">${t("lv.th.exp")}</th><th class="num">×</th><th class="num">${t("op.value")}</th></tr></thead>
        <tbody>${d.products.map((p) => `<tr class="clickable" data-link-tab="stock" data-link-id="${p.sku_id}"><td>${esc(short(p.sku_name))}<span class="sub">${p.sku_id}</span></td>
          <td class="num">${p.units}${p.short ? ` <span class="bad-text">(−${p.short})</span>` : ""}</td><td class="num">${p.forecast_today}</td><td class="num">${p.expected_so_far}</td>
          <td class="num">${p.ratio != null ? (p.selling_fast ? `<b class="bad-text">${p.ratio}</b>` : p.ratio) : "—"}</td><td class="num">${inr(p.value_inr)}</td></tr>`).join("")}</tbody></table></div></div>`
      : emptyCard(t("lv.empty"))}
    <div class="card" style="margin-top:14px"><h3>${t("lv.connect")}</h3><p class="muted">${t("lv.connectH")}</p>
      <pre class="code">curl -X POST ${location.origin}/api/v1/sales \\
  -H "Authorization: Bearer oc_live_..." -H "Content-Type: application/json" \\
  -d '{"bill_id": "NGP-000123", "hub": "Central-Hub", "lines": [{"sku_id": "SKU-GRAIN-04", "qty": 2}]}'</pre>
      <div id="lv-keys"></div></div>
    <p class="muted al-hint">${t("lv.simH")}</p>`;
  const sim = $("#lv-sim");
  if (sim) sim.addEventListener("click", () => {
    if (opsState.simTimer) { clearInterval(opsState.simTimer); opsState.simTimer = null; rerender(); return; }
    const tick = async () => { if (state.tab !== "live") { clearInterval(opsState.simTimer); opsState.simTimer = null; return; } await post("/api/live/simulate", { bills: 2, by: me() || "Shop simulator" }); rerender(); };
    opsState.simTimer = setInterval(tick, 4000); tick();
  });
  clearInterval(opsState.liveTimer);
  opsState.liveTimer = setInterval(() => { if (state.tab !== "live") { clearInterval(opsState.liveTimer); return; } if (!opsState.simTimer && !$("#layer").children.length) rerender(); }, 10000);
  const kb = $("#lv-keys");
  if (!can("admin")) { kb.innerHTML = `<p class="muted">${t("lv.adminOnly")}</p>`; return; }
  const k = await api("/api/live/keys");
  kb.innerHTML = `<h4>${t("lv.keys")}</h4>${k.keys.length ? `<ul class="keys">${k.keys.map((x) => `<li><code>${esc(x.prefix)}…</code> <b>${esc(x.name)}</b>
    <span class="muted">${x.last_used ? t("lv.lastUsed", { t: niceTime(x.last_used) }) : t("lv.never")} · ${x.bills || 0}</span>
    ${x.active ? `<button class="btn ghost small" data-keyoff="${x.id}">${t("lv.keyOff")}</button>` : chip("neutral", t("st.off"))}</li>`).join("")}</ul>` : ""}
    <button class="btn ghost small" id="lv-newkey">${icon("plus")}${t("lv.newKey")}</button>`;
  $("#lv-newkey").addEventListener("click", async () => {
    const v = await modal({ title: t("lv.newKey"), body: `${field("m-kname", t("lv.keyName"), `<input id="m-kname">`)}${nameField()}`, confirm: t("lv.newKey"),
      submit: async (x) => { const r = await post("/api/live/keys", { name: x.kname, by: x.who }); if (!r.ok) return r.error; opsState.newKey = r.data.key; return null; } });
    if (v && opsState.newKey) { await openMessage(t("lv.keyShown"), opsState.newKey); opsState.newKey = null; rerender(); }
  });
  $$("[data-keyoff]").forEach((b) => b.addEventListener("click", async () => { if (await doPost(`/api/live/keys/${b.dataset.keyoff}/off`, {})) rerender(); }));
}

/* ------------------------------------------------------------------ */
/* Transfers between hubs                                               */
/* ------------------------------------------------------------------ */
async function renderTransfers() {
  const d = await api("/api/transfers");
  const hubCity = Object.fromEntries(d.hubs.map((h) => [h.hub_name, cityName(h.city)]));
  actions(can("manager") ? `<button class="btn ghost small" id="tf-new">${icon("plus")}${t("tf.new")}</button>` : "");
  const road = d.transfers.filter((x) => x.status === "IN_TRANSIT");
  view().innerHTML = `
    <div class="card"><h3>${t("tf.sug")}</h3><p class="muted al-hint">${t("tf.sugH")}</p>
      ${d.suggestions.length ? `<div class="table-wrap"><table data-sortable><thead><tr><th>${t("op.product")}</th><th>${t("tf.from")}</th><th>${t("tf.to")}</th><th class="num">${t("op.qty")}</th><th></th><th></th></tr></thead>
        <tbody>${d.suggestions.map((s, i) => `<tr><td>${esc(short(s.sku_name))}<span class="sub">${s.sku_id}</span></td><td>${esc(cityName(s.from_city))}</td>
          <td>${esc(cityName(s.to_city))}<span class="sub">${t("tf.coverNow", { h: "", n: s.receiver_cover_days_now })} → ${t("tf.after", { n: s.receiver_cover_days_after })}</span></td>
          <td class="num">${s.qty}</td><td>${chip(s.urgency === "HIGH" ? "bad" : "warn", s.urgency)}${s.needs_refrigerated_truck ? chip("cold", t("tf.cold")) : ""}</td>
          <td>${can("manager") ? `<button class="btn primary small" data-send="${i}">${t("tf.send")}</button>` : ""}</td></tr>`).join("")}</tbody></table></div>` : `<p class="muted">${t("tf.noneSug")}</p>`}</div>
    <div class="card list" style="margin-top:14px"><div class="listbar"><b>${t("tf.road")}</b><span class="pill show">${road.length}</span></div>
      ${road.length ? `<div class="table-wrap"><table><thead><tr><th>ID</th><th>${t("op.product")}</th><th>${t("tf.from")} → ${t("tf.to")}</th><th class="num">${t("op.qty")}</th><th>${t("op.status")}</th><th></th></tr></thead>
        <tbody>${road.map((x) => `<tr><td>${x.transfer_id}<span class="sub">${niceDate(x.sent_on)} · ${esc(x.sent_by)}</span></td><td>${esc(short(x.sku_name))}</td>
          <td>${hubCity[x.from_hub] || esc(x.from_hub)} → ${hubCity[x.to_hub] || esc(x.to_hub)}</td><td class="num">${x.qty}</td>
          <td>${chip(x.late ? "bad" : "cold", x.late ? t("tf.lateC") : t("tf.arrives", { d: niceDate(x.expected_arrival) }))}${x.cold ? chip("cold", "❄") : ""}</td>
          <td>${can("picker") ? `<button class="btn primary small" data-recv="${x.transfer_id}" data-qty="${x.qty}">${t("tf.receive")}</button>` : ""}</td></tr>`).join("")}</tbody></table></div>` : `<p class="muted" style="padding:12px">${t("op.none")}</p>`}</div>
    ${d.transfers.some((x) => x.status === "RECEIVED") ? `<div class="card list" style="margin-top:14px"><div class="listbar"><b>${t("tf.history")}</b></div><div class="table-wrap"><table data-sortable data-export="transfers"><thead><tr>
      <th>ID</th><th>${t("op.product")}</th><th>${t("tf.from")} → ${t("tf.to")}</th><th class="num">${t("op.qty")}</th><th>${t("op.status")}</th></tr></thead><tbody>
      ${d.transfers.filter((x) => x.status === "RECEIVED").map((x) => `<tr><td>${x.transfer_id}</td><td>${esc(short(x.sku_name))}</td><td>${hubCity[x.from_hub] || x.from_hub} → ${hubCity[x.to_hub] || x.to_hub}</td>
        <td class="num">${x.received_qty}/${x.qty}</td><td>${chip("good", t("tf.s.RECEIVED"))}<span class="sub">${niceDate(x.received_on)} · ${esc(x.received_by)}</span></td></tr>`).join("")}</tbody></table></div></div>` : ""}`;
  $$("[data-send]").forEach((b) => b.addEventListener("click", async () => {
    const s = d.suggestions[+b.dataset.send];
    const v = await modal({ title: `${t("tf.send")}: ${esc(short(s.sku_name))}`, body: `<p>${esc(cityName(s.from_city))} → ${esc(cityName(s.to_city))}${s.needs_refrigerated_truck ? ` · ${t("tf.cold")}` : ""}</p>
      ${field("m-qty", t("op.qty"), `<input type="number" id="m-qty" min="1" value="${s.qty}">`)}${nameField()}`, confirm: t("tf.send"),
      submit: async (x) => { const r = await post("/api/transfers/send", { sku_id: s.sku_id, from_hub: s.from_hub, to_hub: s.to_hub, qty: +x.qty, by: x.who }); if (!r.ok) return r.error;
        toast(t("tf.sent", { id: r.data.transfer_id, q: r.data.qty, d: niceDate(r.data.arrives) }), null, 6000); return null; } });
    if (v) rerender();
  }));
  $$("[data-recv]").forEach((b) => b.addEventListener("click", async () => {
    const v = await modal({ title: `${t("tf.receive")} ${b.dataset.recv}`, body: `${field("m-qty", t("tf.received"), `<input type="number" id="m-qty" min="0" max="${b.dataset.qty}" value="${b.dataset.qty}">`)}
      <p class="muted">${t("tf.missingH")}</p>${nameField()}`, confirm: t("tf.receive"),
      submit: async (x) => { const r = await post(`/api/transfers/${b.dataset.recv}/receive`, { qty: +x.qty, by: x.who }); if (!r.ok) return r.error; toast(t("tf.got", { id: b.dataset.recv })); return null; } });
    if (v) rerender();
  }));
  const nb = $("#tf-new");
  if (nb) nb.addEventListener("click", async () => {
    const prods = await products();
    const v = await modal({ title: t("tf.new"), body: `${field("m-sku", t("op.product"), `<input id="m-sku" list="tf-skus">`)}${skuList("tf-skus", prods)}
      <div class="two-col">${field("m-from", t("tf.from"), `<select id="m-from">${hubOpts(d.hubs)}</select>`)}${field("m-to", t("tf.to"), `<select id="m-to">${hubOpts(d.hubs, d.hubs[1] && d.hubs[1].hub_name)}</select>`)}</div>
      ${field("m-qty", t("op.qty"), `<input type="number" id="m-qty" min="1">`)}${nameField()}`, confirm: t("tf.send"),
      submit: async (x) => { const r = await post("/api/transfers/send", { sku_id: x.sku, from_hub: x.from, to_hub: x.to, qty: +x.qty, by: x.who }); if (!r.ok) return r.error;
        toast(t("tf.sent", { id: r.data.transfer_id, q: r.data.qty, d: niceDate(r.data.arrives) }), null, 6000); return null; } });
    if (v) rerender();
  });
}

/* ------------------------------------------------------------------ */
/* Stock counts (phone friendly)                                        */
/* ------------------------------------------------------------------ */
async function renderCounts() {
  const sel = decodeURIComponent(location.hash.split("/")[1] || "");
  if (sel) return renderCount(sel);
  const d = await api("/api/counts");
  actions(can("picker") ? `<button class="btn primary small" id="cn-new">${icon("plus")}${t("cn.start")}</button>` : "");
  view().innerHTML = `<div class="grid kpis three">${kpi("", t("cn.accuracy"), d.overall_accuracy_pct != null ? d.overall_accuracy_pct + "%" : "—", t("cn.accH"))}
      ${kpi("", t("cn.list"), d.counts.length, "")}${kpi("", t("r.COUNT_AUTO_ACCEPT_INR"), money(d.auto_accept_inr), "")}</div>
    ${d.counts.length ? `<div class="card list" style="margin-top:14px"><div class="table-wrap"><table data-sortable><thead><tr><th>ID</th><th>${t("op.hub")}</th><th>${t("op.reason")}</th>
      <th>${t("op.status")}</th><th class="num">${t("cn.accuracy")}</th></tr></thead><tbody>${d.counts.map((c) => `<tr class="clickable" data-cnt="${c.count_id}">
      <td><b style="font-weight:500">${c.count_id}</b><span class="sub">${niceTime(c.created_at)} · ${esc(c.created_by)}</span></td><td>${esc(c.hub_name)}</td><td>${esc(c.scope)}</td>
      <td>${c.status === "OPEN" ? chip("cold", t("cn.progress", { c: c.counted, n: c.total })) : chip("good", t("cn.closed"))}${c.waiting ? chip("warn", t("cn.s.NEEDS_APPROVAL") + ": " + c.waiting) : ""}</td>
      <td class="num">${c.accuracy_pct != null ? c.accuracy_pct + "%" : "—"}</td></tr>`).join("")}</tbody></table></div></div>` : emptyCard(t("cn.how", { v: money(d.auto_accept_inr) }))}`;
  $$("[data-cnt]").forEach((r) => r.addEventListener("click", () => go("counts", r.dataset.cnt)));
  const nb = $("#cn-new");
  if (nb) nb.addEventListener("click", async () => {
    const v = await modal({ title: t("cn.start"), body: `${field("m-hub", t("op.hub"), `<select id="m-hub">${d.hubs.map((h) => `<option value="${esc(h.hub_name)}">${esc(cityName(h.city))}</option>`).join("")}</select>`)}
      <div class="radios">${["A", "aisle", "random", "all"].map((s, i) => `<label><input type="radio" name="scope" value="${s}" ${i === 0 ? "checked" : ""}> ${t("cn.scope." + s)}</label>`).join("")}</div>
      ${field("m-aisle", t("cn.aisle"), `<input type="number" id="m-aisle" min="1" value="1">`)}${nameField()}`, confirm: t("cn.start"),
      submit: async (x) => { const r = await post("/api/counts", { hub: x.hub, scope: x.scope, aisle: +x.aisle, n: 20, by: x.who }); if (!r.ok) return r.error; opsState.newCount = r.data.count_id; return null; } });
    if (v && opsState.newCount) go("counts", opsState.newCount);
  });
}

async function renderCount(id) {
  const c = await api(`/api/counts/${encodeURIComponent(id)}`);
  const open = c.status === "OPEN";
  actions(`<button class="btn ghost small" id="cn-back">${t("cn.back")}</button>${open && can("picker") ? `<button class="btn primary small" id="cn-close">${t("cn.close")}</button>` : ""}`);
  const byBin = {};
  c.lines.forEach((l) => { (byBin[l.bin_id] = byBin[l.bin_id] || []).push(l); });
  const cls = { TODO: "neutral", MATCH: "good", ADJUSTED: "cold", NEEDS_APPROVAL: "warn", REJECTED: "bad" };
  view().innerHTML = `<div class="card count-head"><div><b>${c.count_id}</b> · ${esc(c.hub_name)} · ${esc(c.scope)}</div>
      <div class="meter"><div class="fill" style="width:${c.total ? (100 * c.counted) / c.total : 0}%"></div></div>
      <div class="muted">${t("cn.progress", { c: c.counted, n: c.total })}${c.accuracy_pct != null ? ` · ${t("cn.accuracy")}: ${c.accuracy_pct}%` : ""}</div>
      ${open ? `<p class="muted al-hint">${t("cn.how", { v: money(c.auto_accept_inr) })}</p>${scanButton("cn-scan", t("cn.scan"))}` : ""}</div>
    ${Object.entries(byBin).map(([bin, lines]) => `<div class="card count-bin" id="bin-${bin}"><h3>${t("cn.bin")} ${bin}</h3>${lines.map((l) => `<div class="count-line">
      <div class="cl-what"><b>${esc(short(l.sku_name))}</b><span class="muted">${l.batch_id} · ${t("cn.books")} ${l.system_qty}${l.expiry_date ? " · " + niceDate(l.expiry_date) : ""}</span></div>
      ${open && (l.status === "TODO" || l.status === "REJECTED") ? `<input type="number" inputmode="numeric" min="0" class="count-in" data-batch="${l.batch_id}" placeholder="${t("cn.counted")}">
        <button class="btn primary small" data-save="${l.batch_id}">${t("op.save")}</button>`
        : `<span class="cl-res">${l.counted_qty ?? ""}${l.diff ? ` (${l.diff > 0 ? "+" : ""}${l.diff}, ${inr(l.diff_value_inr)})` : ""}</span>${chip(cls[l.status], t("cn.s." + l.status))}
        ${l.status === "NEEDS_APPROVAL" && can("manager") ? `<button class="btn primary small" data-acc="${l.batch_id}">${t("cn.accept")}</button><button class="btn ghost small" data-rej="${l.batch_id}">${t("cn.recount")}</button>` : ""}`}
    </div>`).join("")}</div>`).join("")}`;
  $("#cn-back").addEventListener("click", () => { delete state.selected.counts; history.replaceState(null, "", "#counts"); go("counts"); });
  const save = async (batch) => {
    const inp = $(`.count-in[data-batch="${batch}"]`);
    if (!inp || inp.value === "") { if (inp) inp.focus(); return; }
    const who = await askName(); if (!who) return;
    const r = await post(`/api/counts/${encodeURIComponent(id)}/line`, { batch_id: batch, counted: +inp.value, by: who });
    if (!r.ok) { toast(r.error, null, 6000); return; }
    toast(t("cn.s." + r.data.status)); rerender();
  };
  $$("[data-save]").forEach((b) => b.addEventListener("click", () => save(b.dataset.save)));
  $$(".count-in").forEach((i) => i.addEventListener("keydown", (e) => { if (e.key === "Enter") save(i.dataset.batch); }));
  const decide = async (batch, accept) => { const who = await askName(); if (!who) return; const r = await post(`/api/counts/${encodeURIComponent(id)}/decide`, { batch_id: batch, accept, by: who }); if (!r.ok) toast(r.error, null, 6000); rerender(); };
  $$("[data-acc]").forEach((b) => b.addEventListener("click", () => decide(b.dataset.acc, true)));
  $$("[data-rej]").forEach((b) => b.addEventListener("click", () => decide(b.dataset.rej, false)));
  const cb = $("#cn-close");
  if (cb) cb.addEventListener("click", async () => { const who = await askName(); if (!who) return; const r = await post(`/api/counts/${encodeURIComponent(id)}/close`, { by: who }); if (!r.ok) { toast(r.error, null, 6000); return; } rerender(); });
  bindScan("cn-scan", async (code) => {
    const bin = code.replace(/^OMNI:[A-Z]+:/i, "").trim().toUpperCase();
    const el = document.getElementById("bin-" + bin);
    if (!el) { toast(t("cn.notOnList", { b: bin }), null, 5000); return; }
    el.scrollIntoView({ behavior: "smooth", block: "start" }); el.classList.add("flash");
    const first = $(".count-in", el); if (first) first.focus();
  });
}

/* ------------------------------------------------------------------ */
/* Write-offs                                                           */
/* ------------------------------------------------------------------ */
async function renderWriteoffs() {
  const d = await api("/api/writeoffs");
  actions(`${can("picker") ? `<button class="btn primary small" id="wo-new">${icon("plus")}${t("wo.new")}</button>` : ""}`);
  const st = { PENDING: "warn", DONE: "neutral", REJECTED: "bad" };
  view().innerHTML = `<div class="grid kpis four">${kpi("", t("wo.k.month"), money(d.month_value_inr), "")}
      ${kpi("", t("wo.k.shrink"), d.shrinkage_pct != null ? d.shrinkage_pct + "%" : "—", t("wo.k.shrinkH"))}
      ${kpi(d.pending.length ? "high" : "", t("wo.k.pending"), d.pending.length, "")}${kpi(d.expired_on_shelf.length ? "high" : "", t("wo.k.expired"), d.expired_on_shelf.length, "")}</div>
    ${d.expired_on_shelf.length ? `<div class="card" style="margin-top:14px"><div class="card-head"><h3>${t("wo.k.expired")}</h3>${can("manager") ? `<button class="btn primary small" id="wo-exp">${t("wo.expiredAll")}</button>` : ""}</div>
      <ul class="actions">${d.expired_on_shelf.map((b) => `<li>${b.quantity_on_hand} × ${esc(short(b.sku_name))} · ${b.batch_id} · ${esc(b.hub_name)} · ${niceDate(b.expiry_date)} · ${inr(b.value_inr)}</li>`).join("")}</ul></div>` : ""}
    ${Object.keys(d.month_by_reason).length ? `<div class="card" style="margin-top:14px"><h3>${t("wo.byReason")}</h3>${Object.entries(d.month_by_reason).map(([r, v]) => {
      const max = Math.max(...Object.values(d.month_by_reason));
      return `<div class="bar-row"><span>${t("wo.r." + r)}</span><div class="bar-track"><div class="bar-fill" style="width:${(100 * v) / max}%;background:var(--crit)"></div></div><span class="num">${inr(v)}</span></div>`; }).join("")}</div>` : ""}
    ${d.items.length ? `<div class="card list" style="margin-top:14px"><div class="listbar"><b>${t("wo.history")}</b></div><div class="table-wrap"><table data-sortable data-export="write-offs"><thead><tr>
      <th>ID</th><th>${t("op.product")}</th><th class="num">${t("op.qty")}</th><th>${t("op.reason")}</th><th class="num">${t("op.value")}</th><th>${t("op.status")}</th><th></th></tr></thead>
      <tbody>${d.items.map((w) => `<tr><td>${w.writeoff_id}<span class="sub">${niceDate(w.created_on)} · ${esc(w.created_by)}</span></td><td>${esc(short(w.sku_name || w.sku_id))}<span class="sub">${esc(w.batch_id)} · ${esc(w.hub_name)}</span></td>
        <td class="num">${w.qty}</td><td>${t("wo.r." + w.reason)}${w.note ? `<span class="sub">${esc(w.note)}</span>` : ""}</td><td class="num">${inr(w.value_inr)}</td>
        <td>${chip(st[w.status], t("wo.s." + w.status))}${w.decided_by && w.status !== "PENDING" ? `<span class="sub">${esc(w.decided_by)}</span>` : ""}</td>
        <td>${w.status === "PENDING" && can("manager") ? `<button class="btn primary small" data-woa="${w.writeoff_id}">${t("wo.approve")}</button><button class="btn ghost small" data-wor="${w.writeoff_id}">${t("wo.reject")}</button>` : ""}</td></tr>`).join("")}</tbody></table></div></div>` : ""}`;
  const nb = $("#wo-new");
  if (nb) nb.addEventListener("click", async () => {
    const v = await modal({ title: t("wo.new"), body: `${field("m-batch", t("wo.batch"), `<input id="m-batch" autocomplete="off">`)}<div id="m-binfo" class="muted"></div>
      ${field("m-qty", t("op.qty"), `<input type="number" id="m-qty" min="1" value="1">`)}
      ${field("m-reason", t("op.reason"), `<select id="m-reason">${d.reasons.filter((r) => r !== "RETURNED").map((r) => `<option value="${r}">${t("wo.r." + r)}</option>`).join("")}</select>`)}
      ${field("m-note", t("op.note"), `<input id="m-note">`)}${nameField()}`, confirm: t("wo.new"),
      onOpen: (box) => { const i = $("#m-batch", box); i.addEventListener("change", async () => {
        try { const b = await api(`/api/batch/${encodeURIComponent(i.value.trim().toUpperCase())}`); $("#m-binfo", box).textContent = `${b.quantity_on_hand} × ${b.sku_name} · ${b.hub_name} · ${b.bin_id} · ${inr(b.unit_cost_inr)}/unit`; }
        catch (e) { $("#m-binfo", box).textContent = e.message; } }); },
      submit: async (x) => { const r = await post("/api/writeoffs", { batch_id: x.batch.toUpperCase(), qty: +x.qty, reason: x.reason, note: x.note, by: x.who }); if (!r.ok) return r.error;
        toast(r.data.needs_manager ? t("wo.waiting", { v: inr(r.data.value_inr), l: inr(r.data.limit_inr) }) : t("wo.done", { v: inr(r.data.value_inr) }), null, 6000); return null; } });
    if (v) rerender();
  });
  const eb = $("#wo-exp"); if (eb) eb.addEventListener("click", async () => { const r = await doPost("/api/writeoffs/expired", {}, (x) => t("wo.done", { v: inr(x.value_inr) })); if (r) rerender(); });
  $$("[data-woa]").forEach((b) => b.addEventListener("click", async () => { if (await doPost(`/api/writeoffs/${b.dataset.woa}/decide`, { approve: true })) rerender(); }));
  $$("[data-wor]").forEach((b) => b.addEventListener("click", async () => { if (await doPost(`/api/writeoffs/${b.dataset.wor}/decide`, { approve: false })) rerender(); }));
}

/* ------------------------------------------------------------------ */
/* Weekly purchase plan                                                 */
/* ------------------------------------------------------------------ */
async function renderPlan() {
  const d = await api("/api/plan" + (opsState.wpBudget ? `?budget=${opsState.wpBudget}` : ""));
  actions(can("manager") && d.lines ? `<button class="btn primary small" id="wp-make">${icon("doc")}${t("wp.create")}</button>` : "");
  const lineRow = (l) => `<tr class="clickable" data-link-tab="stock" data-link-id="${l.sku_id}"><td>${esc(short(l.sku_name))}<span class="sub">${l.sku_id}</span></td>
    <td>${l.cls ? chip(l.abc === "A" ? "bad" : l.abc === "B" ? "warn" : "neutral", l.cls) : ""}${chip(l.urgency === "CRITICAL" ? "bad" : "warn", l.urgency)}</td>
    <td class="num">${l.qty}${l.original_qty ? `<span class="sub">${t("wp.cut", { q: l.original_qty })}</span>` : ""}</td><td class="num">${inr(l.value_inr)}</td><td class="muted">${l.budget_left_inr != null && l.status === "deferred"
      ? t("wp.deferWhy", { n: inr(l.full_value_inr), l: inr(l.budget_left_inr) })
      : t(l.days_to_stockout != null ? "wp.why" : "wp.whyLater", { d: l.days_to_stockout, u: l.left_at_arrival })}</td></tr>`;
  view().innerHTML = `<div class="card wp-budget"><label for="wp-b">${t("wp.budget")}</label><span>₹</span><input type="number" id="wp-b" value="${d.budget_inr}" step="50000" min="50000">
      <button class="btn ghost small" id="wp-go">${t("wp.recalc")}</button><div class="meter grow"><div class="fill" style="width:${Math.min(100, (100 * d.planned_inr) / d.budget_inr)}%"></div></div></div>
    <div class="grid kpis four" style="margin-top:12px">${kpi("", t("wp.k.planned"), money(d.planned_inr), `/ ${money(d.budget_inr)}`)}${kpi("", t("wp.k.needed"), money(d.needed_inr), "")}
      ${kpi("", t("wp.k.lines"), d.lines, "")}${kpi(d.deferred.length ? "high" : "", t("wp.k.deferred"), d.deferred.length, "")}</div>
    ${d.critical_deferred ? `<div class="card al-err" style="margin-top:12px">${icon("alert")}${t("wp.warn", { n: d.critical_deferred })}</div>` : ""}
    <p class="muted al-hint">${t("wp.rule")}</p>
    ${d.suppliers.length ? d.suppliers.map((g) => `<div class="card list" style="margin-top:12px"><div class="listbar"><b>${esc(g.supplier_name)}</b><span class="muted">${t("wp.arrives", { d: niceDate(g.arrives_usually) })}</span>
      <span class="grow"></span><b>${inr(g.value_inr)}</b></div><div class="table-wrap"><table><thead><tr><th>${t("op.product")}</th><th>${t("wp.th.class")}</th><th class="num">${t("op.qty")}</th><th class="num">${t("op.value")}</th><th>${t("wp.th.why")}</th></tr></thead>
      <tbody>${g.lines.map(lineRow).join("")}</tbody></table></div>
      <div class="table-foot"><span>${g.lines.map((l) => t("wp.promised", { p: l.promised_days, r: l.usual_days })).filter((x, i, a) => a.indexOf(x) === i).join(" · ")}</span></div></div>`).join("") : emptyCard(t("wp.empty"))}
    ${d.deferred.length ? `<div class="card list" style="margin-top:12px"><div class="listbar"><b>${t("wp.deferredT")}</b></div><div class="table-wrap"><table><thead><tr><th>${t("op.product")}</th><th>${t("wp.th.class")}</th>
      <th class="num">${t("op.qty")}</th><th class="num">${t("op.value")}</th><th>${t("wp.th.why")}</th></tr></thead><tbody>${d.deferred.map(lineRow).join("")}</tbody></table></div></div>` : ""}
    ${d.skipped.length ? `<p class="muted al-hint">${t("wp.skipped")}: ${d.skipped.map((s) => esc(short(s.sku_name))).join(", ")}</p>` : ""}`;
  $("#wp-go").addEventListener("click", () => { opsState.wpBudget = +$("#wp-b").value || null; rerender(); });
  $("#wp-b").addEventListener("keydown", (e) => { if (e.key === "Enter") $("#wp-go").click(); });
  const mk = $("#wp-make");
  if (mk) mk.addEventListener("click", async () => {
    const v = await modal({ title: t("wp.create"), body: `<p>${t("wp.k.lines")}: <b>${d.lines}</b> · ${money(d.planned_inr)}</p>${nameField()}`, confirm: t("wp.create"),
      submit: async (x) => { const r = await post("/api/plan/drafts", { budget: opsState.wpBudget, by: x.who }); if (!r.ok) return r.error; toast(t("wp.created", { n: r.data.drafts.length }), { label: t("toast.review"), run: () => go("orders") }); return null; } });
    if (v) rerender();
  });
}

/* ------------------------------------------------------------------ */
/* Supplier claims (and real delivery times)                            */
/* ------------------------------------------------------------------ */
async function renderClaims() {
  const [d, lt] = await Promise.all([api("/api/claims"), api("/api/delivery-times")]);
  const st = { OPEN: "warn", SENT: "cold", SETTLED: "good", REJECTED: "bad" };
  const mgr = can("manager");
  view().innerHTML = `<div class="grid kpis three">${kpi("", t("cl.k.sug"), money(d.suggested_inr), t("cl.k.sugN", { n: d.suggestions_total }))}${kpi(d.open_inr ? "high" : "", t("cl.k.open"), money(d.open_inr), "")}
      ${kpi("", t("cl.k.got"), money(d.recovered_year_inr), "")}</div>
    ${d.claims.length ? `<div class="card list" style="margin-top:14px"><div class="listbar"><b>${t("cl.claims")}</b></div><div class="table-wrap"><table data-sortable data-export="claims"><thead><tr>
      <th>ID</th><th>${t("nw.supplier")}</th><th>${t("op.reason")}</th><th class="num">${t("op.value")}</th><th>${t("op.status")}</th><th></th></tr></thead>
      <tbody>${d.claims.map((c) => `<tr><td>${c.claim_id}<span class="sub">${niceDate(c.created_on)} · ${esc(c.shipment_id || "")}</span></td><td>${esc(c.supplier_name)}<span class="sub">${esc(short(c.sku_name || ""))}</span></td>
        <td>${t("cl.kind." + c.kind)}<span class="sub">${esc(claimNote(c.note))}</span></td><td class="num">${inr(c.amount_inr)}${c.settled_inr != null ? `<span class="sub">${inr(c.settled_inr)}</span>` : ""}</td>
        <td>${chip(st[c.status], t("cl.s." + c.status))}</td><td class="row-actions">${mgr && c.status === "OPEN" ? `<button class="btn primary small" data-clsend="${c.claim_id}">${t("cl.sent")}</button>` : ""}
        ${mgr && ["OPEN", "SENT"].includes(c.status) ? `<button class="btn ghost small" data-clok="${c.claim_id}" data-amt="${c.amount_inr}">${t("cl.settle")}</button><button class="btn ghost small" data-clno="${c.claim_id}">${t("cl.rejectB")}</button>` : ""}</td></tr>`).join("")}</tbody></table></div></div>` : ""}
    <div class="card list" style="margin-top:14px"><div class="listbar"><b>${t("cl.sugT")}</b><span class="muted">${d.suggestions_total > d.suggestions.length ? `${d.suggestions.length}/${d.suggestions_total}` : ""}</span></div>
      ${d.suggestions.length ? `<div class="table-wrap"><table data-sortable data-export="claim-suggestions"><thead><tr><th>${t("nw.supplier")}</th><th>${t("op.product")}</th><th>${t("op.reason")}</th><th class="num">${t("op.value")}</th><th></th></tr></thead>
        <tbody>${d.suggestions.map((s, i) => `<tr><td>${esc(s.supplier_name)}<span class="sub">${s.shipment_id} · ${niceDate(s.arrived)}</span></td><td>${esc(short(s.sku_name))}</td>
          <td>${t("cl.kind." + s.kind)}<span class="sub">${s.kind === "SHORT" ? t("cl.whyShort", { n: s.units, o: s.ordered })
            : s.kind === "LATE" ? t("cl.whyLate", { d: s.late_days, p: s.penalty_pct }) : t("cl.whyWarm")}</span></td><td class="num">${inr(s.amount_inr)}</td>
          <td>${mgr ? `<button class="btn primary small" data-claim="${i}">${t("cl.raise")}</button>` : ""}</td></tr>`).join("")}</tbody></table></div>` : `<p class="muted" style="padding:12px">${t("op.none")}</p>`}</div>
    <div class="card list" style="margin-top:14px"><div class="listbar"><b>${t("cl.delivery")}</b></div><div class="table-wrap"><table data-sortable data-export="delivery-times"><thead><tr>
      <th>${t("nw.supplier")}</th><th class="num">${t("cl.th.promised")}</th><th class="num">${t("cl.th.avg")}</th><th class="num">${t("cl.th.p90")}</th><th class="num">${t("cl.th.late")}</th></tr></thead>
      <tbody>${lt.suppliers.map((s) => `<tr><td>${esc(s.name)}<span class="sub">${s.deliveries} · ${t("cl.v." + s.verdict_key)}</span></td><td class="num">${s.promised_days}</td>
        <td class="num">${s.average_days > s.promised_days + 0.3 ? `<b class="bad-text">${s.average_days}</b>` : s.average_days}</td><td class="num">${s.p90_days}</td><td class="num">${s.late_pct}%</td></tr>`).join("")}</tbody></table></div>
      <div class="table-foot"><span>${t("cl.ltExplain")}</span></div></div>`;
  $$("[data-claim]").forEach((b) => b.addEventListener("click", async () => {
    const s = d.suggestions[+b.dataset.claim];
    const r = await doPost("/api/claims", { shipment_id: s.shipment_id, kind: s.kind }, (x) => t("cl.raised", { c: x.claim_id }));
    if (r) rerender();
  }));
  $$("[data-clsend]").forEach((b) => b.addEventListener("click", async () => {
    const r = await doPost(`/api/claims/${b.dataset.clsend}`, { action: "sent" });
    if (r) { await openMessage(t("cl.email"), r.email.split("\n\n").slice(1).join("\n\n"), r.email.split("\n")[0].replace("Subject: ", "")); rerender(); }
  }));
  $$("[data-clok]").forEach((b) => b.addEventListener("click", async () => {
    const v = await modal({ title: `${t("cl.settle")}: ${b.dataset.clok}`, body: `${field("m-amt", t("cl.amountGot"), `<input type="number" id="m-amt" value="${Math.round(b.dataset.amt)}">`)}${nameField()}`,
      confirm: t("cl.settle"), submit: async (x) => { const r = await post(`/api/claims/${b.dataset.clok}`, { action: "settled", settled_inr: +x.amt, by: x.who }); return r.ok ? null : r.error; } });
    if (v) rerender();
  }));
  $$("[data-clno]").forEach((b) => b.addEventListener("click", async () => { if (await doPost(`/api/claims/${b.dataset.clno}`, { action: "rejected" })) rerender(); }));
}

/* ------------------------------------------------------------------ */
/* Product classes (ABC-XYZ)                                            */
/* ------------------------------------------------------------------ */
async function renderClasses() {
  const d = await api("/api/classes");
  const f = opsState.pcFilter;
  const rows = d.products.filter((p) => !f || p.cls === f);
  const cell = (a, x) => { const m = d.matrix[a + x]; return `<button class="abc-cell abc-${a} ${f === a + x ? "on" : ""}" data-cls="${a + x}" title="${esc(t("pc.adv." + a + x))}">
    <span class="abc-k">${a}${x}</span><span class="abc-n">${t(m.products === 1 ? "pc.product1" : "pc.products", { n: m.products })}</span><span class="abc-v">${t("pc.ofValue", { v: m.value_share_pct })}</span></button>`; };
  view().innerHTML = `<p class="muted al-hint">${t("pc.intro")}</p>
    <div class="abc-wrap card"><div class="abc-grid"><span></span>${["X", "Y", "Z"].map((x) => `<span class="abc-colh">${x}</span>`).join("")}
      ${["A", "B", "C"].map((a) => `<span class="abc-rowh">${a}</span>${["X", "Y", "Z"].map((x) => cell(a, x)).join("")}`).join("")}</div>
      <div class="abc-side"><h3>${t("pc.targets")}</h3>${d.use_class_service_levels ? ["A", "B", "C"].map((a) => `<div class="bar-row"><span>${a}</span><div class="bar-track"><div class="bar-fill" style="width:${(d.targets[a] - 80) * 5}%;background:var(--brand)"></div></div><span class="num">${d.targets[a]}%</span></div>`).join("")
        : `<p class="muted">${t("pc.targetsOff", { v: d.targets.B })}</p>`}<p class="muted al-hint">${t("pc.rules")}</p>
        ${f ? `<p><b>${f}</b>: ${t("pc.adv." + f)}</p><button class="btn ghost small" id="pc-clear">${t("pc.clear")}</button>` : ""}</div></div>
    <div class="card list" style="margin-top:14px"><div class="table-wrap"><table data-sortable data-export="product-classes"><thead><tr><th>${t("op.product")}</th><th>${t("pc.th.class")}</th>
      <th class="num">${t("pc.th.value")}</th><th class="num">${t("pc.th.share")}</th><th class="num">${t("pc.th.cv")}</th><th class="num">%</th><th>${t("pc.th.advice")}</th></tr></thead>
      <tbody>${rows.map((p) => `<tr class="clickable" data-link-tab="stock" data-link-id="${p.sku_id}"><td>${esc(short(p.sku_name))}<span class="sub">${p.sku_id} · ${esc(p.category)}</span></td>
        <td>${chip(p.abc === "A" ? "bad" : p.abc === "B" ? "warn" : "neutral", p.cls)}</td><td class="num" data-v="${p.value_26w_inr}">${money(p.value_26w_inr)}</td><td class="num">${p.value_share_pct}%</td>
        <td class="num">${p.cv ?? "—"}</td><td class="num">${p.service_level_pct}%</td><td class="muted">${t("pc.adv." + p.cls)}</td></tr>`).join("")}</tbody></table></div></div>`;
  $$("[data-cls]").forEach((b) => b.addEventListener("click", () => { opsState.pcFilter = opsState.pcFilter === b.dataset.cls ? null : b.dataset.cls; rerender(); }));
  const c = $("#pc-clear"); if (c) c.addEventListener("click", () => { opsState.pcFilter = null; rerender(); });
}

/* ------------------------------------------------------------------ */
/* Unusual sales                                                        */
/* ------------------------------------------------------------------ */
async function renderUnusual() {
  const d = await api("/api/unusual");
  view().innerHTML = `<p class="muted al-hint">${t("un.intro", { d: d.days_checked })}</p>
    <div class="grid kpis three">${kpi(d.spikes ? "high" : "", t("un.k.spikes"), d.spikes, "")}${kpi(d.stopped ? "high" : "", t("un.k.stopped"), d.stopped, "")}${kpi("", t("r.UNUSUAL_SALES_Z"), d.sensitivity_z, "")}</div>
    ${d.items.length ? `<div class="grid un-grid" style="margin-top:14px">${d.items.map((u) => `<div class="card un-card ${u.kind}">
      <div class="un-head">${chip(u.kind === "stopped" ? "bad" : u.festival ? "neutral" : "warn", u.kind === "stopped" ? t("un.stopped") : u.festival ? t("un.festival") : t("un.spike"))}
        <span class="muted">${niceDate(u.date)}</span>${u.one_off ? chip("good", t("un.isOneOff")) : ""}</div>
      <h3 class="clickable" data-link-tab="stock" data-link-id="${u.sku_id}">${esc(short(u.sku_name))}</h3>
      <p>${u.kind === "stopped" ? t("un.stoppedT", { d: u.days, n: u.normal }) : t("un.units", { u: u.units, n: u.normal })}${u.times_normal ? ` (${u.times_normal}×)` : ""}</p>
      <p class="muted">${t("un.why." + u.reason_key)} · ${t("un.stock", { n: u.stock_now })}</p>
      ${u.kind === "spike" && can("manager") ? `<button class="btn ${u.one_off ? "ghost" : "primary"} small" data-oneoff="${u.sku_id}|${u.date}|${u.one_off ? 1 : 0}">${u.one_off ? t("un.undo") : t("un.oneOff")}</button>` : ""}</div>`).join("")}</div>`
      : emptyCard(t("un.none", { d: d.days_checked }))}
    <p class="muted al-hint">${t("un.method", { d: d.look_days, b: d.base_days, z: d.sensitivity_z, s: d.stop_days })}</p>`;
  $$("[data-oneoff]").forEach((b) => b.addEventListener("click", async () => {
    const [sku, day, undo] = b.dataset.oneoff.split("|");
    if (await doPost("/api/unusual/one-off", { sku_id: sku, date: day, undo: undo === "1" }, undo === "1" ? t("op.saved") : t("un.oneOffDone"))) rerender();
  }));
}

/* ------------------------------------------------------------------ */
/* New products                                                         */
/* ------------------------------------------------------------------ */
async function renderNewProducts() {
  const d = await api("/api/new-products");
  PRODUCTS = d.all_products;
  actions(can("manager") ? `<button class="btn primary small" id="np-add">${icon("plus")}${t("nw.add")}</button>` : "");
  view().innerHTML = `<p class="muted al-hint">${t("nw.intro")}</p>
    ${d.products.length ? `<div class="card list"><div class="table-wrap"><table><thead><tr><th>${t("op.product")}</th><th class="num">${t("nw.days")}</th><th>${t("nw.method")}</th>
      <th class="num">${t("nw.perDay")}</th><th></th></tr></thead><tbody>${d.products.map((p) => `<tr><td><b style="font-weight:500" class="clickable" data-link-tab="stock" data-link-id="${p.sku_id}">${esc(short(p.sku_name))}</b><span class="sub">${p.sku_id} · ${esc(p.category)}</span></td>
      <td class="num">${p.days_of_history}</td><td>${chip(p.method === "like_product" ? "cold" : p.method === "ml_model" ? "good" : "neutral", t("nw.m." + p.method))}
        ${p.like ? `<span class="sub">${esc(short(p.like.sku_name))} × ${Math.round(p.like.scale * 100)}% · ${t(p.like.scale_source === "learned" ? "nw.learned" : "nw.set")}</span>`
          : p.suggestions.length ? `<span class="sub">${t("nw.suggest", { x: p.suggestions.map((s) => esc(short(s.sku_name))).join(", ") })}</span>` : ""}</td>
      <td class="num">${p.avg_daily_next_7d}</td><td class="row-actions">${can("manager") ? `<button class="btn ghost small" data-like="${p.sku_id}">${t("nw.like")}</button>
        ${p.link ? `<button class="btn ghost small" data-unlike="${p.sku_id}">${t("nw.remove")}</button>` : ""}` : ""}</td></tr>`).join("")}</tbody></table></div></div>` : emptyCard(t("nw.none"))}`;
  $$("[data-like]").forEach((b) => b.addEventListener("click", async () => {
    const p = d.products.find((x) => x.sku_id === b.dataset.like);
    const first = (p.link && p.link.like_sku_id) || (p.suggestions[0] && p.suggestions[0].sku_id) || "";
    const v = await modal({ title: t("nw.likeT", { p: esc(short(p.sku_name)) }), body: `${field("m-like", t("op.product"), `<select id="m-like">${d.all_products.filter((x) => x.sku_id !== p.sku_id).map((x) => `<option value="${x.sku_id}" ${x.sku_id === first ? "selected" : ""}>${esc(x.sku_name)}</option>`).join("")}</select>`)}
      ${field("m-scale", t("nw.scale"), `<input type="number" id="m-scale" min="5" max="500" value="${p.link ? Math.round(p.link.scale * 100) : 60}">`)}<p class="muted">${t("nw.scaleH")}</p>${nameField()}`,
      confirm: t("op.save"), submit: async (x) => { const r = await post(`/api/new-products/${p.sku_id}/like`, { like_sku_id: x.like, scale: (+x.scale || 60) / 100, by: x.who }); return r.ok ? null : r.error; } });
    if (v) rerender();
  }));
  $$("[data-unlike]").forEach((b) => b.addEventListener("click", async () => { if (await doPost(`/api/new-products/${b.dataset.unlike}/like`, { remove: true })) rerender(); }));
  const ab = $("#np-add");
  if (ab) ab.addEventListener("click", async () => {
    const v = await modal({ title: t("nw.add"), wide: true, body: `<div class="two-col">${field("m-code", t("nw.code"), `<input id="m-code">`)}${field("m-name", t("nw.name"), `<input id="m-name">`)}</div>
      <div class="two-col">${field("m-cat", t("nw.cat"), `<input id="m-cat" value="staples">`)}${field("m-storage", t("nw.storage"), `<select id="m-storage"><option value="AMBIENT">${t("nw.ambient")}</option><option value="COLD">${t("nw.cold")}</option></select>`)}</div>
      <div class="two-col">${field("m-tmin", t("nw.tmin"), `<input type="number" id="m-tmin" value="2">`)}${field("m-tmax", t("nw.tmax"), `<input type="number" id="m-tmax" value="6">`)}</div>
      <div class="two-col">${field("m-shelf", t("nw.shelf"), `<input type="number" id="m-shelf" value="180">`)}${field("m-safety", t("nw.safety"), `<input type="number" id="m-safety" value="10">`)}</div>
      <div class="two-col">${field("m-sup", t("nw.supplier"), `<select id="m-sup">${d.suppliers.map((s) => `<option value="${s.supplier_id}">${esc(s.name)}</option>`).join("")}</select>`)}${field("m-cost", t("nw.cost"), `<input type="number" id="m-cost">`)}</div>
      <div class="two-col">${field("m-moq", t("nw.moq"), `<input type="number" id="m-moq" value="10">`)}${field("m-lead", t("nw.lead"), `<input type="number" id="m-lead" value="4">`)}</div>
      <div class="two-col">${field("m-like", t("nw.like"), `<select id="m-like"><option value="">—</option>${d.all_products.map((x) => `<option value="${x.sku_id}">${esc(x.sku_name)}</option>`).join("")}</select>`)}
        ${field("m-scale", t("nw.scale"), `<input type="number" id="m-scale" value="60">`)}</div>${nameField()}`,
      confirm: t("nw.add"),
      submit: async (x) => { const r = await post("/api/new-products", { sku_id: x.code, sku_name: x.name, category: x.cat, storage: x.storage, min_temp_c: x.tmin, max_temp_c: x.tmax,
        shelf_life_days: x.shelf, safety_stock: x.safety, supplier_id: x.sup, unit_cost_inr: x.cost, moq_units: x.moq, lead_time_days: x.lead, like_sku_id: x.like, scale: (+x.scale || 60) / 100, by: x.who });
        if (!r.ok) return r.error; toast(t("nw.added", { p: r.data.sku_id })); return null; } });
    if (v) { PRODUCTS = null; state.searchIndex = null; rerender(); }
  });
}
