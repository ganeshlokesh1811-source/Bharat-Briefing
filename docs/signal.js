"use strict";
/* The signal filter. An item earns points for things that could change what a company earns, what investors
   will pay for it or a decision you would make, and loses them for chatter. Edit the rules to tune it. */

const ACT = 5, KNOW = 3;  // score needed for "Act on" and "Worth knowing"

// [points, reason shown on the item, words]
const PAPERWORK_RULE = [-6, "Routine paperwork", /trading window|newspaper (publication|advertisement)|copy of newspaper|loss of share|duplicate share|share certificate|investor grievance|depositories and participants|regulation 74|compliance certificate|book closure|closure of register|cessation of rta|certificate under sebi|esop|esos|redemption\/payment of interest/i];
const CHATTER_RULE = [-6, "Price talk or stock tips", /stocks? (to|for) (buy|watch|sell)|(buy or sell|should you (buy|sell|invest))|\b(top|best) \d*.{0,30}\bstocks?\b|multibagger|prediction|technical (view|analysis|pick)|(sensex|nifty)\b.{0,30}\b(today|ends?|closes?|settles?|gains?|falls?|rises?|opens?)\b|(opening|closing) bell|share price|(shares?|stocks?) (rall|jump|surg|fall|fell|slid|tank|plung|soar|zoom|gain|rise|drop|up|down)|\bstocks? in focus|stock rises|sparks?(ed)? a rally|live updates|market holiday|record date|\bgmp\b|allotment status|subscription status|ipo (opens|day \d)|gainers|losers|\d+% (returns?|rally|upside|gains?)|portfolio:|how to\b/i];

const NOTICE_RULE = [-6, "Routine exchange notice", /acquisition window|opening of offer|for ongoing transactions|adjustment of futures|additions? to the .{0,40}index|listing of|mock trading|empanel/i];
// Serious enough to matter even when the headline is written as a stock tip
const SERIOUS = /cyber ?attack|data breach|fraud|insolvency|\bdefault(s|ed)?\b|forensic/i;

const EVENT_RULES = [
  [5, "Risk event", /insolvency|\bdefault(s|ed)?\b|fraud|forensic|disruption of operations|cyber ?attack|data breach|\braids?\b|resign\w* .{0,30}(auditor|managing director|chief executive|ceo|cfo)|(auditor|ceo|cfo) resign|downgrad/i],
  [5, "Deal or restructuring", /acquisition|acquires?\b|to acquire|amalgamation|\bmerger\b|demerger|scheme of arrangement|slump sale|sale or disposal|stake (sale|buy)/i],
  [4, "Fund raise or buyback", /fund ?rais|preferential (issue|allotment)|\bqip\b|rights issue|buy-?back/i],
  [4, "Rating change", /credit rating.{0,20}(revision|upgrad|watch)|rating (upgrade|watch)/i],
  [3, "Results or guidance", /outcome of board meeting|financial results?|quarterly (profit|results)|net profit|\bq[1-4]\b.{0,20}(profit|loss|results)|guidance/i],
  [3, "Order or contract", /bagging|awarding of order|receiving of orders|\b(bags|wins|secures)\b.{0,60}(order|contract)/i],
  [1, "Legal or regulatory action", /litigation|dispute|orders? passed|show cause|penalty/i],
];
const MACRO_RULE = [3, "Economic data or money flows", /inflation|\bcpi\b|\bwpi\b|\bgdp\b|\biip\b|\bpmi\b|fiscal deficit|trade deficit|forex reserves|current account|credit growth|\bfpis?\b|\bfiis?\b|gst collections?|core sector/i];
const BIG_POLICY_RULE = [3, "Rates, tax or trade", /repo rate|monetary policy|gst council|union budget|\bbudget 20|tariffs?|\bdut(y|ies)\b|anti-dumping|\bfta\b|trade (deal|pact)|export (ban|curb)|windfall|\bpli\b/i];

const amountCrore = text => Math.max(0, ...[...text.matchAll(/(?:₹|rs\.?|inr)\s?([\d,]+(?:\.\d+)?)\s?(lakh )?(?:crore|cr\b)/gi)]
  .map(m => parseFloat(m[1].replace(/,/g, "")) * (m[2] ? 1e5 : 1)));

/* ctx: {kind: "filing" | "policy" | "news" | "broker" | "research", largeCompany, watched, outlets, vote, sourceVotes} */
function scoreItem(item, ctx) {
  const title = item.title, text = `${title} ${item.summary}`;
  let score = 0;
  const why = [];
  const add = (points, reason) => { score += points; why.push(reason); };
  const rule = ([points, reason, re], on) => re.test(on) && (add(points, reason), true);

  let noise = false;
  if (ctx.kind === "filing") {
    noise = rule(PAPERWORK_RULE, item.summary);
    if (!noise) {
      EVENT_RULES.some(r => rule(r, item.summary));  // the first, most important match only
      if (/takeover|insider/i.test(item.cat)) add(3, "Ownership change");
    }
  } else if (ctx.kind === "broker") {
    add(3, "Broker report");
    if (/\b(sell|reduce|underperform)\b/i.test(title)) add(2, "Sell call, which is less common");
  } else if (ctx.kind === "research") {
    add(3, "Research or outlook");
  } else {
    noise = (ctx.kind === "news" && !(SERIOUS.test(title) && /stocks? to watch/i.test(title)) && rule(CHATTER_RULE, title))
      || (ctx.kind === "policy" && rule(NOTICE_RULE, title));
    if (item.routine) { add(-5, "Routine notice"); noise = true; }
    if (!noise) {
      if (item.change) add(item.sector && item.sector !== "Other" ? 4 : 3, /\b(draft|proposes?|proposal|may|likely)\b/i.test(title) ? "Proposed policy change" : "Policy change");
      rule(BIG_POLICY_RULE, title);
      rule(MACRO_RULE, title) || EVENT_RULES.some(r => rule(r, title));
      if (item.official) add(1, "Official source");
      if (item.cat === "Opinion") add(-1, "Opinion");
    }
  }

  if (!noise) {
    const amount = amountCrore(text);
    const sized = ctx.kind !== "broker" && ctx.kind !== "research";  // a big number in an article is not an event
    if (sized && amount >= 1000) add(2, "₹1,000 crore or more");
    else if (sized && amount >= 250) add(1, "₹250 crore or more");
    if (ctx.largeCompany) add(1, "Large company");
    if (ctx.outlets > 1) add(2, `Reported by ${ctx.outlets} outlets`);
    if (ctx.watched) add(4, "On your watchlist");
  }
  if (ctx.sourceVotes <= -3) add(-2, "You often mark this source as noise");
  if (ctx.sourceVotes >= 3) add(1, "You often find this source useful");
  let tier = score >= ACT ? "act" : score >= KNOW ? "know" : "rest";
  if (ctx.vote > 0) { tier = "act"; why.unshift("You marked it useful"); }
  if (ctx.vote < 0) { tier = "rest"; why.unshift("You marked it noise"); }
  return {score, tier, why};
}

// One entry per story: headlines from different publishers that share most of their words
function groupStories(items) {
  const stop = new Set("the a an of to in on for and or with as at by from after over is are be its india indian says".split(" "));
  const stories = [], index = new Map();
  for (const item of items) {
    const words = new Set(item.title.toLowerCase().replace(/[^a-z0-9 ]/g, " ").split(/\s+/).filter(w => w.length > 2 && !stop.has(w)));
    const shared = new Map();
    for (const w of words) for (const s of index.get(w) || []) shared.set(s, (shared.get(s) || 0) + 1);
    let match = null;
    if (item.feed && item.feed.startsWith("nse_")) {  // filings are titled with the company name only
      const key = `${item.title}|${(item.summary.split("SUBJECT:")[1] || item.cat).trim()}|${item.date.slice(0, 10)}`;
      if (!index.has(key)) { index.set(key, []); stories.push({item, words, sources: new Set([item.src])}); }
      continue;
    }
    for (const [story, n] of shared) {
      if (n >= 3 && n / (words.size + story.words.size - n) >= 0.45 && !story.sources.has(item.src)
          && Math.abs(Date.parse(item.date) - Date.parse(story.item.date)) < 3 * 864e5) { match = story; break; }
    }
    if (match) { match.sources.add(item.src); continue; }
    const story = {item, words, sources: new Set([item.src])};
    stories.push(story);
    for (const w of words) index.set(w, [...(index.get(w) || []), story]);
  }
  return stories;
}

if (typeof module !== "undefined") module.exports = {scoreItem, groupStories};
