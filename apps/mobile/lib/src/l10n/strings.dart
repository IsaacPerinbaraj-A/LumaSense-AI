/// Interface strings, in English and Tamil.
///
/// Only strings with **no clinical meaning** live here. Activity titles,
/// instructions, warnings and QC hints come from `package:lumasense_shared`,
/// which is generated from the clinical spec — so the words a parent reads
/// while recording are the reviewed ones, identical to what the clinic sees.
///
/// The Tamil here is machine-assisted and carries the same review requirement as
/// the clinical catalogue (docs/CLINICAL_DECISIONS.md §4). For this app it
/// matters more than anywhere else: a parent reads these while a child is in
/// front of the camera, and a mistranslated instruction changes what the video
/// captures.
library;

import 'dart:ui';

/// Locale codes this app ships.
const List<String> appLocales = <String>['en', 'ta'];

const Map<String, String> _en = <String, String>{
  'app.title': 'LumaSense',
  'app.institution': 'NIEPMD, Chennai',

  'auth.signIn': 'Sign in',
  'auth.email': 'Email address',
  'auth.password': 'Password',
  'auth.signingIn': 'Signing in…',
  'auth.noSignUp': 'Accounts are created by NIEPMD staff. There is no sign-up here.',
  'auth.invalid': 'That email and password do not match an account.',
  'auth.offline': 'No connection. Try again when you have signal.',
  'auth.signOut': 'Sign out',

  'home.greeting': 'Hello, {name}',
  'home.chooseChild': 'Who are you recording for?',
  'home.startSession': 'Start recording',
  'home.continueSession': 'Continue recording',
  'home.rerecordNeeded': '{count} activities need recording again',
  'home.noChildren': 'No children are linked to this account. Contact NIEPMD.',
  'home.uploads': 'Uploads',

  'consent.title': 'Before you start',
  'consent.body':
      'These recordings are used to understand how your child communicates. They are '
      'stored securely, seen only by the clinical team, and deleted if you withdraw.',
  'consent.questions': 'If you have questions, ask the clinic before recording.',
  'consent.understood': 'I understand',

  'session.title': 'Recording session',
  'session.progress': '{done} of {total} activities recorded',
  'session.activityDone': 'Recorded',
  'session.activityPending': 'Not yet recorded',
  'session.record': 'Record',
  'session.rerecord': 'Record again',
  'session.finish': 'Finish for now',
  'session.finishHint': 'You can come back and record the rest later.',

  'record.prepare': 'Get ready',
  'record.instructions': 'What to do',
  'record.warnings': 'Please avoid',
  'record.start': 'Start recording',
  'record.stop': 'Stop',
  'record.countdown': 'Starting in {seconds}',
  'record.elapsed': '{seconds} seconds',
  'record.holdLandscape': 'Turn your phone sideways',
  'record.holdLandscapeBody':
      'Recordings must be sideways so the whole scene fits. Turn the phone and the '
      'camera will start.',
  'record.permissionTitle': 'Camera and microphone needed',
  'record.permissionBody':
      'The app records video and sound of the activity. Nothing is recorded until you '
      'press start, and nothing is sent until you choose to send it.',
  'record.grantPermission': 'Allow',
  'record.tooShort': 'That was shorter than this activity needs. Please record again.',
  'record.review': 'Check the recording',
  'record.keep': 'Use this recording',
  'record.discard': 'Record again',
  'record.checksPassed': 'This recording looks usable.',
  'record.checksFailed': 'Something may make this recording hard to use:',

  'upload.title': 'Uploads',
  'upload.waiting': 'Waiting for a connection',
  'upload.sending': 'Sending',
  'upload.sent': 'Sent',
  'upload.failed': 'Could not be sent. Please tell the clinic.',
  'upload.empty': 'Nothing is waiting to be sent.',
  'upload.keepOpen': 'Keep the app open while these are sending.',
  'upload.wifiHint': 'Sending over mobile data may use a lot of your allowance.',
  'upload.retry': 'Try again',

  'push.rerecord': 'The clinic has asked for an activity to be recorded again.',
  'push.followupDue': 'A follow-up visit is coming up.',
  'push.reportReady': 'A report is ready. The clinic will go through it with you.',
  'push.uploadReceived': 'Your recordings have arrived safely.',
  'push.generic': 'There is an update from the clinic.',

  'common.back': 'Back',
  'common.next': 'Next',
  'common.cancel': 'Cancel',
  'common.retry': 'Try again',
  'common.close': 'Close',
  'common.errorTitle': 'Something went wrong',
  'common.errorBody': 'Please try again. If it keeps happening, tell the clinic.',
};

const Map<String, String> _ta = <String, String>{
  'app.title': 'லுமாசென்ஸ்',
  'app.institution': 'NIEPMD, சென்னை',

  'auth.signIn': 'உள்நுழைக',
  'auth.email': 'மின்னஞ்சல் முகவரி',
  'auth.password': 'கடவுச்சொல்',
  'auth.signingIn': 'உள்நுழைகிறது…',
  'auth.noSignUp':
      'கணக்குகளை NIEPMD பணியாளர்கள் உருவாக்குகிறார்கள். இங்கு சுயப் பதிவு கிடையாது.',
  'auth.invalid': 'அந்த மின்னஞ்சலும் கடவுச்சொல்லும் எந்தக் கணக்குடனும் பொருந்தவில்லை.',
  'auth.offline': 'இணைப்பு இல்லை. சிக்னல் கிடைத்ததும் மீண்டும் முயற்சிக்கவும்.',
  'auth.signOut': 'வெளியேறு',

  'home.greeting': 'வணக்கம், {name}',
  'home.chooseChild': 'யாருக்காகப் பதிவுசெய்கிறீர்கள்?',
  'home.startSession': 'பதிவைத் தொடங்குக',
  'home.continueSession': 'பதிவைத் தொடருக',
  'home.rerecordNeeded': '{count} செயல்பாடுகளை மீண்டும் பதிவுசெய்ய வேண்டும்',
  'home.noChildren':
      'இந்தக் கணக்குடன் எந்தக் குழந்தையும் இணைக்கப்படவில்லை. NIEPMD ஐத் தொடர்புகொள்ளவும்.',
  'home.uploads': 'பதிவேற்றங்கள்',

  'consent.title': 'தொடங்குவதற்கு முன்',
  'consent.body':
      'உங்கள் குழந்தை எவ்வாறு தொடர்புகொள்கிறது என்பதைப் புரிந்துகொள்ள இப்பதிவுகள் '
      'பயன்படுகின்றன. அவை பாதுகாப்பாகச் சேமிக்கப்படுகின்றன, மருத்துவக் குழுவினர் '
      'மட்டுமே பார்க்கிறார்கள், நீங்கள் விலகினால் அழிக்கப்படும்.',
  'consent.questions': 'கேள்விகள் இருந்தால், பதிவுசெய்வதற்கு முன் மருத்துவமனையிடம் கேளுங்கள்.',
  'consent.understood': 'புரிந்துகொண்டேன்',

  'session.title': 'பதிவு அமர்வு',
  'session.progress': '{total} இல் {done} செயல்பாடுகள் பதிவாகியுள்ளன',
  'session.activityDone': 'பதிவாகியது',
  'session.activityPending': 'இன்னும் பதிவாகவில்லை',
  'session.record': 'பதிவுசெய்க',
  'session.rerecord': 'மீண்டும் பதிவுசெய்க',
  'session.finish': 'இப்போதைக்கு நிறுத்துக',
  'session.finishHint': 'மீதியை பின்னர் வந்து பதிவுசெய்யலாம்.',

  'record.prepare': 'தயாராகுங்கள்',
  'record.instructions': 'என்ன செய்ய வேண்டும்',
  'record.warnings': 'தவிர்க்க வேண்டியவை',
  'record.start': 'பதிவைத் தொடங்குக',
  'record.stop': 'நிறுத்துக',
  'record.countdown': '{seconds} இல் தொடங்கும்',
  'record.elapsed': '{seconds} விநாடிகள்',
  'record.holdLandscape': 'தொலைபேசியைக் குறுக்காகத் திருப்புங்கள்',
  'record.holdLandscapeBody':
      'முழுக் காட்சியும் பொருந்த வேண்டும் என்பதால் பதிவுகள் குறுக்காக இருக்க வேண்டும். '
      'தொலைபேசியைத் திருப்பினால் கேமரா தொடங்கும்.',
  'record.permissionTitle': 'கேமராவும் ஒலிவாங்கியும் தேவை',
  'record.permissionBody':
      'செயல்பாட்டின் காணொலியையும் ஒலியையும் செயலி பதிவுசெய்கிறது. நீங்கள் தொடங்கு '
      'என்பதை அழுத்தும் வரை எதுவும் பதிவாகாது, நீங்கள் அனுப்பத் தேர்ந்தெடுக்கும் வரை '
      'எதுவும் அனுப்பப்படாது.',
  'record.grantPermission': 'அனுமதிக்க',
  'record.tooShort':
      'இந்தச் செயல்பாட்டுக்குத் தேவையானதை விட அது குறைவாக இருந்தது. மீண்டும் பதிவுசெய்யவும்.',
  'record.review': 'பதிவைச் சரிபார்க்கவும்',
  'record.keep': 'இந்தப் பதிவைப் பயன்படுத்துக',
  'record.discard': 'மீண்டும் பதிவுசெய்க',
  'record.checksPassed': 'இந்தப் பதிவு பயன்படுத்தத்தக்கதாகத் தெரிகிறது.',
  'record.checksFailed': 'இந்தப் பதிவைப் பயன்படுத்துவதைக் கடினமாக்கக்கூடியவை:',

  'upload.title': 'பதிவேற்றங்கள்',
  'upload.waiting': 'இணைப்புக்குக் காத்திருக்கிறது',
  'upload.sending': 'அனுப்புகிறது',
  'upload.sent': 'அனுப்பப்பட்டது',
  'upload.failed': 'அனுப்ப இயலவில்லை. மருத்துவமனையிடம் தெரிவிக்கவும்.',
  'upload.empty': 'அனுப்புவதற்கு எதுவும் காத்திருக்கவில்லை.',
  'upload.keepOpen': 'இவை அனுப்பப்படும் வரை செயலியைத் திறந்தே வைக்கவும்.',
  'upload.wifiHint':
      'மொபைல் தரவு வழியாக அனுப்புவது உங்கள் தரவு ஒதுக்கீட்டில் அதிகம் செலவாகக்கூடும்.',
  'upload.retry': 'மீண்டும் முயற்சிக்க',

  'push.rerecord': 'ஒரு செயல்பாட்டை மீண்டும் பதிவுசெய்யக் மருத்துவமனை கோரியுள்ளது.',
  'push.followupDue': 'தொடர் வருகை நெருங்குகிறது.',
  'push.reportReady': 'ஓர் அறிக்கை தயாராக உள்ளது. மருத்துவமனை உங்களுடன் அதைப் பார்க்கும்.',
  'push.uploadReceived': 'உங்கள் பதிவுகள் பாதுகாப்பாக வந்து சேர்ந்தன.',
  'push.generic': 'மருத்துவமனையிலிருந்து ஒரு புதுப்பிப்பு உள்ளது.',

  'common.back': 'பின்செல்',
  'common.next': 'அடுத்து',
  'common.cancel': 'ரத்துசெய்',
  'common.retry': 'மீண்டும் முயற்சிக்க',
  'common.close': 'மூடு',
  'common.errorTitle': 'ஏதோ தவறாகிவிட்டது',
  'common.errorBody':
      'மீண்டும் முயற்சிக்கவும். தொடர்ந்து நிகழ்ந்தால், மருத்துவமனையிடம் தெரிவிக்கவும்.',
};

const Map<String, Map<String, String>> _catalogues = <String, Map<String, String>>{
  'en': _en,
  'ta': _ta,
};

/// Looks up interface strings for one locale.
class Strings {
  /// Creates a lookup for a locale, falling back to English.
  Strings(this.locale)
      : _catalogue = _catalogues[locale.languageCode] ?? _en;

  /// The active locale.
  final Locale locale;
  final Map<String, String> _catalogue;

  /// Look up a key, substituting `{name}` placeholders.
  ///
  /// A missing key returns the key itself rather than an empty string: a
  /// visible `home.greeting` on screen gets fixed, a blank space does not.
  String call(String key, [Map<String, Object?> params = const <String, Object?>{}]) {
    String value = _catalogue[key] ?? _en[key] ?? key;
    params.forEach((String name, Object? replacement) {
      value = value.replaceAll('{$name}', '$replacement');
    });
    return value;
  }

  /// Every key in the English catalogue, for the parity test.
  static Iterable<String> get englishKeys => _en.keys;

  /// Every key in the Tamil catalogue, for the parity test.
  static Iterable<String> get tamilKeys => _ta.keys;
}
