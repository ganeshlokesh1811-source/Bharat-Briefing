"""Every source the tracker reads. Add an RSS feed by adding one line to FEEDS."""

NSE_RSS = "https://nsearchives.nseindia.com/content/RSS/{}.xml"
ET = "https://economictimes.indiatimes.com/{}.cms"

BLOGS = "Economists & newsletters"
YOUTUBE = "https://www.youtube.com/feeds/videos.xml?"
RESEARCH = "Company and sector research"
SUBSTACK = "https://{}.substack.com/feed"

# (id, publisher, section, category, url, official)
FEEDS = [
    # Company filings
    ("nse_ann", "NSE", "filings", "Announcements", NSE_RSS.format("Online_announcements"), True),
    ("nse_results", "NSE", "filings", "Financial results", NSE_RSS.format("Financial_Results"), True),
    ("nse_board", "NSE", "filings", "Board meetings", NSE_RSS.format("Board_Meetings"), True),
    ("nse_actions", "NSE", "filings", "Corporate actions", NSE_RSS.format("Corporate_action"), True),
    ("nse_insider", "NSE", "filings", "Insider trading", NSE_RSS.format("Insider_Trading"), True),
    ("nse_sast", "NSE", "filings", "Takeover disclosures", NSE_RSS.format("Sast_Regulation29"), True),
    ("nse_buyback", "NSE", "filings", "Buybacks", NSE_RSS.format("Daily_Buyback"), True),
    ("nse_offer", "NSE", "filings", "Offer documents", NSE_RSS.format("Offer_Documents"), True),
    ("nse_shp", "NSE", "filings", "Shareholding", NSE_RSS.format("Shareholding_Pattern"), True),
    ("nse_annual", "NSE", "filings", "Annual reports", NSE_RSS.format("Annual_Reports"), True),
    # Regulators and government
    ("rbi_press", "RBI", "policy", "RBI press releases", "https://www.rbi.org.in/pressreleases_rss.xml", True),
    ("rbi_notif", "RBI", "policy", "RBI notifications", "https://www.rbi.org.in/notifications_rss.xml", True),
    ("rbi_speech", "RBI", "policy", "RBI speeches", "https://www.rbi.org.in/speeches_rss.xml", True),
    ("sebi", "SEBI", "policy", "SEBI", "https://www.sebi.gov.in/sebirss.xml", True),
    ("pib", "PIB", "policy", "Government (PIB)", "https://www.pib.gov.in/RssMain.aspx?ModId=6&reg=3&lang=1", True),
    ("nse_circ", "NSE", "policy", "NSE circulars", NSE_RSS.format("Circulars"), True),
    ("bse_notice", "BSE", "policy", "BSE notices", "https://www.bseindia.com/data/xml/notices.xml", True),
    # Media: headline, short summary and link only
    ("et_markets", "Economic Times", "news", "Markets", ET.format("markets/rssfeeds/1977021501"), False),
    ("et_economy", "Economic Times", "news", "Economy", ET.format("news/economy/rssfeeds/1373380680"), False),
    ("et_opinion", "Economic Times", "news", "Opinion", ET.format("opinion/rssfeeds/897228639"), False),
    ("mint_markets", "Mint", "news", "Markets", "https://www.livemint.com/rss/markets", False),
    ("mint_economy", "Mint", "news", "Economy", "https://www.livemint.com/rss/economy", False),
    ("mint_opinion", "Mint", "news", "Opinion", "https://www.livemint.com/rss/opinion", False),
    ("bs_markets", "Business Standard", "news", "Markets", "https://www.business-standard.com/rss/markets-106.rss", False),
    ("bs_economy", "Business Standard", "news", "Economy", "https://www.business-standard.com/rss/economy-102.rss", False),
    ("bs_opinion", "Business Standard", "news", "Opinion", "https://www.business-standard.com/rss/opinion-105.rss", False),
    # Economists, research blogs and newsletters
    ("leap", "The Leap Journal", "news", BLOGS, "https://blog.theleapjournal.org/feeds/posts/default", False),
    ("mostlyecon", "Mostly Economics", "news", BLOGS, "https://mostlyeconomics.wordpress.com/feed/", False),
    ("dailybrief", "The Daily Brief (Zerodha)", "news", BLOGS, "https://thedailybrief.zerodha.com/feed", False),
    ("finshots", "Finshots", "news", BLOGS, "https://finshots.in/rss/", False),
    ("tessellatum", "Tessellatum (Neelkanth Mishra)", "news", BLOGS, "https://tessellatum.in/?feed=rss2", False),
    ("capitalmind", "Capitalmind", "news", BLOGS, "https://capitalmind.in/rss.xml", False),
    ("damodaran", "Aswath Damodaran (blog)", "news", BLOGS, "https://aswathdamodaran.blogspot.com/feeds/posts/default", False),
    ("dataforindia", "Data For India", "news", BLOGS, "https://www.dataforindia.com/rss/", False),
    # Company and sector research newsletters
    ("angelone", "Capital Letters by Angel One", "news", RESEARCH, SUBSTACK.format("capitallettersangelone"), False),
    ("soic", "Insights with SOIC", "news", RESEARCH, SUBSTACK.format("soic"), False),
    ("nineone", "Nine One Capital", "news", RESEARCH, SUBSTACK.format("91capital"), False),
    ("dhruva", "Dhruva's Newsletter", "news", RESEARCH, SUBSTACK.format("dhruva"), False),
    ("scientific", "Scientific Investing", "news", RESEARCH, SUBSTACK.format("scientificinvesting"), False),
    ("niveshgyaan", "Prashant Agarwal (NiveshGyaan)", "news", RESEARCH, SUBSTACK.format("prashantagarwal"), False),
    ("quantindia", "Quant India", "news", RESEARCH, SUBSTACK.format("quantindia"), False),
    ("capitalquill", "Capital Quill", "news", RESEARCH, SUBSTACK.format("capitalquill"), False),
    ("stockedge", "StockEdge Explains", "news", RESEARCH, SUBSTACK.format("stockedgestockanalytics"), False),
    ("financelens", "The Finance Lens", "news", RESEARCH, SUBSTACK.format("theequityecho"), False),
    ("moneyorder", "Money Order News", "news", RESEARCH, SUBSTACK.format("moneyordernews"), False),
    ("mispriced", "Mispriced India", "news", RESEARCH, SUBSTACK.format("mispricedindia"), False),
    ("equityessence", "Equity Essence India", "news", RESEARCH, SUBSTACK.format("equityessenceindia"), False),
    # Fund houses (read by special parsers in fetch.py)
    ("absl", "Aditya Birla Sun Life MF", "news", "Fund house views", "https://mutualfund.adityabirlacapital.com/abslamc-knowledge-centre/monthly-outlook", False),
    ("icici", "ICICI Prudential MF", "news", "Fund house views", "https://www.icicipruamc.com/blob/knowledgecentre/general-material/market-outlook/monthly/", False),
    ("dsp", "DSP Mutual Fund", "news", "Fund house views", "https://www.dspim.com/insights-and-downloads/literature-and-insights/market-insights/netra", False),
    # YouTube
    ("yt_core", "The Core", "news", "Videos", YOUTUBE + "channel_id=UCzXJw6XkwZulY4nigdtvs4Q", False),
    ("yt_bs", "Business Standard", "news", "Videos", YOUTUBE + "channel_id=UCQsob4fGjHWhYHW0OLb6rew", False),
    ("yt_marcellus", "Marcellus Investment Managers", "news", "Videos", YOUTUBE + "channel_id=UCjK6_t5lCGl_cX7x7ToBfDQ", False),
    ("yt_soic", "SOIC Finance", "news", "Videos", YOUTUBE + "channel_id=UCB7GnQlJPIL6rBBqEoX87vA", False),
    ("yt_cfa", "CFA Society India", "news", "Videos", YOUTUBE + "channel_id=UCRhiduIwnx9XhEaIvBr8V5g", False),
    ("yt_damodaran", "Aswath Damodaran", "news", "Videos", YOUTUBE + "channel_id=UCLvnJL8htRR1T9cbSccaoVw", False),
    ("yt_netra", "DSP Netra webinar", "news", "Videos", YOUTUBE + "playlist_id=PLGQHsm6WO6S7XVxB6ONlWyLzxmgDYv0pE", False),
]

# Per feed: "trusted" skips the keyword relevance test (market-only feeds);
# "india_only" keeps only items that mention India (global publications)
FEED_FLAGS = {
    "et_markets": {"trusted": True}, "mint_markets": {"trusted": True}, "bs_markets": {"trusted": True},
    **{f: {"trusted": True} for f in ("leap", "mostlyecon", "dailybrief", "finshots", "tessellatum", "dsp",
                                   "capitalmind", "damodaran", "dataforindia", "absl", "icici",
                                   "angelone", "soic", "nineone", "dhruva", "scientific", "niveshgyaan", "quantindia", "capitalquill", "stockedge", "financelens", "moneyorder", "mispriced", "equityessence",
                                   "yt_marcellus", "yt_soic", "yt_cfa", "yt_damodaran", "yt_netra")},
}

# World Bank indicator code -> (title, unit)
MACRO = {
    "NY.GDP.MKTP.KD.ZG": ("Real GDP growth", "%"),
    "FP.CPI.TOTL.ZG": ("Consumer price inflation", "%"),
    "NY.GDP.MKTP.CD": ("GDP, current prices", "US$ tn"),
    "NY.GDP.PCAP.CD": ("GDP per capita", "US$"),
    "NE.GDI.FTOT.ZS": ("Gross fixed capital formation", "% of GDP"),
    "NV.IND.MANF.ZS": ("Manufacturing value added", "% of GDP"),
    "BN.CAB.XOKA.GD.ZS": ("Current account balance", "% of GDP"),
    "BX.KLT.DINV.WD.GD.ZS": ("FDI net inflows", "% of GDP"),
    "FI.RES.TOTL.CD": ("Foreign exchange reserves incl. gold", "US$ bn"),
    "PA.NUS.FCRF": ("Exchange rate, annual average", "₹ per US$"),
    "GC.DOD.TOTL.GD.ZS": ("Central government debt", "% of GDP"),
    "SL.UEM.TOTL.ZS": ("Unemployment (modelled ILO)", "%"),
}

# Official pages worth a bookmark that have no machine-readable feed
DIRECTORY = [
    ("Official data", "RBI Database on Indian Economy", "https://data.rbi.org.in/"),
    ("Official data", "MoSPI (GDP, CPI, IIP)", "https://www.mospi.gov.in/"),
    ("Official data", "Union Budget", "https://www.indiabudget.gov.in/"),
    ("Official data", "Economic Adviser (WPI, core industries)", "https://eaindustry.nic.in/"),
    ("Official data", "GST Council", "https://gstcouncil.gov.in/"),
    ("Markets", "NSE FII/DII activity", "https://www.nseindia.com/reports/fii-dii"),
    ("Markets", "NSDL FPI flows", "https://www.fpi.nsdl.co.in/"),
    ("Markets", "BSE corporate announcements", "https://www.bseindia.com/corporates/ann.html"),
    ("Markets", "AMFI mutual fund data", "https://www.amfiindia.com/"),
    ("Fund house views", "DSP: latest literature", "https://www.dspim.com/latest-literature"),
    ("Fund house views", "Aditya Birla Sun Life: monthly outlook", "https://mutualfund.adityabirlacapital.com/abslamc-knowledge-centre/monthly-outlook"),
    ("Economists and research", "Tessellatum (Neelkanth Mishra)", "https://tessellatum.in/"),
    ("Economists and research", "FinanceRadar (another tracker)", "https://financeradar.news/"),
    ("On X", "@neelkanthmishra", "https://x.com/neelkanthmishra"),
    ("On X", "@SahilKapoor", "https://x.com/SahilKapoor"),
    ("On X", "@Ajay_Bagga", "https://x.com/Ajay_Bagga"),
    ("On X", "@niraj_shah", "https://x.com/niraj_shah"),
    ("On X", "@Nigel__DSouza", "https://x.com/Nigel__DSouza"),
    ("On X", "@aditya_kondawar", "https://x.com/aditya_kondawar"),
    ("On X", "@prasannavishy", "https://x.com/prasannavishy"),
    ("On X", "@ishmohit1", "https://x.com/ishmohit1"),
    ("On X", "@pranaykotas", "https://x.com/pranaykotas"),
    ("On X", "@soicfinance", "https://x.com/soicfinance"),
    ("On X", "@TheTranscript_", "https://x.com/TheTranscript_"),
    ("On X", "@CareEdge_Group", "https://x.com/CareEdge_Group"),
    ("On X", "@CNBCTV18Live", "https://x.com/CNBCTV18Live"),
    ("On X", "@RBI", "https://x.com/RBI"),
    ("On X", "@SEBI_India", "https://x.com/SEBI_India"),
    ("On X", "@FinMinIndia", "https://x.com/FinMinIndia"),
    ("Research", "Economic Survey", "https://www.indiabudget.gov.in/economicsurvey/"),
    ("Research", "RBI Bulletin", "https://www.rbi.org.in/Scripts/BS_ViewBulletin.aspx"),
    ("Research", "CRISIL views", "https://www.crisil.com/en/home/our-analysis/views-and-commentaries.html"),
    ("Research", "ICRA research", "https://www.icra.in/"),
    ("Research", "CareEdge research", "https://www.careratings.com/"),
    ("Research", "India Ratings", "https://www.indiaratings.co.in/"),
    ("Research", "NIPFP", "https://www.nipfp.org.in/"),
    ("Research", "ICRIER", "https://icrier.org/"),
    ("Research", "Ideas for India", "https://www.ideasforindia.in/"),
]
