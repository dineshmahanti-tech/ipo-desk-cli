/* Lightweight zero-dependency i18n dictionary (EN / తెలుగు / हिन्दी) for WeLoveIPO. */

export type LangCode = 'en' | 'te' | 'hi';

export const LANG_STORAGE_KEY = 'weloveipo_lang';

export const LANG_OPTIONS: { code: LangCode; short: string; label: string }[] = [
  { code: 'en', short: 'EN', label: 'English' },
  { code: 'te', short: 'తె', label: 'తెలుగు' },
  { code: 'hi', short: 'हि', label: 'हिन्दी' }
];

export function loadSavedLang(): LangCode {
  if (typeof window === 'undefined') return 'en';
  try {
    const v = localStorage.getItem(LANG_STORAGE_KEY);
    if (v === 'te' || v === 'hi' || v === 'en') return v;
  } catch {
    // Ignore storage access errors in restricted webviews.
  }
  return 'en';
}

export function saveLang(lang: LangCode): void {
  if (typeof window === 'undefined') return;
  try {
    localStorage.setItem(LANG_STORAGE_KEY, lang);
  } catch {
    // Ignore storage quota errors.
  }
}

export function speechLocale(lang: LangCode): string {
  if (lang === 'te') return 'te-IN';
  if (lang === 'hi') return 'hi-IN';
  return 'en-IN';
}

type Dict = Record<string, string>;

const EN: Dict = {
  nav_live: 'Live / Closed',
  nav_upcoming: 'Upcoming',
  nav_allot: 'AllotHub',
  nav_track: 'Track Record',
  nav_compare: 'Compare',
  nav_saved: 'Saved',
  nav_tools: 'Tools',
  nav_learn: 'Learn',
  nav_play: 'Play',
  xray_title: '30s DRHP X-Ray',
  xray_good: 'The Good',
  xray_catch: 'The Catch',
  xray_show: '30s X-Ray',
  xray_hide: 'Hide X-Ray',
  quick_check: 'Quick Check',
  listen: 'Listen',
  stop_audio: 'Stop',
  copy_llm: 'Copy AI Context',
  copied: 'Copied!',
  qc_title: '3-Tap Quick Check',
  qc_goal: '1. Your Goal',
  qc_goal_listing: 'Listing Gain',
  qc_goal_hold: 'Long-Term Hold',
  qc_risk: '2. Risk Appetite',
  qc_risk_safe: 'Safe',
  qc_risk_balanced: 'Balanced',
  qc_risk_aggressive: 'Aggressive',
  qc_cap: '3. Capital Ready',
  qc_cap_single: '1 Lot',
  qc_cap_family: 'Family PANs',
  qc_disclaimer: 'Educational framework only — not SEBI investment advice.',
  ask_title: 'Ask WeLoveIPO Copilot',
  ask_placeholder: 'Ask about EV, GMP, QIB, or risks...',
  ask_local_badge: 'Instant local guide (offline-safe)',
  ask_live_badge: 'Verified live AI answer',
  cmd_placeholder: 'Jump to IPO, /play, /learn term, or /tools...',
  cmd_empty: 'No matches found. Try "QIB", "OFS", "play", or an IPO name.'
};

const TE: Dict = {
  nav_live: 'లైవ్ / క్లోజ్డ్',
  nav_upcoming: 'రాబోయేవి',
  nav_allot: 'అలాట్‌మెంట్',
  nav_track: 'ట్రాక్ రికార్డ్',
  nav_compare: 'పోల్చండి',
  nav_saved: 'సేవ్ చేసినవి',
  nav_tools: 'టూల్స్',
  nav_learn: 'నేర్చుకోండి',
  nav_play: 'ఆడండి',
  xray_title: '30సె DRHP ఎక్స్-రే',
  xray_good: 'మంచి అంశం',
  xray_catch: 'జాగ్రత్త',
  xray_show: '30సె ఎక్స్-రే',
  xray_hide: 'దాచు',
  quick_check: 'క్విక్ చెక్',
  listen: 'వినండి',
  stop_audio: 'ఆపండి',
  copy_llm: 'AI కాంటెక్స్ట్ కాపీ',
  copied: 'కాపీ అయింది!',
  qc_title: '3-ట్యాప్ క్విక్ చెక్',
  qc_goal: '1. మీ లక్ష్యం',
  qc_goal_listing: 'లిస్టింగ్ లాభం',
  qc_goal_hold: 'దీర్ఘకాలం హోల్డ్',
  qc_risk: '2. రిస్క్ స్థాయి',
  qc_risk_safe: 'సురక్షితం',
  qc_risk_balanced: 'సమతుల్యం',
  qc_risk_aggressive: 'ఎక్కువ రిస్క్',
  qc_cap: '3. పెట్టుబడి',
  qc_cap_single: '1 లాట్',
  qc_cap_family: 'కుటుంబ PANలు',
  qc_disclaimer: 'అవగాహన కోసం మాత్రమే — SEBI పెట్టుబడి సలహా కాదు.',
  ask_title: 'WeLoveIPO కోపైలట్‌ని అడగండి',
  ask_placeholder: 'EV, GMP, QIB లేదా రిస్క్ గురించి అడగండి...',
  ask_local_badge: 'స్థానిక గైడ్ (ఆఫ్‌లైన్ సపోర్ట్)',
  ask_live_badge: 'ధృవీకరించిన లైవ్ AI సమాధానం',
  cmd_placeholder: 'IPO, /play, /learn లేదా /tools కు వెళ్లండి...',
  cmd_empty: 'ఫలితాలు లేవు. "QIB", "OFS", "play" ప్రయత్నించండి.'
};

const HI: Dict = {
  nav_live: 'लाइव / बंद',
  nav_upcoming: 'आगामी',
  nav_allot: 'अलॉटमेंट',
  nav_track: 'ट्रैक रिकॉर्ड',
  nav_compare: 'तुलना',
  nav_saved: 'सेव किए गए',
  nav_tools: 'टूल्स',
  nav_learn: 'सीखें',
  nav_play: 'खेलें',
  xray_title: '30से DRHP एक्स-रे',
  xray_good: 'अच्छी बात',
  xray_catch: 'ध्यान दें',
  xray_show: '30से एक्स-रे',
  xray_hide: 'छिपाएं',
  quick_check: 'क्विक चेक',
  listen: 'सुनें',
  stop_audio: 'रोकें',
  copy_llm: 'AI संदर्भ कॉपी',
  copied: 'कॉपी हो गया!',
  qc_title: '3-टैप क्विक चेक',
  qc_goal: '1. आपका लक्ष्य',
  qc_goal_listing: 'लिस्टिंग लाभ',
  qc_goal_hold: 'लंबी अवधि होल्ड',
  qc_risk: '2. जोखिम क्षमता',
  qc_risk_safe: 'सुरक्षित',
  qc_risk_balanced: 'संतुलित',
  qc_risk_aggressive: 'उच्च जोखिम',
  qc_cap: '3. पूंजी तैयार',
  qc_cap_single: '1 लॉट',
  qc_cap_family: 'परिवार के PAN',
  qc_disclaimer: 'केवल शिक्षा के लिए — SEBI निवेश सलाह नहीं।',
  ask_title: 'WeLoveIPO कोपायलट से पूछें',
  ask_placeholder: 'EV, GMP, QIB या जोखिम के बारे में पूछें...',
  ask_local_badge: 'तुरंत लोकल गाइड (ऑफलाइन सुरक्षित)',
  ask_live_badge: 'सत्यापित लाइव AI उत्तर',
  cmd_placeholder: 'IPO, /play, /learn या /tools पर जाएं...',
  cmd_empty: 'कोई परिणाम नहीं। "QIB", "OFS", या "play" लिखें।'
};

const DICTS: Record<LangCode, Dict> = { en: EN, te: TE, hi: HI };

export function t(lang: LangCode, key: string): string {
  return DICTS[lang]?.[key] || EN[key] || key;
}
