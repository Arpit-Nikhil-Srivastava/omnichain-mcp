/* OmniChain, round 14: making the dashboard easy for someone using it for the first time.
   - a welcome that asks what your job is
   - a "Start here" page: your daily routine, questions people ask, first steps
   - a simpler menu that shows only the pages for your job (one click shows everything)
   - a short "what this page is for / how to use it" tip on every page
   Everything is remembered in this browser only. */

Object.assign(ICONS, {
  flag: '<path d="M5.5 20.5V4M5.5 4.5h11l-2 4 2 4h-11"/>',
  minus: '<path d="M6 12h12"/>',
  grid: '<path d="M4.5 4.5h6v6h-6zM13.5 4.5h6v6h-6zM4.5 13.5h6v6h-6zM13.5 13.5h6v6h-6z"/>',
  close: '<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>',
});

const PAGES = ["start", "today", "shipments", "receive", "map", "suppliers", "stock", "clearance", "transfers", "counts", "writeoffs",
  "whatif", "warehouse", "custorders", "live", "promise", "orders", "plan", "claims", "classes", "unusual", "newprod",
  "management", "report", "accuracy", "activity", "settings", "import", "health"];

const ROLES = {
  owner: { icon: "chart", pages: ["start", "today", "management", "report", "orders", "plan", "claims", "classes", "accuracy", "suppliers", "activity", "settings"],
    routine: ["today", "management", "orders", "plan", "claims"], questions: ["q.business", "q.buy", "q.supplier", "q.expire", "q.forecast", "q.who"] },
  warehouse: { icon: "boxes", pages: ["start", "today", "receive", "shipments", "warehouse", "counts", "transfers", "writeoffs", "clearance", "stock", "map"],
    routine: ["today", "receive", "warehouse", "transfers", "counts", "writeoffs"], questions: ["q.truck", "q.expire", "q.out", "q.count", "q.damaged", "q.find"] },
  sales: { icon: "handshake", pages: ["start", "today", "custorders", "promise", "live", "stock", "unusual", "clearance"],
    routine: ["today", "custorders", "promise", "live"], questions: ["q.promise", "q.out", "q.selling", "q.order", "q.return", "q.find"] },
  buyer: { icon: "stamp", pages: ["start", "today", "stock", "plan", "orders", "suppliers", "claims", "shipments", "map", "whatif", "classes", "unusual", "newprod", "accuracy", "clearance"],
    routine: ["today", "stock", "plan", "orders", "suppliers", "unusual"], questions: ["q.out", "q.buy", "q.supplier", "q.truck", "q.forecast", "q.newprod"] },
  all: { icon: "grid", pages: PAGES, routine: ["today", "stock", "custorders", "plan", "orders", "management"],
    questions: ["q.out", "q.promise", "q.buy", "q.truck", "q.expire", "q.business"] },
};
const QUESTIONS = { "q.out": "stock", "q.promise": "promise", "q.buy": "plan", "q.truck": "shipments", "q.expire": "clearance",
  "q.supplier": "suppliers", "q.business": "management", "q.selling": "live", "q.forecast": "accuracy", "q.who": "activity",
  "q.import": "import", "q.unusual": "unusual", "q.count": "counts", "q.damaged": "writeoffs", "q.find": "search",
  "q.order": "custorders", "q.return": "custorders", "q.newprod": "newprod" };
const ACCOUNT_ROLE = { picker: "warehouse", sales: "sales", manager: "buyer", director: "owner", admin: "owner" };

Object.assign(I18N.en, {
  "nav.start": "Start here", "page.start": "Start here", "sub.start": "What to do each day in your job, and where to find it.",
  "sub.transfers": "Move stock from a hub with spare to one running low.", "sub.counts": "Count shelves a few bins at a time, on a phone.",
  "sub.writeoffs": "Remove damaged, expired or lost stock, with approval.", "sub.custorders": "Customer orders from order to dispatch, and returns.",
  "sub.live": "Sales from shop billing systems as they happen.", "sub.plan": "What to buy this week, within a budget.",
  "sub.claims": "Money to claim back from suppliers.", "sub.classes": "Which products matter most, and how steady they sell.",
  "sub.unusual": "Sales days that don't look normal.", "sub.newprod": "Forecasts for products with little history.",
  "role.owner": "Owner or manager", "role.owner.d": "How the business is doing, approvals, money",
  "role.warehouse": "Warehouse", "role.warehouse.d": "Receiving trucks, picking, counting, moving stock",
  "role.sales": "Sales", "role.sales.d": "Customer orders, promises, today's sales",
  "role.buyer": "Buying & planning", "role.buyer.d": "Forecasts, what to order, suppliers",
  "role.all": "Show me everything", "role.all.d": "Explore all 29 pages",
  "wl.t": "Welcome to OmniChain", "wl.d": "OmniChain helps a food & grocery distributor see what needs doing today: stock that will run out, trucks that are late, orders to approve. Tell us your job and we'll show you the pages you need.",
  "wl.q": "What do you do?", "wl.demo": "This is demo data for an imaginary company, so feel free to click anything. Nothing here is real, and it can be reset at any time.",
  "wl.later": "Skip for now",
  "st.hello": "Hello{n}! Here is how to use OmniChain as {r}.", "st.helloAll": "Hello{n}! Here is a quick map of OmniChain.",
  "st.change": "Change job", "st.routine": "Your daily routine", "st.routineH": "Do these in order, it takes about 10 minutes a day.",
  "st.open": "Open", "st.questions": "Questions you can answer here", "st.first": "First steps", "st.firstH": "{a} of {b} done",
  "st.f.role": "Choose your job", "st.f.today": "Open the Dashboard", "st.f.tour": "Take the 1-minute tour",
  "st.f.three": "Open 3 pages of your routine", "st.f.search": "Find something with Ctrl + K", "st.f.lang": "Try Hindi or dark mode",
  "st.tour": "Take the tour", "st.help": "Stuck?", "st.helpD": "Press ? for shortcuts and the meaning of every word, or Ctrl + K to jump to any product, truck or page. Words with a dotted line show their meaning when you point at them.",
  "st.demo": "Demo data: OmniChain Foods, an imaginary distributor. Click anything; to start fresh, run python -m omnichain.reset.",
  "st.ai": "Ask Claude", "st.aiD": "In Claude Desktop you can ask in plain words, for example “What will run out this week?” or “Draft an order for paneer”. Claude reads the same data; people still approve every purchase.",
  "nav.showAll": "Show all pages ({n} more)", "nav.showMine": "Show only my pages",
  "gd.hide": "Hide tip", "gd.show": "Page tip", "gd.allOff": "Tips are hidden on every page.", "gd.allOn": "Show tips again",
  "do.today": "Check what needs action", "do.shipments": "Look for late or warm trucks", "do.receive": "Receive trucks as they arrive",
  "do.map": "See where every truck is", "do.suppliers": "Compare suppliers", "do.stock": "See what will run out",
  "do.clearance": "Save stock that may expire", "do.transfers": "Send and receive transfers", "do.counts": "Count a few bins",
  "do.writeoffs": "Write off damaged stock", "do.whatif": "Try a what-if", "do.warehouse": "Pick today's customer orders",
  "do.custorders": "Take and track customer orders", "do.live": "Watch today's sales", "do.promise": "Check before promising a date",
  "do.orders": "Approve purchase orders", "do.plan": "Review this week's buying plan", "do.claims": "Claim money back from suppliers",
  "do.classes": "See which products matter most", "do.unusual": "Check unusual sales", "do.newprod": "Set up new products",
  "do.management": "See the business on one page", "do.report": "Read and share the daily report", "do.accuracy": "Check the forecast's accuracy",
  "do.activity": "See who did what", "do.settings": "Adjust the rules", "do.import": "Load your own data", "do.health": "Check everything works",
  "q.out": "Will we run out of something soon?", "q.promise": "Can I promise 50 units by Friday?", "q.buy": "What should we buy this week?",
  "q.truck": "Which truck is late or too warm?", "q.expire": "What will expire before it sells?", "q.supplier": "Which supplier can we trust?",
  "q.business": "How is the business doing?", "q.selling": "What is selling right now?", "q.forecast": "How accurate is the forecast?",
  "q.who": "Who approved this order?", "q.import": "How do I load my own products?", "q.unusual": "Is something selling strangely?",
  "q.count": "Is the stock on the shelf what the system says?", "q.damaged": "Some stock is damaged. What now?",
  "q.find": "Where is a product, truck or batch?", "q.order": "A customer wants to order. Where?", "q.return": "A customer is sending goods back",
  "q.newprod": "We're launching a new product. How much will it sell?",
  "tour.8.t": "Start here", "tour.8.d": "Your daily routine and the questions this tool answers, for your job. The menu shows only your pages; “Show all pages” at the bottom shows the rest.",
  "gl.abc": "ABC-XYZ", "gl.abc.d": "A, B, C ranks products by value sold (A = the few that make up 80%). X, Y, Z ranks how steady their weekly sales are (X steady, Z erratic).",
  "gl.backorder": "Back-order", "gl.backorder.d": "An order taken even though there isn't enough stock yet; the shortfall is delivered later.",
  "gl.cycle": "Stock count (cycle count)", "gl.cycle.d": "Counting a few bins every day instead of closing the warehouse once a year to count everything.",
  "gl.writeoff": "Write-off", "gl.writeoff.d": "Removing stock from the books because it is damaged, expired or lost. Its cost becomes a loss.",
  "gl.shrink": "Shrinkage", "gl.shrink.d": "Stock lost to damage, expiry or theft, as a share of the cost of goods sold.",
  "gl.apikey": "API key", "gl.apikey.d": "A secret password a shop's billing software uses to send sales to OmniChain.",
  "gl.oneoff": "One-off", "gl.oneoff.d": "A sales spike that won't repeat (a single bulk order). Marked as one-off, the forecast ignores it.",
  "gl.like": "Similar product (new products)", "gl.like.d": "A new product borrows the forecast of an existing one it should sell like, times a scale.",
});
Object.assign(I18N.hi, {
  "nav.start": "यहाँ से शुरू करें", "page.start": "यहाँ से शुरू करें", "sub.start": "आपके काम में रोज़ क्या करना है, और वह कहाँ मिलेगा।",
  "sub.transfers": "फ़ालतू स्टॉक वाले हब से कम स्टॉक वाले हब में माल भेजें।", "sub.counts": "फ़ोन पर कुछ बिन रोज़ गिनें।",
  "sub.writeoffs": "टूटा, एक्सपायर या खोया स्टॉक मंज़ूरी के साथ हटाएँ।", "sub.custorders": "ऑर्डर से डिस्पैच तक ग्राहक ऑर्डर, और वापसी।",
  "sub.live": "दुकानों के बिलिंग सिस्टम से आती बिक्री, उसी समय।", "sub.plan": "इस हफ़्ते क्या ख़रीदें, बजट के अंदर।",
  "sub.claims": "सप्लायर से वापस लेने लायक़ पैसा।", "sub.classes": "कौन से प्रोडक्ट सबसे ज़रूरी हैं, और कितनी स्थिर बिक्री है।",
  "sub.unusual": "बिक्री के असामान्य दिन।", "sub.newprod": "कम इतिहास वाले प्रोडक्ट का अनुमान।",
  "role.owner": "मालिक या मैनेजर", "role.owner.d": "बिज़नेस कैसा चल रहा है, मंज़ूरियाँ, पैसा",
  "role.warehouse": "वेयरहाउस", "role.warehouse.d": "ट्रक लेना, पिकिंग, गिनती, स्टॉक भेजना",
  "role.sales": "सेल्स", "role.sales.d": "ग्राहक ऑर्डर, वादे, आज की बिक्री",
  "role.buyer": "ख़रीद और योजना", "role.buyer.d": "अनुमान, क्या ऑर्डर करें, सप्लायर",
  "role.all": "सब कुछ दिखाएँ", "role.all.d": "सभी 29 पेज देखें",
  "wl.t": "OmniChain में स्वागत है", "wl.d": "OmniChain एक खाद्य और किराना वितरक को दिखाता है कि आज क्या करना है: कौन सा स्टॉक ख़त्म होगा, कौन से ट्रक देर से हैं, कौन से ऑर्डर मंज़ूर करने हैं। अपना काम बताइए, हम आपके काम के पेज दिखाएँगे।",
  "wl.q": "आप क्या करते हैं?", "wl.demo": "यह एक काल्पनिक कंपनी का डेमो डेटा है, इसलिए कुछ भी क्लिक करें। यहाँ कुछ भी असली नहीं है, और इसे कभी भी रीसेट किया जा सकता है।",
  "wl.later": "अभी छोड़ें",
  "st.hello": "नमस्ते{n}! {r} के रूप में OmniChain ऐसे इस्तेमाल करें।", "st.helloAll": "नमस्ते{n}! यह रहा OmniChain का छोटा नक़्शा।",
  "st.change": "काम बदलें", "st.routine": "आपका रोज़ का काम", "st.routineH": "इन्हें क्रम से करें, रोज़ लगभग 10 मिनट लगते हैं।",
  "st.open": "खोलें", "st.questions": "सवाल जिनके जवाब यहाँ मिलते हैं", "st.first": "पहले क़दम", "st.firstH": "{b} में से {a} पूरे",
  "st.f.role": "अपना काम चुनें", "st.f.today": "डैशबोर्ड खोलें", "st.f.tour": "1 मिनट का टूर लें",
  "st.f.three": "अपने रोज़ के काम के 3 पेज खोलें", "st.f.search": "Ctrl + K से कुछ खोजें", "st.f.lang": "हिंदी या डार्क मोड आज़माएँ",
  "st.tour": "टूर लें", "st.help": "अटक गए?", "st.helpD": "शॉर्टकट और हर शब्द का मतलब देखने के लिए ? दबाएँ, या किसी भी प्रोडक्ट, ट्रक या पेज पर जाने के लिए Ctrl + K। बिंदु वाली रेखा वाले शब्द पर माउस ले जाएँ तो मतलब दिखेगा।",
  "st.demo": "डेमो डेटा: OmniChain Foods, एक काल्पनिक वितरक। कुछ भी क्लिक करें; नए सिरे से शुरू करने के लिए python -m omnichain.reset चलाएँ।",
  "st.ai": "Claude से पूछें", "st.aiD": "Claude Desktop में सीधे शब्दों में पूछें, जैसे “इस हफ़्ते क्या ख़त्म होगा?” या “पनीर का ऑर्डर ड्राफ़्ट करो”। Claude वही डेटा पढ़ता है; हर ख़रीद को इंसान ही मंज़ूर करता है।",
  "nav.showAll": "सभी पेज दिखाएँ ({n} और)", "nav.showMine": "सिर्फ़ मेरे पेज दिखाएँ",
  "gd.hide": "टिप छिपाएँ", "gd.show": "पेज टिप", "gd.allOff": "हर पेज पर टिप छिपी हैं।", "gd.allOn": "टिप फिर दिखाएँ",
  "do.today": "देखें क्या करना ज़रूरी है", "do.shipments": "देर से या गर्म ट्रक देखें", "do.receive": "ट्रक आते ही दर्ज करें",
  "do.map": "हर ट्रक कहाँ है देखें", "do.suppliers": "सप्लायरों की तुलना करें", "do.stock": "देखें क्या ख़त्म होगा",
  "do.clearance": "एक्सपायर होने वाला स्टॉक बचाएँ", "do.transfers": "ट्रांसफ़र भेजें और प्राप्त करें", "do.counts": "कुछ बिन गिनें",
  "do.writeoffs": "टूटा स्टॉक राइट-ऑफ़ करें", "do.whatif": "अगर-तो आज़माएँ", "do.warehouse": "आज के ग्राहक ऑर्डर उठाएँ",
  "do.custorders": "ग्राहक ऑर्डर लें और ट्रैक करें", "do.live": "आज की बिक्री देखें", "do.promise": "तारीख़ का वादा करने से पहले जाँचें",
  "do.orders": "ख़रीद ऑर्डर मंज़ूर करें", "do.plan": "इस हफ़्ते की ख़रीद योजना देखें", "do.claims": "सप्लायर से पैसा वापस माँगें",
  "do.classes": "देखें कौन से प्रोडक्ट सबसे ज़रूरी हैं", "do.unusual": "असामान्य बिक्री जाँचें", "do.newprod": "नए प्रोडक्ट सेट करें",
  "do.management": "पूरा बिज़नेस एक पेज पर देखें", "do.report": "रोज़ की रिपोर्ट पढ़ें और भेजें", "do.accuracy": "अनुमान की सटीकता देखें",
  "do.activity": "देखें किसने क्या किया", "do.settings": "नियम बदलें", "do.import": "अपना डेटा लोड करें", "do.health": "जाँचें सब ठीक चल रहा है",
  "q.out": "क्या जल्द कुछ ख़त्म होने वाला है?", "q.promise": "क्या मैं शुक्रवार तक 50 यूनिट का वादा कर सकता हूँ?", "q.buy": "इस हफ़्ते क्या ख़रीदें?",
  "q.truck": "कौन सा ट्रक देर से या ज़्यादा गर्म है?", "q.expire": "बिकने से पहले क्या एक्सपायर होगा?", "q.supplier": "किस सप्लायर पर भरोसा करें?",
  "q.business": "बिज़नेस कैसा चल रहा है?", "q.selling": "अभी क्या बिक रहा है?", "q.forecast": "अनुमान कितना सही है?",
  "q.who": "यह ऑर्डर किसने मंज़ूर किया?", "q.import": "अपने प्रोडक्ट कैसे लोड करूँ?", "q.unusual": "क्या कुछ अजीब तरह से बिक रहा है?",
  "q.count": "क्या शेल्फ़ पर उतना ही स्टॉक है जितना सिस्टम कहता है?", "q.damaged": "कुछ स्टॉक टूट गया है, अब क्या?",
  "q.find": "कोई प्रोडक्ट, ट्रक या बैच कहाँ है?", "q.order": "ग्राहक ऑर्डर देना चाहता है, कहाँ लूँ?", "q.return": "ग्राहक माल वापस भेज रहा है",
  "q.newprod": "नया प्रोडक्ट लॉन्च हो रहा है, कितना बिकेगा?",
  "tour.8.t": "यहाँ से शुरू करें", "tour.8.d": "आपके काम के लिए रोज़ का काम और वे सवाल जिनका जवाब यह टूल देता है। मेन्यू सिर्फ़ आपके पेज दिखाता है; नीचे “सभी पेज दिखाएँ” से बाक़ी दिखते हैं।",
  "gl.abc": "ABC-XYZ", "gl.abc.d": "A, B, C प्रोडक्ट को बिकी क़ीमत से रैंक करता है (A = वे कुछ जो 80% बनाते हैं)। X, Y, Z बताता है हफ़्ते की बिक्री कितनी स्थिर है (X स्थिर, Z बेतरतीब)।",
  "gl.backorder": "बैक-ऑर्डर", "gl.backorder.d": "स्टॉक पूरा न होने पर भी लिया गया ऑर्डर; कमी बाद में भेजी जाती है।",
  "gl.cycle": "स्टॉक गिनती (साइकिल काउंट)", "gl.cycle.d": "साल में एक बार गोदाम बंद करके सब गिनने के बजाय रोज़ कुछ बिन गिनना।",
  "gl.writeoff": "राइट-ऑफ़", "gl.writeoff.d": "टूटा, एक्सपायर या खोया स्टॉक किताबों से हटाना। उसकी लागत नुक़सान बनती है।",
  "gl.shrink": "श्रिंकेज", "gl.shrink.d": "टूट-फूट, एक्सपायरी या चोरी से खोया स्टॉक, बिके माल की लागत के हिस्से के रूप में।",
  "gl.apikey": "API कुंजी", "gl.apikey.d": "एक गुप्त पासवर्ड जिससे दुकान का बिलिंग सॉफ़्टवेयर OmniChain को बिक्री भेजता है।",
  "gl.oneoff": "एक बार का", "gl.oneoff.d": "बिक्री का ऐसा उछाल जो दोबारा नहीं होगा (एक बड़ा ऑर्डर)। एक बार का माना जाए तो अनुमान उसे नज़रअंदाज़ करता है।",
  "gl.like": "मिलता-जुलता प्रोडक्ट (नए प्रोडक्ट)", "gl.like.d": "नया प्रोडक्ट किसी मौजूदा प्रोडक्ट का अनुमान × एक पैमाना उधार लेता है।",
});

/* Page tips: one sentence about the page, then the steps to use it. */
const GUIDE = {
  en: {
    start: ["Your starting point: what to do each day in your job, and where to find it.", ["Pick your job", "Follow the daily routine from the top", "Come back here from the top of the menu any time"]],
    today: ["Everything that needs a decision now, most urgent first.", ["Start with the red “Act now” list", "Click a row to see why and what to do", "Use ⋮ to mark it handled when done"]],
    shipments: ["Every delivery on the road or arrived recently, with its temperature log.", ["Look at late or too-warm trucks first", "Click a shipment for its temperature chart", "When it arrives, book it on Receive a truck"]],
    receive: ["Book an arriving truck into stock, step by step, on a phone or computer.", ["Pick the shipment or scan its label", "Count what arrived and check the temperature", "Scan the bin you put it in"]],
    map: ["Where every truck is now, and the weather on its route.", ["Red markers need attention", "Click a truck for its details"]],
    suppliers: ["How reliable each supplier is: on time, complete and cold enough.", ["Compare scores before choosing a supplier", "Check real against promised delivery days", "Open the monthly review before a supplier meeting"]],
    stock: ["How long each product's stock will last, and what to reorder.", ["Pick a product", "Read the forecast and the run-out date", "Follow the suggestion or create a purchase order"]],
    clearance: ["Stock that may expire before it sells, and the cheapest way to save it.", ["Start with the biggest amount", "Choose discount, transfer or donation", "Write off what can't be saved"]],
    transfers: ["Move stock from a hub with spare to a hub running low.", ["Send a suggested transfer", "Receive it at the other hub when the truck arrives"]],
    counts: ["Count shelves a few bins at a time, on a phone.", ["Start a count (one aisle is a good start)", "Scan a bin and type what is on the shelf", "A manager checks the big differences"]],
    writeoffs: ["Remove damaged, expired or lost stock from the books, with approval.", ["Write off a batch and give a reason", "Big amounts wait for a manager", "Watch the monthly total by reason"]],
    whatif: ["Try “what if demand changes?” without changing anything real.", ["Pick a product", "Move the demand slider", "See when stock runs out and what to order"]],
    warehouse: ["The shortest walk through the warehouse to pick today's orders.", ["Choose the hub", "Follow the numbered route", "Confirm when everything is picked"]],
    custorders: ["Customer orders from taking the order to dispatch, plus returns.", ["New order: stock is checked before you promise", "Pick it on Warehouse picking", "Dispatch here and print the delivery note"]],
    live: ["Sales from shop billing systems as they happen.", ["Watch for products “selling faster than forecast”", "Try the shop simulator for a demo", "An admin connects real shops with an API key"]],
    promise: ["Can we deliver this many units by this date? A clear yes or no, with the reason.", ["Enter product, quantity, hub and date", "Read the answer and the earliest full date", "Save it as a customer order"]],
    orders: ["Purchase orders waiting for approval: the AI drafts, people decide.", ["Open a draft and read why it was made", "Approve or reject (big ones need a director)", "Every step goes into the Activity log"]],
    plan: ["What to buy this week for every product, within a budget.", ["Set this week's budget", "Check the list, most urgent first", "Create the purchase-order drafts in one click"]],
    claims: ["Money to claim back from suppliers for short, warm or late deliveries.", ["Raise a suggested claim", "Send the ready-made email", "Record what the supplier credited"]],
    classes: ["Which products matter most (A, B, C) and how steady their sales are (X, Y, Z).", ["Click a box to see its products", "A products get more safety stock", "Use the advice column"]],
    unusual: ["Sales days that don't look normal: spikes, and products that stopped selling.", ["Check stopped sales first (often an empty shelf)", "For a one-off spike, click “Treat as one-off”"]],
    newprod: ["Forecasts for products with little or no sales history.", ["Add a product and pick one it sells like", "After two weeks the scale is learned from its own sales"]],
    management: ["The business on one page, for owners: sales, stock value, risks and suppliers.", ["Read the tiles from the top", "Compare with last month and last year"]],
    report: ["A one-page summary of the day that you can print or email.", ["Read it", "Print it or send it"]],
    accuracy: ["How good the forecast is, tested honestly on weeks it never saw.", ["Lower error is better", "Compare with the simple 28-day average", "Retrain after loading new data"]],
    activity: ["Who did what and when: every approval, change and AI action.", ["Filter by type or person", "Export it for an audit"]],
    settings: ["The business rules: limits, buffers and alerts. Every change is logged.", ["Change a value and save", "Values outside the safe range are refused", "Reset to defaults at any time"]],
    import: ["Load your own data from Excel or CSV.", ["Download a template", "Fill it in in Excel", "Upload it: every row is checked before anything is saved"]],
    health: ["Is everything working? Data, model, backups and alerts.", ["Green is fine", "For anything red, follow the fix shown"]],
  },
  hi: {
    start: ["आपकी शुरुआत: आपके काम में रोज़ क्या करना है, और वह कहाँ मिलेगा।", ["अपना काम चुनें", "रोज़ का काम ऊपर से शुरू करें", "मेन्यू में सबसे ऊपर से कभी भी यहाँ लौटें"]],
    today: ["वह सब जिस पर अभी फ़ैसला चाहिए, सबसे ज़रूरी पहले।", ["लाल “अभी करें” सूची से शुरू करें", "क्यों और क्या करना है देखने के लिए पंक्ति पर क्लिक करें", "हो जाने पर ⋮ से निपटा हुआ चुनें"]],
    shipments: ["रास्ते में या हाल में पहुँची हर डिलीवरी, तापमान लॉग के साथ।", ["पहले देर से या गर्म ट्रक देखें", "तापमान चार्ट के लिए शिपमेंट पर क्लिक करें", "पहुँचने पर “ट्रक प्राप्त करें” पर दर्ज करें"]],
    receive: ["आए हुए ट्रक को क़दम-दर-क़दम स्टॉक में दर्ज करें, फ़ोन या कंप्यूटर पर।", ["शिपमेंट चुनें या उसका लेबल स्कैन करें", "जो आया वह गिनें और तापमान जाँचें", "जिस बिन में रखा उसे स्कैन करें"]],
    map: ["हर ट्रक अभी कहाँ है, और उसके रास्ते का मौसम।", ["लाल निशानों पर ध्यान दें", "विवरण के लिए ट्रक पर क्लिक करें"]],
    suppliers: ["हर सप्लायर कितना भरोसेमंद है: समय पर, पूरा और ठंडा।", ["सप्लायर चुनने से पहले स्कोर मिलाएँ", "वादे और असली डिलीवरी दिन मिलाएँ", "सप्लायर मीटिंग से पहले मासिक समीक्षा खोलें"]],
    stock: ["हर प्रोडक्ट का स्टॉक कितने दिन चलेगा, और क्या दोबारा मँगाना है।", ["प्रोडक्ट चुनें", "अनुमान और ख़त्म होने की तारीख़ पढ़ें", "सुझाव मानें या ख़रीद ऑर्डर बनाएँ"]],
    clearance: ["वह स्टॉक जो बिकने से पहले एक्सपायर हो सकता है, और उसे बचाने का सबसे सस्ता तरीक़ा।", ["सबसे बड़ी रक़म से शुरू करें", "छूट, ट्रांसफ़र या दान चुनें", "जो न बचे उसे राइट-ऑफ़ करें"]],
    transfers: ["फ़ालतू स्टॉक वाले हब से कम स्टॉक वाले हब में माल भेजें।", ["सुझाया ट्रांसफ़र भेजें", "ट्रक पहुँचने पर दूसरे हब पर प्राप्त करें"]],
    counts: ["फ़ोन पर कुछ बिन रोज़ गिनें।", ["गिनती शुरू करें (एक गली अच्छी शुरुआत है)", "बिन स्कैन करें और शेल्फ़ पर जो है लिखें", "बड़े फ़र्क़ मैनेजर जाँचता है"]],
    writeoffs: ["टूटा, एक्सपायर या खोया स्टॉक मंज़ूरी के साथ किताबों से हटाएँ।", ["बैच राइट-ऑफ़ करें और कारण दें", "बड़ी रक़म मैनेजर की मंज़ूरी का इंतज़ार करती है", "महीने का कुल, कारण के हिसाब से देखें"]],
    whatif: ["“अगर माँग बदले तो?” आज़माएँ, कुछ भी असली बदले बिना।", ["प्रोडक्ट चुनें", "माँग का स्लाइडर खिसकाएँ", "देखें स्टॉक कब ख़त्म होगा और क्या मँगाना है"]],
    warehouse: ["आज के ऑर्डर उठाने के लिए गोदाम में सबसे छोटा रास्ता।", ["हब चुनें", "क्रम वाले रास्ते पर चलें", "सब उठ जाने पर पुष्टि करें"]],
    custorders: ["ऑर्डर लेने से डिस्पैच तक ग्राहक ऑर्डर, और वापसी।", ["नया ऑर्डर: वादे से पहले स्टॉक जाँचा जाता है", "वेयरहाउस पिकिंग पर उठाएँ", "यहाँ से भेजें और डिलीवरी नोट छापें"]],
    live: ["दुकानों के बिलिंग सिस्टम से आती बिक्री, उसी समय।", ["“अनुमान से तेज़ बिक रहे” प्रोडक्ट देखें", "डेमो के लिए दुकान सिम्युलेटर आज़माएँ", "एडमिन API कुंजी से असली दुकानें जोड़ता है"]],
    promise: ["क्या हम इस तारीख़ तक इतनी यूनिट दे सकते हैं? साफ़ हाँ या ना, कारण के साथ।", ["प्रोडक्ट, मात्रा, हब और तारीख़ डालें", "जवाब और सबसे जल्दी पूरी तारीख़ पढ़ें", "इसे ग्राहक ऑर्डर के रूप में सेव करें"]],
    orders: ["मंज़ूरी का इंतज़ार करते ख़रीद ऑर्डर: AI ड्राफ़्ट करता है, फ़ैसला इंसान करते हैं।", ["ड्राफ़्ट खोलें और पढ़ें क्यों बना", "मंज़ूर या अस्वीकार करें (बड़े ऑर्डर पर डायरेक्टर)", "हर क़दम गतिविधि लॉग में जाता है"]],
    plan: ["इस हफ़्ते हर प्रोडक्ट के लिए क्या ख़रीदें, बजट के अंदर।", ["इस हफ़्ते का बजट रखें", "सूची देखें, सबसे ज़रूरी पहले", "एक क्लिक में ख़रीद ऑर्डर ड्राफ़्ट बनाएँ"]],
    claims: ["कम, गर्म या देर से आई डिलीवरी के लिए सप्लायर से वापस लेने लायक़ पैसा।", ["सुझाया क्लेम उठाएँ", "तैयार ईमेल भेजें", "सप्लायर ने जो क्रेडिट किया वह दर्ज करें"]],
    classes: ["कौन से प्रोडक्ट सबसे ज़रूरी हैं (A, B, C) और उनकी बिक्री कितनी स्थिर है (X, Y, Z)।", ["प्रोडक्ट देखने के लिए किसी डिब्बे पर क्लिक करें", "A प्रोडक्ट को ज़्यादा सेफ़्टी स्टॉक मिलता है", "“क्या करें” कॉलम देखें"]],
    unusual: ["बिक्री के असामान्य दिन: उछाल, और प्रोडक्ट जिनकी बिक्री रुक गई।", ["पहले रुकी बिक्री देखें (अक्सर ख़ाली शेल्फ़)", "एक बार के उछाल पर “एक बार का मानें” क्लिक करें"]],
    newprod: ["कम या बिना बिक्री इतिहास वाले प्रोडक्ट का अनुमान।", ["प्रोडक्ट जोड़ें और चुनें वह किस जैसा बिकेगा", "दो हफ़्ते बाद पैमाना उसकी अपनी बिक्री से सीखा जाता है"]],
    management: ["मालिकों के लिए पूरा बिज़नेस एक पेज पर: बिक्री, स्टॉक की क़ीमत, जोखिम और सप्लायर।", ["ऊपर से टाइल्स पढ़ें", "पिछले महीने और पिछले साल से तुलना करें"]],
    report: ["दिन का एक पेज का सार जिसे आप छाप या ईमेल कर सकते हैं।", ["पढ़ें", "छापें या भेजें"]],
    accuracy: ["अनुमान कितना अच्छा है, उन हफ़्तों पर ईमानदारी से जाँचा जो उसने कभी नहीं देखे।", ["कम ग़लती बेहतर है", "सीधे 28 दिन के औसत से तुलना करें", "नया डेटा लोड करने के बाद दोबारा ट्रेन करें"]],
    activity: ["किसने क्या और कब किया: हर मंज़ूरी, बदलाव और AI काम।", ["प्रकार या व्यक्ति से छाँटें", "ऑडिट के लिए एक्सपोर्ट करें"]],
    settings: ["बिज़नेस के नियम: सीमाएँ, बफ़र और अलर्ट। हर बदलाव दर्ज होता है।", ["मान बदलें और सेव करें", "सुरक्षित सीमा से बाहर के मान अस्वीकार होते हैं", "कभी भी डिफ़ॉल्ट पर लौटें"]],
    import: ["Excel या CSV से अपना डेटा लोड करें।", ["टेम्पलेट डाउनलोड करें", "Excel में भरें", "अपलोड करें: सेव से पहले हर पंक्ति जाँची जाती है"]],
    health: ["क्या सब ठीक चल रहा है? डेटा, मॉडल, बैकअप और अलर्ट।", ["हरा मतलब ठीक", "लाल हो तो दिखाया गया उपाय करें"]],
  },
};

/* ------------------------------------------------------------------ */
/* What this browser remembers                                          */
/* ------------------------------------------------------------------ */
const pref = {
  get role() { const a = AUTH.user && ACCOUNT_ROLE[AUTH.user.role]; return memory.get("omnichain-role") || a || null; },
  set role(v) { memory.set("omnichain-role", v); },
  get showAll() { return memory.get("omnichain-nav-all") === "1"; },
  set showAll(v) { memory.set("omnichain-nav-all", v ? "1" : "0"); },
  list(k) { try { return JSON.parse(memory.get(k) || "[]"); } catch { return []; } },
  add(k, v) { const l = pref.list(k); if (!l.includes(v)) { l.push(v); memory.set(k, JSON.stringify(l)); } },
  drop(k, v) { memory.set(k, JSON.stringify(pref.list(k).filter((x) => x !== v))); },
};

/* ------------------------------------------------------------------ */
/* Menu: "Start here" on top, and only the pages for your job           */
/* ------------------------------------------------------------------ */
(function addStartButton() {
  const b = document.createElement("button");
  b.dataset.tab = "start";
  b.innerHTML = `<span class="ico" data-ico="flag"></span><span class="label" data-i18n="nav.start">Start here</span>`;
  b.addEventListener("click", () => go("start"));
  $("#nav").prepend(b);
  const more = document.createElement("button");
  more.className = "nav-more"; more.id = "nav-more";
  more.addEventListener("click", () => { pref.showAll = !pref.showAll; applyMenu(); });
  $("#nav").append(more);
})();

function applyMenu() {
  const role = pref.role;
  const mine = new Set((ROLES[role] || ROLES.all).pages);
  const simple = role && role !== "all" && !pref.showAll;
  let hidden = 0;
  $$("#nav > button[data-tab]").forEach((b) => {
    const off = simple && !mine.has(b.dataset.tab) && b.dataset.tab !== state.tab;
    b.hidden = off; if (off) hidden += 1;
  });
  // a group title only shows when one of its pages does
  $$("#nav > .group").forEach((g) => {
    let el = g.nextElementSibling, any = false;
    while (el && !el.classList.contains("group")) { if (el.dataset.tab && !el.hidden) any = true; el = el.nextElementSibling; }
    g.hidden = !any;
  });
  const more = $("#nav-more");
  const showToggle = role && role !== "all";
  more.hidden = !showToggle;
  more.innerHTML = `${icon(pref.showAll ? "minus" : "plus")}<span class="label">${pref.showAll ? t("nav.showMine") : t("nav.showAll", { n: hidden })}</span>`;
}

/* ------------------------------------------------------------------ */
/* Page tip under every page title                                      */
/* ------------------------------------------------------------------ */
(function addGuideSlot() {
  const slot = document.createElement("div");
  slot.id = "page-guide";
  $("main .pagehead").after(slot);
})();

function drawGuide(tab) {
  const slot = $("#page-guide");
  const g = (GUIDE[LANG] || GUIDE.en)[tab] || GUIDE.en[tab];
  const off = pref.list("omnichain-guides-off").includes(tab) || memory.get("omnichain-guides") === "off";
  if (!g || off) {
    slot.innerHTML = g ? `<button class="link guide-show" id="g-show">${icon("help")}${t("gd.show")}</button>` : "";
    const s = $("#g-show"); if (s) s.addEventListener("click", () => { pref.drop("omnichain-guides-off", tab); memory.set("omnichain-guides", "on"); drawGuide(tab); });
    return;
  }
  slot.innerHTML = `<div class="guide"><span class="g-ico">${icon("help")}</span><div class="g-body"><p>${esc(g[0])}</p>
    <ol class="g-steps">${g[1].map((s) => `<li>${esc(s)}</li>`).join("")}</ol></div>
    <button class="icon-btn g-hide" id="g-hide" title="${t("gd.hide")}" aria-label="${t("gd.hide")}">${icon("close")}</button></div>`;
  $("#g-hide").addEventListener("click", () => { pref.add("omnichain-guides-off", tab); drawGuide(tab); });
}

/* go() also draws the tip, keeps the menu right and remembers which pages you've seen. */
const _go = go;
go = function (tab, id) {
  _go(tab, id);
  drawGuide(tab);
  pref.add("omnichain-visited", tab);
  applyMenu();
};
const _applyChrome = applyChrome;
applyChrome = function () { _applyChrome(); applyMenu(); };
const _openSearch = openSearch;
openSearch = function () { pref.add("omnichain-did", "search"); return _openSearch(); };
document.addEventListener("click", (e) => { if (e.target.closest("[data-lang=hi], #theme")) pref.add("omnichain-did", "lang"); }, true);
Object.assign(PAGE_ICONS, { start: "flag", transfers: "swap", counts: "scan", writeoffs: "block", custorders: "doc", live: "pulse",
  plan: "clock", claims: "stamp", classes: "target", unusual: "alert", newprod: "plus" });
CRUMB.start = null;
TOUR.splice(1, 0, { sel: "#nav [data-tab=start]", n: 8 });
Object.assign(GLOSSARY.en, Object.fromEntries(["abc", "backorder", "cycle", "writeoff", "shrink", "apikey", "oneoff", "like"].map((k) => [k + "_r14", [I18N.en["gl." + k], I18N.en["gl." + k + ".d"]]])));
if (GLOSSARY.hi) Object.assign(GLOSSARY.hi, Object.fromEntries(["abc", "backorder", "cycle", "writeoff", "shrink", "apikey", "oneoff", "like"].map((k) => [k + "_r14", [I18N.hi["gl." + k], I18N.hi["gl." + k + ".d"]]])));

/* ------------------------------------------------------------------ */
/* Welcome: what is your job?                                           */
/* ------------------------------------------------------------------ */
function rolePicker(current) {
  return `<div class="role-grid">${Object.keys(ROLES).map((r) => `<button class="role-card ${r === current ? "on" : ""}" data-role="${r}">
    <span class="r-ico">${icon(ROLES[r].icon)}</span><b>${t("role." + r)}</b><span class="muted">${t("role." + r + ".d")}</span></button>`).join("")}</div>`;
}

function showWelcome() {
  const layer = $("#layer");
  layer.innerHTML = `<div class="backdrop"><div class="modal welcome" role="dialog" aria-modal="true" aria-labelledby="wl-t">
    <h2 id="wl-t">${t("wl.t")}</h2><div class="m-body"><p>${t("wl.d")}</p><h3>${t("wl.q")}</h3>${rolePicker(pref.role)}
    <p class="muted wl-demo">${t("wl.demo")}</p></div>
    <div class="m-actions"><div class="seg">${["en", "hi"].map((l) => `<button data-wl-lang="${l}" class="${LANG === l ? "on" : ""}">${l === "en" ? "EN" : "हिं"}</button>`).join("")}</div>
      <span style="flex:1"></span><button class="link" id="wl-later">${t("wl.later")}</button></div></div></div>`;
  $$("[data-role]", layer).forEach((b) => b.addEventListener("click", () => {
    pref.role = b.dataset.role; pref.showAll = false; layer.innerHTML = ""; applyMenu(); go("start");
  }));
  $$("[data-wl-lang]", layer).forEach((b) => b.addEventListener("click", () => { const btn = $(`.top-actions [data-lang=${b.dataset.wlLang}]`); if (btn) btn.click(); showWelcome(); }));
  $("#wl-later").addEventListener("click", () => { pref.role = "all"; layer.innerHTML = ""; applyMenu(); });
  const onKey = (e) => { if (e.key === "Escape" && $(".welcome")) { e.preventDefault(); document.removeEventListener("keydown", onKey, true); $("#wl-later").click(); } };
  document.addEventListener("keydown", onKey, true);
  const first = $("[data-role]", layer); if (first) first.focus();
}

window.firstRun = function () {
  if ($("#layer").children.length) return;
  if (!pref.role) { showWelcome(); return; }
  if (!memory.get("omnichain-tour-done") && state.tab === "start") startTour();
};

/* ------------------------------------------------------------------ */
/* Start here page                                                      */
/* ------------------------------------------------------------------ */
async function renderStart() {
  const role = pref.role || "all";
  const R = ROLES[role];
  const name = me();
  const visited = pref.list("omnichain-visited"), did = pref.list("omnichain-did");
  let s = null;
  try { s = await api("/api/ops-summary"); } catch { /* the page still works without the counts */ }
  let pulse = null;
  try { pulse = await api("/api/pulse"); } catch { /* optional */ }
  const badge = (tab) => {
    if (!s) return "";
    const n = { today: pulse ? pulse.critical.length : null, orders: pulse ? pulse.pending_pos : null, custorders: s.orders_open,
      transfers: s.transfers_on_road, writeoffs: s.approvals, unusual: s.unusual, claims: s.claims, live: s.bills_today }[tab];
    return n ? `<span class="pill show">${n}</span>` : "";
  };
  const steps = [
    ["st.f.role", !!pref.role], ["st.f.today", visited.includes("today")], ["st.f.tour", !!memory.get("omnichain-tour-done")],
    ["st.f.three", R.routine.filter((p) => visited.includes(p)).length >= 3], ["st.f.search", did.includes("search")], ["st.f.lang", did.includes("lang")],
  ];
  const done = steps.filter((x) => x[1]).length;
  actions(`<button class="btn ghost small" id="st-role">${t("st.change")}</button><button class="btn primary small" id="st-tour">${icon("play")}${t("st.tour")}</button>`);
  view().innerHTML = `
    <div class="card st-hello"><p class="st-greet">${role === "all" ? t("st.helloAll", { n: name ? ", " + esc(name.split(" ")[0]) : "" })
      : t("st.hello", { n: name ? ", " + esc(name.split(" ")[0]) : "", r: `<b>${t("role." + role)}</b>` })}</p>
      <p class="muted">${t("st.demo")}</p></div>
    <div class="st-grid">
      <div class="card"><h3>${t("st.routine")}</h3><p class="muted al-hint">${t("st.routineH")}</p>
        <ol class="routine">${R.routine.map((p) => `<li><button class="rt-item" data-link-tab="${p}"><span class="rt-ico">${icon(PAGE_ICONS[p] || "doc")}</span>
          <span class="rt-txt"><b>${t("do." + p)}</b><span class="muted">${esc(((GUIDE[LANG] || GUIDE.en)[p] || [""])[0])}</span></span>
          ${badge(p)}${visited.includes(p) ? `<span class="rt-seen">${icon("check")}</span>` : ""}<span class="rt-go">${t("st.open")}</span></button></li>`).join("")}</ol></div>
      <div class="st-side">
        <div class="card"><h3>${t("st.first")}</h3><div class="meter"><div class="fill" style="width:${(100 * done) / steps.length}%"></div></div>
          <p class="muted al-hint">${t("st.firstH", { a: done, b: steps.length })}</p>
          <ul class="checklist">${steps.map(([k, ok]) => `<li class="${ok ? "ok" : ""}">${icon(ok ? "check" : "dot")}<span>${t(k)}</span></li>`).join("")}</ul></div>
        <div class="card"><h3>${t("st.help")}</h3><p class="muted">${t("st.helpD")}</p></div>
        <div class="card"><h3>${t("st.ai")}</h3><p class="muted">${t("st.aiD")}</p></div>
      </div>
    </div>
    <div class="card" style="margin-top:14px"><h3>${t("st.questions")}</h3><div class="q-grid">${R.questions.map((q) =>
      `<button class="q-item" data-q="${QUESTIONS[q]}">${icon(QUESTIONS[q] === "search" ? "search" : PAGE_ICONS[QUESTIONS[q]] || "doc")}<span>${t(q)}</span></button>`).join("")}</div></div>`;
  $$("[data-q]").forEach((b) => b.addEventListener("click", () => (b.dataset.q === "search" ? openSearch() : go(b.dataset.q))));
  $("#st-role").addEventListener("click", showWelcome);
  $("#st-tour").addEventListener("click", startTour);
}
TABS.start = renderStart;
