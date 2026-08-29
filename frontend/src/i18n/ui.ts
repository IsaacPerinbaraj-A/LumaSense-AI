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

  // --- public landing page ---------------------------------------------------
  // The only page an anonymous visitor sees, so it is read by families before
  // they have an account, by NIEPMD, and by an ethics committee.
  //
  // It says what the system DOES - a family records short activities at home,
  // each recording is checked automatically, a speech-language pathologist
  // reviews them - and never what it concludes. Nothing here may claim that the
  // system assesses, predicts, detects or diagnoses anything: the bundled models
  // are demonstration bundles fitted on synthetic data, no recording has been
  // through the pipeline in the field, and every sentence on this page is one
  // NIEPMD would have to defend.
  //
  // The verbatim disclaimer shown on this page is `wording.disclaimer` from the
  // clinical catalogue, never a copy of it kept here.
  //
  // "Speech-language pathologist" is spelled the way `role.slp.label` spells it,
  // so the public page and the clinical screens name the same person the same
  // way.
  'ui.landing.heroTitle': 'Short play sessions, recorded at home, reviewed by the clinical team.',
  'ui.landing.heroBody':
    'Families record a few short activities with their child at home. The recordings go to NIEPMD, where a speech-language pathologist watches them and decides what they show.',
  'ui.landing.signIn': 'Sign in',
  'ui.landing.signInHint': 'For families and staff who already have an account.',
  'ui.landing.accountsTitle': 'Getting an account',
  'ui.landing.accountsBody':
    'Accounts are created by NIEPMD staff. There is no self sign-up. If your child is enrolled and you do not have an account yet, ask the team at NIEPMD.',
  'ui.landing.stepsTitle': 'How it works',
  'ui.landing.stepsIntro': 'Three steps, in this order.',
  'ui.landing.stepNumber': 'Step {number}',
  'ui.landing.step1Title': 'Recording at home',
  'ui.landing.step1Body':
    'A parent records a few short activities with their child on a phone at home, following the instructions on the screen.',
  'ui.landing.step2Title': 'Automatic quality checks',
  'ui.landing.step2Body':
    'Each recording is checked for length, lighting and sound, so a family finds out early if an activity needs recording again.',
  'ui.landing.step3Title': 'Review by a speech-language pathologist',
  'ui.landing.step3Body':
    'A speech-language pathologist at NIEPMD watches the recordings and makes every clinical judgement themselves.',
  'ui.landing.purposeTitle': 'What this is for',
  'ui.landing.purposeBody':
    'The system collects recordings and keeps them in order, so a clinical team can look at the same activities over time. It does not assess a child, and it does not decide anything about a child. Those judgements belong to the clinicians who know them.',
  'ui.landing.researchTitle': 'A research system',
  'ui.landing.researchBody':
    'This is a research system and is still being developed at NIEPMD. Anything it produces automatically is there to point a clinician towards a recording, not to state a finding.',
  'ui.landing.privacyTitle': 'Who can see the recordings',
  'ui.landing.privacyBody':
    'Only clinical staff at NIEPMD can watch what a family records. Other families cannot, and researchers working with the study data cannot. Recordings are never shown publicly. If a family withdraws from the study, their recordings are scheduled for deletion.',
  'ui.landing.footerInstitutionLabel': 'Built for',
  'ui.landing.footerProtocolLabel': 'Research protocol',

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
  'ui.nav.record': 'Your children',
  'ui.nav.adminUsers': 'Users',
  'ui.nav.adminAudit': 'Audit log',
  'ui.nav.adminRetention': 'Retention',
  'ui.nav.adminSettings': 'Settings',
  'ui.nav.account': 'Your account',
  'ui.nav.sectionClinical': 'Clinical',
  'ui.nav.sectionAdmin': 'Administration',
  'ui.nav.sectionRecording': 'Recording',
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

  // --- participants list (P9) ------------------------------------------------
  'ui.participants.title': 'Participants',
  'ui.participants.subtitle': 'Everyone enrolled in the study, by code.',
  'ui.participants.search': 'Search by participant code',
  'ui.participants.searchHint': 'Codes only. Names are encrypted and cannot be searched.',
  'ui.participants.filterGroup': 'Diagnostic group',
  'ui.participants.filterStatus': 'Status',
  'ui.participants.filterAll': 'All',
  'ui.participants.onlyFollowUpDue': 'Only follow-ups due',
  'ui.participants.count': '{count} participants',
  'ui.participants.empty': 'No participants match these filters.',
  'ui.participants.emptyAll': 'Nobody is enrolled yet.',
  'ui.participants.colCode': 'Code',
  'ui.participants.colGroup': 'Group',
  'ui.participants.colStatus': 'Status',
  'ui.participants.colBaseline': 'Baseline',
  'ui.participants.colFollowUp': 'Follow-up',
  'ui.participants.colVideos': 'Videos',
  'ui.participants.colLastSession': 'Last session',
  'ui.participants.newParticipant': 'Enrol participant',
  'ui.participants.open': 'Open workspace',
  'ui.participants.baselineDone': 'Recorded',
  'ui.participants.baselineMissing': 'Not yet',
  'ui.participants.noFollowUp': 'None scheduled',
  'ui.participants.awaitingQc': '{count} awaiting checks',
  'ui.participants.rerecord': '{count} to re-record',
  'ui.participants.page': 'Page {page} of {total}',
  'ui.participants.previous': 'Previous',
  'ui.participants.next': 'Next',

  // --- participant workspace -------------------------------------------------
  'ui.workspace.back': 'All participants',
  'ui.workspace.tabOverview': 'Overview',
  'ui.workspace.tabClinical': 'Clinical',
  'ui.workspace.tabRatings': 'Ratings',
  'ui.workspace.tabsLabel': 'Participant sections',
  'ui.workspace.enrolled': 'Enrolled',
  'ui.workspace.birthMonth': 'Birth month',
  'ui.workspace.consentVersion': 'Consent version',
  'ui.workspace.consentGivenBy': 'Given by',
  'ui.workspace.consentGivenAt': 'Given on',
  'ui.workspace.consentWithdrawn': 'Consent withdrawn',
  'ui.workspace.noConsent': 'No consent recorded.',
  'ui.workspace.noBaseline': 'No baseline assessment recorded yet.',
  'ui.workspace.withdraw': 'Withdraw participant',
  'ui.workspace.withdrawTitle': 'Withdraw from the study',
  'ui.workspace.withdrawBody':
    'Recordings are scheduled for deletion after the retention period. The clinical record is kept until then.',
  'ui.workspace.withdrawReason': 'Reason for withdrawal',
  'ui.workspace.withdrawConfirm': 'Withdraw',
  'ui.workspace.withdrawn': 'This participant has withdrawn from the study.',
  'ui.workspace.sessions': 'Recording sessions',
  'ui.workspace.noSessions': 'No recordings yet.',
  'ui.workspace.identityLocked':
    'Identifying details are held separately and are visible to administrators only.',

  // --- clinical baseline -----------------------------------------------------
  'ui.baseline.title': 'Baseline assessment',
  'ui.baseline.assessedBy': 'Assessed by',
  'ui.baseline.assessedAt': 'Assessed on',
  'ui.baseline.capabilityTitle': 'Physical and sensory capability',
  'ui.baseline.capabilityHelp':
    'These determine which behaviours can be assessed. A behaviour a child cannot physically perform is never scored.',
  'ui.baseline.communicationModes': 'Current communication',

  // --- ratings ---------------------------------------------------------------
  'ui.ratings.title': 'Domain ratings',
  'ui.ratings.timepoint': 'Timepoint',
  'ui.ratings.colDomain': 'Domain',
  'ui.ratings.colRating': 'Rating',
  'ui.ratings.colEvidence': 'Evidence',
  'ui.ratings.colRatedBy': 'Rated by',
  'ui.ratings.notRated': 'Not rated',
  'ui.ratings.markUnrated': 'Cannot be assessed',
  'ui.ratings.save': 'Save ratings',
  'ui.ratings.saving': 'Saving…',
  'ui.ratings.saved': 'Ratings saved.',
  'ui.ratings.saveFailed': 'Ratings could not be saved.',
  'ui.ratings.notDemonstrable': 'Not physically demonstrable',
  'ui.ratings.notDemonstrableHelp':
    'This behaviour cannot be assessed for this child. It is left unrated, never scored zero.',
  'ui.ratings.thinEvidence': 'Not enough evidence',
  'ui.ratings.thinEvidenceHelp':
    'The recordings did not capture enough of this behaviour. Recording again may resolve it.',
  'ui.ratings.evidenceCoverage': '{available} of {total} measures available',
  'ui.ratings.maskedBecause': 'Excluded because:',
  'ui.ratings.overallTitle': 'Overall communication level',
  'ui.ratings.overallHelp':
    'A separate clinical judgement. It is not calculated from the six domain ratings above.',
  'ui.ratings.overallRationale': 'Reasoning (optional)',
  'ui.ratings.overallSave': 'Save overall level',
  'ui.ratings.overallNotSet': 'Not set',
  'ui.ratings.readOnly': 'You can view these ratings but not change them.',

  // --- enrolment wizard ------------------------------------------------------
  'ui.enrol.title': 'Enrol a participant',
  'ui.enrol.step': 'Step {step} of {total}',
  'ui.enrol.stepIdentity': 'Identity',
  'ui.enrol.stepConsent': 'Consent',
  'ui.enrol.stepBaseline': 'Baseline',
  'ui.enrol.stepReview': 'Review',
  'ui.enrol.identityHelp':
    'These details are encrypted before they are stored and are visible to administrators only.',
  'ui.enrol.participantCode': 'Participant code',
  'ui.enrol.participantCodeHelp': 'Format MUL-0001. This is what appears on paper records.',
  'ui.enrol.group': 'Diagnostic group',
  'ui.enrol.birthMonth': 'Birth month',
  'ui.enrol.childName': 'Child name',
  'ui.enrol.guardianName': 'Guardian name',
  'ui.enrol.guardianPhone': 'Guardian phone',
  'ui.enrol.consentHelp':
    'A participant cannot be enrolled without recorded consent. Both are saved together.',
  'ui.enrol.consentVersion': 'Consent form version',
  'ui.enrol.consentGivenBy': 'Consent given by',
  'ui.enrol.baselineOptional': 'The baseline assessment can be recorded now or later.',
  'ui.enrol.includeBaseline': 'Record the baseline now',
  'ui.enrol.ageMonths': 'Age in months',
  'ui.enrol.reviewHelp': 'Check these details. Identifying information is shown here only once.',
  'ui.enrol.back': 'Back',
  'ui.enrol.continue': 'Continue',
  'ui.enrol.submit': 'Enrol participant',
  'ui.enrol.submitting': 'Enrolling…',
  'ui.enrol.created': 'Participant {code} enrolled.',
  'ui.enrol.codeTaken': 'That participant code is already in use.',
  'ui.enrol.failed': 'The participant could not be enrolled.',
  'ui.enrol.required': 'This field is required.',
  'ui.enrol.codeFormat': 'Use the format MUL-0001.',
  'ui.enrol.monthFormat': 'Use the format 2020-04.',

  // --- follow-ups ------------------------------------------------------------
  'ui.followUps.title': 'Follow-ups',
  'ui.followUps.subtitle': 'Scheduled six- and twelve-month reassessments.',
  'ui.followUps.onlyOverdue': 'Only overdue',
  'ui.followUps.colParticipant': 'Participant',
  'ui.followUps.colTimepoint': 'Timepoint',
  'ui.followUps.colDue': 'Due',
  'ui.followUps.colStatus': 'Status',
  'ui.followUps.dueIn': 'Due in {days} days',
  'ui.followUps.overdueBy': 'Overdue by {days} days',
  'ui.followUps.dueToday': 'Due today',
  'ui.followUps.markComplete': 'Mark complete',
  'ui.followUps.completed': 'Completed',
  'ui.followUps.empty': 'No follow-ups are scheduled.',
  'ui.followUps.emptyOverdue': 'Nothing is overdue.',
  'ui.dashboard.greeting': 'Signed in as {name}',
  'ui.dashboard.overdueTitle': 'Follow-ups are overdue',
  'ui.dashboard.overdueBody': '{count} reassessments are past their scheduled date.',
  'ui.dashboard.videosProcessing': 'Recordings being analysed',

  // --- videos (P10) ----------------------------------------------------------
  'ui.videos.title': 'Recordings',
  'ui.videos.duration': 'Length',
  'ui.videos.resolution': 'Resolution',
  'ui.videos.watch': 'Watch',
  'ui.videos.qualityChecks': 'Quality checks',
  'ui.videos.qcPassed': 'All checks passed',
  'ui.videos.qcFailed': 'Some checks did not pass',
  'ui.videos.qcUnavailable': 'Quality checks have not run for this recording yet.',
  'ui.videos.parentHints': 'Guidance for the next recording',
  'ui.videos.qcShowAll': 'Show every check',
  'ui.videos.qcHideAll': 'Hide the full list',
  'ui.videos.analyse': 'Analyse',
  'ui.videos.analyseRunning': 'Analysing…',
  'ui.videos.analyseQueued': 'Analysis has been queued.',
  'ui.videos.analyseFailed': 'Analysis could not be queued.',
  'ui.videos.analyseAlreadyRunning': 'Analysis is already running for this recording.',
  'ui.videos.analyseNotUploaded':
    'Nothing has been uploaded for this activity yet, so there is nothing to analyse.',
  'ui.videos.requestRerecord': 'Ask to record again',
  'ui.videos.rerecordRequested': 'A new recording has been requested.',
  'ui.videos.rerecordReason': 'What should be done differently',
  'ui.videos.rerecordReasonHelp':
    'A parent reads this. Describe what to change about the recording, not what the child did.',
  'ui.videos.noMediaAccess':
    'You can see that recordings exist and their status. Playback is limited to clinical staff.',

  // --- what the analysis is doing --------------------------------------------
  // Every stage name and every status label comes from the catalogue; these
  // strings only place them in a sentence. A stage the pipeline cancelled is
  // never called a failure here: the commonest reason by far is profiling
  // waiting for the rest of the session, and a clinician who reads that as
  // broken will chase a family for a recording that already arrived.
  'ui.videos.jobsTitle': 'Analysis',
  'ui.videos.analysisProgress': 'Analysis progress',
  'ui.videos.analysisNow': 'Now on {stage} — {status}. {done} of {total} steps finished.',
  'ui.videos.analysisDone': 'All {total} steps finished.',
  'ui.videos.analysisStopped': 'Analysis stopped at {stage}. {done} of {total} steps finished.',
  'ui.videos.analysisIncomplete': '{done} of {total} steps finished. {skipped} did not run.',
  'ui.videos.analysisChainHelp':
    'The steps run in this order, and each one needs the step before it to have finished.',
  'ui.videos.stageSkippedWaiting':
    'Not a failure. Profiling waits until every activity in this session has been sent.',
  'ui.videos.stageSkippedQcFailed':
    'This step did not run: the recording did not pass quality control.',
  'ui.videos.stageSkippedRerecord': 'This step did not run: a new recording has been asked for.',
  'ui.videos.stageSkippedEarlier': 'This step did not run: an earlier step did not finish.',
  'ui.videos.stageSkippedSessionMissing':
    'This step did not run: the recording session could not be read.',
  'ui.videos.stageSkippedNoReport':
    'This step did not run: no report has been asked for, so there was nothing to refresh.',
  'ui.videos.stageSkippedOther': 'This step did not run. Recorded reason: {reason}',
  'ui.videos.stageSkippedUnstated': 'This step did not run, and no reason was recorded.',
  'ui.videos.stageFailed': 'This step failed. Recorded reason: {reason}',
  'ui.videos.stageFailedUnstated': 'This step failed, and no reason was recorded.',
  'ui.videos.nextTitle': 'What happens next',
  'ui.videos.nextRunning':
    'This takes several minutes. The page keeps itself up to date — there is nothing to do now.',
  'ui.videos.nextDone':
    'The quality checks are below. The communication profile is on the {tab} tab.',
  'ui.videos.nextWaiting':
    'The quality checks for this recording are below. The profile is produced once every activity in this session has been sent.',
  'ui.videos.nextRerecord':
    'Ask the family to record this activity again. The later steps run once a usable recording arrives.',
  'ui.videos.nextFailed':
    'Nothing further will run for this recording. You can start the analysis again.',
  'ui.videos.nextIncomplete': 'Some steps did not run. What did run is shown above.',

  // --- opening a session -----------------------------------------------------
  // Clinical staff read this, so it may name the study directly. The timepoint
  // itself is never spelled out here — the catalogue owns those labels, and a
  // second copy of them would drift out of step with the protocol.
  'ui.videos.openSessionTitle': 'Open a recording session',
  'ui.videos.openSessionHelp':
    'A session is what a family records into, and its timepoint is what places those recordings in the study.',
  'ui.videos.openSessionTimepoint': 'Timepoint',
  'ui.videos.openSessionSubmit': 'Open session',
  'ui.videos.openSessionSubmitting': 'Opening…',
  'ui.videos.openSessionCreated': 'The session is open. The family can record into it now.',
  'ui.videos.openSessionFailed': 'The session could not be opened.',
  'ui.videos.openSessionWithdrawn':
    'This participant has withdrawn. No further recordings are collected from them.',
  'ui.videos.openSessionExists':
    'A session is already open for this participant. Use that one, so a single visit is not split across two records.',

  // --- profile ---------------------------------------------------------------
  'ui.profile.title': 'Communication profile',
  'ui.profile.modelVersion': 'Model {version}',
  'ui.profile.mockMode': 'demonstration data',
  'ui.profile.noOverallLevel': 'No overall level stated',
  'ui.profile.uncertaintyBand': 'Likely between {lower} and {upper}',
  'ui.profile.lowConfidence':
    'The model is not confident in this rating. Treat it as a prompt to look, not a finding.',
  'ui.profile.contributors': 'What contributed',
  'ui.profile.unavailable': 'No profile has been produced for this participant yet.',

  // --- prognosis -------------------------------------------------------------
  'ui.prognosis.title': 'Likelihood of change',
  'ui.prognosis.horizonLabel': 'At {horizon}',
  'ui.prognosis.overall': 'Overall likelihood of improvement',
  'ui.prognosis.interval': 'Between {lower}% and {upper}%',
  'ui.prognosis.wideInterval':
    'This estimate spans a wide range. It says little about this child specifically.',
  'ui.prognosis.atCeiling': 'Already established',
  'ui.prognosis.atCeilingHelp':
    'This domain is already at the top of the scale, so improvement is not a meaningful question.',
  'ui.prognosis.noEstimate': 'No estimate',
  'ui.prognosis.unavailable': 'No prognosis has been produced for this participant yet.',
  'ui.prognosis.horizonSelect': 'Time horizon',

  // --- reports ---------------------------------------------------------------
  'ui.reports.title': 'Reports',
  'ui.reports.generate': 'Generate report',
  'ui.reports.generating': 'Requesting…',
  'ui.reports.language': 'Report language',
  'ui.reports.queued': 'The report has been requested. It will appear here when it is ready.',
  'ui.reports.colCreated': 'Requested',
  'ui.reports.colLanguage': 'Language',
  'ui.reports.colStatus': 'Status',
  'ui.reports.ready': 'Ready',
  'ui.reports.preparing': 'Preparing',
  'ui.reports.empty': 'No reports have been generated yet.',
  'ui.reports.download': 'Download',

  // --- uploads ---------------------------------------------------------------
  'ui.uploads.title': 'Uploads',
  'ui.uploads.subtitle': 'Recordings waiting for quality checks or being analysed.',
  'ui.uploads.empty': 'Nothing is waiting.',
  'ui.uploads.colActivity': 'Activity',
  'ui.uploads.colParticipant': 'Participant',
  'ui.uploads.colUploaded': 'Received',

  // --- notifications ---------------------------------------------------------
  'ui.notifications.title': 'Notifications',
  'ui.notifications.markAllRead': 'Mark all as read',
  'ui.notifications.empty': 'You have no notifications.',
  'ui.notifications.unreadOnly': 'Unread only',
  'ui.notifications.markRead': 'Mark as read',
  'ui.notifications.rerecord': 'A new recording was requested for {participant_code}.',
  'ui.notifications.followupDue': 'A follow-up is due for {participant_code}.',
  'ui.notifications.reportReady': 'A report is ready for {participant_code}.',
  'ui.notifications.uploadReceived': 'New recordings arrived for {participant_code}.',

  // --- administration --------------------------------------------------------
  'ui.admin.usersTitle': 'Accounts',
  'ui.admin.usersSubtitle': 'Accounts are created here. There is no self sign-up.',
  'ui.admin.colName': 'Name',
  'ui.admin.colEmail': 'Email',
  'ui.admin.colRole': 'Role',
  'ui.admin.colActive': 'Active',
  'ui.admin.colLastLogin': 'Last signed in',
  'ui.admin.never': 'Never',
  'ui.admin.auditTitle': 'Audit log',
  'ui.admin.auditSubtitle': 'Every recorded action, newest first.',
  'ui.admin.auditNote':
    'Entries record that an action happened and by whom. They never contain the data that was read.',
  'ui.admin.colAction': 'Action',
  'ui.admin.colWho': 'Who',
  'ui.admin.colWhat': 'Subject',
  'ui.admin.colWhen': 'When',
  'ui.admin.filterAction': 'Action',
  'ui.admin.retentionTitle': 'Data retention',
  'ui.admin.retentionSubtitle': 'Scheduled deletions following consent withdrawal.',
  'ui.admin.retentionNote':
    'Completed purges are kept as evidence that data was destroyed on time.',
  'ui.admin.colScheduled': 'Scheduled',
  'ui.admin.colExecuted': 'Carried out',
  'ui.admin.pending': 'Pending',
  'ui.admin.overdue': 'Overdue',
  'ui.admin.done': 'Done',
  'ui.admin.retentionEmpty': 'No deletions are scheduled.',

  // --- settings --------------------------------------------------------------
  'ui.settings.title': 'Settings',
  'ui.settings.subtitle': 'How this deployment is configured.',
  'ui.settings.readOnly':
    'These values come from the environment the service was started with. Changing one means changing that environment and restarting.',
  'ui.settings.service': 'Service',
  'ui.settings.version': 'Version',
  'ui.settings.mode': 'Analysis mode',
  'ui.settings.modeMock': 'Demonstration',
  'ui.settings.modeReal': 'Live',
  'ui.settings.apiBase': 'API address',
  'ui.settings.client': 'This interface',
  'ui.settings.dataHandling': 'Data handling',
  'ui.settings.identityNote':
    'Names and contact details are encrypted before they are stored and are readable only by an administrator. Every read is recorded in the audit log.',
  'ui.settings.mediaNote':
    'Recordings are never served directly. Playback uses a link that expires, issued one view at a time, and researchers are never issued one.',
  'ui.settings.retentionNote':
    'Withdrawing a participant schedules their recordings for deletion. The record of that deletion is kept afterwards as evidence it happened on time.',

  // --- your own account ------------------------------------------------------
  // `ui.settings.*` above is the admin deployment screen, so the account holder's
  // own screen is `ui.account.*`. A family reads this one, so it follows the
  // parent-area rules below: short, plain, and never asking for something that
  // cannot work.
  //
  // Exactly two things on it are the account holder's to change — the password
  // and the language. Everything else is *stated* as held by the clinic rather
  // than offered as a field: a name or email input here would have to post to
  // `PATCH /admin/users/{user_id}`, which is `AdminDep`, so a parent editing it
  // would either be refused or — worse — see a form that looked like it saved.
  // The child's details are not shown at all; the identity vault is admin-only
  // and every read of it is audited.
  'ui.account.title': 'Your account',
  'ui.account.subtitle':
    "You can change your password and the language of this app here. Your name, your email address and your child's details are held by the clinic.",
  'ui.account.passwordTitle': 'Change your password',
  // The endpoint asks for the current password even though the caller is signed
  // in, and a parent who is not told why reads it as the app doubting them.
  'ui.account.passwordWhyCurrent':
    'Your current password is asked for again so that nobody else using this device while you are signed in can change it.',
  'ui.account.currentPassword': 'Current password',
  'ui.account.newPassword': 'New password',
  'ui.account.confirmPassword': 'Repeat the new password',
  'ui.account.passwordSubmit': 'Change password',
  'ui.account.passwordSubmitting': 'Changing…',
  'ui.account.passwordMismatch':
    'The two new passwords are not the same. Please type the new password again.',
  'ui.account.passwordTooShort': 'Please use at least {count} characters.',
  'ui.account.passwordWrong': 'That is not your current password. Please try again.',
  'ui.account.passwordSaved': 'Your password has been changed.',
  'ui.account.passwordFailed':
    'Your password could not be changed just now. Please try again in a moment.',
  'ui.account.detailsTitle': 'Your details',
  'ui.account.name': 'Name',
  'ui.account.email': 'Email address',
  'ui.account.detailsHeldByClinic':
    'Your name and email address are held by the clinic and cannot be changed here. Please contact NIEPMD and they will change them for you.',
  'ui.account.childDetailsTitle': "Your child's details",
  'ui.account.childDetailsHeldByClinic':
    "Your child's details are held by NIEPMD and are not shown here. Please contact the clinic if anything about your child needs to change.",
  'ui.account.languageTitle': 'Language',
  'ui.account.languageHelp': 'This changes the language of this app for you. The page will reload.',

  // --- parent area -----------------------------------------------------------
  // Everything below is read by a family, often in a second language and
  // sometimes just after being asked to record something again. Keep it short,
  // say what happens next, and never imply the parent did something wrong.
  'ui.parent.childrenTitle': 'Your children',
  'ui.parent.childrenSubtitle': 'Choose a child to see what still needs recording.',
  'ui.parent.noChildren':
    'No child is linked to your account yet. The team at NIEPMD can link one for you.',
  'ui.parent.loadFailed': 'This could not be loaded just now. Please try again in a moment.',
  'ui.parent.childCodeLabel': 'Participant code',
  'ui.parent.childCodeHelp': 'This is the code NIEPMD uses for your child on paper records.',
  'ui.parent.relationshipLabel': 'You are recorded as',
  'ui.parent.sessionOpen': 'Ready to record',
  'ui.parent.sessionTimepoint': '{timepoint} session',
  'ui.parent.progress': '{recorded} of {total} activities recorded',
  'ui.parent.needsAgain':
    '{count, plural, one {# activity needs another recording} other {# activities need another recording}}',
  'ui.parent.startRecording': 'Start recording',
  'ui.parent.continueRecording': 'Continue recording',
  'ui.parent.nothingToRecord': 'Nothing to record right now.',
  'ui.parent.nextSessionScheduled':
    'Your clinic will schedule the next session and tell you when it is due.',
  'ui.parent.withdrawnTitle': 'Withdrawn from the study',
  'ui.parent.withdrawnBody':
    'Recording has stopped for this child. Your clinic can explain what happens next.',
  'ui.parent.privacyTitle': 'Who can see these recordings',
  'ui.parent.privacyBody':
    'Only the clinical team looking after your child can watch what you record. Recordings are stored securely and are not shown to anyone else.',
  'ui.parent.back': 'Your children',

  // --- recording session -----------------------------------------------------
  // The activity count is always interpolated. It comes from the catalogue, and
  // hardcoding "five" here would silently go stale if the protocol changes.
  //
  // The card states below describe the activity, not the video. A video's own
  // status label comes from status.video_status.* and the clinic's request for a
  // new recording is wording.rerecord_message — both live in the catalogue.
  'ui.record.sessionTitle': 'Activities to record',
  'ui.record.sessionSubtitle':
    'There are {total} short activities. You can record them in any order, and stop and come back later.',
  'ui.record.forChild': 'For {code}',
  'ui.record.progress': '{recorded} of {total} recorded',
  'ui.record.progressLabel': 'Recording progress',
  'ui.record.allDoneTitle': 'All activities recorded',
  'ui.record.allDoneBody':
    'Nothing else is needed from you for this session. The clinical team will look at the recordings.',
  'ui.record.activityNumber': 'Activity {number}',
  'ui.record.lengthLabel': 'Length',
  'ui.record.activityTodo': 'Not recorded yet',
  'ui.record.activityDone': 'Recorded',
  'ui.record.activityAgain': 'Needs another recording',
  'ui.record.openActivity': 'Record this activity',
  'ui.record.sentCannotWatch':
    'Once a recording is sent it can only be watched by the clinical team.',

  // --- recording steps and instructions --------------------------------------
  // Only the headings are here. The activity title, the instructions and the
  // warnings under them are clinical text and come from activity.* instead.
  'ui.record.stepsLabel': 'Recording steps',
  'ui.record.stepInstructions': 'What to do',
  'ui.record.stepRecord': 'Record',
  'ui.record.stepReview': 'Check',
  'ui.record.stepSend': 'Send',
  'ui.record.instructionsTitle': 'What to do',
  'ui.record.warningsTitle': 'Please remember',
  'ui.record.mustCaptureTitle': 'What needs to be in the picture',
  'ui.record.environmentTitle': 'Where to record',
  'ui.record.begin': 'Open the camera',
  'ui.record.backToActivities': 'All activities',

  // --- choosing a video already on the device --------------------------------
  // The second way into the same screen, not a second way past it: a chosen file
  // runs the same pre-upload checks and the same upload as one recorded here.
  // `chooseFileSameChecks` says so on the page, because a parent who believes
  // this route skips the checks is being invited to use it to get past one.
  //
  // `chooseFileUnreadable` is the honest end of the road for a file this browser
  // cannot decode. With no duration, no frame size and no lighting sample there
  // is nothing to check, and sending it anyway would put an unmeasured recording
  // under the same "What was checked here" heading as a measured one.
  'ui.record.chooseFileTitle': 'Or choose a video you already have',
  'ui.record.chooseFileBody':
    'If you already recorded this activity on a phone, you can choose that video instead of recording it again here.',
  'ui.record.chooseFile': 'Choose a video',
  'ui.record.chooseFileFormats':
    'MP4 and WebM videos can be sent. A video recorded on a phone is usually an MP4.',
  'ui.record.chooseFileSameChecks':
    'A video you choose goes through the same checks as one recorded here, and is sent the same way.',
  'ui.record.chooseFileOnDevice':
    'The video is checked on this device first. Nothing is sent until you press send.',
  'ui.record.chooseFileNotVideo':
    'That file is not a video. Please choose a video recorded on a phone or a camera.',
  'ui.record.chooseFileTooLarge':
    'This video is larger than {limit} and cannot be sent. A shorter video, or one recorded at a lower quality, will go through.',
  'ui.record.chooseFileUnreadable':
    'This device could not open that video, so it cannot be checked here. Please choose a different video, or record the activity here instead.',

  // --- camera ----------------------------------------------------------------
  'ui.record.cameraPreviewLabel': 'Camera preview',
  'ui.record.permissionTitle': 'Camera access is needed',
  'ui.record.permissionBody':
    'Your browser will ask to use the camera and the microphone. Nothing is recorded until you press start.',
  'ui.record.permissionAllow': 'Allow the camera',
  'ui.record.permissionDeniedTitle': 'The camera is blocked',
  'ui.record.permissionDeniedBody':
    'Your browser is not letting this page use the camera. Open the site settings in your browser — usually the icon beside the address — allow the camera and the microphone, then reload this page.',
  'ui.record.noCameraTitle': 'No camera found',
  'ui.record.noCameraBody':
    'This device does not seem to have a camera available. A phone or a tablet will work.',
  'ui.record.cameraBusyTitle': 'The camera is in use',
  'ui.record.cameraBusyBody': 'Another app is using the camera. Close it and try again.',
  'ui.record.unsupportedTitle': 'This browser cannot record',
  'ui.record.unsupportedBody':
    'Recording needs a newer browser. Please update this browser, or record on a phone.',
  'ui.record.rotateTitle': 'Turn your phone sideways',
  'ui.record.rotateBody': 'Hold the phone sideways so the picture is wider than it is tall.',
  'ui.record.start': 'Start recording',
  'ui.record.stop': 'Stop recording',
  'ui.record.recording': 'Recording',
  'ui.record.elapsed': '{time} recorded',
  'ui.record.timeRemaining': '{time} left',
  'ui.record.minimumNotReached': 'Keep going — at least {time} is needed.',
  'ui.record.liveChecksTitle': 'While you record',
  'ui.record.lightLabel': 'Light',
  'ui.record.lightOk': 'Light looks fine',
  'ui.record.lightLow': 'The picture looks dark',
  'ui.record.audioLabel': 'Sound',
  // The recorder measures two different things and only one of them is about
  // sound. `measurements.hasAudioTrack` is the browser's statement that a usable
  // microphone track exists, which is all "the microphone is on" claims;
  // `audioPeakRms` is the loudest analyser window actually heard, and only that
  // number earns "sound is coming through". These two labels used to make the
  // second claim on the strength of the first, so a family whose microphone was
  // capturing nothing audible read the same reassurance as one it was.
  'ui.record.audioOk': 'The microphone is on',
  'ui.record.audioHeard': 'Sound is coming through',
  // Not a failure, and worded so it does not read as one: a child can be quiet,
  // and a peak below the silence floor — or no window sampled at all — is not
  // evidence that anything is wrong.
  'ui.record.audioNotHeard': 'No sound yet — that is fine if the room is quiet',
  'ui.record.audioMissing': 'The microphone is not on',
  'ui.record.privacyOnDevice': 'Nothing leaves this device until you send it.',

  // --- review before sending -------------------------------------------------
  // These label the on-device checks in @lumasense/shared, which are a local
  // approximation of the pipeline's QC. The pipeline's own outcome labels come
  // from qc.outcome.*, and what to change about a recording from qc.*.parent_hint.
  //
  // "Not checked here" is a real gap, not a failure: the browser cannot look for
  // a face without shipping a model, so that check only runs after upload.
  'ui.record.reviewTitle': 'Check your recording',
  'ui.record.reviewBody':
    'Watch it back before you send it. If something is not right, you can record it again.',
  'ui.record.playbackLabel': 'Your recording',
  'ui.record.checksTitle': 'What was checked here',
  'ui.record.checkOk': 'Looks fine',
  'ui.record.checkProblem': 'Needs a change',
  'ui.record.checkAdvisory': 'Worth a look',
  'ui.record.checkSkipped': 'Not checked here',
  'ui.record.checksAfterUploadTitle': 'Checked after you send it',
  'ui.record.checksAfterUploadBody':
    'Some checks only run once the recording reaches NIEPMD; this page cannot do them here. If one of them finds something, your clinic will ask for a new recording.',
  'ui.record.blockedTitle': 'Please record this one again before sending',
  'ui.record.blockedBody':
    'Something in this recording would stop the team using it. The note below says what to change.',
  'ui.record.advisoryTitle': 'You can send this recording',
  'ui.record.advisoryBody':
    'The notes below are things that would make the next recording clearer.',
  'ui.record.keep': 'Keep this one',
  'ui.record.recordAgain': 'Record again',
  'ui.record.recordAgainHint':
    'Recording again replaces what you just recorded. Nothing has been sent yet.',
  'ui.record.upload': 'Send recording',

  // --- sending ---------------------------------------------------------------
  // A recording is up to ~90 MB on a home connection, so every state here is one
  // a parent will actually sit and watch.
  'ui.record.uploading': 'Sending…',
  'ui.record.uploadingPercent': 'Sending — {percent}%',
  'ui.record.uploadingBody': 'Please keep this page open until it finishes.',
  'ui.record.uploadProgressLabel': 'Upload progress',
  'ui.record.uploadCancel': 'Stop sending',
  'ui.record.uploadCancelled': 'Sending was stopped. Nothing was sent.',
  'ui.record.uploadDoneTitle': 'Recording sent',
  'ui.record.uploadDoneBody':
    'It has reached NIEPMD. The team will check it and tell you if anything more is needed.',
  'ui.record.uploadFailedTitle': 'The recording did not go through',
  // The three fallbacks, in the order `uploadErrorMessageKey` reaches them, and
  // each says only what was established: no response came back, NIEPMD's side
  // failed on bytes that did arrive, or this build cannot name the refusal. The
  // third used to be the first, so a parent whose recording had been refused
  // outright was told their connection had dropped.
  'ui.record.uploadFailedBody':
    'This usually means the connection dropped. Your recording is still here — please try sending it again.',
  'ui.record.uploadServerProblem':
    'The recording reached NIEPMD, but their system could not take it just now. Your recording is still here — please wait a minute and try sending it again.',
  // Shown with no retry button: nothing here has been established well enough to
  // promise a second attempt would go any differently.
  'ui.record.uploadUnclear':
    'The recording could not be sent, and this page cannot tell why. Trying again is unlikely to help. Please tell your clinic what happened — they will tell you what to do next.',
  'ui.record.uploadRetry': 'Try sending again',
  'ui.record.uploadTooLarge':
    'This recording is too large to send. A shorter recording, or a lower camera quality, will go through.',
  'ui.record.uploadUnsupported':
    'This device recorded in a format that cannot be accepted. Please record on a phone instead.',
  // Shown with no retry button, so it has to carry the whole answer: what went
  // wrong, that waiting or tapping again will not change it, and who to ask.
  'ui.record.uploadDeviceCannotSend':
    'This device cannot send recordings to NIEPMD. Trying again will not help. Please tell your clinic — they will arrange another way to record this activity.',
  'ui.record.uploadAlreadySent':
    'This activity has already been sent. Nothing was changed — you can go back to the activities and record another one.',
  'ui.record.uploadWithdrawn':
    'Recording has stopped for this child, so nothing can be sent. Your clinic can tell you more.',
  'ui.record.uploadEmpty': 'Nothing was recorded. Please record the activity again.',
  'ui.record.uploadNotFound': 'This recording could not be found. Please start the activity again.',
  'ui.record.offline':
    'You are not connected. The recording stays on this page until you are back online.',
  'ui.record.leaveWarning':
    'Your recording has not been sent yet. If you leave now it will be lost.',
  'ui.record.nextActivity': 'Next activity',
  'ui.record.doneForNow': 'Back to the activities',
} as const;

const ta: Record<keyof typeof en, string> = {
  'ui.app.name': 'LumaSense AI',
  'ui.app.tagline': 'பன்முக ஊனமுள்ள குழந்தைகளுக்கான தொடர்பாடல் மதிப்பீடு',
  'ui.app.institution': 'NIEPMD, சென்னை',
  'ui.app.skipToContent': 'முதன்மை உள்ளடக்கத்திற்குச் செல்',

  // --- public landing page ---------------------------------------------------
  'ui.landing.heroTitle':
    'சிறிய விளையாட்டு அமர்வுகள் வீட்டில் பதிவுசெய்யப்படுகின்றன; மருத்துவக் குழு அவற்றைப் பார்க்கிறது.',
  'ui.landing.heroBody':
    'குடும்பங்கள் தம் குழந்தையுடன் சில சிறிய செயல்பாடுகளை வீட்டில் பதிவுசெய்கிறார்கள். அந்தப் பதிவுகள் NIEPMD ஐ அடைகின்றன; அங்குள்ள பேச்சு-மொழி நிபுணர் அவற்றைப் பார்த்து, அவை என்ன காட்டுகின்றன என்பதைத் தீர்மானிக்கிறார்.',
  'ui.landing.signIn': 'உள்நுழைக',
  'ui.landing.signInHint': 'ஏற்கனவே கணக்கு உள்ள குடும்பங்களுக்கும் பணியாளர்களுக்கும்.',
  'ui.landing.accountsTitle': 'கணக்கு பெறுவது எப்படி',
  'ui.landing.accountsBody':
    'கணக்குகள் NIEPMD பணியாளர்களால் உருவாக்கப்படுகின்றன. சுயமாகப் பதிவு செய்ய இயலாது. உங்கள் குழந்தை ஆய்வில் சேர்க்கப்பட்டிருந்தும் உங்களுக்கு இன்னும் கணக்கு இல்லை என்றால், NIEPMD குழுவிடம் கேளுங்கள்.',
  'ui.landing.stepsTitle': 'இது எப்படி நடக்கிறது',
  'ui.landing.stepsIntro': 'மூன்று படிகள், இதே வரிசையில்.',
  'ui.landing.stepNumber': 'படி {number}',
  'ui.landing.step1Title': 'வீட்டில் பதிவுசெய்தல்',
  'ui.landing.step1Body':
    'திரையில் உள்ள வழிமுறைகளைப் பின்பற்றி, பெற்றோர் தம் குழந்தையுடன் சில சிறிய செயல்பாடுகளை வீட்டிலேயே கைபேசியில் பதிவுசெய்கிறார்.',
  'ui.landing.step2Title': 'தானியங்கித் தரச் சோதனைகள்',
  'ui.landing.step2Body':
    'ஒவ்வொரு பதிவும் கால அளவு, வெளிச்சம், ஒலி ஆகியவற்றுக்காகச் சோதிக்கப்படுகிறது; ஒரு செயல்பாட்டை மீண்டும் பதிவுசெய்ய வேண்டுமானால், அது குடும்பத்திற்கு விரைவிலேயே தெரியும்.',
  'ui.landing.step3Title': 'பேச்சு-மொழி நிபுணரின் பரிசீலனை',
  'ui.landing.step3Body':
    'NIEPMD இல் உள்ள பேச்சு-மொழி நிபுணர் பதிவுகளைப் பார்த்து, ஒவ்வொரு மருத்துவ முடிவையும் தாமே எடுக்கிறார்.',
  'ui.landing.purposeTitle': 'இது எதற்காக',
  'ui.landing.purposeBody':
    'ஒரே செயல்பாடுகளைக் காலப்போக்கில் மருத்துவக் குழு பார்க்க முடியும் வகையில், இந்த அமைப்பு பதிவுகளைச் சேகரித்து ஒழுங்காக வைத்திருக்கிறது. இது ஒரு குழந்தையை மதிப்பிடுவதில்லை; குழந்தையைப் பற்றி எதையும் தீர்மானிப்பதில்லை. அந்த முடிவுகள், குழந்தையை அறிந்த மருத்துவர்களுடையவை.',
  'ui.landing.researchTitle': 'ஒரு ஆய்வு அமைப்பு',
  'ui.landing.researchBody':
    'இது ஒரு ஆய்வு அமைப்பு; NIEPMD இல் இன்னும் உருவாக்கப்பட்டு வருகிறது. இது தானாக உருவாக்குவது எதுவும், ஒரு பதிவை நோக்கி மருத்துவரின் கவனத்தைத் திருப்பவே தவிர, ஒரு முடிவைக் கூறுவதற்கு அல்ல.',
  'ui.landing.privacyTitle': 'பதிவுகளை யார் பார்க்க முடியும்',
  'ui.landing.privacyBody':
    'ஒரு குடும்பம் பதிவுசெய்வதை NIEPMD-இன் மருத்துவப் பணியாளர்கள் மட்டுமே பார்க்க முடியும். மற்ற குடும்பங்களால் முடியாது; ஆய்வுத் தரவுடன் பணியாற்றும் ஆய்வாளர்களாலும் முடியாது. பதிவுகள் பொதுவில் ஒருபோதும் காட்டப்படுவதில்லை. ஒரு குடும்பம் ஆய்விலிருந்து விலகினால், அவர்களது பதிவுகள் அழிக்கப்படுவதற்குத் திட்டமிடப்படுகின்றன.',
  'ui.landing.footerInstitutionLabel': 'இதற்காக உருவாக்கப்பட்டது',
  'ui.landing.footerProtocolLabel': 'ஆய்வு நெறிமுறை',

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
  'ui.nav.record': 'உங்கள் குழந்தைகள்',
  'ui.nav.adminUsers': 'பயனர்கள்',
  'ui.nav.adminAudit': 'தணிக்கைப் பதிவு',
  'ui.nav.adminRetention': 'தரவு வைத்திருத்தல்',
  'ui.nav.adminSettings': 'அமைப்புகள்',
  'ui.nav.account': 'உங்கள் கணக்கு',
  'ui.nav.sectionClinical': 'மருத்துவம்',
  'ui.nav.sectionAdmin': 'நிர்வாகம்',
  'ui.nav.sectionRecording': 'பதிவுசெய்தல்',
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

  // --- participants list (P9) ------------------------------------------------
  'ui.participants.title': 'பங்கேற்பாளர்கள்',
  'ui.participants.subtitle': 'ஆய்வில் பதிவுசெய்யப்பட்ட அனைவரும், குறியீட்டின்படி.',
  'ui.participants.search': 'பங்கேற்பாளர் குறியீட்டைத் தேடுக',
  'ui.participants.searchHint':
    'குறியீடுகள் மட்டுமே. பெயர்கள் மறையாக்கம் செய்யப்பட்டுள்ளன, தேட முடியாது.',
  'ui.participants.filterGroup': 'நோயறிதல் குழு',
  'ui.participants.filterStatus': 'நிலை',
  'ui.participants.filterAll': 'அனைத்தும்',
  'ui.participants.onlyFollowUpDue': 'தொடர் பரிசோதனை நிலுவையில் உள்ளவர்கள் மட்டும்',
  'ui.participants.count': '{count} பங்கேற்பாளர்கள்',
  'ui.participants.empty': 'இந்த வடிகட்டிகளுக்கு எந்தப் பங்கேற்பாளரும் பொருந்தவில்லை.',
  'ui.participants.emptyAll': 'இதுவரை யாரும் பதிவுசெய்யப்படவில்லை.',
  'ui.participants.colCode': 'குறியீடு',
  'ui.participants.colGroup': 'குழு',
  'ui.participants.colStatus': 'நிலை',
  'ui.participants.colBaseline': 'அடிப்படை மதிப்பீடு',
  'ui.participants.colFollowUp': 'தொடர் பரிசோதனை',
  'ui.participants.colVideos': 'காணொலிகள்',
  'ui.participants.colLastSession': 'கடைசி அமர்வு',
  'ui.participants.newParticipant': 'பங்கேற்பாளரைப் பதிவுசெய்க',
  'ui.participants.open': 'பணியிடத்தைத் திறக்க',
  'ui.participants.baselineDone': 'பதிவுசெய்யப்பட்டது',
  'ui.participants.baselineMissing': 'இன்னும் இல்லை',
  'ui.participants.noFollowUp': 'எதுவும் திட்டமிடப்படவில்லை',
  'ui.participants.awaitingQc': '{count} சோதனைக்குக் காத்திருக்கிறது',
  'ui.participants.rerecord': '{count} மீண்டும் பதிவுசெய்ய வேண்டும்',
  'ui.participants.page': 'பக்கம் {page} / {total}',
  'ui.participants.previous': 'முந்தையது',
  'ui.participants.next': 'அடுத்தது',

  // --- participant workspace -------------------------------------------------
  'ui.workspace.back': 'அனைத்துப் பங்கேற்பாளர்கள்',
  'ui.workspace.tabOverview': 'மேலோட்டம்',
  'ui.workspace.tabClinical': 'மருத்துவத் தகவல்',
  'ui.workspace.tabRatings': 'மதிப்பீடுகள்',
  'ui.workspace.tabsLabel': 'பங்கேற்பாளர் பிரிவுகள்',
  'ui.workspace.enrolled': 'பதிவுசெய்யப்பட்ட நாள்',
  'ui.workspace.birthMonth': 'பிறந்த மாதம்',
  'ui.workspace.consentVersion': 'ஒப்புதல் பதிப்பு',
  'ui.workspace.consentGivenBy': 'ஒப்புதல் அளித்தவர்',
  'ui.workspace.consentGivenAt': 'ஒப்புதல் அளித்த நாள்',
  'ui.workspace.consentWithdrawn': 'ஒப்புதல் திரும்பப் பெறப்பட்டது',
  'ui.workspace.noConsent': 'ஒப்புதல் எதுவும் பதிவுசெய்யப்படவில்லை.',
  'ui.workspace.noBaseline': 'அடிப்படை மதிப்பீடு இன்னும் பதிவுசெய்யப்படவில்லை.',
  'ui.workspace.withdraw': 'பங்கேற்பாளரை விலக்குக',
  'ui.workspace.withdrawTitle': 'ஆய்விலிருந்து விலக்குதல்',
  'ui.workspace.withdrawBody':
    'தக்கவைப்புக் காலத்திற்குப் பிறகு பதிவுகள் நீக்கத் திட்டமிடப்படும். அதுவரை மருத்துவப் பதிவு வைக்கப்படும்.',
  'ui.workspace.withdrawReason': 'விலக்கலுக்கான காரணம்',
  'ui.workspace.withdrawConfirm': 'விலக்குக',
  'ui.workspace.withdrawn': 'இந்தப் பங்கேற்பாளர் ஆய்விலிருந்து விலகியுள்ளார்.',
  'ui.workspace.sessions': 'பதிவு அமர்வுகள்',
  'ui.workspace.noSessions': 'இதுவரை பதிவுகள் இல்லை.',
  'ui.workspace.identityLocked':
    'அடையாளத் தகவல்கள் தனியாக வைக்கப்பட்டுள்ளன, நிர்வாகிகளுக்கு மட்டுமே தெரியும்.',

  // --- clinical baseline -----------------------------------------------------
  'ui.baseline.title': 'அடிப்படை மதிப்பீடு',
  'ui.baseline.assessedBy': 'மதிப்பிட்டவர்',
  'ui.baseline.assessedAt': 'மதிப்பிட்ட நாள்',
  'ui.baseline.capabilityTitle': 'உடல் மற்றும் புலன் திறன்',
  'ui.baseline.capabilityHelp':
    'எந்த நடத்தைகளை மதிப்பிட முடியும் என்பதை இவை தீர்மானிக்கின்றன. குழந்தையால் உடல்ரீதியாகச் செய்ய இயலாத நடத்தைக்கு மதிப்பெண் அளிக்கப்படுவதில்லை.',
  'ui.baseline.communicationModes': 'தற்போதைய தொடர்பு முறைகள்',

  // --- ratings ---------------------------------------------------------------
  'ui.ratings.title': 'புலம் வாரியான மதிப்பீடுகள்',
  'ui.ratings.timepoint': 'கால இடைவெளி',
  'ui.ratings.colDomain': 'புலம்',
  'ui.ratings.colRating': 'மதிப்பீடு',
  'ui.ratings.colEvidence': 'சான்று',
  'ui.ratings.colRatedBy': 'மதிப்பிட்டவர்',
  'ui.ratings.notRated': 'மதிப்பிடப்படவில்லை',
  'ui.ratings.markUnrated': 'மதிப்பிட இயலாது',
  'ui.ratings.save': 'மதிப்பீடுகளைச் சேமிக்க',
  'ui.ratings.saving': 'சேமிக்கிறது…',
  'ui.ratings.saved': 'மதிப்பீடுகள் சேமிக்கப்பட்டன.',
  'ui.ratings.saveFailed': 'மதிப்பீடுகளைச் சேமிக்க இயலவில்லை.',
  'ui.ratings.notDemonstrable': 'உடல்ரீதியாக வெளிப்படுத்த இயலாது',
  'ui.ratings.notDemonstrableHelp':
    'இந்தக் குழந்தைக்கு இந்த நடத்தையை மதிப்பிட இயலாது. மதிப்பெண் பூஜ்ஜியம் அல்ல — மதிப்பிடப்படாமல் விடப்படுகிறது.',
  'ui.ratings.thinEvidence': 'போதுமான சான்று இல்லை',
  'ui.ratings.thinEvidenceHelp':
    'பதிவுகளில் இந்த நடத்தை போதுமான அளவு பதிவாகவில்லை. மீண்டும் பதிவுசெய்வது இதைத் தீர்க்கக்கூடும்.',
  'ui.ratings.evidenceCoverage': '{total} அளவீடுகளில் {available} கிடைக்கின்றன',
  'ui.ratings.maskedBecause': 'விலக்கப்பட்டதற்குக் காரணம்:',
  'ui.ratings.overallTitle': 'ஒட்டுமொத்தத் தொடர்பு நிலை',
  'ui.ratings.overallHelp':
    'இது தனி மருத்துவ முடிவு. மேலுள்ள ஆறு புல மதிப்பீடுகளிலிருந்து கணக்கிடப்படுவதில்லை.',
  'ui.ratings.overallRationale': 'காரணம் (விருப்பத்தேர்வு)',
  'ui.ratings.overallSave': 'ஒட்டுமொத்த நிலையைச் சேமிக்க',
  'ui.ratings.overallNotSet': 'அமைக்கப்படவில்லை',
  'ui.ratings.readOnly': 'இந்த மதிப்பீடுகளைப் பார்க்கலாம், மாற்ற இயலாது.',

  // --- enrolment wizard ------------------------------------------------------
  'ui.enrol.title': 'பங்கேற்பாளரைப் பதிவுசெய்க',
  'ui.enrol.step': 'படி {step} / {total}',
  'ui.enrol.stepIdentity': 'அடையாளம்',
  'ui.enrol.stepConsent': 'ஒப்புதல்',
  'ui.enrol.stepBaseline': 'அடிப்படை மதிப்பீடு',
  'ui.enrol.stepReview': 'மறுபரிசீலனை',
  'ui.enrol.identityHelp':
    'இந்தத் தகவல்கள் சேமிக்கப்படுவதற்கு முன் மறையாக்கம் செய்யப்படும், நிர்வாகிகளுக்கு மட்டுமே தெரியும்.',
  'ui.enrol.participantCode': 'பங்கேற்பாளர் குறியீடு',
  'ui.enrol.participantCodeHelp': 'MUL-0001 வடிவம். இதுவே காகிதப் பதிவுகளில் இடம்பெறும்.',
  'ui.enrol.group': 'நோயறிதல் குழு',
  'ui.enrol.birthMonth': 'பிறந்த மாதம்',
  'ui.enrol.childName': 'குழந்தையின் பெயர்',
  'ui.enrol.guardianName': 'பாதுகாவலரின் பெயர்',
  'ui.enrol.guardianPhone': 'பாதுகாவலரின் தொலைபேசி',
  'ui.enrol.consentHelp':
    'ஒப்புதல் பதிவின்றி பங்கேற்பாளரைப் பதிவுசெய்ய இயலாது. இரண்டும் சேர்ந்தே சேமிக்கப்படும்.',
  'ui.enrol.consentVersion': 'ஒப்புதல் படிவப் பதிப்பு',
  'ui.enrol.consentGivenBy': 'ஒப்புதல் அளித்தவர்',
  'ui.enrol.baselineOptional': 'அடிப்படை மதிப்பீட்டை இப்போது அல்லது பின்னர் பதிவுசெய்யலாம்.',
  'ui.enrol.includeBaseline': 'அடிப்படை மதிப்பீட்டை இப்போது பதிவுசெய்க',
  'ui.enrol.ageMonths': 'வயது (மாதங்களில்)',
  'ui.enrol.reviewHelp':
    'இந்தத் தகவல்களைச் சரிபார்க்கவும். அடையாளத் தகவல் இங்கு ஒருமுறை மட்டுமே காட்டப்படுகிறது.',
  'ui.enrol.back': 'பின்செல்',
  'ui.enrol.continue': 'தொடர்க',
  'ui.enrol.submit': 'பங்கேற்பாளரைப் பதிவுசெய்க',
  'ui.enrol.submitting': 'பதிவுசெய்கிறது…',
  'ui.enrol.created': 'பங்கேற்பாளர் {code} பதிவுசெய்யப்பட்டார்.',
  'ui.enrol.codeTaken': 'அந்தப் பங்கேற்பாளர் குறியீடு ஏற்கனவே பயன்பாட்டில் உள்ளது.',
  'ui.enrol.failed': 'பங்கேற்பாளரைப் பதிவுசெய்ய இயலவில்லை.',
  'ui.enrol.required': 'இந்தப் புலம் அவசியம்.',
  'ui.enrol.codeFormat': 'MUL-0001 வடிவத்தைப் பயன்படுத்தவும்.',
  'ui.enrol.monthFormat': '2020-04 வடிவத்தைப் பயன்படுத்தவும்.',

  // --- follow-ups ------------------------------------------------------------
  'ui.followUps.title': 'தொடர் பரிசோதனைகள்',
  'ui.followUps.subtitle': 'திட்டமிடப்பட்ட ஆறு மற்றும் பன்னிரண்டு மாத மறுமதிப்பீடுகள்.',
  'ui.followUps.onlyOverdue': 'தாமதமானவை மட்டும்',
  'ui.followUps.colParticipant': 'பங்கேற்பாளர்',
  'ui.followUps.colTimepoint': 'கால இடைவெளி',
  'ui.followUps.colDue': 'நிர்ணய நாள்',
  'ui.followUps.colStatus': 'நிலை',
  'ui.followUps.dueIn': '{days} நாட்களில் நிர்ணயம்',
  'ui.followUps.overdueBy': '{days} நாட்கள் தாமதம்',
  'ui.followUps.dueToday': 'இன்று நிர்ணயம்',
  'ui.followUps.markComplete': 'முடிந்ததெனக் குறிக்க',
  'ui.followUps.completed': 'முடிந்தது',
  'ui.followUps.empty': 'தொடர் பரிசோதனைகள் எதுவும் திட்டமிடப்படவில்லை.',
  'ui.followUps.emptyOverdue': 'தாமதமானவை எதுவும் இல்லை.',
  'ui.dashboard.greeting': '{name} ஆக உள்நுழைந்துள்ளீர்கள்',
  'ui.dashboard.overdueTitle': 'தொடர் பரிசோதனைகள் தாமதமாகியுள்ளன',
  'ui.dashboard.overdueBody': '{count} மறுமதிப்பீடுகள் நிர்ணய நாளைக் கடந்துவிட்டன.',
  'ui.dashboard.videosProcessing': 'பகுப்பாய்வில் உள்ள பதிவுகள்',

  // --- videos (P10) ----------------------------------------------------------
  'ui.videos.title': 'பதிவுகள்',
  'ui.videos.duration': 'கால அளவு',
  'ui.videos.resolution': 'தெளிவுத்திறன்',
  'ui.videos.watch': 'பார்க்க',
  'ui.videos.qualityChecks': 'தர சோதனைகள்',
  'ui.videos.qcPassed': 'அனைத்துச் சோதனைகளும் நிறைவேறின',
  'ui.videos.qcFailed': 'சில சோதனைகள் நிறைவேறவில்லை',
  'ui.videos.qcUnavailable': 'இந்தப் பதிவுக்குத் தர சோதனைகள் இன்னும் நடத்தப்படவில்லை.',
  'ui.videos.parentHints': 'அடுத்த பதிவுக்கான வழிகாட்டுதல்',
  'ui.videos.qcShowAll': 'அனைத்துச் சோதனைகளையும் காட்டு',
  'ui.videos.qcHideAll': 'முழுப் பட்டியலை மறை',
  'ui.videos.analyse': 'பகுப்பாய்வு செய்க',
  'ui.videos.analyseRunning': 'பகுப்பாய்வு நடக்கிறது…',
  'ui.videos.analyseQueued': 'பகுப்பாய்வு வரிசையில் சேர்க்கப்பட்டது.',
  'ui.videos.analyseFailed': 'பகுப்பாய்வை வரிசைப்படுத்த இயலவில்லை.',
  'ui.videos.analyseAlreadyRunning':
    'இந்தப் பதிவுக்குப் பகுப்பாய்வு ஏற்கனவே நடந்துகொண்டிருக்கிறது.',
  'ui.videos.analyseNotUploaded':
    'இந்தச் செயல்பாட்டுக்கு இன்னும் எதுவும் பதிவேற்றப்படவில்லை, எனவே பகுப்பாய்வு செய்ய ஒன்றுமில்லை.',
  'ui.videos.requestRerecord': 'மீண்டும் பதிவுசெய்யக் கோருக',
  'ui.videos.rerecordRequested': 'புதிய பதிவு கோரப்பட்டுள்ளது.',
  'ui.videos.rerecordReason': 'என்ன வேறுபட்டுச் செய்ய வேண்டும்',
  'ui.videos.rerecordReasonHelp':
    'இதைப் பெற்றோர் படிப்பார்கள். குழந்தை என்ன செய்யவில்லை என்பதல்ல, பதிவில் என்ன மாற்ற வேண்டும் என்பதைக் குறிப்பிடவும்.',
  'ui.videos.noMediaAccess':
    'பதிவுகள் உள்ளன என்பதையும் அவற்றின் நிலையையும் பார்க்கலாம். காணொலியைப் பார்ப்பது மருத்துவப் பணியாளர்களுக்கு மட்டுமே.',
  'ui.videos.jobsTitle': 'பகுப்பாய்வு',
  'ui.videos.analysisProgress': 'பகுப்பாய்வு முன்னேற்றம்',
  'ui.videos.analysisNow': 'இப்போது {stage} — {status}. {total} படிகளில் {done} முடிந்துள்ளன.',
  'ui.videos.analysisDone': '{total} படிகளும் முடிந்தன.',
  'ui.videos.analysisStopped':
    '{stage} படியில் பகுப்பாய்வு நின்றுவிட்டது. {total} படிகளில் {done} முடிந்துள்ளன.',
  'ui.videos.analysisIncomplete':
    '{total} படிகளில் {done} முடிந்துள்ளன. {skipped} படி இயங்கவில்லை.',
  'ui.videos.analysisChainHelp':
    'படிகள் இந்த வரிசையில் இயங்கும்; ஒவ்வொரு படிக்கும் அதற்கு முந்தைய படி முடிந்திருக்க வேண்டும்.',
  'ui.videos.stageSkippedWaiting':
    'இது தோல்வி அல்ல. இந்த அமர்வின் அனைத்துச் செயல்பாடுகளும் வந்து சேரும்வரை வரையறைப் படி காத்திருக்கும்.',
  'ui.videos.stageSkippedQcFailed': 'இந்தப் படி இயங்கவில்லை: பதிவு தரக் கட்டுப்பாட்டில் தேறவில்லை.',
  'ui.videos.stageSkippedRerecord': 'இந்தப் படி இயங்கவில்லை: புதிய பதிவு கோரப்பட்டுள்ளது.',
  'ui.videos.stageSkippedEarlier': 'இந்தப் படி இயங்கவில்லை: முந்தைய படி ஒன்று முடியவில்லை.',
  'ui.videos.stageSkippedSessionMissing':
    'இந்தப் படி இயங்கவில்லை: பதிவு அமர்வைப் படிக்க இயலவில்லை.',
  'ui.videos.stageSkippedNoReport':
    'இந்தப் படி இயங்கவில்லை: அறிக்கை எதுவும் கோரப்படவில்லை, எனவே புதுப்பிக்க ஒன்றுமில்லை.',
  'ui.videos.stageSkippedOther': 'இந்தப் படி இயங்கவில்லை. பதிவான காரணம்: {reason}',
  'ui.videos.stageSkippedUnstated': 'இந்தப் படி இயங்கவில்லை; காரணம் எதுவும் பதிவாகவில்லை.',
  'ui.videos.stageFailed': 'இந்தப் படி தோல்வியடைந்தது. பதிவான காரணம்: {reason}',
  'ui.videos.stageFailedUnstated': 'இந்தப் படி தோல்வியடைந்தது; காரணம் எதுவும் பதிவாகவில்லை.',
  'ui.videos.nextTitle': 'அடுத்து என்ன நடக்கும்',
  'ui.videos.nextRunning':
    'இதற்குச் சில நிமிடங்கள் ஆகும். இந்தப் பக்கம் தானாகவே புதுப்பித்துக்கொள்ளும் — இப்போது எதுவும் செய்யத் தேவையில்லை.',
  'ui.videos.nextDone': 'தர சோதனைகள் கீழே உள்ளன. தொடர்பாடல் வரையறை {tab} தாவலில் உள்ளது.',
  'ui.videos.nextWaiting':
    'இந்தப் பதிவின் தர சோதனைகள் கீழே உள்ளன. இந்த அமர்வின் அனைத்துச் செயல்பாடுகளும் வந்தபிறகே வரையறை உருவாக்கப்படும்.',
  'ui.videos.nextRerecord':
    'இந்தச் செயல்பாட்டை மீண்டும் பதிவுசெய்யுமாறு குடும்பத்திடம் கேட்கவும். பயன்படுத்தக்கூடிய பதிவு வந்தபிறகு அடுத்த படிகள் இயங்கும்.',
  'ui.videos.nextFailed':
    'இந்தப் பதிவுக்கு மேலும் எதுவும் இயங்காது. பகுப்பாய்வை மீண்டும் தொடங்கலாம்.',
  'ui.videos.nextIncomplete': 'சில படிகள் இயங்கவில்லை. இயங்கியவை மேலே காட்டப்பட்டுள்ளன.',

  // --- opening a session -----------------------------------------------------
  'ui.videos.openSessionTitle': 'பதிவு அமர்வைத் தொடங்குக',
  'ui.videos.openSessionHelp':
    'குடும்பம் பதிவுசெய்வது ஒரு அமர்வுக்குள்தான்; அந்த அமர்வின் கால இடைவெளிதான் அப்பதிவுகளை ஆய்வில் இடம்பெறச் செய்கிறது.',
  'ui.videos.openSessionTimepoint': 'கால இடைவெளி',
  'ui.videos.openSessionSubmit': 'அமர்வைத் தொடங்குக',
  'ui.videos.openSessionSubmitting': 'தொடங்குகிறது…',
  'ui.videos.openSessionCreated': 'அமர்வு தொடங்கப்பட்டது. குடும்பம் இப்போது இதில் பதிவுசெய்யலாம்.',
  'ui.videos.openSessionFailed': 'அமர்வைத் தொடங்க இயலவில்லை.',
  'ui.videos.openSessionWithdrawn':
    'இந்தப் பங்கேற்பாளர் ஆய்விலிருந்து விலகியுள்ளார். இனி இவரிடமிருந்து பதிவுகள் சேகரிக்கப்படுவதில்லை.',
  'ui.videos.openSessionExists':
    'இந்தப் பங்கேற்பாளருக்கு ஏற்கனவே ஒரு அமர்வு திறந்திருக்கிறது. ஒரே வருகை இரு பதிவேடுகளாகப் பிரிந்துவிடாமல் இருக்க அதையே பயன்படுத்தவும்.',

  // --- profile ---------------------------------------------------------------
  'ui.profile.title': 'தொடர்பாடல் விவரக்குறிப்பு',
  'ui.profile.modelVersion': 'மாதிரி {version}',
  'ui.profile.mockMode': 'செயல்விளக்கத் தரவு',
  'ui.profile.noOverallLevel': 'ஒட்டுமொத்த நிலை கூறப்படவில்லை',
  'ui.profile.uncertaintyBand': '{lower} முதல் {upper} வரை இருக்கக்கூடும்',
  'ui.profile.lowConfidence':
    'இந்த மதிப்பீட்டில் மாதிரிக்கு நம்பிக்கை குறைவு. இதை ஒரு முடிவாக அல்ல, கவனிக்கும் தூண்டுதலாகக் கருதவும்.',
  'ui.profile.contributors': 'பங்களித்தவை',
  'ui.profile.unavailable': 'இந்தப் பங்கேற்பாளருக்கு இன்னும் விவரக்குறிப்பு உருவாக்கப்படவில்லை.',

  // --- prognosis -------------------------------------------------------------
  'ui.prognosis.title': 'மாற்றத்திற்கான வாய்ப்பு',
  'ui.prognosis.horizonLabel': '{horizon} இல்',
  'ui.prognosis.overall': 'ஒட்டுமொத்த முன்னேற்ற வாய்ப்பு',
  'ui.prognosis.interval': '{lower}% முதல் {upper}% வரை',
  'ui.prognosis.wideInterval':
    'இந்த மதிப்பீடு பரந்த வரம்பைக் கொண்டுள்ளது. இக்குழந்தையைப் பற்றி இது அதிகம் கூறவில்லை.',
  'ui.prognosis.atCeiling': 'ஏற்கனவே நிலைபெற்றது',
  'ui.prognosis.atCeilingHelp':
    'இந்தப் புலம் ஏற்கனவே அளவுகோலின் உச்சத்தில் உள்ளது, எனவே முன்னேற்றம் பொருத்தமான கேள்வி அல்ல.',
  'ui.prognosis.noEstimate': 'மதிப்பீடு இல்லை',
  'ui.prognosis.unavailable': 'இந்தப் பங்கேற்பாளருக்கு இன்னும் முன்கணிப்பு உருவாக்கப்படவில்லை.',
  'ui.prognosis.horizonSelect': 'கால எல்லை',

  // --- reports ---------------------------------------------------------------
  'ui.reports.title': 'அறிக்கைகள்',
  'ui.reports.generate': 'அறிக்கையை உருவாக்குக',
  'ui.reports.generating': 'கோருகிறது…',
  'ui.reports.language': 'அறிக்கையின் மொழி',
  'ui.reports.queued': 'அறிக்கை கோரப்பட்டுள்ளது. தயாரானதும் இங்கு தோன்றும்.',
  'ui.reports.colCreated': 'கோரப்பட்ட நாள்',
  'ui.reports.colLanguage': 'மொழி',
  'ui.reports.colStatus': 'நிலை',
  'ui.reports.ready': 'தயார்',
  'ui.reports.preparing': 'தயாராகிறது',
  'ui.reports.empty': 'இதுவரை அறிக்கைகள் எதுவும் உருவாக்கப்படவில்லை.',
  'ui.reports.download': 'பதிவிறக்குக',

  // --- uploads ---------------------------------------------------------------
  'ui.uploads.title': 'பதிவேற்றங்கள்',
  'ui.uploads.subtitle': 'தர சோதனைக்குக் காத்திருக்கும் அல்லது பகுப்பாய்வில் உள்ள பதிவுகள்.',
  'ui.uploads.empty': 'எதுவும் காத்திருக்கவில்லை.',
  'ui.uploads.colActivity': 'செயல்பாடு',
  'ui.uploads.colParticipant': 'பங்கேற்பாளர்',
  'ui.uploads.colUploaded': 'பெறப்பட்ட நாள்',

  // --- notifications ---------------------------------------------------------
  'ui.notifications.title': 'அறிவிப்புகள்',
  'ui.notifications.markAllRead': 'அனைத்தையும் படித்ததாகக் குறிக்க',
  'ui.notifications.empty': 'உங்களுக்கு அறிவிப்புகள் எதுவும் இல்லை.',
  'ui.notifications.unreadOnly': 'படிக்காதவை மட்டும்',
  'ui.notifications.markRead': 'படித்ததாகக் குறிக்க',
  'ui.notifications.rerecord': '{participant_code} க்கு புதிய பதிவு கோரப்பட்டது.',
  'ui.notifications.followupDue': '{participant_code} க்கு தொடர் பரிசோதனை நிர்ணயமாகியுள்ளது.',
  'ui.notifications.reportReady': '{participant_code} க்கான அறிக்கை தயாராக உள்ளது.',
  'ui.notifications.uploadReceived': '{participant_code} க்கு புதிய பதிவுகள் வந்துள்ளன.',

  // --- administration --------------------------------------------------------
  'ui.admin.usersTitle': 'கணக்குகள்',
  'ui.admin.usersSubtitle': 'கணக்குகள் இங்கு உருவாக்கப்படுகின்றன. சுயப் பதிவு கிடையாது.',
  'ui.admin.colName': 'பெயர்',
  'ui.admin.colEmail': 'மின்னஞ்சல்',
  'ui.admin.colRole': 'பங்கு',
  'ui.admin.colActive': 'செயலில்',
  'ui.admin.colLastLogin': 'கடைசியாக உள்நுழைந்தது',
  'ui.admin.never': 'ஒருபோதும் இல்லை',
  'ui.admin.auditTitle': 'தணிக்கைப் பதிவு',
  'ui.admin.auditSubtitle': 'பதிவுசெய்யப்பட்ட ஒவ்வொரு செயலும், புதியவை முதலில்.',
  'ui.admin.auditNote':
    'ஒரு செயல் நிகழ்ந்தது யாரால் என்பதை மட்டுமே இப்பதிவுகள் குறிக்கின்றன. படிக்கப்பட்ட தரவை அவை ஒருபோதும் கொண்டிருப்பதில்லை.',
  'ui.admin.colAction': 'செயல்',
  'ui.admin.colWho': 'யார்',
  'ui.admin.colWhat': 'எது',
  'ui.admin.colWhen': 'எப்போது',
  'ui.admin.filterAction': 'செயல்',
  'ui.admin.retentionTitle': 'தரவுத் தக்கவைப்பு',
  'ui.admin.retentionSubtitle': 'ஒப்புதல் திரும்பப் பெற்ற பின் திட்டமிடப்பட்ட நீக்கங்கள்.',
  'ui.admin.retentionNote':
    'தரவு உரிய நேரத்தில் அழிக்கப்பட்டதற்கான சான்றாக முடிந்த நீக்கங்கள் வைக்கப்படுகின்றன.',
  'ui.admin.colScheduled': 'திட்டமிடப்பட்டது',
  'ui.admin.colExecuted': 'நிறைவேற்றப்பட்டது',
  'ui.admin.pending': 'நிலுவையில்',
  'ui.admin.overdue': 'தாமதம்',
  'ui.admin.done': 'முடிந்தது',
  'ui.admin.retentionEmpty': 'நீக்கங்கள் எதுவும் திட்டமிடப்படவில்லை.',

  // --- settings --------------------------------------------------------------
  'ui.settings.title': 'அமைப்புகள்',
  'ui.settings.subtitle': 'இந்தப் பயன்பாடு எவ்வாறு அமைக்கப்பட்டுள்ளது.',
  'ui.settings.readOnly':
    'சேவை தொடங்கப்பட்ட சூழலிலிருந்து இந்த மதிப்புகள் வருகின்றன. ஒன்றை மாற்ற வேண்டுமெனில் அச்சூழலை மாற்றி மீண்டும் தொடங்க வேண்டும்.',
  'ui.settings.service': 'சேவை',
  'ui.settings.version': 'பதிப்பு',
  'ui.settings.mode': 'பகுப்பாய்வு முறை',
  'ui.settings.modeMock': 'செயல்விளக்கம்',
  'ui.settings.modeReal': 'நேரடி',
  'ui.settings.apiBase': 'API முகவரி',
  'ui.settings.client': 'இந்த இடைமுகம்',
  'ui.settings.dataHandling': 'தரவுக் கையாளுகை',
  'ui.settings.identityNote':
    'பெயர்களும் தொடர்புத் தகவல்களும் சேமிக்கப்படுவதற்கு முன் மறையாக்கம் செய்யப்படுகின்றன, நிர்வாகிக்கு மட்டுமே படிக்க இயலும். ஒவ்வொரு படிப்பும் தணிக்கைப் பதிவில் பதிவாகிறது.',
  'ui.settings.mediaNote':
    'பதிவுகள் நேரடியாக வழங்கப்படுவதில்லை. காலாவதியாகும் இணைப்பு ஒவ்வொரு பார்வைக்கும் தனித்தனியாக வழங்கப்படுகிறது; ஆய்வாளர்களுக்கு ஒருபோதும் வழங்கப்படுவதில்லை.',
  'ui.settings.retentionNote':
    'ஒரு பங்கேற்பாளரை விலக்கும்போது அவரது பதிவுகள் நீக்கத் திட்டமிடப்படும். அது உரிய நேரத்தில் நிகழ்ந்ததற்கான சான்றாக அப்பதிவு பின்னரும் வைக்கப்படும்.',

  // --- your own account ------------------------------------------------------
  'ui.account.title': 'உங்கள் கணக்கு',
  'ui.account.subtitle':
    'உங்கள் கடவுச்சொல்லையும் இந்தச் செயலியின் மொழியையும் இங்கே மாற்றலாம். உங்கள் பெயர், மின்னஞ்சல் முகவரி மற்றும் உங்கள் குழந்தையின் விவரங்கள் மருத்துவமனையிடம் உள்ளன.',
  'ui.account.passwordTitle': 'கடவுச்சொல்லை மாற்றுக',
  'ui.account.passwordWhyCurrent':
    'நீங்கள் உள்நுழைந்திருக்கும்போது இந்தச் சாதனத்தைப் பயன்படுத்தும் வேறு யாரும் கடவுச்சொல்லை மாற்றிவிடக் கூடாது என்பதற்காகவே தற்போதைய கடவுச்சொல் மீண்டும் கேட்கப்படுகிறது.',
  'ui.account.currentPassword': 'தற்போதைய கடவுச்சொல்',
  'ui.account.newPassword': 'புதிய கடவுச்சொல்',
  'ui.account.confirmPassword': 'புதிய கடவுச்சொல்லை மீண்டும் உள்ளிடவும்',
  'ui.account.passwordSubmit': 'கடவுச்சொல்லை மாற்று',
  'ui.account.passwordSubmitting': 'மாற்றுகிறது…',
  'ui.account.passwordMismatch':
    'இரண்டு புதிய கடவுச்சொற்களும் ஒன்றாக இல்லை. புதிய கடவுச்சொல்லை மீண்டும் உள்ளிடவும்.',
  'ui.account.passwordTooShort': 'குறைந்தது {count} எழுத்துகள் இருக்க வேண்டும்.',
  'ui.account.passwordWrong': 'இது உங்கள் தற்போதைய கடவுச்சொல் அல்ல. மீண்டும் முயற்சிக்கவும்.',
  'ui.account.passwordSaved': 'உங்கள் கடவுச்சொல் மாற்றப்பட்டது.',
  'ui.account.passwordFailed':
    'உங்கள் கடவுச்சொல்லை இப்போது மாற்ற இயலவில்லை. சிறிது நேரம் கழித்து மீண்டும் முயற்சிக்கவும்.',
  'ui.account.detailsTitle': 'உங்கள் விவரங்கள்',
  'ui.account.name': 'பெயர்',
  'ui.account.email': 'மின்னஞ்சல் முகவரி',
  'ui.account.detailsHeldByClinic':
    'உங்கள் பெயரும் மின்னஞ்சல் முகவரியும் மருத்துவமனையிடம் உள்ளன; அவற்றை இங்கே மாற்ற இயலாது. மாற்ற வேண்டுமெனில் NIEPMD ஐத் தொடர்பு கொள்ளவும், அவர்கள் மாற்றித் தருவார்கள்.',
  'ui.account.childDetailsTitle': 'உங்கள் குழந்தையின் விவரங்கள்',
  'ui.account.childDetailsHeldByClinic':
    'உங்கள் குழந்தையின் விவரங்கள் NIEPMD இடம் உள்ளன; அவை இங்கே காட்டப்படுவதில்லை. உங்கள் குழந்தையைப் பற்றி ஏதேனும் மாற வேண்டுமெனில் மருத்துவமனையைத் தொடர்பு கொள்ளவும்.',
  'ui.account.languageTitle': 'மொழி',
  'ui.account.languageHelp':
    'இது உங்களுக்கு இந்தச் செயலியின் மொழியை மாற்றும். பக்கம் மீண்டும் ஏற்றப்படும்.',

  // --- parent area -----------------------------------------------------------
  'ui.parent.childrenTitle': 'உங்கள் குழந்தைகள்',
  'ui.parent.childrenSubtitle':
    'இன்னும் எதைப் பதிவுசெய்ய வேண்டும் என்று பார்க்க ஒரு குழந்தையைத் தேர்ந்தெடுக்கவும்.',
  'ui.parent.noChildren':
    'உங்கள் கணக்குடன் இன்னும் எந்தக் குழந்தையும் இணைக்கப்படவில்லை. NIEPMD குழு உங்களுக்காக இணைத்துத் தரும்.',
  'ui.parent.loadFailed':
    'இதை இப்போது ஏற்ற இயலவில்லை. சிறிது நேரம் கழித்து மீண்டும் முயற்சிக்கவும்.',
  'ui.parent.childCodeLabel': 'பங்கேற்பாளர் குறியீடு',
  'ui.parent.childCodeHelp':
    'காகிதப் பதிவுகளில் உங்கள் குழந்தைக்கு NIEPMD பயன்படுத்தும் குறியீடு இது.',
  'ui.parent.relationshipLabel': 'நீங்கள் பதிவாகியுள்ள உறவு',
  'ui.parent.sessionOpen': 'பதிவுசெய்யத் தயார்',
  'ui.parent.sessionTimepoint': '{timepoint} அமர்வு',
  'ui.parent.progress': '{total} செயல்பாடுகளில் {recorded} பதிவுசெய்யப்பட்டுள்ளன',
  'ui.parent.needsAgain':
    '{count, plural, one {# செயல்பாட்டை மீண்டும் பதிவுசெய்ய வேண்டும்} other {# செயல்பாடுகளை மீண்டும் பதிவுசெய்ய வேண்டும்}}',
  'ui.parent.startRecording': 'பதிவுசெய்யத் தொடங்கு',
  'ui.parent.continueRecording': 'பதிவைத் தொடர்க',
  'ui.parent.nothingToRecord': 'இப்போது பதிவுசெய்ய எதுவும் இல்லை.',
  'ui.parent.nextSessionScheduled':
    'அடுத்த அமர்வை உங்கள் மருத்துவமனை திட்டமிட்டு, நாள் நெருங்கும்போது உங்களுக்குத் தெரிவிக்கும்.',
  'ui.parent.withdrawnTitle': 'ஆய்விலிருந்து விலகியுள்ளது',
  'ui.parent.withdrawnBody':
    'இந்தக் குழந்தைக்குப் பதிவுசெய்தல் நிறுத்தப்பட்டுள்ளது. அடுத்து என்ன நடக்கும் என்பதை உங்கள் மருத்துவக் குழு விளக்கும்.',
  'ui.parent.privacyTitle': 'இந்தப் பதிவுகளை யார் பார்க்க முடியும்',
  'ui.parent.privacyBody':
    'நீங்கள் பதிவுசெய்வதை உங்கள் குழந்தையைக் கவனிக்கும் மருத்துவக் குழு மட்டுமே பார்க்க முடியும். பதிவுகள் பாதுகாப்பாகச் சேமிக்கப்படுகின்றன, வேறு யாருக்கும் காட்டப்படுவதில்லை.',
  'ui.parent.back': 'உங்கள் குழந்தைகள்',

  // --- recording session -----------------------------------------------------
  'ui.record.sessionTitle': 'பதிவுசெய்ய வேண்டிய செயல்பாடுகள்',
  'ui.record.sessionSubtitle':
    '{total} சிறிய செயல்பாடுகள் உள்ளன. எந்த வரிசையிலும் பதிவுசெய்யலாம்; இடையில் நிறுத்திவிட்டுப் பின்னர் தொடரலாம்.',
  'ui.record.forChild': '{code} க்காக',
  'ui.record.progress': '{total} இல் {recorded} பதிவுசெய்யப்பட்டுள்ளன',
  'ui.record.progressLabel': 'பதிவின் முன்னேற்றம்',
  'ui.record.allDoneTitle': 'அனைத்துச் செயல்பாடுகளும் பதிவுசெய்யப்பட்டன',
  'ui.record.allDoneBody':
    'இந்த அமர்வுக்கு உங்களிடமிருந்து வேறு எதுவும் தேவையில்லை. மருத்துவக் குழு பதிவுகளைப் பார்க்கும்.',
  'ui.record.activityNumber': 'செயல்பாடு {number}',
  'ui.record.lengthLabel': 'கால அளவு',
  'ui.record.activityTodo': 'இன்னும் பதிவுசெய்யப்படவில்லை',
  'ui.record.activityDone': 'பதிவுசெய்யப்பட்டது',
  'ui.record.activityAgain': 'மீண்டும் ஒரு பதிவு தேவை',
  'ui.record.openActivity': 'இந்தச் செயல்பாட்டைப் பதிவுசெய்க',
  'ui.record.sentCannotWatch': 'அனுப்பப்பட்ட பதிவை மருத்துவக் குழு மட்டுமே பார்க்க முடியும்.',

  // --- recording steps and instructions --------------------------------------
  'ui.record.stepsLabel': 'பதிவின் படிகள்',
  'ui.record.stepInstructions': 'என்ன செய்ய வேண்டும்',
  'ui.record.stepRecord': 'பதிவுசெய்க',
  'ui.record.stepReview': 'சரிபார்க்க',
  'ui.record.stepSend': 'அனுப்பு',
  'ui.record.instructionsTitle': 'என்ன செய்ய வேண்டும்',
  'ui.record.warningsTitle': 'நினைவில் கொள்ளவும்',
  'ui.record.mustCaptureTitle': 'படத்தில் இருக்க வேண்டியவை',
  'ui.record.environmentTitle': 'எங்கே பதிவுசெய்வது',
  'ui.record.begin': 'கேமராவைத் திற',
  'ui.record.backToActivities': 'அனைத்துச் செயல்பாடுகள்',

  // --- choosing a video already on the device --------------------------------
  'ui.record.chooseFileTitle': 'அல்லது உங்களிடம் ஏற்கனவே உள்ள காணொலியைத் தேர்ந்தெடுக்கவும்',
  'ui.record.chooseFileBody':
    'இந்தச் செயல்பாட்டை ஏற்கனவே கைபேசியில் பதிவுசெய்திருந்தால், மீண்டும் இங்கே பதிவுசெய்யாமல் அந்தக் காணொலியைத் தேர்ந்தெடுக்கலாம்.',
  'ui.record.chooseFile': 'காணொலியைத் தேர்ந்தெடுக்க',
  'ui.record.chooseFileFormats':
    'MP4 மற்றும் WebM காணொலிகளை அனுப்பலாம். கைபேசியில் பதிவுசெய்த காணொலி பொதுவாக MP4 ஆக இருக்கும்.',
  'ui.record.chooseFileSameChecks':
    'நீங்கள் தேர்ந்தெடுக்கும் காணொலியும் இங்கே பதிவுசெய்த காணொலியைப் போலவே அதே சோதனைகளுக்கு உட்படும், அதே வழியிலேயே அனுப்பப்படும்.',
  'ui.record.chooseFileOnDevice':
    'காணொலி முதலில் இந்தச் சாதனத்திலேயே சரிபார்க்கப்படும். நீங்கள் அனுப்பு என்பதை அழுத்தும் வரை எதுவும் அனுப்பப்படாது.',
  'ui.record.chooseFileNotVideo':
    'இந்தக் கோப்பு காணொலி அல்ல. கைபேசியிலோ கேமராவிலோ பதிவுசெய்த காணொலி ஒன்றைத் தேர்ந்தெடுக்கவும்.',
  'ui.record.chooseFileTooLarge':
    'இந்தக் காணொலி {limit} ஐ விடப் பெரியது, எனவே அனுப்ப இயலாது. குறைவான கால அளவு அல்லது குறைந்த தரம் கொண்ட காணொலி சென்று சேரும்.',
  'ui.record.chooseFileUnreadable':
    'இந்தச் சாதனத்தால் அந்தக் காணொலியைத் திறக்க இயலவில்லை, எனவே அதை இங்கே சரிபார்க்க முடியாது. வேறு காணொலி ஒன்றைத் தேர்ந்தெடுக்கவும், அல்லது செயல்பாட்டை இங்கேயே பதிவுசெய்யவும்.',

  // --- camera ----------------------------------------------------------------
  'ui.record.cameraPreviewLabel': 'கேமரா முன்னோட்டம்',
  'ui.record.permissionTitle': 'கேமரா அனுமதி தேவை',
  'ui.record.permissionBody':
    'கேமராவையும் ஒலிவாங்கியையும் பயன்படுத்த உங்கள் உலாவி அனுமதி கேட்கும். நீங்கள் தொடங்கு என்பதை அழுத்தும் வரை எதுவும் பதிவாகாது.',
  'ui.record.permissionAllow': 'கேமராவை அனுமதிக்க',
  'ui.record.permissionDeniedTitle': 'கேமரா தடுக்கப்பட்டுள்ளது',
  'ui.record.permissionDeniedBody':
    'இந்தப் பக்கம் கேமராவைப் பயன்படுத்த உங்கள் உலாவி அனுமதிக்கவில்லை. உலாவியில் தள அமைப்புகளைத் திறந்து — பொதுவாக முகவரிக்கு அருகிலுள்ள சின்னம் — கேமராவுக்கும் ஒலிவாங்கிக்கும் அனுமதி அளித்து, இந்தப் பக்கத்தை மீண்டும் ஏற்றவும்.',
  'ui.record.noCameraTitle': 'கேமரா கிடைக்கவில்லை',
  'ui.record.noCameraBody':
    'இந்தச் சாதனத்தில் கேமரா இருப்பதாகத் தெரியவில்லை. கைபேசி அல்லது டேப்லெட்டில் பதிவுசெய்யலாம்.',
  'ui.record.cameraBusyTitle': 'கேமரா பயன்பாட்டில் உள்ளது',
  'ui.record.cameraBusyBody':
    'வேறொரு செயலி கேமராவைப் பயன்படுத்துகிறது. அதை மூடிவிட்டு மீண்டும் முயற்சிக்கவும்.',
  'ui.record.unsupportedTitle': 'இந்த உலாவியில் பதிவுசெய்ய இயலாது',
  'ui.record.unsupportedBody':
    'பதிவுசெய்ய புதிய உலாவி தேவை. உலாவியைப் புதுப்பிக்கவும், அல்லது கைபேசியில் பதிவுசெய்யவும்.',
  'ui.record.rotateTitle': 'கைபேசியைக் குறுக்காகப் பிடிக்கவும்',
  'ui.record.rotateBody': 'படம் உயரத்தைவிட அகலமாக இருக்குமாறு கைபேசியைக் குறுக்காகப் பிடிக்கவும்.',
  'ui.record.start': 'பதிவைத் தொடங்கு',
  'ui.record.stop': 'பதிவை நிறுத்து',
  'ui.record.recording': 'பதிவாகிறது',
  'ui.record.elapsed': '{time} பதிவாகியுள்ளது',
  'ui.record.timeRemaining': 'இன்னும் {time}',
  'ui.record.minimumNotReached': 'தொடரவும் — குறைந்தது {time} தேவை.',
  'ui.record.liveChecksTitle': 'பதிவின்போது',
  'ui.record.lightLabel': 'வெளிச்சம்',
  'ui.record.lightOk': 'வெளிச்சம் நன்றாக உள்ளது',
  'ui.record.lightLow': 'படம் இருட்டாகத் தெரிகிறது',
  'ui.record.audioLabel': 'ஒலி',
  'ui.record.audioOk': 'ஒலிவாங்கி இயங்குகிறது',
  'ui.record.audioHeard': 'ஒலி பதிவாகிறது',
  'ui.record.audioNotHeard': 'இதுவரை ஒலி எதுவும் இல்லை — அறை அமைதியாக இருந்தால் இது சரிதான்',
  'ui.record.audioMissing': 'ஒலிவாங்கி இயங்கவில்லை',
  'ui.record.privacyOnDevice':
    'நீங்கள் அனுப்பும் வரை எதுவும் இந்தச் சாதனத்தை விட்டு வெளியே செல்லாது.',

  // --- review before sending -------------------------------------------------
  'ui.record.reviewTitle': 'உங்கள் பதிவைச் சரிபார்க்கவும்',
  'ui.record.reviewBody':
    'அனுப்பும் முன் ஒருமுறை பார்த்துக்கொள்ளுங்கள். ஏதேனும் சரியில்லை என்றால் மீண்டும் பதிவுசெய்யலாம்.',
  'ui.record.playbackLabel': 'உங்கள் பதிவு',
  'ui.record.checksTitle': 'இங்கு சரிபார்க்கப்பட்டவை',
  'ui.record.checkOk': 'நன்றாக உள்ளது',
  'ui.record.checkProblem': 'மாற்றம் தேவை',
  'ui.record.checkAdvisory': 'கவனிக்கத்தக்கது',
  'ui.record.checkSkipped': 'இங்கு சரிபார்க்கப்படவில்லை',
  'ui.record.checksAfterUploadTitle': 'அனுப்பிய பிறகு சரிபார்க்கப்படுபவை',
  'ui.record.checksAfterUploadBody':
    'சில சோதனைகள் பதிவு NIEPMD ஐ அடைந்த பிறகுதான் நடக்கும்; அவற்றை இந்தப் பக்கத்தால் இங்கே செய்ய இயலாது. அவற்றில் ஏதேனும் ஒன்றில் சிக்கல் தென்பட்டால், புதிய பதிவு ஒன்றை உங்கள் மருத்துவக் குழு கேட்கும்.',
  'ui.record.blockedTitle': 'அனுப்பும் முன் இதை மீண்டும் பதிவுசெய்யவும்',
  'ui.record.blockedBody':
    'இந்தப் பதிவில் உள்ள ஒன்று, குழு இதைப் பயன்படுத்துவதைத் தடுக்கும். என்ன மாற்ற வேண்டும் என்பது கீழே உள்ளது.',
  'ui.record.advisoryTitle': 'இந்தப் பதிவை அனுப்பலாம்',
  'ui.record.advisoryBody': 'அடுத்த பதிவு இன்னும் தெளிவாக இருக்க உதவும் குறிப்புகள் கீழே உள்ளன.',
  'ui.record.keep': 'இதை வைத்துக்கொள்',
  'ui.record.recordAgain': 'மீண்டும் பதிவுசெய்க',
  'ui.record.recordAgainHint':
    'மீண்டும் பதிவுசெய்தால் இப்போது பதிவுசெய்தது மாற்றப்படும். இதுவரை எதுவும் அனுப்பப்படவில்லை.',
  'ui.record.upload': 'பதிவை அனுப்பு',

  // --- sending ---------------------------------------------------------------
  'ui.record.uploading': 'அனுப்புகிறது…',
  'ui.record.uploadingPercent': 'அனுப்புகிறது — {percent}%',
  'ui.record.uploadingBody': 'முடியும் வரை இந்தப் பக்கத்தைத் திறந்தே வைத்திருக்கவும்.',
  'ui.record.uploadProgressLabel': 'அனுப்பும் முன்னேற்றம்',
  'ui.record.uploadCancel': 'அனுப்புவதை நிறுத்து',
  'ui.record.uploadCancelled': 'அனுப்புவது நிறுத்தப்பட்டது. எதுவும் அனுப்பப்படவில்லை.',
  'ui.record.uploadDoneTitle': 'பதிவு அனுப்பப்பட்டது',
  'ui.record.uploadDoneBody':
    'இது NIEPMD ஐ அடைந்துவிட்டது. குழு இதைச் சரிபார்த்து, மேலும் ஏதேனும் தேவைப்பட்டால் உங்களுக்குத் தெரிவிக்கும்.',
  'ui.record.uploadFailedTitle': 'பதிவு சென்று சேரவில்லை',
  'ui.record.uploadFailedBody':
    'பொதுவாக இணைப்பு துண்டிக்கப்பட்டதே இதற்குக் காரணம். உங்கள் பதிவு இங்கேயே உள்ளது — மீண்டும் அனுப்ப முயற்சிக்கவும்.',
  'ui.record.uploadServerProblem':
    'பதிவு NIEPMD ஐ அடைந்தது, ஆனால் அவர்களது அமைப்பால் இப்போது அதை ஏற்க இயலவில்லை. உங்கள் பதிவு இங்கேயே உள்ளது — ஒரு நிமிடம் கழித்து மீண்டும் அனுப்ப முயற்சிக்கவும்.',
  'ui.record.uploadUnclear':
    'பதிவை அனுப்ப இயலவில்லை; ஏன் என்பதை இந்தப் பக்கத்தால் கூற இயலாது. மீண்டும் முயற்சிப்பதால் பயன் இருக்க வாய்ப்பில்லை. நடந்ததை உங்கள் மருத்துவக் குழுவிடம் தெரிவிக்கவும் — அடுத்து என்ன செய்வது என்பதை அவர்கள் கூறுவார்கள்.',
  'ui.record.uploadRetry': 'மீண்டும் அனுப்ப முயற்சிக்க',
  'ui.record.uploadTooLarge':
    'இந்தப் பதிவு அனுப்ப முடியாத அளவு பெரியது. குறைவான கால அளவு அல்லது குறைந்த கேமரா தரம் கொண்ட பதிவு சென்று சேரும்.',
  'ui.record.uploadUnsupported':
    'இந்தச் சாதனம் ஏற்க இயலாத வடிவத்தில் பதிவுசெய்துள்ளது. கைபேசியில் பதிவுசெய்யவும்.',
  'ui.record.uploadDeviceCannotSend':
    'இந்தச் சாதனத்தால் NIEPMD க்குப் பதிவுகளை அனுப்ப இயலாது. மீண்டும் முயற்சிப்பதால் பயனில்லை. உங்கள் மருத்துவக் குழுவிடம் தெரிவிக்கவும் — இந்தச் செயல்பாட்டைப் பதிவுசெய்ய அவர்கள் வேறு வழி ஏற்பாடு செய்வார்கள்.',
  'ui.record.uploadAlreadySent':
    'இந்தச் செயல்பாடு ஏற்கனவே அனுப்பப்பட்டுவிட்டது. எதுவும் மாற்றப்படவில்லை — செயல்பாடுகளுக்குத் திரும்பி வேறு ஒன்றைப் பதிவுசெய்யலாம்.',
  'ui.record.uploadWithdrawn':
    'இந்தக் குழந்தைக்குப் பதிவுசெய்தல் நிறுத்தப்பட்டுள்ளது, எனவே எதையும் அனுப்ப இயலாது. மேலும் விவரங்களை உங்கள் மருத்துவக் குழு கூறும்.',
  'ui.record.uploadEmpty': 'எதுவும் பதிவாகவில்லை. செயல்பாட்டை மீண்டும் பதிவுசெய்யவும்.',
  'ui.record.uploadNotFound': 'இந்தப் பதிவைக் காண இயலவில்லை. செயல்பாட்டை மீண்டும் தொடங்கவும்.',
  'ui.record.offline':
    'நீங்கள் இணையத்தில் இல்லை. இணைப்பு திரும்பும் வரை பதிவு இந்தப் பக்கத்திலேயே இருக்கும்.',
  'ui.record.leaveWarning':
    'உங்கள் பதிவு இன்னும் அனுப்பப்படவில்லை. இப்போது வெளியேறினால் அது இழக்கப்படும்.',
  'ui.record.nextActivity': 'அடுத்த செயல்பாடு',
  'ui.record.doneForNow': 'செயல்பாடுகளுக்குத் திரும்பு',
};

/** UI chrome messages, keyed by locale. */
export const UI_MESSAGES: Record<string, Record<string, string>> = { en, ta };

/** Every UI message key, for the parity test. */
export type UiMessageKey = keyof typeof en;
