"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";

export type Lang = "en" | "hi" | "gu";

export const LANGUAGES: Array<{ code: Lang; label: string; native: string }> = [
  { code: "en", label: "English", native: "English" },
  { code: "hi", label: "Hindi", native: "हिन्दी" },
  { code: "gu", label: "Gujarati", native: "ગુજરાતી" },
];

type Dict = Record<string, string>;

const en: Dict = {
  // common
  cancel: "Cancel", save: "Save", close: "Close", delete: "Delete", loading: "Loading…",
  // login
  tagline: "Digital evidence, in order.",
  heroTitle: "Scattered files become a verified timeline.",
  heroBody: "TraceLine reads emails, transcripts, PDFs and transaction logs the way an investigator does — keeping every claim attached to the line it came from.",
  step1: "Every file is fingerprinted with SHA-256 at intake.",
  step2: "Names, identifiers and times are extracted — never invented.",
  step3: "Each event cites its exact source line for reviewer sign-off.",
  securityNote: "Argon2id credential hashing, server-side sessions, CSRF protection, and audit records for consequential actions.",
  signIn: "Sign in", createAccount: "Create account",
  welcomeBack: "Welcome back", welcomeBackSub: "Sign in to your authorized workspace.",
  joinCase: "Join a case", joinCaseSub: "Pick a role — an admin can grant further access later.",
  email: "Email", password: "Password", fullName: "Full name",
  passwordHint: "At least 8 characters", signInBtn: "Sign in",
  reviewer: "Reviewer", viewer: "Viewer",
  reviewerDesc: "Verifies extracted events — accepts, rejects, or corrects them.",
  viewerDesc: "Read-only access to authorized case timelines and event discussions.",
  roleNote: "Investigator, final approver, and admin roles are invite-only.",
  loginFootnote: "Access is role-based and case-scoped. Every sign-in, upload, review decision and export is recorded in the append-only audit trail.",
  signingIn: "Signing in…", creatingAccount: "Creating account…", createRoleAccount: "Create account",
  // navbar
  navHowItWorks: "How it works", navSettings: "Settings", navChangePassword: "Change password",
  navSignOut: "Sign out", navNotifications: "Notifications", signedInAs: "Signed in as",
  // dashboard
  workspace: "Workspace", signedInAsRole: "Signed in as", newCase: "New case",
  tabOverview: "Overview", tabCases: "Cases", tabUsers: "Users",
  accounts: "Accounts", accountsSub: "Manage status, roles, and password recovery (admin only)",
  active: "Active", deactivated: "Deactivated", resetPassword: "Reset password",
  activate: "Activate", noAssignedCases: "No assigned cases",
  noAssignedCasesSub: "You are not currently assigned to any active investigation cases.",
  createFirstCase: "Create your first case", loadingCases: "Loading cases…",
  // case page
  allCases: "All cases", timeline: "Timeline", entities: "Entities", evidence: "Evidence",
  reviewQueue: "Review queue", correlations: "Correlations", auditTrail: "Audit trail",
  exports: "Exports", addEvidence: "Add evidence", exportReport: "Export report",
  recordEvent: "Record event", loadMore: "Load more", deleteCase: "Delete case",
  // timeline
  searchPlaceholder: "Search narrative, participants, quotes…", applyFilter: "Apply filter",
  starred: "Starred", eventsShown: "events shown", dated: "Dated", undated: "Undated",
  inspect: "Inspect", discussion: "Discussion", density: "Event density over time",
  // settings
  settings: "Settings", profile: "Profile", appearance: "Appearance",
  lightMode: "Day", darkMode: "Night", language: "Language",
  about: "About", systemStatus: "System status", database: "Database",
  connected: "connected", version: "Version", changePhoto: "Change photo",
  removePhoto: "Remove photo", uploading: "Uploading…", photoNote: "Images are resized to 128×128 in your browser before upload.",
  saved: "Saved",
  confirmPassword: "Confirm password", passwordsDontMatch: "Passwords do not match.",
  sendNotification: "Send notification", broadcast: "Broadcast",
  audience: "Audience", allUsers: "All users", caseMembers: "Case members",
  notifTitle: "Title", notifMessage: "Message", send: "Send", sending: "Sending…",
  notifSent: "Notification sent", selectCase: "Select case",
};

const hi: Dict = {
  cancel: "रद्द करें", save: "सहेजें", close: "बंद करें", delete: "हटाएँ", loading: "लोड हो रहा है…",
  tagline: "डिजिटल सबूत, क्रम में।",
  heroTitle: "बिखरी फ़ाइलें एक सत्यापित टाइमलाइन बन जाती हैं।",
  heroBody: "TraceLine ईमेल, प्रतिलेख, PDF और लेन-देन लॉग को जाँच अधिकारी की तरह पढ़ता है — हर दावे को उसकी स्रोत-पंक्ति से जोड़े रखते हुए।",
  step1: "हर फ़ाइल का इनटेक पर SHA-256 फ़िंगरप्रिंट बनता है।",
  step2: "नाम, पहचानकर्ता और समय निकाले जाते हैं — कभी बनाए नहीं जाते।",
  step3: "हर घटना समीक्षक की स्वीकृति के लिए अपनी सटीक स्रोत-पंक्ति उद्धृत करती है।",
  securityNote: "Argon2id हैशिंग, सर्वर-साइड सेशन, CSRF सुरक्षा और महत्वपूर्ण कार्यों के ऑडिट रिकॉर्ड।",
  signIn: "साइन इन", createAccount: "खाता बनाएँ",
  welcomeBack: "वापसी पर स्वागत है", welcomeBackSub: "अपने अधिकृत वर्कस्पेस में साइन इन करें।",
  joinCase: "केस में शामिल हों", joinCaseSub: "भूमिका चुनें — एडमिन बाद में और एक्सेस दे सकता है।",
  email: "ईमेल", password: "पासवर्ड", fullName: "पूरा नाम",
  passwordHint: "कम से कम 8 अक्षर", signInBtn: "साइन इन",
  reviewer: "समीक्षक", viewer: "दर्शक",
  reviewerDesc: "निकाली गई घटनाओं को सत्यापित करता है — स्वीकार, अस्वीकार या सुधार करता है।",
  viewerDesc: "अधिकृत केस टाइमलाइन और इवेंट चर्चा का केवल-पठन एक्सेस।",
  roleNote: "इन्वेस्टिगेटर, अंतिम अनुमोदक और एडमिन भूमिकाएँ केवल आमंत्रण से मिलती हैं।",
  loginFootnote: "पहुँच भूमिका-आधारित और केस-सीमित है। हर साइन-इन, अपलोड, समीक्षा निर्णय और निर्यात एपेंड-ओनली ऑडिट ट्रेल में दर्ज होता है।",
  signingIn: "साइन इन हो रहा है…", creatingAccount: "खाता बन रहा है…", createRoleAccount: "खाता बनाएँ",
  navHowItWorks: "यह कैसे काम करता है", navSettings: "सेटिंग्स", navChangePassword: "पासवर्ड बदलें",
  navSignOut: "साइन आउट", navNotifications: "सूचनाएँ", signedInAs: "इस रूप में साइन इन",
  workspace: "वर्कस्पेस", signedInAsRole: "इस रूप में लॉगइन", newCase: "नया केस",
  tabOverview: "अवलोकन", tabCases: "केस", tabUsers: "उपयोगकर्ता",
  accounts: "खाते", accountsSub: "स्थिति, भूमिकाएँ और पासवर्ड रीसेट प्रबंधित करें (केवल एडमिन)",
  active: "सक्रिय", deactivated: "निष्क्रिय", resetPassword: "पासवर्ड रीसेट",
  activate: "सक्रिय करें", noAssignedCases: "कोई निर्धारित केस नहीं",
  noAssignedCasesSub: "आप इस समय किसी सक्रिय जाँच केस से संबद्ध नहीं हैं।",
  createFirstCase: "अपना पहला केस बनाएँ", loadingCases: "केस लोड हो रहे हैं…",
  allCases: "सभी केस", timeline: "टाइमलाइन", entities: "एंटिटी", evidence: "सबूत",
  reviewQueue: "समीक्षा कतार", correlations: "सहसंबंध", auditTrail: "ऑडिट ट्रेल",
  exports: "निर्यात", addEvidence: "सबूत जोड़ें", exportReport: "रिपोर्ट निर्यात",
  recordEvent: "घटना दर्ज करें", loadMore: "और लोड करें", deleteCase: "केस हटाएँ",
  searchPlaceholder: "कथा, प्रतिभागी, उद्धरण खोजें…", applyFilter: "फ़िल्टर लागू करें",
  starred: "तारांकित", eventsShown: "घटनाएँ दिखीं", dated: "दिनांकित", undated: "अदिनांकित",
  inspect: "निरीक्षण", discussion: "चर्चा", density: "समय के साथ घटना घनत्व",
  settings: "सेटिंग्स", profile: "प्रोफ़ाइल", appearance: "रूप-रंग",
  lightMode: "दिन", darkMode: "रात", language: "भाषा",
  about: "परिचय", systemStatus: "सिस्टम स्थिति", database: "डेटाबेस",
  connected: "जुड़ा हुआ", version: "संस्करण", changePhoto: "फ़ोटो बदलें",
  removePhoto: "फ़ोटो हटाएँ", uploading: "अपलोड हो रहा है…", photoNote: "अपलोड से पहले छवियाँ आपके ब्राउज़र में 128×128 पर छोटी की जाती हैं।",
  saved: "सहेजा गया",
  confirmPassword: "पासवर्ड की पुष्टि करें", passwordsDontMatch: "पासवर्ड मेल नहीं खाते।",
  sendNotification: "सूचना भेजें", broadcast: "प्रसारण",
  audience: "श्रोता", allUsers: "सभी उपयोगकर्ता", caseMembers: "केस सदस्य",
  notifTitle: "शीर्षक", notifMessage: "संदेश", send: "भेजें", sending: "भेज रहे हैं…",
  notifSent: "सूचना भेज दी गई", selectCase: "केस चुनें",
};

const gu: Dict = {
  cancel: "રદ કરો", save: "સાચવો", close: "બંધ કરો", delete: "કાઢી નાખો", loading: "લોડ થાય છે…",
  tagline: "ડિજિટલ પુરાવા, ક્રમમાં.",
  heroTitle: "વેરવિખેરી ફાઇલો ચકાસાયેલ ટાઇમલાઇન બની જાય છે.",
  heroBody: "TraceLine ઈમેઇલ, પ્રતિલિપિ, PDF અને વ્યવહાર લોગને તપાસ અધિકારીની જેમ વાંચે છે — દરેક દાવાને તેની સ્ત્રોત-પંક્તિ સાથે જોડે રાખીને.",
  step1: "દરેક ફાઇલનો ઇનટેક પર SHA-256 ફિંગરપ્રિન્ટ બને છે.",
  step2: "નામ, ઓળખચિહ્નો અને સમય કાઢવામાં આવે છે — ક્યારેય બનાવવામાં નથી આવતા.",
  step3: "દરેક ઘટના સમીક્ષકની મંજૂરી માટે તેની સચોટ સ્ત્રોત-પંક્તિ ટાંકે છે.",
  securityNote: "Argon2id હેશિંગ, સર્વર-સાઇડ સેશન, CSRF સુરક્ષા અને મહત્વપૂર્ણ ક્રિયાઓના ઑડિટ રેકોર્ડ.",
  signIn: "સાઇન ઇન", createAccount: "ખાતું બનાવો",
  welcomeBack: "પાછા આવવાનું સ્વાગત છે", welcomeBackSub: "તમારા અધિકૃત વર્કસ્પેસમાં સાઇન ઇન કરો.",
  joinCase: "કેસમાં જોડાઓ", joinCaseSub: "ભૂમિકા પસંદ કરો — એડમિન પછીથી વધુ એક્સેસ આપી શકે છે.",
  email: "ઈમેઇલ", password: "પાસવર્ડ", fullName: "પૂરું નામ",
  passwordHint: "ઓછામાં ઓછા 8 અક્ષર", signInBtn: "સાઇન ઇન",
  reviewer: "સમીક્ષક", viewer: "દર્શક",
  reviewerDesc: "કાઢેલી ઘટનાઓને ચકાસે છે — સ્વીકારે, નકારે કે સુધારે છે.",
  viewerDesc: "અધિકૃત કેસ ટાઇમલાઇન અને ઇવેન્ટ ચર્ચાનો ફક્ત-વાંચન એક્સેસ.",
  roleNote: "ઇન્વેસ્ટિગેટર, અંતિમ મંજૂરી આપનાર અને એડમિન ભૂમિકાઓ ફક્ત આમંત્રણથી મળે છે.",
  loginFootnote: "પ્રવેશ ભૂમિકા-આધારિત અને કેસ-સીમિત છે. દરેક સાઇન-ઇન, અપલોડ, સમીક્ષા નિર્ણય અને નિકાસ એપેન્ડ-ઓન્લી ઑડિટ ટ્રેલમાં નોંધાય છે.",
  signingIn: "સાઇન ઇન થાય છે…", creatingAccount: "ખાતું બને છે…", createRoleAccount: "ખાતું બનાવો",
  navHowItWorks: "તે કેવી રીતે કામ કરે છે", navSettings: "સેટિંગ્સ", navChangePassword: "પાસવર્ડ બદલો",
  navSignOut: "સાઇન આઉટ", navNotifications: "સૂચનાઓ", signedInAs: "આ તરીકે સાઇન ઇન",
  workspace: "વર્કસ્પેસ", signedInAsRole: "આ રૂપે લોગિન", newCase: "નવો કેસ",
  tabOverview: "ઝાંખી", tabCases: "કેસ", tabUsers: "વપરાશકર્તા",
  accounts: "ખાતાં", accountsSub: "સ્થિતિ, ભૂમિકાઓ અને પાસવર્ડ રીસેટ મેનેજ કરો (ફક્ત એડમિન)",
  active: "સક્રિય", deactivated: "નિષ્ક્રિય", resetPassword: "પાસવર્ડ રીસેટ",
  activate: "સક્રિય કરો", noAssignedCases: "કોઈ સોંપેલો કેસ નથી",
  noAssignedCasesSub: "તમે હાલમાં કોઈપણ સક્રિય તપાસ કેસ સાથે સંકળાયેલા નથી.",
  createFirstCase: "તમારો પહલો કેસ બનાવો", loadingCases: "કેસ લોડ થાય છે…",
  allCases: "બધા કેસ", timeline: "ટાઇમલાઇન", entities: "એન્ટિટી", evidence: "પુરાવા",
  reviewQueue: "સમીક્ષા કતાર", correlations: "સહસંબંધ", auditTrail: "ઑડિટ ટ્રેલ",
  exports: "નિકાસ", addEvidence: "પુરાવા ઉમેરો", exportReport: "રિપોર્ટ નિકાસ",
  recordEvent: "ઘટના નોંધો", loadMore: "વધુ લોડ કરો", deleteCase: "કેસ કાઢો",
  searchPlaceholder: "કથા, સહભાગીઓ, અવતરણો શોધો…", applyFilter: "ફિલ્ટર લાગુ કરો",
  starred: "તારાંકિત", eventsShown: "ઘટનાઓ દેખાઈ", dated: "તારીખવાળી", undated: "તારીખ વગરની",
  inspect: "નિરીક્ષણ", discussion: "ચર્ચા", density: "સમય સાથે ઘટના ઘનતા",
  settings: "સેટિંગ્સ", profile: "પ્રોફાઇલ", appearance: "દેખાવ",
  lightMode: "દિવસ", darkMode: "રાત્રિ", language: "ભાષા",
  about: "પરિચય", systemStatus: "સિસ્ટમ સ્થિતિ", database: "ડેટાબેઝ",
  connected: "જોડાયેલ", version: "આવૃત્તિ", changePhoto: "ફોટો બદલો",
  removePhoto: "ફોટો કાઢો", uploading: "અપલોડ થાય છે…", photoNote: "અપલોડ પહેલાં છબીઓ તમારા બ્રાઉઝરમાં 128×128 પર નાની કરવામાં આવે છે.",
  saved: "સાચવ્યું",
  confirmPassword: "પાસવર્ડની પુષ્ટિ કરો", passwordsDontMatch: "પાસવર્ડ મેળ ખાતા નથી.",
  sendNotification: "સૂચના મોકલો", broadcast: "પ્રસારણ",
  audience: "શ્રોતા", allUsers: "બધા વપરાશકર્તા", caseMembers: "કેસ સભ્યો",
  notifTitle: "શીર્ષક", notifMessage: "સંદેશ", send: "મોકલો", sending: "મોકલી રહ્યા છીએ…",
  notifSent: "સૂચના મોકલાઈ", selectCase: "કેસ પસંદ કરો",
};

const DICTS: Record<Lang, Dict> = { en, hi, gu };

interface I18nContextType {
  lang: Lang;
  setLang: (l: Lang) => void;
  t: (key: string) => string;
}

const I18nContext = createContext<I18nContextType | undefined>(undefined);

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<Lang>("en");

  useEffect(() => {
    try {
      const saved = localStorage.getItem("traceline-lang") as Lang | null;
      if (saved && DICTS[saved]) {
        setLangState(saved);
        document.documentElement.lang = saved;
      }
    } catch { /* storage unavailable */ }
  }, []);

  const setLang = useCallback((l: Lang) => {
    setLangState(l);
    document.documentElement.lang = l;
    try { localStorage.setItem("traceline-lang", l); } catch { /* ignore */ }
  }, []);

  const t = useCallback((key: string) => DICTS[lang][key] ?? DICTS.en[key] ?? key, [lang]);

  return (
    <I18nContext.Provider value={{ lang, setLang, t }}>
      {children}
    </I18nContext.Provider>
  );
}

export function useI18n() {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n must be used within LanguageProvider");
  return ctx;
}
