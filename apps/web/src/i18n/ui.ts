/**
 * Interface chrome strings, in both locales.
 *
 * Only strings with **no clinical meaning** belong here: navigation labels,
 * button text, table headers, empty states. Anything the clinical model declares
 * — a domain name, a rating label, a status, the disclaimer — comes from the
 * generated catalogue instead, so there is exactly one wording for it and the
 * Tamil is the reviewed one.
 *
 * Section 9 of the build spec forbids hardcoded strings. Nothing renders text
 * that did not come from here or from the clinical catalogue.
 *
 * The Tamil below is machine-assisted and needs the same native review as the
 * clinical catalogue — tracked in docs/CLINICAL_DECISIONS.md §4.
 */

const en = {
  // --- product ---------------------------------------------------------------
  'ui.app.name': 'LumaSense AI',
  'ui.app.tagline': 'Communication assessment for children with multiple disabilities',
  'ui.app.institution': 'NIEPMD, Chennai',
  'ui.app.skipToContent': 'Skip to main content',

  // --- authentication --------------------------------------------------------
  'ui.auth.signInTitle': 'Sign in',
  'ui.auth.signInSubtitle': 'Accounts are created by NIEPMD staff. There is no self sign-up.',
  'ui.auth.email': 'Email address',
  'ui.auth.password': 'Password',
  'ui.auth.submit': 'Sign in',
  'ui.auth.submitting': 'Signing in…',
  'ui.auth.signOut': 'Sign out',
  'ui.auth.invalid': 'That email and password do not match an account.',
  'ui.auth.inactive': 'This account has been deactivated. Contact an administrator.',
  'ui.auth.required': 'Please sign in to continue.',
  'ui.auth.emailRequired': 'Enter your email address.',
  'ui.auth.emailInvalid': 'Enter a valid email address.',
  'ui.auth.passwordRequired': 'Enter your password.',
  'ui.auth.demoHint': 'Demo mode — any listed account signs in with password "demo".',

  // --- navigation ------------------------------------------------------------
  'ui.nav.dashboard': 'Dashboard',
  'ui.nav.participants': 'Participants',
  'ui.nav.followUps': 'Follow-ups',
  'ui.nav.uploads': 'Uploads',
  'ui.nav.adminUsers': 'Users',
  'ui.nav.adminAudit': 'Audit log',
  'ui.nav.adminRetention': 'Retention',
  'ui.nav.adminSettings': 'Settings',
  'ui.nav.sectionClinical': 'Clinical',
  'ui.nav.sectionAdmin': 'Administration',
  'ui.nav.openMenu': 'Open navigation menu',
  'ui.nav.closeMenu': 'Close navigation menu',

  // --- shell -----------------------------------------------------------------
  'ui.shell.notifications': 'Notifications',
  'ui.shell.notificationsEmpty': 'No notifications.',
  'ui.shell.unreadCount': '{count, plural, =0 {No unread} one {# unread} other {# unread}}',
  'ui.shell.markAllRead': 'Mark all as read',
  'ui.shell.userMenu': 'Account menu',
  'ui.shell.language': 'Language',
  'ui.shell.languageEnglish': 'English',
  'ui.shell.languageTamil': 'தமிழ்',

  // --- common actions --------------------------------------------------------
  'ui.action.save': 'Save',
  'ui.action.cancel': 'Cancel',
  'ui.action.retry': 'Try again',
  'ui.action.search': 'Search',
  'ui.action.filter': 'Filter',
  'ui.action.clear': 'Clear',
  'ui.action.viewAll': 'View all',
  'ui.action.close': 'Close',

  // --- states ----------------------------------------------------------------
  'ui.state.loading': 'Loading…',
  'ui.state.empty': 'Nothing to show yet.',
  'ui.state.errorTitle': 'Something went wrong',
  'ui.state.errorBody':
    'The page could not be loaded. Try again, or contact an administrator if it keeps happening.',
  'ui.state.notFoundTitle': 'Page not found',
  'ui.state.notFoundBody': 'That page does not exist.',
  'ui.state.forbiddenTitle': 'Not available for your role',
  'ui.state.forbiddenBody': 'Your account does not have access to this page.',
  'ui.state.backToDashboard': 'Back to the dashboard',

  // --- dashboard -------------------------------------------------------------
  'ui.dashboard.title': 'Dashboard',
  'ui.dashboard.participantsByGroup': 'Participants by group',
  'ui.dashboard.followUpsDue': 'Follow-ups due',
  'ui.dashboard.awaitingQc': 'Awaiting quality control',
  'ui.dashboard.processing': 'Processing',
  'ui.dashboard.recentReports': 'Recent reports',
  'ui.dashboard.activeParticipants': 'Active participants',
  'ui.dashboard.withdrawn': 'Withdrawn',
  'ui.dashboard.reRecordRequested': 'Re-record requested',

  // --- clinical framing (not clinical wording) --------------------------------
  'ui.clinical.aiPredicted': 'AI',
  'ui.clinical.slpRated': 'SLP',
  'ui.clinical.confidence': 'Confidence',
  'ui.clinical.evidence': '{count, plural, one {# feature} other {# features}}',
  'ui.clinical.notRatedYet': 'Not rated yet',
  'ui.clinical.maskedExplain':
    'Excluded because this behaviour cannot be physically demonstrated. It is not scored as absent.',
  'ui.clinical.insufficientExplain': 'Not enough usable recordings have reached this domain yet.',
} as const;

const ta: Record<keyof typeof en, string> = {
  'ui.app.name': 'LumaSense AI',
  'ui.app.tagline': 'பன்முக ஊனமுள்ள குழந்தைகளுக்கான தொடர்பாடல் மதிப்பீடு',
  'ui.app.institution': 'NIEPMD, சென்னை',
  'ui.app.skipToContent': 'முதன்மை உள்ளடக்கத்திற்குச் செல்',

  'ui.auth.signInTitle': 'உள்நுழைக',
  'ui.auth.signInSubtitle':
    'கணக்குகள் NIEPMD பணியாளர்களால் உருவாக்கப்படுகின்றன. சுயமாகப் பதிவு செய்ய இயலாது.',
  'ui.auth.email': 'மின்னஞ்சல் முகவரி',
  'ui.auth.password': 'கடவுச்சொல்',
  'ui.auth.submit': 'உள்நுழைக',
  'ui.auth.submitting': 'உள்நுழைகிறது…',
  'ui.auth.signOut': 'வெளியேறு',
  'ui.auth.invalid': 'இந்த மின்னஞ்சலும் கடவுச்சொல்லும் எந்தக் கணக்குடனும் பொருந்தவில்லை.',
  'ui.auth.inactive':
    'இந்தக் கணக்கு செயலிழக்கச் செய்யப்பட்டுள்ளது. நிர்வாகியைத் தொடர்பு கொள்ளவும்.',
  'ui.auth.required': 'தொடர உள்நுழையவும்.',
  'ui.auth.emailRequired': 'உங்கள் மின்னஞ்சல் முகவரியை உள்ளிடவும்.',
  'ui.auth.emailInvalid': 'சரியான மின்னஞ்சல் முகவரியை உள்ளிடவும்.',
  'ui.auth.passwordRequired': 'உங்கள் கடவுச்சொல்லை உள்ளிடவும்.',
  'ui.auth.demoHint':
    'செயல்விளக்க முறை — பட்டியலிலுள்ள எந்தக் கணக்கும் "demo" கடவுச்சொல்லுடன் உள்நுழையும்.',

  'ui.nav.dashboard': 'முகப்பு',
  'ui.nav.participants': 'பங்கேற்பாளர்கள்',
  'ui.nav.followUps': 'தொடர் மதிப்பீடுகள்',
  'ui.nav.uploads': 'பதிவேற்றங்கள்',
  'ui.nav.adminUsers': 'பயனர்கள்',
  'ui.nav.adminAudit': 'தணிக்கைப் பதிவு',
  'ui.nav.adminRetention': 'தரவு வைத்திருத்தல்',
  'ui.nav.adminSettings': 'அமைப்புகள்',
  'ui.nav.sectionClinical': 'மருத்துவம்',
  'ui.nav.sectionAdmin': 'நிர்வாகம்',
  'ui.nav.openMenu': 'வழிசெலுத்தல் பட்டியைத் திற',
  'ui.nav.closeMenu': 'வழிசெலுத்தல் பட்டியை மூடு',

  'ui.shell.notifications': 'அறிவிப்புகள்',
  'ui.shell.notificationsEmpty': 'அறிவிப்புகள் எதுவும் இல்லை.',
  'ui.shell.unreadCount':
    '{count, plural, =0 {படிக்காதவை இல்லை} one {# படிக்கப்படாதது} other {# படிக்கப்படாதவை}}',
  'ui.shell.markAllRead': 'அனைத்தையும் படித்ததாகக் குறி',
  'ui.shell.userMenu': 'கணக்குப் பட்டி',
  'ui.shell.language': 'மொழி',
  'ui.shell.languageEnglish': 'English',
  'ui.shell.languageTamil': 'தமிழ்',

  'ui.action.save': 'சேமி',
  'ui.action.cancel': 'ரத்து செய்',
  'ui.action.retry': 'மீண்டும் முயற்சி செய்',
  'ui.action.search': 'தேடு',
  'ui.action.filter': 'வடிகட்டு',
  'ui.action.clear': 'அழி',
  'ui.action.viewAll': 'அனைத்தையும் பார்',
  'ui.action.close': 'மூடு',

  'ui.state.loading': 'ஏற்றுகிறது…',
  'ui.state.empty': 'இன்னும் காட்ட எதுவும் இல்லை.',
  'ui.state.errorTitle': 'ஏதோ தவறு நேர்ந்தது',
  'ui.state.errorBody':
    'பக்கத்தை ஏற்ற முடியவில்லை. மீண்டும் முயற்சிக்கவும்; தொடர்ந்தால் நிர்வாகியைத் தொடர்பு கொள்ளவும்.',
  'ui.state.notFoundTitle': 'பக்கம் கிடைக்கவில்லை',
  'ui.state.notFoundBody': 'அந்தப் பக்கம் இல்லை.',
  'ui.state.forbiddenTitle': 'உங்கள் பணிநிலைக்குக் கிடைக்கவில்லை',
  'ui.state.forbiddenBody': 'இந்தப் பக்கத்தை அணுக உங்கள் கணக்குக்கு அனுமதி இல்லை.',
  'ui.state.backToDashboard': 'முகப்புக்குத் திரும்பு',

  'ui.dashboard.title': 'முகப்பு',
  'ui.dashboard.participantsByGroup': 'குழு வாரியாகப் பங்கேற்பாளர்கள்',
  'ui.dashboard.followUpsDue': 'நிலுவையிலுள்ள தொடர் மதிப்பீடுகள்',
  'ui.dashboard.awaitingQc': 'தரக் கட்டுப்பாட்டிற்குக் காத்திருப்பவை',
  'ui.dashboard.processing': 'செயலாக்கத்தில்',
  'ui.dashboard.recentReports': 'சமீபத்திய அறிக்கைகள்',
  'ui.dashboard.activeParticipants': 'செயலிலுள்ள பங்கேற்பாளர்கள்',
  'ui.dashboard.withdrawn': 'விலகியவர்கள்',
  'ui.dashboard.reRecordRequested': 'மீண்டும் பதிவு கோரப்பட்டவை',

  'ui.clinical.aiPredicted': 'செயற்கை நுண்ணறிவு',
  'ui.clinical.slpRated': 'பேச்சு-மொழி நிபுணர்',
  'ui.clinical.confidence': 'நம்பகத்தன்மை',
  'ui.clinical.evidence': '{count, plural, one {# அம்சம்} other {# அம்சங்கள்}}',
  'ui.clinical.notRatedYet': 'இன்னும் மதிப்பிடப்படவில்லை',
  'ui.clinical.maskedExplain':
    'இந்த நடத்தையை உடல் ரீதியாக வெளிப்படுத்த இயலாததால் விலக்கப்பட்டுள்ளது. இது இல்லாதது எனக் கணக்கிடப்படவில்லை.',
  'ui.clinical.insufficientExplain':
    'இந்தப் புலத்திற்கு இன்னும் போதுமான பயன்படுத்தத்தக்க பதிவுகள் வந்து சேரவில்லை.',
};

/** UI chrome messages, keyed by locale. */
export const UI_MESSAGES: Record<string, Record<string, string>> = { en, ta };

/** Every UI message key, for the parity test. */
export type UiMessageKey = keyof typeof en;
