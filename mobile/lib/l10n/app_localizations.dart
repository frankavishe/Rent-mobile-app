import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:intl/intl.dart' as intl;

import 'app_localizations_en.dart';
import 'app_localizations_sw.dart';

// ignore_for_file: type=lint

/// Callers can lookup localized strings with an instance of AppLocalizations
/// returned by `AppLocalizations.of(context)`.
///
/// Applications need to include `AppLocalizations.delegate()` in their app's
/// `localizationDelegates` list, and the locales they support in the app's
/// `supportedLocales` list. For example:
///
/// ```dart
/// import 'l10n/app_localizations.dart';
///
/// return MaterialApp(
///   localizationsDelegates: AppLocalizations.localizationsDelegates,
///   supportedLocales: AppLocalizations.supportedLocales,
///   home: MyApplicationHome(),
/// );
/// ```
///
/// ## Update pubspec.yaml
///
/// Please make sure to update your pubspec.yaml to include the following
/// packages:
///
/// ```yaml
/// dependencies:
///   # Internationalization support.
///   flutter_localizations:
///     sdk: flutter
///   intl: any # Use the pinned version from flutter_localizations
///
///   # Rest of dependencies
/// ```
///
/// ## iOS Applications
///
/// iOS applications define key application metadata, including supported
/// locales, in an Info.plist file that is built into the application bundle.
/// To configure the locales supported by your app, you’ll need to edit this
/// file.
///
/// First, open your project’s ios/Runner.xcworkspace Xcode workspace file.
/// Then, in the Project Navigator, open the Info.plist file under the Runner
/// project’s Runner folder.
///
/// Next, select the Information Property List item, select Add Item from the
/// Editor menu, then select Localizations from the pop-up menu.
///
/// Select and expand the newly-created Localizations item then, for each
/// locale your application supports, add a new item and select the locale
/// you wish to add from the pop-up menu in the Value field. This list should
/// be consistent with the languages listed in the AppLocalizations.supportedLocales
/// property.
abstract class AppLocalizations {
  AppLocalizations(String locale)
    : localeName = intl.Intl.canonicalizedLocale(locale.toString());

  final String localeName;

  static AppLocalizations of(BuildContext context) {
    return Localizations.of<AppLocalizations>(context, AppLocalizations)!;
  }

  static const LocalizationsDelegate<AppLocalizations> delegate =
      _AppLocalizationsDelegate();

  /// A list of this localizations delegate along with the default localizations
  /// delegates.
  ///
  /// Returns a list of localizations delegates containing this delegate along with
  /// GlobalMaterialLocalizations.delegate, GlobalCupertinoLocalizations.delegate,
  /// and GlobalWidgetsLocalizations.delegate.
  ///
  /// Additional delegates can be added by appending to this list in
  /// MaterialApp. This list does not have to be used at all if a custom list
  /// of delegates is preferred or required.
  static const List<LocalizationsDelegate<dynamic>> localizationsDelegates =
      <LocalizationsDelegate<dynamic>>[
        delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
      ];

  /// A list of this localizations delegate's supported locales.
  static const List<Locale> supportedLocales = <Locale>[
    Locale('en'),
    Locale('sw'),
  ];

  /// No description provided for @appTitle.
  ///
  /// In en, this message translates to:
  /// **'Dalali'**
  String get appTitle;

  /// No description provided for @navFeed.
  ///
  /// In en, this message translates to:
  /// **'Rooms'**
  String get navFeed;

  /// No description provided for @navFavourites.
  ///
  /// In en, this message translates to:
  /// **'Saved'**
  String get navFavourites;

  /// No description provided for @navSettings.
  ///
  /// In en, this message translates to:
  /// **'Settings'**
  String get navSettings;

  /// No description provided for @feedTitle.
  ///
  /// In en, this message translates to:
  /// **'Verified rooms'**
  String get feedTitle;

  /// No description provided for @filters.
  ///
  /// In en, this message translates to:
  /// **'Filters'**
  String get filters;

  /// No description provided for @clearFilters.
  ///
  /// In en, this message translates to:
  /// **'Clear filters'**
  String get clearFilters;

  /// No description provided for @applyFilters.
  ///
  /// In en, this message translates to:
  /// **'Show results'**
  String get applyFilters;

  /// No description provided for @neighborhood.
  ///
  /// In en, this message translates to:
  /// **'Neighborhood'**
  String get neighborhood;

  /// No description provided for @roomType.
  ///
  /// In en, this message translates to:
  /// **'Room type'**
  String get roomType;

  /// No description provided for @rentRange.
  ///
  /// In en, this message translates to:
  /// **'Monthly rent (TSh)'**
  String get rentRange;

  /// No description provided for @minRent.
  ///
  /// In en, this message translates to:
  /// **'Minimum'**
  String get minRent;

  /// No description provided for @maxRent.
  ///
  /// In en, this message translates to:
  /// **'Maximum'**
  String get maxRent;

  /// No description provided for @minGreaterThanMax.
  ///
  /// In en, this message translates to:
  /// **'Minimum rent cannot be more than maximum'**
  String get minGreaterThanMax;

  /// No description provided for @typeSingleRoom.
  ///
  /// In en, this message translates to:
  /// **'Single room'**
  String get typeSingleRoom;

  /// No description provided for @typeMaster.
  ///
  /// In en, this message translates to:
  /// **'Master room'**
  String get typeMaster;

  /// No description provided for @typeSelfContained.
  ///
  /// In en, this message translates to:
  /// **'Self-contained'**
  String get typeSelfContained;

  /// No description provided for @typeHouse.
  ///
  /// In en, this message translates to:
  /// **'Whole house'**
  String get typeHouse;

  /// No description provided for @perMonth.
  ///
  /// In en, this message translates to:
  /// **'{amount} / month'**
  String perMonth(String amount);

  /// No description provided for @advanceMonths.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{1 month advance} other{{count} months advance}}'**
  String advanceMonths(int count);

  /// No description provided for @noResults.
  ///
  /// In en, this message translates to:
  /// **'No rooms match these filters'**
  String get noResults;

  /// No description provided for @offline.
  ///
  /// In en, this message translates to:
  /// **'You\'re offline or the server can\'t be reached'**
  String get offline;

  /// No description provided for @retry.
  ///
  /// In en, this message translates to:
  /// **'Try again'**
  String get retry;

  /// No description provided for @loadError.
  ///
  /// In en, this message translates to:
  /// **'Something went wrong'**
  String get loadError;

  /// No description provided for @verifiedOn.
  ///
  /// In en, this message translates to:
  /// **'Verified {date}'**
  String verifiedOn(String date);

  /// No description provided for @amenities.
  ///
  /// In en, this message translates to:
  /// **'Amenities'**
  String get amenities;

  /// No description provided for @utilities.
  ///
  /// In en, this message translates to:
  /// **'Electricity & water'**
  String get utilities;

  /// No description provided for @lukuOwn.
  ///
  /// In en, this message translates to:
  /// **'Own LUKU meter'**
  String get lukuOwn;

  /// No description provided for @lukuShared.
  ///
  /// In en, this message translates to:
  /// **'Shared LUKU meter'**
  String get lukuShared;

  /// No description provided for @lukuNone.
  ///
  /// In en, this message translates to:
  /// **'No LUKU meter'**
  String get lukuNone;

  /// No description provided for @dawasaYes.
  ///
  /// In en, this message translates to:
  /// **'DAWASA water connected'**
  String get dawasaYes;

  /// No description provided for @dawasaNo.
  ///
  /// In en, this message translates to:
  /// **'No DAWASA connection'**
  String get dawasaNo;

  /// No description provided for @waterTank.
  ///
  /// In en, this message translates to:
  /// **'Water storage tank'**
  String get waterTank;

  /// No description provided for @approxArea.
  ///
  /// In en, this message translates to:
  /// **'Approximate area'**
  String get approxArea;

  /// No description provided for @approxAreaNote.
  ///
  /// In en, this message translates to:
  /// **'Exact location is shared when your viewing is confirmed'**
  String get approxAreaNote;

  /// No description provided for @videoTour.
  ///
  /// In en, this message translates to:
  /// **'Video tour'**
  String get videoTour;

  /// No description provided for @videoError.
  ///
  /// In en, this message translates to:
  /// **'Video couldn\'t load'**
  String get videoError;

  /// No description provided for @noLongerAvailable.
  ///
  /// In en, this message translates to:
  /// **'This room is no longer available'**
  String get noLongerAvailable;

  /// No description provided for @amenityTiles.
  ///
  /// In en, this message translates to:
  /// **'Tiles'**
  String get amenityTiles;

  /// No description provided for @amenityGypsum.
  ///
  /// In en, this message translates to:
  /// **'Gypsum ceiling'**
  String get amenityGypsum;

  /// No description provided for @amenityFence.
  ///
  /// In en, this message translates to:
  /// **'Fence'**
  String get amenityFence;

  /// No description provided for @amenityParking.
  ///
  /// In en, this message translates to:
  /// **'Parking'**
  String get amenityParking;

  /// No description provided for @amenityPrivateToilet.
  ///
  /// In en, this message translates to:
  /// **'Private toilet'**
  String get amenityPrivateToilet;

  /// No description provided for @amenityKitchen.
  ///
  /// In en, this message translates to:
  /// **'Kitchen'**
  String get amenityKitchen;

  /// No description provided for @amenityWardrobe.
  ///
  /// In en, this message translates to:
  /// **'Wardrobe'**
  String get amenityWardrobe;

  /// No description provided for @amenityAc.
  ///
  /// In en, this message translates to:
  /// **'Air conditioning'**
  String get amenityAc;

  /// No description provided for @amenityCeilingFan.
  ///
  /// In en, this message translates to:
  /// **'Ceiling fan'**
  String get amenityCeilingFan;

  /// No description provided for @amenitySecurityGuard.
  ///
  /// In en, this message translates to:
  /// **'Security guard'**
  String get amenitySecurityGuard;

  /// No description provided for @loginTitle.
  ///
  /// In en, this message translates to:
  /// **'Log in with your phone'**
  String get loginTitle;

  /// No description provided for @loginSubtitle.
  ///
  /// In en, this message translates to:
  /// **'We\'ll send you a 6-digit code by SMS'**
  String get loginSubtitle;

  /// No description provided for @phoneLabel.
  ///
  /// In en, this message translates to:
  /// **'Phone number'**
  String get phoneLabel;

  /// No description provided for @phoneHint.
  ///
  /// In en, this message translates to:
  /// **'07XX XXX XXX'**
  String get phoneHint;

  /// No description provided for @invalidPhone.
  ///
  /// In en, this message translates to:
  /// **'Enter a valid Tanzanian mobile number'**
  String get invalidPhone;

  /// No description provided for @sendCode.
  ///
  /// In en, this message translates to:
  /// **'Send code'**
  String get sendCode;

  /// No description provided for @otpTitle.
  ///
  /// In en, this message translates to:
  /// **'Enter the code'**
  String get otpTitle;

  /// No description provided for @otpSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Sent to {phone}'**
  String otpSubtitle(String phone);

  /// No description provided for @verify.
  ///
  /// In en, this message translates to:
  /// **'Verify'**
  String get verify;

  /// No description provided for @resendCode.
  ///
  /// In en, this message translates to:
  /// **'Resend code'**
  String get resendCode;

  /// No description provided for @resendIn.
  ///
  /// In en, this message translates to:
  /// **'Resend in {seconds}s'**
  String resendIn(int seconds);

  /// No description provided for @invalidCode.
  ///
  /// In en, this message translates to:
  /// **'Wrong code. Please try again'**
  String get invalidCode;

  /// No description provided for @codeExpired.
  ///
  /// In en, this message translates to:
  /// **'This code has expired. Request a new one'**
  String get codeExpired;

  /// No description provided for @tooManyAttempts.
  ///
  /// In en, this message translates to:
  /// **'Too many attempts. Request a new code'**
  String get tooManyAttempts;

  /// No description provided for @rateLimited.
  ///
  /// In en, this message translates to:
  /// **'Please wait before requesting another code'**
  String get rateLimited;

  /// No description provided for @favouritesTitle.
  ///
  /// In en, this message translates to:
  /// **'Saved rooms'**
  String get favouritesTitle;

  /// No description provided for @noFavourites.
  ///
  /// In en, this message translates to:
  /// **'Tap the heart on a room to save it here'**
  String get noFavourites;

  /// No description provided for @loginToSave.
  ///
  /// In en, this message translates to:
  /// **'Log in to save rooms'**
  String get loginToSave;

  /// No description provided for @unavailable.
  ///
  /// In en, this message translates to:
  /// **'Not available'**
  String get unavailable;

  /// No description provided for @settingsTitle.
  ///
  /// In en, this message translates to:
  /// **'Settings'**
  String get settingsTitle;

  /// No description provided for @language.
  ///
  /// In en, this message translates to:
  /// **'Language'**
  String get language;

  /// No description provided for @account.
  ///
  /// In en, this message translates to:
  /// **'Account'**
  String get account;

  /// No description provided for @loggedInAs.
  ///
  /// In en, this message translates to:
  /// **'Logged in as {phone}'**
  String loggedInAs(String phone);

  /// No description provided for @logIn.
  ///
  /// In en, this message translates to:
  /// **'Log in'**
  String get logIn;

  /// No description provided for @logOut.
  ///
  /// In en, this message translates to:
  /// **'Log out'**
  String get logOut;

  /// No description provided for @languageSwahili.
  ///
  /// In en, this message translates to:
  /// **'Kiswahili'**
  String get languageSwahili;

  /// No description provided for @languageEnglish.
  ///
  /// In en, this message translates to:
  /// **'English'**
  String get languageEnglish;

  /// No description provided for @navScout.
  ///
  /// In en, this message translates to:
  /// **'Scout'**
  String get navScout;

  /// No description provided for @requestStatusNew.
  ///
  /// In en, this message translates to:
  /// **'New'**
  String get requestStatusNew;

  /// No description provided for @requestStatusAssigned.
  ///
  /// In en, this message translates to:
  /// **'Assigned'**
  String get requestStatusAssigned;

  /// No description provided for @requestStatusVisited.
  ///
  /// In en, this message translates to:
  /// **'Visited'**
  String get requestStatusVisited;

  /// No description provided for @requestStatusSubmitted.
  ///
  /// In en, this message translates to:
  /// **'Submitted'**
  String get requestStatusSubmitted;

  /// No description provided for @requestStatusApproved.
  ///
  /// In en, this message translates to:
  /// **'Approved'**
  String get requestStatusApproved;

  /// No description provided for @requestStatusRejected.
  ///
  /// In en, this message translates to:
  /// **'Rejected'**
  String get requestStatusRejected;

  /// No description provided for @errorNotScout.
  ///
  /// In en, this message translates to:
  /// **'Only scouts can use Scout Mode.'**
  String get errorNotScout;

  /// No description provided for @errorRequestRateLimited.
  ///
  /// In en, this message translates to:
  /// **'You have sent too many requests today. Please try again tomorrow.'**
  String get errorRequestRateLimited;

  /// No description provided for @offlineBanner.
  ///
  /// In en, this message translates to:
  /// **'You\'re offline. Showing saved data.'**
  String get offlineBanner;

  /// No description provided for @requestFab.
  ///
  /// In en, this message translates to:
  /// **'Nina Chumba / Nyumba'**
  String get requestFab;

  /// No description provided for @requestTitle.
  ///
  /// In en, this message translates to:
  /// **'List your room or house'**
  String get requestTitle;

  /// No description provided for @requestIntro.
  ///
  /// In en, this message translates to:
  /// **'Move the map so the pin sits on the property. A Dalali scout will call you and visit.'**
  String get requestIntro;

  /// No description provided for @requestUseMyLocation.
  ///
  /// In en, this message translates to:
  /// **'Use my location'**
  String get requestUseMyLocation;

  /// No description provided for @requestLocationUnavailable.
  ///
  /// In en, this message translates to:
  /// **'Couldn\'t get your location. Move the map to the property.'**
  String get requestLocationUnavailable;

  /// No description provided for @requestContactPhone.
  ///
  /// In en, this message translates to:
  /// **'Phone the scout should call'**
  String get requestContactPhone;

  /// No description provided for @requestType.
  ///
  /// In en, this message translates to:
  /// **'Type (optional)'**
  String get requestType;

  /// No description provided for @requestNote.
  ///
  /// In en, this message translates to:
  /// **'Note for the scout (optional)'**
  String get requestNote;

  /// No description provided for @requestNoteHint.
  ///
  /// In en, this message translates to:
  /// **'e.g. Near Shekilango Rd, blue gate'**
  String get requestNoteHint;

  /// No description provided for @requestSubmit.
  ///
  /// In en, this message translates to:
  /// **'Send request'**
  String get requestSubmit;

  /// No description provided for @requestSentTitle.
  ///
  /// In en, this message translates to:
  /// **'Request sent'**
  String get requestSentTitle;

  /// No description provided for @requestSentBody.
  ///
  /// In en, this message translates to:
  /// **'Thank you! A Dalali scout will call you soon. You can follow your request under Settings → My requests.'**
  String get requestSentBody;

  /// No description provided for @ok.
  ///
  /// In en, this message translates to:
  /// **'OK'**
  String get ok;

  /// No description provided for @myRequestsTitle.
  ///
  /// In en, this message translates to:
  /// **'My requests'**
  String get myRequestsTitle;

  /// No description provided for @myRequestsEmpty.
  ///
  /// In en, this message translates to:
  /// **'You haven\'t sent any requests yet. Tap \"Nina Chumba / Nyumba\" on the home screen to list a property.'**
  String get myRequestsEmpty;

  /// No description provided for @requestSentOn.
  ///
  /// In en, this message translates to:
  /// **'Sent {date}'**
  String requestSentOn(String date);

  /// No description provided for @requestRejectionReason.
  ///
  /// In en, this message translates to:
  /// **'Reason: {reason}'**
  String requestRejectionReason(String reason);

  /// No description provided for @requestNumber.
  ///
  /// In en, this message translates to:
  /// **'Request #{id}'**
  String requestNumber(int id);

  /// No description provided for @cancel.
  ///
  /// In en, this message translates to:
  /// **'Cancel'**
  String get cancel;

  /// No description provided for @scoutAssignmentsTitle.
  ///
  /// In en, this message translates to:
  /// **'My assignments'**
  String get scoutAssignmentsTitle;

  /// No description provided for @scoutAssignmentsEmpty.
  ///
  /// In en, this message translates to:
  /// **'No assignments yet. Staff will assign landlord requests to you.'**
  String get scoutAssignmentsEmpty;

  /// No description provided for @scoutWaitingUpload.
  ///
  /// In en, this message translates to:
  /// **'Waiting to upload'**
  String get scoutWaitingUpload;

  /// No description provided for @scoutUploading.
  ///
  /// In en, this message translates to:
  /// **'Uploading…'**
  String get scoutUploading;

  /// No description provided for @scoutUploadFailed.
  ///
  /// In en, this message translates to:
  /// **'Upload failed: {reason}'**
  String scoutUploadFailed(String reason);

  /// No description provided for @scoutUploadNow.
  ///
  /// In en, this message translates to:
  /// **'Upload now'**
  String get scoutUploadNow;

  /// No description provided for @scoutNoticeUploaded.
  ///
  /// In en, this message translates to:
  /// **'Visit for request #{id} uploaded.'**
  String scoutNoticeUploaded(int id);

  /// No description provided for @scoutNoticeDiscarded.
  ///
  /// In en, this message translates to:
  /// **'Request #{id} is no longer yours or was closed. Its saved visit was removed.'**
  String scoutNoticeDiscarded(int id);

  /// No description provided for @scoutNoticeRemoved.
  ///
  /// In en, this message translates to:
  /// **'Request #{id} was reassigned or closed and was removed from this phone.'**
  String scoutNoticeRemoved(int id);

  /// No description provided for @scoutNotFound.
  ///
  /// In en, this message translates to:
  /// **'This assignment is no longer available.'**
  String get scoutNotFound;

  /// No description provided for @scoutLandlordPhone.
  ///
  /// In en, this message translates to:
  /// **'Landlord phone'**
  String get scoutLandlordPhone;

  /// No description provided for @scoutStepConsent.
  ///
  /// In en, this message translates to:
  /// **'1. Landlord consent'**
  String get scoutStepConsent;

  /// No description provided for @scoutConsentMissing.
  ///
  /// In en, this message translates to:
  /// **'Consent not recorded yet'**
  String get scoutConsentMissing;

  /// No description provided for @scoutStepRecord.
  ///
  /// In en, this message translates to:
  /// **'2. Record the walkthrough'**
  String get scoutStepRecord;

  /// No description provided for @scoutMediaCount.
  ///
  /// In en, this message translates to:
  /// **'{videos} of 2 videos, {photos} photos'**
  String scoutMediaCount(int videos, int photos);

  /// No description provided for @scoutOpenCamera.
  ///
  /// In en, this message translates to:
  /// **'Open camera'**
  String get scoutOpenCamera;

  /// No description provided for @scoutStepChecklist.
  ///
  /// In en, this message translates to:
  /// **'3. Fill in the checklist and submit'**
  String get scoutStepChecklist;

  /// No description provided for @scoutOpenChecklist.
  ///
  /// In en, this message translates to:
  /// **'Open checklist'**
  String get scoutOpenChecklist;

  /// No description provided for @scoutRecord.
  ///
  /// In en, this message translates to:
  /// **'Record'**
  String get scoutRecord;

  /// No description provided for @scoutStop.
  ///
  /// In en, this message translates to:
  /// **'Stop'**
  String get scoutStop;

  /// No description provided for @scoutTakePhoto.
  ///
  /// In en, this message translates to:
  /// **'Photo'**
  String get scoutTakePhoto;

  /// No description provided for @scoutDone.
  ///
  /// In en, this message translates to:
  /// **'Done'**
  String get scoutDone;

  /// No description provided for @scoutRecordingLeft.
  ///
  /// In en, this message translates to:
  /// **'{time} left'**
  String scoutRecordingLeft(String time);

  /// No description provided for @scoutCameraUnavailable.
  ///
  /// In en, this message translates to:
  /// **'The camera isn\'t available.'**
  String get scoutCameraUnavailable;

  /// No description provided for @scoutLocationOff.
  ///
  /// In en, this message translates to:
  /// **'Turn on location to record. Every video must show where it was filmed.'**
  String get scoutLocationOff;

  /// No description provided for @scoutLocationDenied.
  ///
  /// In en, this message translates to:
  /// **'Allow location access for Dalali to record. Every video must show where it was filmed.'**
  String get scoutLocationDenied;

  /// No description provided for @scoutLocationTimeout.
  ///
  /// In en, this message translates to:
  /// **'Couldn\'t get a GPS fix. Move to an open spot and try again.'**
  String get scoutLocationTimeout;

  /// No description provided for @scoutGpsPoorTitle.
  ///
  /// In en, this message translates to:
  /// **'Weak GPS signal'**
  String get scoutGpsPoorTitle;

  /// No description provided for @scoutGpsPoorBody.
  ///
  /// In en, this message translates to:
  /// **'Your location is only accurate to about {metres} m. Wait a moment for a better fix, or record anyway.'**
  String scoutGpsPoorBody(int metres);

  /// No description provided for @scoutRecordAnyway.
  ///
  /// In en, this message translates to:
  /// **'Record anyway'**
  String get scoutRecordAnyway;

  /// No description provided for @scoutMismatchTitle.
  ///
  /// In en, this message translates to:
  /// **'Far from the pin'**
  String get scoutMismatchTitle;

  /// No description provided for @scoutMismatchBody.
  ///
  /// In en, this message translates to:
  /// **'You are about {metres} m from the landlord\'s pin. Move closer, or explain why the pin is wrong.'**
  String scoutMismatchBody(int metres);

  /// No description provided for @scoutMismatchHint.
  ///
  /// In en, this message translates to:
  /// **'Explanation'**
  String get scoutMismatchHint;

  /// No description provided for @scoutContinue.
  ///
  /// In en, this message translates to:
  /// **'Continue'**
  String get scoutContinue;

  /// No description provided for @scoutMaxVideos.
  ///
  /// In en, this message translates to:
  /// **'You\'ve recorded the most videos allowed (2).'**
  String get scoutMaxVideos;

  /// No description provided for @scoutMaxPhotos.
  ///
  /// In en, this message translates to:
  /// **'You\'ve taken the most photos allowed (10).'**
  String get scoutMaxPhotos;

  /// No description provided for @scoutChecklistTitle.
  ///
  /// In en, this message translates to:
  /// **'Checklist'**
  String get scoutChecklistTitle;

  /// No description provided for @scoutFieldTitle.
  ///
  /// In en, this message translates to:
  /// **'Listing title'**
  String get scoutFieldTitle;

  /// No description provided for @scoutFieldDescription.
  ///
  /// In en, this message translates to:
  /// **'Description'**
  String get scoutFieldDescription;

  /// No description provided for @scoutFieldLandlordName.
  ///
  /// In en, this message translates to:
  /// **'Landlord\'s name'**
  String get scoutFieldLandlordName;

  /// No description provided for @scoutFieldType.
  ///
  /// In en, this message translates to:
  /// **'Type'**
  String get scoutFieldType;

  /// No description provided for @scoutFieldNeighborhood.
  ///
  /// In en, this message translates to:
  /// **'Neighbourhood'**
  String get scoutFieldNeighborhood;

  /// No description provided for @scoutFieldRent.
  ///
  /// In en, this message translates to:
  /// **'Monthly rent (TSh)'**
  String get scoutFieldRent;

  /// No description provided for @scoutFieldAdvance.
  ///
  /// In en, this message translates to:
  /// **'Months paid in advance'**
  String get scoutFieldAdvance;

  /// No description provided for @scoutFieldLuku.
  ///
  /// In en, this message translates to:
  /// **'Electricity (LUKU)'**
  String get scoutFieldLuku;

  /// No description provided for @scoutFieldWater.
  ///
  /// In en, this message translates to:
  /// **'Water (DAWASA)'**
  String get scoutFieldWater;

  /// No description provided for @waterPipedInside.
  ///
  /// In en, this message translates to:
  /// **'Piped inside'**
  String get waterPipedInside;

  /// No description provided for @waterSharedTap.
  ///
  /// In en, this message translates to:
  /// **'Shared tap'**
  String get waterSharedTap;

  /// No description provided for @waterNone.
  ///
  /// In en, this message translates to:
  /// **'No DAWASA water'**
  String get waterNone;

  /// No description provided for @waterOther.
  ///
  /// In en, this message translates to:
  /// **'Other source'**
  String get waterOther;

  /// No description provided for @scoutFieldLandmark.
  ///
  /// In en, this message translates to:
  /// **'Nearby landmark'**
  String get scoutFieldLandmark;

  /// No description provided for @scoutRequired.
  ///
  /// In en, this message translates to:
  /// **'Required'**
  String get scoutRequired;

  /// No description provided for @scoutRentRange.
  ///
  /// In en, this message translates to:
  /// **'Enter a whole amount from 10,000 to 10,000,000'**
  String get scoutRentRange;

  /// No description provided for @scoutNeedVideo.
  ///
  /// In en, this message translates to:
  /// **'Record at least one walkthrough video first.'**
  String get scoutNeedVideo;

  /// No description provided for @scoutSubmitVisit.
  ///
  /// In en, this message translates to:
  /// **'Submit visit'**
  String get scoutSubmitVisit;

  /// No description provided for @scoutQueued.
  ///
  /// In en, this message translates to:
  /// **'Saved. It uploads as soon as you\'re online.'**
  String get scoutQueued;

  /// No description provided for @errorConsentRequired.
  ///
  /// In en, this message translates to:
  /// **'Record the landlord\'s consent before submitting.'**
  String get errorConsentRequired;

  /// No description provided for @errorMismatchExplanation.
  ///
  /// In en, this message translates to:
  /// **'You were far from the pin. Add an explanation when recording, then submit again.'**
  String get errorMismatchExplanation;

  /// No description provided for @errorVideoRequired.
  ///
  /// In en, this message translates to:
  /// **'Record at least one walkthrough video.'**
  String get errorVideoRequired;

  /// No description provided for @scoutConsentExplain.
  ///
  /// In en, this message translates to:
  /// **'Ask the landlord to agree to the listing. They get an SMS with a code. By reading the code to you, they agree that the room is listed on Digital Dalali. Their phone number and exact address stay private.'**
  String get scoutConsentExplain;

  /// No description provided for @scoutConsentSendCode.
  ///
  /// In en, this message translates to:
  /// **'Send consent code'**
  String get scoutConsentSendCode;

  /// No description provided for @scoutConsentCodeSent.
  ///
  /// In en, this message translates to:
  /// **'Code sent to {phone}. Ask the landlord to read it to you.'**
  String scoutConsentCodeSent(String phone);

  /// No description provided for @scoutConsentCodeLabel.
  ///
  /// In en, this message translates to:
  /// **'Consent code'**
  String get scoutConsentCodeLabel;

  /// No description provided for @scoutConsentReceived.
  ///
  /// In en, this message translates to:
  /// **'Consent received'**
  String get scoutConsentReceived;

  /// No description provided for @scoutConsentReceivedSms.
  ///
  /// In en, this message translates to:
  /// **'Confirmed by SMS code'**
  String get scoutConsentReceivedSms;

  /// No description provided for @scoutConsentManualPending.
  ///
  /// In en, this message translates to:
  /// **'Manual consent: signed slip photographed. Staff will check it.'**
  String get scoutConsentManualPending;

  /// No description provided for @scoutConsentManual.
  ///
  /// In en, this message translates to:
  /// **'Manual consent (paper slip)'**
  String get scoutConsentManual;

  /// No description provided for @scoutConsentManualHint.
  ///
  /// In en, this message translates to:
  /// **'Only when the landlord\'s phone can\'t get the SMS: photograph the signed consent slip.'**
  String get scoutConsentManualHint;

  /// No description provided for @scoutConsentNeedsConnection.
  ///
  /// In en, this message translates to:
  /// **'Sending a code needs a connection. Without data, use manual consent.'**
  String get scoutConsentNeedsConnection;

  /// No description provided for @scoutSlipTitle.
  ///
  /// In en, this message translates to:
  /// **'Consent slip'**
  String get scoutSlipTitle;

  /// No description provided for @scoutSlipInstructions.
  ///
  /// In en, this message translates to:
  /// **'Lay the signed slip flat in good light so the name and signature can be read.'**
  String get scoutSlipInstructions;

  /// No description provided for @scoutSlipPhotograph.
  ///
  /// In en, this message translates to:
  /// **'Photograph slip'**
  String get scoutSlipPhotograph;

  /// No description provided for @scoutSlipRetake.
  ///
  /// In en, this message translates to:
  /// **'Retake'**
  String get scoutSlipRetake;

  /// No description provided for @scoutSlipRemove.
  ///
  /// In en, this message translates to:
  /// **'Remove'**
  String get scoutSlipRemove;

  /// No description provided for @errorConsentRecorded.
  ///
  /// In en, this message translates to:
  /// **'Consent for this request is already recorded.'**
  String get errorConsentRecorded;

  /// No description provided for @earningsTitle.
  ///
  /// In en, this message translates to:
  /// **'My earnings'**
  String get earningsTitle;

  /// No description provided for @earningsPendingTotal.
  ///
  /// In en, this message translates to:
  /// **'Pending'**
  String get earningsPendingTotal;

  /// No description provided for @earningsPaidTotal.
  ///
  /// In en, this message translates to:
  /// **'Paid'**
  String get earningsPaidTotal;

  /// No description provided for @earningsEmpty.
  ///
  /// In en, this message translates to:
  /// **'No earnings yet. You earn a payment for every listing staff approve from your visits.'**
  String get earningsEmpty;

  /// No description provided for @payoutStatusPending.
  ///
  /// In en, this message translates to:
  /// **'Pending'**
  String get payoutStatusPending;

  /// No description provided for @payoutStatusPaid.
  ///
  /// In en, this message translates to:
  /// **'Paid'**
  String get payoutStatusPaid;

  /// No description provided for @earningsApprovedOn.
  ///
  /// In en, this message translates to:
  /// **'Approved {date}'**
  String earningsApprovedOn(String date);

  /// No description provided for @earningsPaidOn.
  ///
  /// In en, this message translates to:
  /// **'Paid {date}'**
  String earningsPaidOn(String date);

  /// No description provided for @viewingBook.
  ///
  /// In en, this message translates to:
  /// **'Book a viewing'**
  String get viewingBook;

  /// No description provided for @viewingPickTitle.
  ///
  /// In en, this message translates to:
  /// **'Choose a viewing time'**
  String get viewingPickTitle;

  /// No description provided for @viewingTimesNote.
  ///
  /// In en, this message translates to:
  /// **'Times are Dar es Salaam time. A refundable deposit holds your time.'**
  String get viewingTimesNote;

  /// No description provided for @viewingNoSlots.
  ///
  /// In en, this message translates to:
  /// **'No viewing times are available right now. Check again later.'**
  String get viewingNoSlots;

  /// No description provided for @viewingPickSlot.
  ///
  /// In en, this message translates to:
  /// **'Pick a time'**
  String get viewingPickSlot;

  /// No description provided for @viewingConfirm.
  ///
  /// In en, this message translates to:
  /// **'Book {when}'**
  String viewingConfirm(String when);

  /// No description provided for @viewingBookedTitle.
  ///
  /// In en, this message translates to:
  /// **'Viewing booked'**
  String get viewingBookedTitle;

  /// No description provided for @viewingBookedBody.
  ///
  /// In en, this message translates to:
  /// **'We\'ve told the landlord to expect you on {when}. You\'ll get an SMS reminder before the viewing.'**
  String viewingBookedBody(String when);

  /// No description provided for @myViewingsTitle.
  ///
  /// In en, this message translates to:
  /// **'My viewings'**
  String get myViewingsTitle;

  /// No description provided for @myViewingsUpcoming.
  ///
  /// In en, this message translates to:
  /// **'Upcoming'**
  String get myViewingsUpcoming;

  /// No description provided for @myViewingsPast.
  ///
  /// In en, this message translates to:
  /// **'Past'**
  String get myViewingsPast;

  /// No description provided for @myViewingsEmpty.
  ///
  /// In en, this message translates to:
  /// **'No viewings yet. Open a room and tap “Book a viewing”.'**
  String get myViewingsEmpty;

  /// No description provided for @viewingStatusConfirmed.
  ///
  /// In en, this message translates to:
  /// **'Confirmed'**
  String get viewingStatusConfirmed;

  /// No description provided for @viewingStatusCancelled.
  ///
  /// In en, this message translates to:
  /// **'Cancelled'**
  String get viewingStatusCancelled;

  /// No description provided for @viewingStatusCancelledStaff.
  ///
  /// In en, this message translates to:
  /// **'Cancelled by Dalali'**
  String get viewingStatusCancelledStaff;

  /// No description provided for @viewingStatusAttended.
  ///
  /// In en, this message translates to:
  /// **'Attended'**
  String get viewingStatusAttended;

  /// No description provided for @viewingStatusNoShow.
  ///
  /// In en, this message translates to:
  /// **'Missed'**
  String get viewingStatusNoShow;

  /// No description provided for @viewingCancel.
  ///
  /// In en, this message translates to:
  /// **'Cancel viewing'**
  String get viewingCancel;

  /// No description provided for @viewingCancelConfirm.
  ///
  /// In en, this message translates to:
  /// **'Cancel this viewing? The landlord will be told.'**
  String get viewingCancelConfirm;

  /// No description provided for @viewingKeep.
  ///
  /// In en, this message translates to:
  /// **'Keep it'**
  String get viewingKeep;

  /// No description provided for @viewingCancelled.
  ///
  /// In en, this message translates to:
  /// **'Viewing cancelled.'**
  String get viewingCancelled;

  /// No description provided for @viewingLateChange.
  ///
  /// In en, this message translates to:
  /// **'It\'s too close to the viewing to cancel in the app. Please contact support.'**
  String get viewingLateChange;

  /// No description provided for @viewingExactLocation.
  ///
  /// In en, this message translates to:
  /// **'Exact location'**
  String get viewingExactLocation;

  /// No description provided for @viewingLocationLater.
  ///
  /// In en, this message translates to:
  /// **'The exact location appears here on the day of your viewing.'**
  String get viewingLocationLater;

  /// No description provided for @viewingOpenListing.
  ///
  /// In en, this message translates to:
  /// **'View room'**
  String get viewingOpenListing;

  /// No description provided for @viewingNameTitle.
  ///
  /// In en, this message translates to:
  /// **'Your name'**
  String get viewingNameTitle;

  /// No description provided for @viewingNameBody.
  ///
  /// In en, this message translates to:
  /// **'The landlord sees your name so they know who is coming. Your phone number stays private.'**
  String get viewingNameBody;

  /// No description provided for @viewingNameLabel.
  ///
  /// In en, this message translates to:
  /// **'Full name'**
  String get viewingNameLabel;

  /// No description provided for @viewingNameSave.
  ///
  /// In en, this message translates to:
  /// **'Continue'**
  String get viewingNameSave;

  /// No description provided for @viewingNameRequired.
  ///
  /// In en, this message translates to:
  /// **'Enter your full name to book a viewing.'**
  String get viewingNameRequired;

  /// No description provided for @errorSlotTaken.
  ///
  /// In en, this message translates to:
  /// **'Someone just booked that time. Pick another one.'**
  String get errorSlotTaken;

  /// No description provided for @errorSlotUnavailable.
  ///
  /// In en, this message translates to:
  /// **'That time is no longer available. Pick another one.'**
  String get errorSlotUnavailable;

  /// No description provided for @errorOverlappingBooking.
  ///
  /// In en, this message translates to:
  /// **'You already have a viewing at that time.'**
  String get errorOverlappingBooking;

  /// No description provided for @errorListingAlreadyBooked.
  ///
  /// In en, this message translates to:
  /// **'You already have an upcoming viewing for this room.'**
  String get errorListingAlreadyBooked;

  /// No description provided for @errorTooManyBookings.
  ///
  /// In en, this message translates to:
  /// **'You have too many upcoming viewings. Cancel one first.'**
  String get errorTooManyBookings;

  /// No description provided for @errorNotCancellable.
  ///
  /// In en, this message translates to:
  /// **'This viewing can no longer be cancelled.'**
  String get errorNotCancellable;

  /// No description provided for @payTitle.
  ///
  /// In en, this message translates to:
  /// **'Pay the viewing deposit'**
  String get payTitle;

  /// No description provided for @payAmount.
  ///
  /// In en, this message translates to:
  /// **'Deposit: {amount}'**
  String payAmount(String amount);

  /// No description provided for @payRules.
  ///
  /// In en, this message translates to:
  /// **'You get it back if you cancel in time or attend. It counts toward rent if you take the room. You lose it if you don\'t show up.'**
  String get payRules;

  /// No description provided for @payWallet.
  ///
  /// In en, this message translates to:
  /// **'Pay with'**
  String get payWallet;

  /// No description provided for @payPhone.
  ///
  /// In en, this message translates to:
  /// **'Phone number to pay from'**
  String get payPhone;

  /// No description provided for @payPhoneInvalid.
  ///
  /// In en, this message translates to:
  /// **'Enter a Tanzanian mobile number.'**
  String get payPhoneInvalid;

  /// No description provided for @paySubmit.
  ///
  /// In en, this message translates to:
  /// **'Pay {amount}'**
  String paySubmit(String amount);

  /// No description provided for @walletMpesa.
  ///
  /// In en, this message translates to:
  /// **'M-Pesa'**
  String get walletMpesa;

  /// No description provided for @walletAirtel.
  ///
  /// In en, this message translates to:
  /// **'Airtel Money'**
  String get walletAirtel;

  /// No description provided for @walletMixx.
  ///
  /// In en, this message translates to:
  /// **'Mixx by Yas'**
  String get walletMixx;

  /// No description provided for @paymentWaitTitle.
  ///
  /// In en, this message translates to:
  /// **'Confirm the payment'**
  String get paymentWaitTitle;

  /// No description provided for @paymentWaitBody.
  ///
  /// In en, this message translates to:
  /// **'Check your phone and enter your PIN to pay {amount}. We hold the time for you until then.'**
  String paymentWaitBody(String amount);

  /// No description provided for @paymentWaitCountdown.
  ///
  /// In en, this message translates to:
  /// **'Time left: {time}'**
  String paymentWaitCountdown(String time);

  /// No description provided for @paymentFailedTitle.
  ///
  /// In en, this message translates to:
  /// **'Payment not completed'**
  String get paymentFailedTitle;

  /// No description provided for @paymentFailedBody.
  ///
  /// In en, this message translates to:
  /// **'The viewing was not booked and no money was taken.'**
  String get paymentFailedBody;

  /// No description provided for @paymentPickAnother.
  ///
  /// In en, this message translates to:
  /// **'Pick another time'**
  String get paymentPickAnother;

  /// No description provided for @viewingStatusAwaitingPayment.
  ///
  /// In en, this message translates to:
  /// **'Awaiting payment'**
  String get viewingStatusAwaitingPayment;

  /// No description provided for @viewingStatusExpired.
  ///
  /// In en, this message translates to:
  /// **'Not paid'**
  String get viewingStatusExpired;

  /// No description provided for @errorPaymentInProgress.
  ///
  /// In en, this message translates to:
  /// **'Finish or cancel your other deposit payment first.'**
  String get errorPaymentInProgress;

  /// No description provided for @errorPaymentUnavailable.
  ///
  /// In en, this message translates to:
  /// **'The payment service is unavailable. Please try again shortly.'**
  String get errorPaymentUnavailable;

  /// No description provided for @errorInvalidPhone.
  ///
  /// In en, this message translates to:
  /// **'Enter a valid Tanzanian mobile number to pay from.'**
  String get errorInvalidPhone;

  /// No description provided for @depositStatusAwaitingPayment.
  ///
  /// In en, this message translates to:
  /// **'Deposit: awaiting payment'**
  String get depositStatusAwaitingPayment;

  /// No description provided for @depositStatusPaymentFailed.
  ///
  /// In en, this message translates to:
  /// **'Deposit: not paid'**
  String get depositStatusPaymentFailed;

  /// No description provided for @depositStatusHeld.
  ///
  /// In en, this message translates to:
  /// **'Deposit held'**
  String get depositStatusHeld;

  /// No description provided for @depositStatusRefundInProgress.
  ///
  /// In en, this message translates to:
  /// **'Refund in progress'**
  String get depositStatusRefundInProgress;

  /// No description provided for @depositStatusRefunded.
  ///
  /// In en, this message translates to:
  /// **'Deposit refunded'**
  String get depositStatusRefunded;

  /// No description provided for @depositStatusForfeited.
  ///
  /// In en, this message translates to:
  /// **'Deposit lost'**
  String get depositStatusForfeited;

  /// No description provided for @depositStatusCredited.
  ///
  /// In en, this message translates to:
  /// **'Credited to rent'**
  String get depositStatusCredited;

  /// No description provided for @depositHeldAmount.
  ///
  /// In en, this message translates to:
  /// **'Deposit held: {amount}'**
  String depositHeldAmount(String amount);

  /// No description provided for @depositRuleCancel.
  ///
  /// In en, this message translates to:
  /// **'Cancel now and you get the full deposit back.'**
  String get depositRuleCancel;

  /// No description provided for @depositRuleAttend.
  ///
  /// In en, this message translates to:
  /// **'Attend the viewing to get your deposit back. If you don\'t show up, you lose it.'**
  String get depositRuleAttend;

  /// No description provided for @depositsTitle.
  ///
  /// In en, this message translates to:
  /// **'Deposits'**
  String get depositsTitle;

  /// No description provided for @depositsEmpty.
  ///
  /// In en, this message translates to:
  /// **'No deposits yet. You pay one when you book a viewing.'**
  String get depositsEmpty;

  /// No description provided for @depositsCreditTotal.
  ///
  /// In en, this message translates to:
  /// **'Rent credit: {amount}'**
  String depositsCreditTotal(String amount);

  /// No description provided for @depositPaidFrom.
  ///
  /// In en, this message translates to:
  /// **'{wallet} {phone}'**
  String depositPaidFrom(String wallet, String phone);

  /// No description provided for @takeRoom.
  ///
  /// In en, this message translates to:
  /// **'Take this room'**
  String get takeRoom;

  /// No description provided for @viewMyDeal.
  ///
  /// In en, this message translates to:
  /// **'View my deal'**
  String get viewMyDeal;

  /// No description provided for @dealTitle.
  ///
  /// In en, this message translates to:
  /// **'My deal'**
  String get dealTitle;

  /// No description provided for @dealRequestedTitle.
  ///
  /// In en, this message translates to:
  /// **'Waiting for the offer'**
  String get dealRequestedTitle;

  /// No description provided for @dealRequestedBody.
  ///
  /// In en, this message translates to:
  /// **'We are agreeing the terms with the landlord. You will get an SMS when your offer is ready.'**
  String get dealRequestedBody;

  /// No description provided for @dealMonthlyRent.
  ///
  /// In en, this message translates to:
  /// **'Monthly rent'**
  String get dealMonthlyRent;

  /// No description provided for @dealRentTotal.
  ///
  /// In en, this message translates to:
  /// **'Rent for {months} months'**
  String dealRentTotal(String months);

  /// No description provided for @dealCommission.
  ///
  /// In en, this message translates to:
  /// **'Service fee'**
  String get dealCommission;

  /// No description provided for @dealCredit.
  ///
  /// In en, this message translates to:
  /// **'Rent credit'**
  String get dealCredit;

  /// No description provided for @dealTotal.
  ///
  /// In en, this message translates to:
  /// **'Total to pay'**
  String get dealTotal;

  /// No description provided for @dealMoveIn.
  ///
  /// In en, this message translates to:
  /// **'Move-in date: {date}'**
  String dealMoveIn(String date);

  /// No description provided for @dealOfferExpires.
  ///
  /// In en, this message translates to:
  /// **'Sign and pay by {when}'**
  String dealOfferExpires(String when);

  /// No description provided for @dealReadAndSign.
  ///
  /// In en, this message translates to:
  /// **'Read and sign'**
  String get dealReadAndSign;

  /// No description provided for @dealPay.
  ///
  /// In en, this message translates to:
  /// **'Pay {amount}'**
  String dealPay(String amount);

  /// No description provided for @dealSignedByYou.
  ///
  /// In en, this message translates to:
  /// **'You signed the lease. Pay now to hold the room.'**
  String get dealSignedByYou;

  /// No description provided for @dealPaymentPending.
  ///
  /// In en, this message translates to:
  /// **'Your payment is being processed.'**
  String get dealPaymentPending;

  /// No description provided for @dealPaymentContinue.
  ///
  /// In en, this message translates to:
  /// **'See payment'**
  String get dealPaymentContinue;

  /// No description provided for @dealPaidTitle.
  ///
  /// In en, this message translates to:
  /// **'Waiting for the landlord to sign'**
  String get dealPaidTitle;

  /// No description provided for @dealPaidBody.
  ///
  /// In en, this message translates to:
  /// **'The landlord signs by {when}. If they don\'t, you get all your money back.'**
  String dealPaidBody(String when);

  /// No description provided for @dealPaidBodyLender.
  ///
  /// In en, this message translates to:
  /// **'The landlord signs by {when}. If they don\'t, we return all the money to {lender}.'**
  String dealPaidBodyLender(String when, String lender);

  /// No description provided for @dealClosedTitle.
  ///
  /// In en, this message translates to:
  /// **'The room is yours'**
  String get dealClosedTitle;

  /// No description provided for @dealReference.
  ///
  /// In en, this message translates to:
  /// **'Reference: {reference}'**
  String dealReference(String reference);

  /// No description provided for @dealAmountPaid.
  ///
  /// In en, this message translates to:
  /// **'Paid: {amount}'**
  String dealAmountPaid(String amount);

  /// No description provided for @dealOpenLease.
  ///
  /// In en, this message translates to:
  /// **'Open lease'**
  String get dealOpenLease;

  /// No description provided for @dealExpiredTitle.
  ///
  /// In en, this message translates to:
  /// **'The offer expired'**
  String get dealExpiredTitle;

  /// No description provided for @dealCancelledTitle.
  ///
  /// In en, this message translates to:
  /// **'The deal was cancelled'**
  String get dealCancelledTitle;

  /// No description provided for @dealRefundInProgress.
  ///
  /// In en, this message translates to:
  /// **'Refund in progress: {amount}'**
  String dealRefundInProgress(String amount);

  /// No description provided for @dealRefunded.
  ///
  /// In en, this message translates to:
  /// **'Refunded: {amount}'**
  String dealRefunded(String amount);

  /// No description provided for @dealStatusRequested.
  ///
  /// In en, this message translates to:
  /// **'Requested'**
  String get dealStatusRequested;

  /// No description provided for @dealStatusOffered.
  ///
  /// In en, this message translates to:
  /// **'Offer ready'**
  String get dealStatusOffered;

  /// No description provided for @dealStatusTenantSigned.
  ///
  /// In en, this message translates to:
  /// **'Signed by you'**
  String get dealStatusTenantSigned;

  /// No description provided for @dealStatusPaid.
  ///
  /// In en, this message translates to:
  /// **'Paid'**
  String get dealStatusPaid;

  /// No description provided for @dealStatusSigned.
  ///
  /// In en, this message translates to:
  /// **'Signed'**
  String get dealStatusSigned;

  /// No description provided for @dealStatusClosed.
  ///
  /// In en, this message translates to:
  /// **'Closed'**
  String get dealStatusClosed;

  /// No description provided for @dealStatusExpired.
  ///
  /// In en, this message translates to:
  /// **'Expired'**
  String get dealStatusExpired;

  /// No description provided for @dealStatusCancelled.
  ///
  /// In en, this message translates to:
  /// **'Cancelled'**
  String get dealStatusCancelled;

  /// No description provided for @dealPayTitle.
  ///
  /// In en, this message translates to:
  /// **'Pay for the room'**
  String get dealPayTitle;

  /// No description provided for @dealPayMethod.
  ///
  /// In en, this message translates to:
  /// **'Pay with'**
  String get dealPayMethod;

  /// No description provided for @dealPayBank.
  ///
  /// In en, this message translates to:
  /// **'Bank transfer'**
  String get dealPayBank;

  /// No description provided for @dealWaitTitle.
  ///
  /// In en, this message translates to:
  /// **'Waiting for payment'**
  String get dealWaitTitle;

  /// No description provided for @dealWaitWalletBody.
  ///
  /// In en, this message translates to:
  /// **'Check your phone and enter your PIN to pay {amount}.'**
  String dealWaitWalletBody(String amount);

  /// No description provided for @dealWaitBankBody.
  ///
  /// In en, this message translates to:
  /// **'Transfer {amount} to this account. Use the reference exactly so we can match your payment.'**
  String dealWaitBankBody(String amount);

  /// No description provided for @dealBankName.
  ///
  /// In en, this message translates to:
  /// **'Bank'**
  String get dealBankName;

  /// No description provided for @dealBankAccountName.
  ///
  /// In en, this message translates to:
  /// **'Account name'**
  String get dealBankAccountName;

  /// No description provided for @dealBankAccountNumber.
  ///
  /// In en, this message translates to:
  /// **'Account number'**
  String get dealBankAccountNumber;

  /// No description provided for @dealBankReference.
  ///
  /// In en, this message translates to:
  /// **'Reference'**
  String get dealBankReference;

  /// No description provided for @dealCopied.
  ///
  /// In en, this message translates to:
  /// **'Copied'**
  String get dealCopied;

  /// No description provided for @dealPaymentFailed.
  ///
  /// In en, this message translates to:
  /// **'The payment did not go through. No money was taken.'**
  String get dealPaymentFailed;

  /// No description provided for @leaseTitle.
  ///
  /// In en, this message translates to:
  /// **'Lease'**
  String get leaseTitle;

  /// No description provided for @leaseScrollToSign.
  ///
  /// In en, this message translates to:
  /// **'Read to the end to sign'**
  String get leaseScrollToSign;

  /// No description provided for @leaseSign.
  ///
  /// In en, this message translates to:
  /// **'Sign'**
  String get leaseSign;

  /// No description provided for @signNidaLabel.
  ///
  /// In en, this message translates to:
  /// **'NIDA number'**
  String get signNidaLabel;

  /// No description provided for @signNidaHelp.
  ///
  /// In en, this message translates to:
  /// **'The 20 digits on your national ID'**
  String get signNidaHelp;

  /// No description provided for @signCheckNida.
  ///
  /// In en, this message translates to:
  /// **'Check NIDA'**
  String get signCheckNida;

  /// No description provided for @signVerifiedAs.
  ///
  /// In en, this message translates to:
  /// **'NIDA confirmed: {name}. We sent you a code by SMS.'**
  String signVerifiedAs(String name);

  /// No description provided for @signCodeLabel.
  ///
  /// In en, this message translates to:
  /// **'6-digit code'**
  String get signCodeLabel;

  /// No description provided for @signSubmit.
  ///
  /// In en, this message translates to:
  /// **'Sign the lease'**
  String get signSubmit;

  /// No description provided for @signDone.
  ///
  /// In en, this message translates to:
  /// **'You signed the lease'**
  String get signDone;

  /// No description provided for @myHomeTitle.
  ///
  /// In en, this message translates to:
  /// **'My home'**
  String get myHomeTitle;

  /// No description provided for @myHomeEmpty.
  ///
  /// In en, this message translates to:
  /// **'No deals yet. After a viewing, tap \"Take this room\".'**
  String get myHomeEmpty;

  /// No description provided for @dealNotFound.
  ///
  /// In en, this message translates to:
  /// **'This deal was not found.'**
  String get dealNotFound;

  /// No description provided for @errorNotAttended.
  ///
  /// In en, this message translates to:
  /// **'You can take a room after you attend its viewing.'**
  String get errorNotAttended;

  /// No description provided for @errorDealExists.
  ///
  /// In en, this message translates to:
  /// **'You already have an open deal for this room.'**
  String get errorDealExists;

  /// No description provided for @errorOfferExpired.
  ///
  /// In en, this message translates to:
  /// **'This offer has expired.'**
  String get errorOfferExpired;

  /// No description provided for @errorDealState.
  ///
  /// In en, this message translates to:
  /// **'This can\'t be done now. Pull down to refresh.'**
  String get errorDealState;

  /// No description provided for @errorNotSigned.
  ///
  /// In en, this message translates to:
  /// **'Sign the lease before you pay.'**
  String get errorNotSigned;

  /// No description provided for @errorInvalidNida.
  ///
  /// In en, this message translates to:
  /// **'Enter the 20-digit NIDA number.'**
  String get errorInvalidNida;

  /// No description provided for @errorNidaNotFound.
  ///
  /// In en, this message translates to:
  /// **'That NIDA number was not found.'**
  String get errorNidaNotFound;

  /// No description provided for @errorNidaMismatch.
  ///
  /// In en, this message translates to:
  /// **'The name on this NIDA doesn\'t match the name on your account.'**
  String get errorNidaMismatch;

  /// No description provided for @errorIdentityUnavailable.
  ///
  /// In en, this message translates to:
  /// **'NIDA checks are unavailable. Please try again shortly.'**
  String get errorIdentityUnavailable;

  /// No description provided for @errorNameRequired.
  ///
  /// In en, this message translates to:
  /// **'Add your full name before signing.'**
  String get errorNameRequired;

  /// No description provided for @errorNotVerified.
  ///
  /// In en, this message translates to:
  /// **'Check your NIDA number first.'**
  String get errorNotVerified;

  /// No description provided for @signLoading.
  ///
  /// In en, this message translates to:
  /// **'Opening the room…'**
  String get signLoading;

  /// No description provided for @signUnavailableTitle.
  ///
  /// In en, this message translates to:
  /// **'This room is no longer available'**
  String get signUnavailableTitle;

  /// No description provided for @signUnavailableBody.
  ///
  /// In en, this message translates to:
  /// **'It has been rented or taken off the app. These verified rooms are nearby:'**
  String get signUnavailableBody;

  /// No description provided for @signUnavailableNone.
  ///
  /// In en, this message translates to:
  /// **'It has been rented or taken off the app.'**
  String get signUnavailableNone;

  /// No description provided for @signRevokedTitle.
  ///
  /// In en, this message translates to:
  /// **'This sign is no longer active'**
  String get signRevokedTitle;

  /// No description provided for @signNotFoundTitle.
  ///
  /// In en, this message translates to:
  /// **'We couldn\'t find this sign'**
  String get signNotFoundTitle;

  /// No description provided for @signBrowseRooms.
  ///
  /// In en, this message translates to:
  /// **'Browse rooms'**
  String get signBrowseRooms;

  /// No description provided for @rentTitle.
  ///
  /// In en, this message translates to:
  /// **'Rent'**
  String get rentTitle;

  /// No description provided for @rentNextDue.
  ///
  /// In en, this message translates to:
  /// **'Next rent: {amount} on {date}'**
  String rentNextDue(String amount, String date);

  /// No description provided for @rentDueInDays.
  ///
  /// In en, this message translates to:
  /// **'{days, plural, =1{Due tomorrow} other{Due in {days} days}}'**
  String rentDueInDays(int days);

  /// No description provided for @rentDueToday.
  ///
  /// In en, this message translates to:
  /// **'Due today'**
  String get rentDueToday;

  /// No description provided for @rentDaysLate.
  ///
  /// In en, this message translates to:
  /// **'{days, plural, =1{1 day late} other{{days} days late}}'**
  String rentDaysLate(int days);

  /// No description provided for @rentAllPaid.
  ///
  /// In en, this message translates to:
  /// **'All rent is paid. Nothing is due right now.'**
  String get rentAllPaid;

  /// No description provided for @rentPay.
  ///
  /// In en, this message translates to:
  /// **'Pay rent'**
  String get rentPay;

  /// No description provided for @rentPayTitle.
  ///
  /// In en, this message translates to:
  /// **'Pay rent'**
  String get rentPayTitle;

  /// No description provided for @rentStatusActive.
  ///
  /// In en, this message translates to:
  /// **'Collecting'**
  String get rentStatusActive;

  /// No description provided for @rentStatusPaused.
  ///
  /// In en, this message translates to:
  /// **'Paused'**
  String get rentStatusPaused;

  /// No description provided for @rentStatusEnded.
  ///
  /// In en, this message translates to:
  /// **'Ended'**
  String get rentStatusEnded;

  /// No description provided for @rentPausedNote.
  ///
  /// In en, this message translates to:
  /// **'Rent collection is paused. You can\'t pay in the app for now.'**
  String get rentPausedNote;

  /// No description provided for @rentEndedNote.
  ///
  /// In en, this message translates to:
  /// **'Rent collection has ended.'**
  String get rentEndedNote;

  /// No description provided for @rentHistory.
  ///
  /// In en, this message translates to:
  /// **'Past months'**
  String get rentHistory;

  /// No description provided for @rentHistoryEmpty.
  ///
  /// In en, this message translates to:
  /// **'No past months yet.'**
  String get rentHistoryEmpty;

  /// No description provided for @rentMonthPaid.
  ///
  /// In en, this message translates to:
  /// **'Paid {date}'**
  String rentMonthPaid(String date);

  /// No description provided for @rentMonthPaidOutside.
  ///
  /// In en, this message translates to:
  /// **'Paid outside the app'**
  String get rentMonthPaidOutside;

  /// No description provided for @rentMonthCancelled.
  ///
  /// In en, this message translates to:
  /// **'Cancelled'**
  String get rentMonthCancelled;

  /// No description provided for @rentMonthOpen.
  ///
  /// In en, this message translates to:
  /// **'Not paid'**
  String get rentMonthOpen;

  /// No description provided for @rentWaitTitle.
  ///
  /// In en, this message translates to:
  /// **'Waiting for payment'**
  String get rentWaitTitle;

  /// No description provided for @rentPaidTitle.
  ///
  /// In en, this message translates to:
  /// **'Rent paid'**
  String get rentPaidTitle;

  /// No description provided for @rentPaidSnack.
  ///
  /// In en, this message translates to:
  /// **'Rent paid. Thank you!'**
  String get rentPaidSnack;

  /// No description provided for @rentPaymentFailed.
  ///
  /// In en, this message translates to:
  /// **'The payment did not go through. Any money taken is being refunded.'**
  String get rentPaymentFailed;

  /// No description provided for @errorNotOldest.
  ///
  /// In en, this message translates to:
  /// **'Pay the oldest unpaid month first.'**
  String get errorNotOldest;

  /// No description provided for @errorTooEarly.
  ///
  /// In en, this message translates to:
  /// **'This month can\'t be paid yet.'**
  String get errorTooEarly;

  /// No description provided for @errorRentPaused.
  ///
  /// In en, this message translates to:
  /// **'Rent collection is paused for this home.'**
  String get errorRentPaused;

  /// No description provided for @errorNotPayable.
  ///
  /// In en, this message translates to:
  /// **'This month can\'t be paid.'**
  String get errorNotPayable;

  /// No description provided for @errorPaymentPending.
  ///
  /// In en, this message translates to:
  /// **'A payment for this month is already in progress.'**
  String get errorPaymentPending;

  /// No description provided for @servicesTitle.
  ///
  /// In en, this message translates to:
  /// **'Services'**
  String get servicesTitle;

  /// No description provided for @billFee.
  ///
  /// In en, this message translates to:
  /// **'Service fee'**
  String get billFee;

  /// No description provided for @billAmount.
  ///
  /// In en, this message translates to:
  /// **'Amount'**
  String get billAmount;

  /// No description provided for @billTotal.
  ///
  /// In en, this message translates to:
  /// **'Total'**
  String get billTotal;

  /// No description provided for @statusProcessing.
  ///
  /// In en, this message translates to:
  /// **'Processing'**
  String get statusProcessing;

  /// No description provided for @statusRefundInProgress.
  ///
  /// In en, this message translates to:
  /// **'Refund in progress'**
  String get statusRefundInProgress;

  /// No description provided for @statusRefunded.
  ///
  /// In en, this message translates to:
  /// **'Refunded'**
  String get statusRefunded;

  /// No description provided for @statusAwaitingPayment.
  ///
  /// In en, this message translates to:
  /// **'Waiting for payment'**
  String get statusAwaitingPayment;

  /// No description provided for @statusPaymentFailed.
  ///
  /// In en, this message translates to:
  /// **'Payment failed'**
  String get statusPaymentFailed;

  /// No description provided for @statusDelivered.
  ///
  /// In en, this message translates to:
  /// **'Done'**
  String get statusDelivered;

  /// No description provided for @servicesBillPayTitle.
  ///
  /// In en, this message translates to:
  /// **'LUKU and water bills'**
  String get servicesBillPayTitle;

  /// No description provided for @servicesBillPayBody.
  ///
  /// In en, this message translates to:
  /// **'Buy electricity tokens or pay your DAWASA bill with mobile money.'**
  String get servicesBillPayBody;

  /// No description provided for @servicesBillHistory.
  ///
  /// In en, this message translates to:
  /// **'My bill payments'**
  String get servicesBillHistory;

  /// No description provided for @billPayTitle.
  ///
  /// In en, this message translates to:
  /// **'Pay a bill'**
  String get billPayTitle;

  /// No description provided for @billKindLuku.
  ///
  /// In en, this message translates to:
  /// **'LUKU'**
  String get billKindLuku;

  /// No description provided for @billKindDawasa.
  ///
  /// In en, this message translates to:
  /// **'DAWASA water'**
  String get billKindDawasa;

  /// No description provided for @billMeterNumber.
  ///
  /// In en, this message translates to:
  /// **'Meter number'**
  String get billMeterNumber;

  /// No description provided for @billAccountNumber.
  ///
  /// In en, this message translates to:
  /// **'Account number'**
  String get billAccountNumber;

  /// No description provided for @billLookUp.
  ///
  /// In en, this message translates to:
  /// **'Look up'**
  String get billLookUp;

  /// No description provided for @billCustomer.
  ///
  /// In en, this message translates to:
  /// **'Name: {name}'**
  String billCustomer(String name);

  /// No description provided for @billOutstanding.
  ///
  /// In en, this message translates to:
  /// **'Bill due: {amount}'**
  String billOutstanding(String amount);

  /// No description provided for @billAmountRange.
  ///
  /// In en, this message translates to:
  /// **'From {min} to {max}'**
  String billAmountRange(String min, String max);

  /// No description provided for @billPayButton.
  ///
  /// In en, this message translates to:
  /// **'Pay {amount}'**
  String billPayButton(String amount);

  /// No description provided for @billPaySheetTitle.
  ///
  /// In en, this message translates to:
  /// **'Pay with mobile money'**
  String get billPaySheetTitle;

  /// No description provided for @billPayContinue.
  ///
  /// In en, this message translates to:
  /// **'Pay now'**
  String get billPayContinue;

  /// No description provided for @errorInvalidNumber.
  ///
  /// In en, this message translates to:
  /// **'Check the number and try again.'**
  String get errorInvalidNumber;

  /// No description provided for @errorAccountNotFound.
  ///
  /// In en, this message translates to:
  /// **'We couldn\'t find that meter or account.'**
  String get errorAccountNotFound;

  /// No description provided for @errorProviderUnavailable.
  ///
  /// In en, this message translates to:
  /// **'The bill service isn\'t responding. Please try again shortly.'**
  String get errorProviderUnavailable;

  /// No description provided for @errorAmountOutOfRange.
  ///
  /// In en, this message translates to:
  /// **'Enter an amount within the allowed range.'**
  String get errorAmountOutOfRange;

  /// No description provided for @errorNothingToPay.
  ///
  /// In en, this message translates to:
  /// **'This account has no bill to pay.'**
  String get errorNothingToPay;

  /// No description provided for @errorLimitReached.
  ///
  /// In en, this message translates to:
  /// **'You can save up to 10 numbers.'**
  String get errorLimitReached;

  /// No description provided for @errorDuplicateAccount.
  ///
  /// In en, this message translates to:
  /// **'This number is already saved.'**
  String get errorDuplicateAccount;

  /// No description provided for @errorBillPaymentPending.
  ///
  /// In en, this message translates to:
  /// **'A payment for this bill is already in progress.'**
  String get errorBillPaymentPending;

  /// No description provided for @errorBillNotPayable.
  ///
  /// In en, this message translates to:
  /// **'This bill can\'t be paid again.'**
  String get errorBillNotPayable;

  /// No description provided for @billWaitTitle.
  ///
  /// In en, this message translates to:
  /// **'Bill payment'**
  String get billWaitTitle;

  /// No description provided for @billWaitApprove.
  ///
  /// In en, this message translates to:
  /// **'Approve the payment of {amount} on your phone.'**
  String billWaitApprove(String amount);

  /// No description provided for @billProcessingBody.
  ///
  /// In en, this message translates to:
  /// **'Payment received. We\'re completing it with the provider.'**
  String get billProcessingBody;

  /// No description provided for @billTokenTitle.
  ///
  /// In en, this message translates to:
  /// **'Your LUKU token'**
  String get billTokenTitle;

  /// No description provided for @billUnits.
  ///
  /// In en, this message translates to:
  /// **'{units} units'**
  String billUnits(String units);

  /// No description provided for @billReceipt.
  ///
  /// In en, this message translates to:
  /// **'Receipt: {receipt}'**
  String billReceipt(String receipt);

  /// No description provided for @billDawasaPaid.
  ///
  /// In en, this message translates to:
  /// **'Water bill paid'**
  String get billDawasaPaid;

  /// No description provided for @billCopyToken.
  ///
  /// In en, this message translates to:
  /// **'Copy token'**
  String get billCopyToken;

  /// No description provided for @billTokenCopied.
  ///
  /// In en, this message translates to:
  /// **'Token copied'**
  String get billTokenCopied;

  /// No description provided for @billPaymentFailedBody.
  ///
  /// In en, this message translates to:
  /// **'The payment didn\'t go through. No money was taken.'**
  String get billPaymentFailedBody;

  /// No description provided for @billRefundInProgressBody.
  ///
  /// In en, this message translates to:
  /// **'We couldn\'t complete your purchase. Your {amount} is being refunded.'**
  String billRefundInProgressBody(String amount);

  /// No description provided for @billRefundedBody.
  ///
  /// In en, this message translates to:
  /// **'Your {amount} has been refunded to your wallet.'**
  String billRefundedBody(String amount);

  /// No description provided for @billSaveNumber.
  ///
  /// In en, this message translates to:
  /// **'Save this number'**
  String get billSaveNumber;

  /// No description provided for @billNickname.
  ///
  /// In en, this message translates to:
  /// **'Name, e.g. Nyumbani'**
  String get billNickname;

  /// No description provided for @billSave.
  ///
  /// In en, this message translates to:
  /// **'Save'**
  String get billSave;

  /// No description provided for @billNumberSaved.
  ///
  /// In en, this message translates to:
  /// **'Saved'**
  String get billNumberSaved;

  /// No description provided for @billPayAnother.
  ///
  /// In en, this message translates to:
  /// **'Pay another bill'**
  String get billPayAnother;

  /// No description provided for @billHistoryEmpty.
  ///
  /// In en, this message translates to:
  /// **'No bill payments yet.'**
  String get billHistoryEmpty;

  /// No description provided for @servicesMovingTitle.
  ///
  /// In en, this message translates to:
  /// **'Moving truck'**
  String get servicesMovingTitle;

  /// No description provided for @servicesMovingBody.
  ///
  /// In en, this message translates to:
  /// **'Book a Kirikuu or Canter, with helpers, to move your things.'**
  String get servicesMovingBody;

  /// No description provided for @servicesMyMoves.
  ///
  /// In en, this message translates to:
  /// **'My moves'**
  String get servicesMyMoves;

  /// No description provided for @moveRequestTitle.
  ///
  /// In en, this message translates to:
  /// **'Book a moving truck'**
  String get moveRequestTitle;

  /// No description provided for @moveSizeLabel.
  ///
  /// In en, this message translates to:
  /// **'Truck'**
  String get moveSizeLabel;

  /// No description provided for @moveSizeKirikuu.
  ///
  /// In en, this message translates to:
  /// **'Kirikuu'**
  String get moveSizeKirikuu;

  /// No description provided for @moveSizeKirikuuBody.
  ///
  /// In en, this message translates to:
  /// **'Small truck: a room\'s worth'**
  String get moveSizeKirikuuBody;

  /// No description provided for @moveSizeCanter.
  ///
  /// In en, this message translates to:
  /// **'Canter'**
  String get moveSizeCanter;

  /// No description provided for @moveSizeCanterBody.
  ///
  /// In en, this message translates to:
  /// **'Large truck: a house\'s worth'**
  String get moveSizeCanterBody;

  /// No description provided for @moveDateLabel.
  ///
  /// In en, this message translates to:
  /// **'Day'**
  String get moveDateLabel;

  /// No description provided for @moveDatePick.
  ///
  /// In en, this message translates to:
  /// **'Choose a day'**
  String get moveDatePick;

  /// No description provided for @moveWindowLabel.
  ///
  /// In en, this message translates to:
  /// **'Time'**
  String get moveWindowLabel;

  /// No description provided for @moveWindowMorning.
  ///
  /// In en, this message translates to:
  /// **'Morning'**
  String get moveWindowMorning;

  /// No description provided for @moveWindowMidday.
  ///
  /// In en, this message translates to:
  /// **'Midday'**
  String get moveWindowMidday;

  /// No description provided for @moveWindowAfternoon.
  ///
  /// In en, this message translates to:
  /// **'Afternoon'**
  String get moveWindowAfternoon;

  /// No description provided for @movePickupLabel.
  ///
  /// In en, this message translates to:
  /// **'Pickup point'**
  String get movePickupLabel;

  /// No description provided for @movePickupNote.
  ///
  /// In en, this message translates to:
  /// **'Directions at pickup, e.g. blue gate behind the mosque'**
  String get movePickupNote;

  /// No description provided for @moveDestinationLabel.
  ///
  /// In en, this message translates to:
  /// **'Destination'**
  String get moveDestinationLabel;

  /// No description provided for @moveDestinationPrefilled.
  ///
  /// In en, this message translates to:
  /// **'Your new home is filled in. Move the map to change it.'**
  String get moveDestinationPrefilled;

  /// No description provided for @moveDestinationNote.
  ///
  /// In en, this message translates to:
  /// **'Directions at the destination'**
  String get moveDestinationNote;

  /// No description provided for @moveHelpersLabel.
  ///
  /// In en, this message translates to:
  /// **'Helpers'**
  String get moveHelpersLabel;

  /// No description provided for @moveTenantNote.
  ///
  /// In en, this message translates to:
  /// **'Anything else the mover should know'**
  String get moveTenantNote;

  /// No description provided for @moveSubmit.
  ///
  /// In en, this message translates to:
  /// **'Ask for a quote'**
  String get moveSubmit;

  /// No description provided for @moveSizeRequired.
  ///
  /// In en, this message translates to:
  /// **'Choose a truck'**
  String get moveSizeRequired;

  /// No description provided for @moveDateRequired.
  ///
  /// In en, this message translates to:
  /// **'Choose the day'**
  String get moveDateRequired;

  /// No description provided for @moveWindowRequired.
  ///
  /// In en, this message translates to:
  /// **'Choose a time'**
  String get moveWindowRequired;

  /// No description provided for @moveRequestedSnack.
  ///
  /// In en, this message translates to:
  /// **'Request sent. We\'ll send you a quote.'**
  String get moveRequestedSnack;

  /// No description provided for @movesEmpty.
  ///
  /// In en, this message translates to:
  /// **'No moves yet.'**
  String get movesEmpty;

  /// No description provided for @moveNew.
  ///
  /// In en, this message translates to:
  /// **'Book a truck'**
  String get moveNew;

  /// No description provided for @moveDetailTitle.
  ///
  /// In en, this message translates to:
  /// **'Moving truck'**
  String get moveDetailTitle;

  /// No description provided for @moveStatusRequested.
  ///
  /// In en, this message translates to:
  /// **'Waiting for a quote'**
  String get moveStatusRequested;

  /// No description provided for @moveStatusQuoted.
  ///
  /// In en, this message translates to:
  /// **'Quote ready'**
  String get moveStatusQuoted;

  /// No description provided for @moveStatusQuoteExpired.
  ///
  /// In en, this message translates to:
  /// **'Quote expired'**
  String get moveStatusQuoteExpired;

  /// No description provided for @moveStatusBooked.
  ///
  /// In en, this message translates to:
  /// **'Booked'**
  String get moveStatusBooked;

  /// No description provided for @moveStatusCompleted.
  ///
  /// In en, this message translates to:
  /// **'Completed'**
  String get moveStatusCompleted;

  /// No description provided for @moveStatusCancelledTenant.
  ///
  /// In en, this message translates to:
  /// **'Cancelled'**
  String get moveStatusCancelledTenant;

  /// No description provided for @moveStatusCancelledStaff.
  ///
  /// In en, this message translates to:
  /// **'Cancelled by Digital Dalali'**
  String get moveStatusCancelledStaff;

  /// No description provided for @moveWaitingQuoteBody.
  ///
  /// In en, this message translates to:
  /// **'We\'re finding a mover. You\'ll get the quote here and by SMS.'**
  String get moveWaitingQuoteBody;

  /// No description provided for @moveQuoteExpires.
  ///
  /// In en, this message translates to:
  /// **'Pay before {when}'**
  String moveQuoteExpires(String when);

  /// No description provided for @moveQuoteExpiresIn.
  ///
  /// In en, this message translates to:
  /// **'Expires in {time}'**
  String moveQuoteExpiresIn(String time);

  /// No description provided for @moveAcceptPay.
  ///
  /// In en, this message translates to:
  /// **'Accept and pay {amount}'**
  String moveAcceptPay(String amount);

  /// No description provided for @movePaySheetTitle.
  ///
  /// In en, this message translates to:
  /// **'Pay for the truck'**
  String get movePaySheetTitle;

  /// No description provided for @movePayingBody.
  ///
  /// In en, this message translates to:
  /// **'Approve the payment of {amount} on your phone.'**
  String movePayingBody(String amount);

  /// No description provided for @movePaymentFailed.
  ///
  /// In en, this message translates to:
  /// **'The payment didn\'t go through. You can try again.'**
  String get movePaymentFailed;

  /// No description provided for @moveBookedBody.
  ///
  /// In en, this message translates to:
  /// **'Your truck is booked. The mover will call you before they come.'**
  String get moveBookedBody;

  /// No description provided for @moveMover.
  ///
  /// In en, this message translates to:
  /// **'Mover'**
  String get moveMover;

  /// No description provided for @moveCopyPhone.
  ///
  /// In en, this message translates to:
  /// **'Copy number'**
  String get moveCopyPhone;

  /// No description provided for @movePhoneCopied.
  ///
  /// In en, this message translates to:
  /// **'Number copied'**
  String get movePhoneCopied;

  /// No description provided for @moveCancel.
  ///
  /// In en, this message translates to:
  /// **'Cancel move'**
  String get moveCancel;

  /// No description provided for @moveCancelConfirm.
  ///
  /// In en, this message translates to:
  /// **'Cancel this move? You will get a full refund.'**
  String get moveCancelConfirm;

  /// No description provided for @moveWithdraw.
  ///
  /// In en, this message translates to:
  /// **'Withdraw request'**
  String get moveWithdraw;

  /// No description provided for @moveWithdrawConfirm.
  ///
  /// In en, this message translates to:
  /// **'Withdraw this request?'**
  String get moveWithdrawConfirm;

  /// No description provided for @moveKeep.
  ///
  /// In en, this message translates to:
  /// **'Keep it'**
  String get moveKeep;

  /// No description provided for @moveCancelTooLate.
  ///
  /// In en, this message translates to:
  /// **'It\'s too late to cancel in the app. Please contact support.'**
  String get moveCancelTooLate;

  /// No description provided for @moveExpiredBody.
  ///
  /// In en, this message translates to:
  /// **'This quote has expired. You can ask again.'**
  String get moveExpiredBody;

  /// No description provided for @moveAskAgain.
  ///
  /// In en, this message translates to:
  /// **'Ask again'**
  String get moveAskAgain;

  /// No description provided for @moveCancelReason.
  ///
  /// In en, this message translates to:
  /// **'Reason: {reason}'**
  String moveCancelReason(String reason);

  /// No description provided for @moveRefundInProgress.
  ///
  /// In en, this message translates to:
  /// **'Your refund of {amount} is on its way.'**
  String moveRefundInProgress(String amount);

  /// No description provided for @moveRefunded.
  ///
  /// In en, this message translates to:
  /// **'Your {amount} has been refunded.'**
  String moveRefunded(String amount);

  /// No description provided for @moveHelpersValue.
  ///
  /// In en, this message translates to:
  /// **'{count} helpers'**
  String moveHelpersValue(int count);

  /// No description provided for @errorMoveDate.
  ///
  /// In en, this message translates to:
  /// **'Choose a day from tomorrow.'**
  String get errorMoveDate;

  /// No description provided for @errorMovePoint.
  ///
  /// In en, this message translates to:
  /// **'Pick both places on the map.'**
  String get errorMovePoint;

  /// No description provided for @errorQuoteExpired.
  ///
  /// In en, this message translates to:
  /// **'This quote has expired. Ask for a new one.'**
  String get errorQuoteExpired;

  /// No description provided for @errorMoveNotPayable.
  ///
  /// In en, this message translates to:
  /// **'This move can\'t be paid.'**
  String get errorMoveNotPayable;

  /// No description provided for @errorMovePaymentPending.
  ///
  /// In en, this message translates to:
  /// **'A payment for this move is already in progress.'**
  String get errorMovePaymentPending;

  /// No description provided for @errorMoveNotCancellable.
  ///
  /// In en, this message translates to:
  /// **'This move can\'t be cancelled.'**
  String get errorMoveNotCancellable;

  /// No description provided for @financingTitle.
  ///
  /// In en, this message translates to:
  /// **'Split your advance rent'**
  String get financingTitle;

  /// No description provided for @financingIntro.
  ///
  /// In en, this message translates to:
  /// **'{lender} can pay this deal now and you repay them in instalments.'**
  String financingIntro(String lender);

  /// No description provided for @financingDisclaimer.
  ///
  /// In en, this message translates to:
  /// **'{lender} is the lender, not Digital Dalali. The plan\'s figures come from {lender}.'**
  String financingDisclaimer(String lender);

  /// No description provided for @financingApply.
  ///
  /// In en, this message translates to:
  /// **'Apply with {lender}'**
  String financingApply(String lender);

  /// No description provided for @financingSentTitle.
  ///
  /// In en, this message translates to:
  /// **'Your application was sent to {lender}.'**
  String financingSentTitle(String lender);

  /// No description provided for @financingSentBody.
  ///
  /// In en, this message translates to:
  /// **'{lender} usually replies within 48 hours. You can still pay normally.'**
  String financingSentBody(String lender);

  /// No description provided for @financingOfferTitle.
  ///
  /// In en, this message translates to:
  /// **'Offer from {lender}'**
  String financingOfferTitle(String lender);

  /// No description provided for @financingPlanInstalments.
  ///
  /// In en, this message translates to:
  /// **'{count} instalments of {amount}'**
  String financingPlanInstalments(int count, String amount);

  /// No description provided for @financingPlanTotal.
  ///
  /// In en, this message translates to:
  /// **'Total to repay {lender}: {amount}'**
  String financingPlanTotal(String lender, String amount);

  /// No description provided for @financingAccept.
  ///
  /// In en, this message translates to:
  /// **'Accept plan'**
  String get financingAccept;

  /// No description provided for @financingDecline.
  ///
  /// In en, this message translates to:
  /// **'Decline'**
  String get financingDecline;

  /// No description provided for @financingSignFirstTitle.
  ///
  /// In en, this message translates to:
  /// **'Sign the lease first'**
  String get financingSignFirstTitle;

  /// No description provided for @financingSignFirst.
  ///
  /// In en, this message translates to:
  /// **'Read and sign the lease, then come back to accept the plan.'**
  String get financingSignFirst;

  /// No description provided for @financingAcceptedTitle.
  ///
  /// In en, this message translates to:
  /// **'Waiting for {lender} to pay'**
  String financingAcceptedTitle(String lender);

  /// No description provided for @financingAcceptedBody.
  ///
  /// In en, this message translates to:
  /// **'{lender} has been asked to pay {amount}. We\'ll tell you when it arrives.'**
  String financingAcceptedBody(String lender, String amount);

  /// No description provided for @financingFundedTitle.
  ///
  /// In en, this message translates to:
  /// **'Paid by {lender}'**
  String financingFundedTitle(String lender);

  /// No description provided for @financingDeclinedTitle.
  ///
  /// In en, this message translates to:
  /// **'{lender} declined your application.'**
  String financingDeclinedTitle(String lender);

  /// No description provided for @financingClosedTitle.
  ///
  /// In en, this message translates to:
  /// **'This application is closed.'**
  String get financingClosedTitle;

  /// No description provided for @financingPayNormally.
  ///
  /// In en, this message translates to:
  /// **'You can still pay the deal normally.'**
  String get financingPayNormally;

  /// No description provided for @financingWithdraw.
  ///
  /// In en, this message translates to:
  /// **'Withdraw application'**
  String get financingWithdraw;

  /// No description provided for @financingIncomeBand.
  ///
  /// In en, this message translates to:
  /// **'Monthly income'**
  String get financingIncomeBand;

  /// No description provided for @financingIncomeSource.
  ///
  /// In en, this message translates to:
  /// **'Main source of income'**
  String get financingIncomeSource;

  /// No description provided for @financingEmployer.
  ///
  /// In en, this message translates to:
  /// **'Employer or business (optional)'**
  String get financingEmployer;

  /// No description provided for @financingConsentAgree.
  ///
  /// In en, this message translates to:
  /// **'I agree'**
  String get financingConsentAgree;

  /// No description provided for @financingSubmit.
  ///
  /// In en, this message translates to:
  /// **'Send application'**
  String get financingSubmit;

  /// No description provided for @incomeBandLt300k.
  ///
  /// In en, this message translates to:
  /// **'Below TSh 300,000'**
  String get incomeBandLt300k;

  /// No description provided for @incomeBand300k700k.
  ///
  /// In en, this message translates to:
  /// **'TSh 300,000–700,000'**
  String get incomeBand300k700k;

  /// No description provided for @incomeBand700k1500k.
  ///
  /// In en, this message translates to:
  /// **'TSh 700,000–1,500,000'**
  String get incomeBand700k1500k;

  /// No description provided for @incomeBandGt1500k.
  ///
  /// In en, this message translates to:
  /// **'Above TSh 1,500,000'**
  String get incomeBandGt1500k;

  /// No description provided for @incomeSourceSalaried.
  ///
  /// In en, this message translates to:
  /// **'Salary'**
  String get incomeSourceSalaried;

  /// No description provided for @incomeSourceBusiness.
  ///
  /// In en, this message translates to:
  /// **'Business'**
  String get incomeSourceBusiness;

  /// No description provided for @incomeSourceCasual.
  ///
  /// In en, this message translates to:
  /// **'Casual work'**
  String get incomeSourceCasual;

  /// No description provided for @incomeSourceOther.
  ///
  /// In en, this message translates to:
  /// **'Other'**
  String get incomeSourceOther;

  /// No description provided for @dealPaidByLender.
  ///
  /// In en, this message translates to:
  /// **'Paid by {lender}. You repay {lender} on their terms.'**
  String dealPaidByLender(String lender);

  /// No description provided for @dealLenderPaymentPending.
  ///
  /// In en, this message translates to:
  /// **'Waiting for the partner lender to pay.'**
  String get dealLenderPaymentPending;

  /// No description provided for @errorFinancingUnavailable.
  ///
  /// In en, this message translates to:
  /// **'Rent-split financing isn\'t available for this deal.'**
  String get errorFinancingUnavailable;

  /// No description provided for @errorFinancingConsentRequired.
  ///
  /// In en, this message translates to:
  /// **'Agree to share your details with the lender first.'**
  String get errorFinancingConsentRequired;

  /// No description provided for @errorApplicationOpen.
  ///
  /// In en, this message translates to:
  /// **'You already have an open application for this deal.'**
  String get errorApplicationOpen;

  /// No description provided for @errorLenderUnavailable.
  ///
  /// In en, this message translates to:
  /// **'The lender can\'t be reached right now. Try again later.'**
  String get errorLenderUnavailable;

  /// No description provided for @errorFinancingNotAcceptable.
  ///
  /// In en, this message translates to:
  /// **'This plan can\'t be accepted any more.'**
  String get errorFinancingNotAcceptable;

  /// No description provided for @errorFinancingNotWithdrawable.
  ///
  /// In en, this message translates to:
  /// **'This application is already closed.'**
  String get errorFinancingNotWithdrawable;
}

class _AppLocalizationsDelegate
    extends LocalizationsDelegate<AppLocalizations> {
  const _AppLocalizationsDelegate();

  @override
  Future<AppLocalizations> load(Locale locale) {
    return SynchronousFuture<AppLocalizations>(lookupAppLocalizations(locale));
  }

  @override
  bool isSupported(Locale locale) =>
      <String>['en', 'sw'].contains(locale.languageCode);

  @override
  bool shouldReload(_AppLocalizationsDelegate old) => false;
}

AppLocalizations lookupAppLocalizations(Locale locale) {
  // Lookup logic when only language code is specified.
  switch (locale.languageCode) {
    case 'en':
      return AppLocalizationsEn();
    case 'sw':
      return AppLocalizationsSw();
  }

  throw FlutterError(
    'AppLocalizations.delegate failed to load unsupported locale "$locale". This is likely '
    'an issue with the localizations generation tool. Please file an issue '
    'on GitHub with a reproducible sample app and the gen-l10n configuration '
    'that was used.',
  );
}
