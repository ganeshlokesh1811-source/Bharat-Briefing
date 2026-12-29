# Bharat Briefing

A static website that collects Indian market and economy information from named sources.

## Run it on your computer

Needs Python 3.9 or newer, with nothing to install.

```bash
python3 tracker/fetch.py
```

Then open `docs/index.html`. The first run downloads about three years of index data and takes a few minutes.

## Update the Substack newsletters

Substack refuses GitHub's servers, so run this on your own computer whenever you want fresh articles.
It needs Python and Git, signed in to GitHub.

```bash
python tracker/newsletters.py
```

## Update automatically every day (GitHub, free for a public repository)

1. Create a repository and push this folder to its `main` branch.
2. Settings → Pages → Source: **GitHub Actions**.
3. Actions → Daily update → **Run workflow**.

It then runs about every 3 hours. GitHub can start scheduled runs late.
Pages for a private repository needs a paid GitHub plan, and the published site is public on most plans.

Some Indian sites refuse requests from cloud servers. After the first run, check the site's **Sources** page.
Economic Times and Mint feeds have not been tested yet.

## What is collected

| Area | Source |
|---|---|
| Company filings | NSE RSS feeds |
| Policy | RBI, SEBI, PIB, NSE circulars, BSE notices |
| News and opinion | Economic Times, Mint, Business Standard RSS (headline, short summary, link) |
| Economists and newsletters | The Leap Journal, Mostly Economics, The Daily Brief, Finshots, Tessellatum, Capitalmind, Aswath Damodaran, Data For India |
| Fund house views | DSP, Aditya Birla Sun Life and ICICI Prudential (debt) outlooks |
| Company and sector research | 13 Substack newsletters, listed in `tracker/sources.py` |
| Broker research | Business Standard research report listing (links to each broker's PDF) |
| Video | YouTube channel feeds |
| Bank lending by industry (Trends page) | RBI Bulletin tables, collected by `tracker/credit.py` |
| High-frequency indicator heatmap (Indicators page) | RBI Bulletin: images fetched automatically, figures typed into `docs/data/activity.json` |
| Indices, valuations, breadth, deals | NSE daily files |
| Current rates and currency | RBI home page |
| Rate and currency history | FRED (St. Louis Fed); repo rate from the RBI Handbook and policy statements |
| Long-run macro | World Bank |

Add an RSS source by adding one line to `tracker/sources.py`. Edit `tracker/classify.py` to change
what counts as relevant, how sectors are matched and which companies each theme lists.

## Company pages

Each Nifty 500 company has a page with a year of prices, signals, filings, broker reports, research, news,
sector policy changes and large deals.

## Trends scorecard

The sectors and the rules are at the top of `docs/trends.js`. Production, sales and import figures are in
`docs/data/activity.json`, typed by hand from RBI's heatmap tables: update it when a new Bulletin appears.

## Signal filter

The **Signal** page sorts stories into Act on, Worth knowing and Everything else. The rules and their points are
in `docs/signal.js`.

## Limits

- End-of-day data, not live prices.
- FII/DII flows are linked, not collected: NSE has no stable file for them.
- Monthly CPI, IIP, GST and trade figures arrive as PIB headlines, not as charts.
- Saved items, notes and the watchlist live in your browser. Use **Export backup**.
