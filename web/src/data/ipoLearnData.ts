export type LearnCategory =
  | 'All'
  | 'Demand & Bidding'
  | 'Company Strength'
  | 'Price & GMP'
  | 'Red Flags'
  | 'Listing & After';

export interface LearnItem {
  id: string;
  aliases?: string[];
  title: string;
  category: Exclude<LearnCategory, 'All'>;
  visual:
    | 'qib'
    | 'buckets'
    | 'fresh_ofs'
    | 'gmp_scale'
    | 'fundamentals'
    | 'pe_valuation'
    | 'anchor_lock'
    | 'odds'
    | 'listing_path'
    | 'drhp_flags';
  simpleMeaning: string;
  good: string;
  watch: string;
  risky: string;
  example: string;
}

export const LEARN_CATEGORIES: LearnCategory[] = [
  'All',
  'Demand & Bidding',
  'Company Strength',
  'Price & GMP',
  'Red Flags',
  'Listing & After'
];

export const LEARN_ITEMS: LearnItem[] = [
  {
    id: 'qib',
    aliases: ['strong_qib', 'low_qib', 'dii_support'],
    title: 'QIB (Qualified Institutional Buyers)',
    category: 'Demand & Bidding',
    visual: 'qib',
    simpleMeaning: 'Big banks, mutual funds, and insurance firms that study the full DRHP before placing huge Day-3 bids.',
    good: '10x+ QIB (strong smart-money conviction)',
    watch: '2x–10x QIB (decent, verify valuation)',
    risky: '< 1x QIB (institutions staying away)',
    example: 'If big institutions jump in from 0.5x to 45x after 2 PM on Day 3, real research money sees value.'
  },
  {
    id: 'retail-nii',
    aliases: ['steady_retail', 'blind_retail'],
    title: 'Retail vs. NII (HNI) Demand',
    category: 'Demand & Bidding',
    visual: 'buckets',
    simpleMeaning: 'Comparing regular small investors (Retail) against big individual bidders (NII/HNI) and institutions (QIB).',
    good: 'Balanced demand across QIB, NII & Retail',
    watch: 'High NII funded by loans, moderate QIB',
    risky: '100x Retail hype while QIB stays near 0x',
    example: 'When only Retail rushes in without QIB support, the crowd is often chasing noise instead of numbers.'
  },
  {
    id: 'fresh-vs-ofs',
    aliases: ['fresh_capex', 'ofs_100'],
    title: 'Fresh Issue vs. OFS (Offer for Sale)',
    category: 'Company Strength',
    visual: 'fresh_ofs',
    simpleMeaning: 'Fresh Issue puts your money into growing the company; OFS pays exiting promoters or early investors.',
    good: 'Majority Fresh Issue (factories, expansion, R&D)',
    watch: '50/50 split between Fresh & OFS',
    risky: '80–100% OFS (mostly insiders cashing out)',
    example: 'In a ₹100 Cr IPO where ₹80 Cr goes to promoters, only ₹20 Cr actually enters the business.'
  },
  {
    id: 'gmp',
    aliases: ['hype_gmp', 'gmp_boost', 'influencer_pump'],
    title: 'GMP (Grey Market Premium) vs. Reality',
    category: 'Price & GMP',
    visual: 'gmp_scale',
    simpleMeaning: 'GMP is an unofficial, unregulated side-market guess of listing pop — it swings wildly and can vanish overnight.',
    good: 'Moderate GMP backed by strong QIB & fair P/E',
    watch: 'Rising GMP before Day-3 bids come in',
    risky: 'Huge GMP hype with weak QIB or high OFS',
    example: 'Think of GMP like cricket stadium buzz before the toss — fun to notice, risky to bet everything on.'
  },
  {
    id: 'fundamentals',
    aliases: ['debt_free', 'growing_margins', 'customer_trust', 'sector_tailwind'],
    title: 'What Makes Fundamentals "Strong"',
    category: 'Company Strength',
    visual: 'fundamentals',
    simpleMeaning: 'Five quick health checks that separate real compounders from dressed-up IPO stories.',
    good: 'Growing sales, solid margins, low debt, positive cash flow, fair P/E',
    watch: '3–4 checks green, 1 area needs closer look',
    risky: 'Shrinking margins, rising debt, or negative cash flow',
    example: 'A boring company generating real cash every year beats a flashy headline business burning money.'
  },
  {
    id: 'pe-valuation',
    aliases: ['fair_pe', 'overpriced_pe'],
    title: 'P/E Ratio & Valuation',
    category: 'Price & GMP',
    visual: 'pe_valuation',
    simpleMeaning: 'How many rupees you pay for every ₹1 of the company’s annual profit, compared to similar listed companies.',
    good: 'At or below listed peer P/E with faster growth',
    watch: 'Slightly above peers with strong margins',
    risky: '2x–3x pricier than peers with no clear edge',
    example: 'Paying P/E 80x for an IPO when strong listed rivals trade at 25x leaves very little room for error.'
  },
  {
    id: 'anchor-lockin',
    aliases: ['anchor_lockin', 'no_anchor', 'promoter_hold'],
    title: 'Anchor Investors & Lock-In Period',
    category: 'Listing & After',
    visual: 'anchor_lock',
    simpleMeaning: 'Big marquee funds who buy a day before the IPO opens and are legally locked from selling for 30 or 90 days.',
    good: 'Top mutual funds + 90-day half lock-in',
    watch: 'Mix of domestic & smaller foreign anchors',
    risky: 'Zero credible anchors or heavy Day-30 exit',
    example: 'When the 30-day or 90-day lock-in ends, early anchor funds can book profit — watch for temporary dips.'
  },
  {
    id: 'allotment-odds',
    aliases: ['allotment_barrier'],
    title: 'Allotment Odds (Lottery Logic)',
    category: 'Demand & Bidding',
    visual: 'odds',
    simpleMeaning: 'In oversubscribed retail categories, SEBI runs a computer lottery — applying from multiple lots on 1 PAN does not help.',
    good: '1x–5x Retail sub (high real chance of 1 lot)',
    watch: '10x–20x Retail sub (~1 in 10 to 1 in 20)',
    risky: '100x+ frenzy (<1% chance, UPI stays blocked)',
    example: 'At 10x Retail sub, 10 people fight for 1 lot. Applying with separate family PANs gives each person 1 ticket.'
  },
  {
    id: 'listing-day',
    aliases: ['dividend_orb', 'earnings_beat', 'market_leader'],
    title: 'Listing Day: Book Profit vs. Hold',
    category: 'Listing & After',
    visual: 'listing_path',
    simpleMeaning: 'Decide before listing whether you are playing a safe Day-1 listing pop or holding a quality business for years.',
    good: 'Book profit on weak/hyped names; hold strong compounders',
    watch: 'Sell half at open, trail stop-loss on rest',
    risky: 'Holding a weak hype IPO hoping it recovers',
    example: 'If you applied only for listing gain, don’t turn a short trade into an accidental long-term bag.'
  },
  {
    id: 'drhp-red-flags',
    aliases: ['clean_drhp', 'heavy_debt', 'related_party', 'pre_ipo_jump', 'tiny_float'],
    title: 'DRHP Red Flags (Quick Spotter)',
    category: 'Red Flags',
    visual: 'drhp_flags',
    simpleMeaning: 'Classic warning signs hiding in the draft prospectus before you commit your ₹15,000 lot.',
    good: 'Clean audits, steady 3-year profit trend',
    watch: 'Minor pending tax or legal disputes',
    risky: 'Sudden pre-IPO profit spike, RPTs, or debt-only use',
    example: 'If profit jumps 4x strictly in the year right before filing the IPO, always ask whether it can repeat.'
  }
];

export function resolveLearnId(termId: string): string {
  const exact = LEARN_ITEMS.find((i) => i.id === termId || (i.aliases || []).includes(termId));
  return exact ? exact.id : 'drhp-red-flags';
}
