"""Keyword rules: which items are relevant, which sector a policy touches, who is exposed.

These are plain word matches, not analysis. Edit the lists below to tune them.
"""
import re


def words(*terms):
    return re.compile(r"\b(?:" + "|".join(terms) + r")\b", re.I)


MARKET = words(
    r"markets?", r"stocks?", r"shares?", r"shareholders?", r"equit(?:y|ies)", "sensex", "nifty", r"ipos?", "sebi",
    "rbi", "reserve bank", "repo", r"rate (?:hike|cut)s?", r"interest rates?", "inflation", "cpi", "wpi", "gdp",
    r"econom\w*", "fiscal", "deficit", "budget", r"tax(?:es|ation)?", "gst", r"tariffs?", r"dut(?:y|ies)",
    "trade", r"exports?", r"imports?", "rupee", "forex", r"bonds?", r"yields?", r"bank(?:s|ing)?", "credit",
    r"loans?", r"nbfcs?", r"insur\w+", r"mutual funds?", r"invest\w*", "fdi", r"fpis?", "earnings", r"profits?",
    "revenue", r"valuations?", r"mergers?", r"acqui\w+", "demerger", r"dividends?", r"compan(?:y|ies)",
    "corporate", r"firms?", r"industr\w+", r"manufactur\w+", r"sectors?", r"regulat\w+", r"jobs?",
    r"employment", r"wages?", r"prices?", "crude", "gold", "growth", "capex", r"subsid\w+", r"disinvest\w+",
    r"start-?ups?", r"fund(?:s|ing)?", r"financ\w+", "monetary", "business(?:es)?", "upi", "payments?",
    r"pensions?", "msme", "crore", "billion", "fta", "patents?", "poverty", r"data cent(?:re|er)s?",
)
OFF_TOPIC = words(
    r"films?", r"movies?", "bollywood", "hollywood", "blockbuster", "avengers", "box office", "web series",
    "ott release", "trailer", "actor", "actress", "celebrity", "cricket", "ipl auction", "world cup",
    "olympics?", "football", "tennis", "horoscope", "astrology", "recipes?", "wedding", "fashion week",
    "speaking tree", "spiritual", "picnicking", "meet the writer", "^announcements$",
)
CEREMONY = words(
    "greetings", "pays? (?:floral )?tributes?", "birth anniversary", "jayanti", "subhashitam", "statue",
    "raising day", "condoles?", "condolences", "felicitates?", "bal diwas", "award-winning", "arrested",
    r"seiz(?:es?|ed|ure)",
)
INDIA = words("india", r"indian\w*", "rbi", "sebi", "rupee", "modi", "sensex", "nifty", "mumbai", "delhi",
              "adani", "reliance", "tata")

# A policy change: something a government body or regulator does
CHANGE = words(
    r"dut(?:y|ies)", r"tariffs?", "anti-dumping", "safeguard", "gst", "cess", r"tax(?:es|ed)?", r"ban(?:s|ned)?",
    r"curbs?", r"restrict\w+", "pli", r"incentives?", r"subsid\w+", r"notif(?:y|ies|ied|ication)",
    r"regulations?", r"norms", r"rules", r"guidelines", r"directions", "quota", "msp", "price cap",
    r"licen[cs]\w+", "cabinet", r"amend\w+", r"draft", r"circular", "framework", r"scheme", r"mandat\w+",
    r"exempt\w+", r"moratorium",
)
ACTOR = words(
    "govt", "government", "centre", "cabinet", r"ministr\w+", "rbi", "reserve bank", "sebi", "cbic", "cbdt",
    "dgft", "dgtr", "gst council", "trai", "fssai", "irdai", "pfrda", "cci", "dot", "meity", "mnre",
    "parliament", "niti aayog", "supreme court",
)
ROUTINE = words(
    "auction", "recovery certificate", "in the matter of", "in respect of", "adjudication", "penalty",
    "monetary penalty", "attachment", "settlement order", "remittance advice", "mwpl", "listing of",
    "mock trading", "daily bulletin", "tender offer", "money market operations", "weekly statistical",
    "government stock", "treasury bills", "state government securities", "podcast", "cancellation of",
    "surveillance measure", "trading holiday", "scrip", "writing books",
)
MACRO = words("inflation", "gdp", "fiscal", "deficit", "budget", "repo", "monetary policy", "income tax",
              "forex", "rupee", "trade deficit", "current account", "pay commission", "fta", "free trade")

# Changes that cut across industries, tried when no industry matches
CROSS_SECTOR = {
    "Trade and tariffs": words(r"tariffs?", "fta", "free trade", "trade (?:deal|pact|agreement)", r"exports?", r"imports?",
                               "customs", "anti-dumping", "dgft", "fdi"),
    "Tax and public finance": words("gst", "income tax", "tax", "fiscal", "budget", "pay commission", "disinvestment"),
    "Market rules": words("sebi", r"fpis?", "insider trading", "ipos?", "listed", "investors?", "securities",
                          "clearing corporations?", "stock exchanges?"),
}
# "Reserve Bank of India" must not count as news about banks
NOT_A_BANK = re.compile(r"\b(?:reserve bank(?: of india)?|world bank)\b", re.I)

# NSE industry -> words that point to it
SECTORS = {
    "Automobile and Auto Components": words(r"auto(?:mobiles?)?", r"vehicles?", "evs?", r"tyres?", r"two-wheelers?", r"tractors?"),
    "Capital Goods": words("capital goods", "machinery", "defence", "shipbuilding", "railway equipment", r"transformers?", r"drones?"),
    "Chemicals": words(r"chemicals?", r"fertili[sz]ers?", r"agrochemicals?", r"petrochemicals?", r"polymers?"),
    "Construction": words("highways?", "infrastructure projects?", "epc", "road construction", "construction sector"),
    "Construction Materials": words("cement"),
    "Consumer Durables": words(r"appliances?", "consumer electronics", r"jewell?ery", r"air conditioners?", "footwear", "smartphones?", "mobile phones?"),
    "Consumer Services": words("retail(?:ers)?", "e-commerce", "hotels?", "restaurants?", "quick commerce", "tourism"),
    "Fast Moving Consumer Goods": words("fmcg", "sugar", "edible oils?", "tobacco", r"cigarettes?", "dairy", "food products?", "liquor", "wheat", "rice", "pulses", "onions?"),
    "Financial Services": words(r"banks?", "banking", r"nbfcs?", r"lend(?:er|ers|ing)", r"insur\w+", r"mutual funds?", r"brok(?:er|ers|ing)", "upi", r"payments?", "microfinance", "asset reconstruction", "credit information", "financial institutions", "demat", "asset managers?", r"depositor(?:y|ies)"),
    "Healthcare": words("pharma(?:ceuticals?)?", r"drugs?", r"medicines?", r"hospitals?", "medical devices?", r"vaccines?", "healthcare"),
    "Information Technology": words("it services", "software", "h-1b", "data protection", "it sector", "it companies"),
    "Media Entertainment & Publication": words("broadcast(?:ing|ers)?", "ott platforms?", "television", "media sector"),
    "Metals & Mining": words("steel", "alumini?um", "copper", "zinc", "iron ore", "mining", r"minerals?", r"metals?"),
    "Oil Gas & Consumable Fuels": words("crude", "petroleum", "natural gas", "lng", "lpg", "petrol", "diesel", "coal", "windfall tax", "city gas"),
    "Power": words(r"electricity", "power (?:sector|plants?|distribution|tariffs?)", "discoms?", "renewable", "solar", "wind energy", "transmission"),
    "Realty": words("real estate", "housing", "rera", "stamp duty", "property"),
    "Services": words("ports?", "shipping", "logistics", "airports?", "aviation", "airlines?"),
    "Telecommunication": words(r"telecom\w*", "spectrum", "agr", "broadband"),
    "Textiles": words(r"textiles?", "cotton", r"apparels?", "yarn", r"garments?"),
}

# theme -> (sector, words, exposed NSE symbols, who is on each side)
THEMES = {
    "Steel": ("Metals & Mining", words("steel"), "TATASTEEL JSWSTEEL SAIL JINDALSTEL", "Makers gain from import protection; autos, builders and capital goods pay the price."),
    "Aluminium and copper": ("Metals & Mining", words("alumini?um", "copper"), "HINDALCO NATIONALUM VEDL HINDCOPPER", "Producers and users of the metal move in opposite directions."),
    "Cement": ("Construction Materials", words("cement"), "ULTRACEMCO AMBUJACEM SHREECEM DALBHARAT ACC", "Cement makers; builders are the main buyers."),
    "Sugar and ethanol": ("Fast Moving Consumer Goods", words("sugar", "ethanol", "molasses"), "BALRAMCHIN TRIVENI EIDPARRY RENUKA DALMIASUG", "Mills depend on export quotas, cane prices and ethanol rates."),
    "Edible oils": ("Fast Moving Consumer Goods", words("edible oils?", "palm oil"), "AWL PATANJALI MARICO", "Refiners and packaged-food makers."),
    "Tobacco": ("Fast Moving Consumer Goods", words("tobacco", r"cigarettes?"), "ITC GODFRYPHLP VSTIND", "Cigarette makers are sensitive to tax changes."),
    "Liquor": ("Fast Moving Consumer Goods", words("liquor", "alcohol(?:ic)?", "excise policy"), "UNITDSPR UBL RADICO", "State excise rules matter most."),
    "Solar and renewables": ("Power", words("solar", "renewable", "wind energy", "green hydrogen"), "WAAREEENER PREMIERENE ADANIGREEN SUZLON NTPCGREEN", "Equipment makers gain from import barriers; developers pay more for them."),
    "Power utilities": ("Power", words("electricity", "discoms?", "power tariffs?", "power sector", "transmission"), "NTPC POWERGRID TATAPOWER ADANIPOWER JSWENERGY", "Generators, transmitters and distributors."),
    "Coal": ("Oil Gas & Consumable Fuels", words("coal"), "COALINDIA", "Also affects coal-fired power and metal producers."),
    "Fuel retail and refining": ("Oil Gas & Consumable Fuels", words("petrol", "diesel", "lpg", "windfall tax", "crude", "refin(?:er|ers|ing|ery)"), "IOC BPCL HINDPETRO RELIANCE ONGC OIL", "Refiners and producers react differently to the same price or tax move."),
    "Natural and city gas": ("Oil Gas & Consumable Fuels", words("natural gas", "lng", "city gas", "cng", "gas price"), "IGL MGL GAIL PETRONET", "Gas producers, pipelines and city distributors."),
    "Autos and EVs": ("Automobile and Auto Components", words("evs?", "electric vehicles?", r"vehicles?", "automobiles?", r"two-wheelers?"), "MARUTI M&M TMPV BAJAJ-AUTO HEROMOTOCO EICHERMOT TVSMOTOR HYUNDAI", "Vehicle makers and their parts suppliers."),
    "Tyres and rubber": ("Automobile and Auto Components", words(r"tyres?", "rubber"), "MRF APOLLOTYRE CEATLTD BALKRISIND JKTYRE", "Rubber duties change input costs."),
    "Pharma": ("Healthcare", words("pharma(?:ceuticals?)?", r"drugs?", r"medicines?", "drug price"), "SUNPHARMA DRREDDY CIPLA DIVISLAB LUPIN AUROPHARMA", "Price controls and export rules hit drug makers."),
    "Banks": ("Financial Services", words(r"banks?", "banking"), "HDFCBANK ICICIBANK SBIN AXISBANK KOTAKBANK BANKBARODA", "Banks, public and private."),
    "Non-bank lenders": ("Financial Services", words(r"nbfcs?", "microfinance", "gold loans?", "housing finance"), "BAJFINANCE SHRIRAMFIN CHOLAFIN MUTHOOTFIN MANAPPURAM LICHSGFIN", "Lenders outside the banking system."),
    "Insurance": ("Financial Services", words(r"insur(?:ance|ers?)", "irdai"), "LICI SBILIFE HDFCLIFE ICICIGI STARHEALTH", "Life, general and health insurers."),
    "Capital market firms": ("Financial Services", words(r"mutual funds?", r"brok(?:er|ers|erage|ing)", r"stock exchanges?", r"depositor(?:y|ies)", "demat", "f&o", "derivatives"), "BSE MCX CDSL ANGELONE HDFCAMC NAM-INDIA CAMS 360ONE", "Exchanges, brokers, depositories and asset managers."),
    "Payments": ("Financial Services", words("upi", "digital payments?", "payment aggregators?", "payment systems?", "prepaid", "mdr"), "PAYTM SBICARD PINELABS", "Payment firms and card issuers; banks too."),
    "Telecom": ("Telecommunication", words(r"telecom\w*", "spectrum", "agr", "trai"), "BHARTIARTL IDEA INDUSTOWER RELIANCE", "Operators and tower companies."),
    "Airlines and airports": ("Services", words("aviation", "airlines?", "airports?", "dgca", "atf"), "INDIGO GMRAIRPORT", "Fuel taxes and flying rules hit airlines."),
    "Ports and shipping": ("Services", words("ports?", "shipping"), "ADANIPORTS JSWINFRA SCI CONCOR", "Port operators and shippers."),
    "Railways and defence": ("Capital Goods", words("defence", "railways?", "shipbuilding"), "HAL BEL BDL MAZDOCK COCHINSHIP RVNL IRFC TITAGARH", "Order books depend on government spending."),
    "Electronics": ("Consumer Durables", words("electronics", "semiconductors?", "smartphones?", "mobile phones?", "laptops?"), "DIXON KAYNES AMBER SYRMA CGPOWER", "Local assemblers and component makers."),
    "Gems and jewellery": ("Consumer Durables", words(r"jewell?ery", "gems?", "gold import", "diamonds?"), "TITAN KALYANKJIL SENCO", "Duty on gold changes demand and inventory value."),
    "Textiles": ("Textiles", words(r"textiles?", "cotton", r"apparels?", "yarn", r"garments?"), "PAGEIND KPRMILL TRIDENT VTL WELSPUNLIV", "Exporters watch tariffs; cotton duty changes input costs."),
    "Fertilisers and agrochemicals": ("Chemicals", words(r"fertili[sz]ers?", "urea", r"agrochemicals?", r"pesticides?"), "COROMANDEL CHAMBLFERT DEEPAKFERT UPL PIIND", "Subsidy rates drive fertiliser earnings."),
    "IT services": ("Information Technology", words("h-1b", "it services", "it sector", "software exports?"), "TCS INFY HCLTECH WIPRO TECHM LTM", "US visa and tax rules matter most."),
    "Real estate": ("Realty", words("real estate", "rera", "stamp duty", "housing"), "DLF GODREJPROP LODHA OBEROIRLTY PRESTIGE", "Developers; home lenders too."),
    "E-commerce and quick commerce": ("Consumer Services", words("e-commerce", "quick commerce", "food delivery", "gig workers?"), "ETERNAL SWIGGY NYKAA MEESHO", "Online marketplaces and delivery platforms."),
}


def relevant(item, section, feed):
    """False for items that should not be shown at all. feed carries the source's flags."""
    text = f"{item['title']} {item['summary']}"
    if section == "policy":
        if item["src"] != "PIB":
            return True
        return not CEREMONY.search(item["title"]) and on_topic(text)
    if OFF_TOPIC.search(item["title"]):
        return False
    if feed.get("india_only") and not INDIA.search(text):
        return False
    return bool(feed.get("trusted")) or on_topic(text)


def on_topic(text):
    return bool(MARKET.search(text) or any(r.search(text) for r in SECTORS.values()))


def tag(item):
    """Add sector, theme, change flag and exposed symbols to a policy or news item."""
    title, text = item["title"], f"{item['title']} {item['summary']}"
    for key in ("sector", "theme", "symbols", "sides", "change", "routine"):
        item.pop(key, None)
    item["routine"] = bool(ROUTINE.search(title))
    official_body = item["src"] in ("RBI", "SEBI", "PIB")
    item["change"] = (not item["routine"] and item["cat"] not in ("Opinion", "Economists & newsletters", "Fund house views", "Videos", "Company and sector research") and bool(CHANGE.search(text))
                      and (official_body or bool(ACTOR.search(text))))
    if item["routine"]:
        return item
    # The headline decides first: summaries mention other sectors in passing
    title, text = NOT_A_BANK.sub("RBI", title), NOT_A_BANK.sub("RBI", text)
    for where in (title, text):
        # Specific themes before broad ones, so "payment systems for banks" is filed under Payments
        theme = next((n for n in sorted(THEMES, key=lambda n: n == "Banks") if THEMES[n][1].search(where)), None)
        if theme:
            item["sector"], item["theme"] = THEMES[theme][0], theme
            item["symbols"], item["sides"] = THEMES[theme][2].split(), THEMES[theme][3]
            return item
        sector = next((n for n, r in SECTORS.items() if r.search(where)), None)
        if sector:
            item["sector"] = sector
            return item
        cross = next((n for n, r in CROSS_SECTOR.items() if r.search(where)), None)
        if cross:
            item["sector"] = cross
            return item
    item["sector"] = "Economy-wide" if MACRO.search(text) else "Other"
    return item
