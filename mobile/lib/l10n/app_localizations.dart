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
