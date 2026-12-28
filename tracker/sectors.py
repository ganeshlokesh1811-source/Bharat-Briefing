"""How each sector's shares are doing, worked out from the stored daily closes."""
from statistics import median

# Groups the Nifty industry list does not separate
GROUPS = {"Aviation and hotels": ["INDIGO", "INDHOTEL", "EIHOTEL", "CHALET", "LEMONTREE", "ITCHOTELS"]}


def measure(closes):
    """(one-year %, three-month %, above its 200-day average) or None. A split-sized jump makes it unusable."""
    if len(closes) < 200 or any(not 0.65 <= b / a <= 1.6 for a, b in zip(closes, closes[1:])):
        return None
    last = closes[-1]
    return (last / closes[0] - 1) * 100, (last / closes[-63] - 1) * 100, last > sum(closes[-200:]) / 200


def summarise(prices, companies):
    measures = {s: m for s, rows in prices["stocks"].items() if (m := measure([r[0] for r in rows if r]))}
    members = {}
    for symbol, (_, industry, _) in companies.items():
        if industry:
            members.setdefault(industry, []).append(symbol)
    members.update(GROUPS)
    out = {}
    for name, symbols in members.items():
        found = [measures[s] for s in symbols if s in measures]
        if len(found) >= 3:  # too few stocks say nothing about a sector
            out[name] = {"stocks": len(found), "year": round(median(f[0] for f in found), 1),
                         "quarter": round(median(f[1] for f in found), 1),
                         "above": round(100 * sum(f[2] for f in found) / len(found))}
    market = [measures[s] for s, c in companies.items() if c[1] and s in measures]
    return {"date": prices["days"][-1] if prices["days"] else None,
            "market": {"year": round(median(m[0] for m in market), 1), "quarter": round(median(m[1] for m in market), 1)}
            if market else None, "sectors": out}
