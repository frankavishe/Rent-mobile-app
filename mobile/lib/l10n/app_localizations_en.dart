// ignore: unused_import
import 'package:intl/intl.dart' as intl;
import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for English (`en`).
class AppLocalizationsEn extends AppLocalizations {
  AppLocalizationsEn([String locale = 'en']) : super(locale);

  @override
  String get appTitle => 'Dalali';

  @override
  String get navFeed => 'Rooms';

  @override
  String get navFavourites => 'Saved';

  @override
  String get navSettings => 'Settings';

  @override
  String get feedTitle => 'Verified rooms';

  @override
  String get filters => 'Filters';

  @override
  String get clearFilters => 'Clear filters';

  @override
  String get applyFilters => 'Show results';

  @override
  String get neighborhood => 'Neighborhood';

  @override
  String get roomType => 'Room type';

  @override
  String get rentRange => 'Monthly rent (TSh)';

  @override
  String get minRent => 'Minimum';

  @override
  String get maxRent => 'Maximum';

  @override
  String get minGreaterThanMax => 'Minimum rent cannot be more than maximum';

  @override
  String get typeSingleRoom => 'Single room';

  @override
  String get typeMaster => 'Master room';

  @override
  String get typeSelfContained => 'Self-contained';

  @override
  String get typeHouse => 'Whole house';

  @override
  String perMonth(String amount) {
    return '$amount / month';
  }

  @override
  String advanceMonths(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count months advance',
      one: '1 month advance',
    );
    return '$_temp0';
  }

  @override
  String get noResults => 'No rooms match these filters';

  @override
  String get offline => 'You\'re offline or the server can\'t be reached';

  @override
  String get retry => 'Try again';

  @override
  String get loadError => 'Something went wrong';

  @override
  String verifiedOn(String date) {
    return 'Verified $date';
  }

  @override
  String get amenities => 'Amenities';

  @override
  String get utilities => 'Electricity & water';

  @override
  String get lukuOwn => 'Own LUKU meter';

  @override
  String get lukuShared => 'Shared LUKU meter';

  @override
  String get lukuNone => 'No LUKU meter';

  @override
  String get dawasaYes => 'DAWASA water connected';

  @override
  String get dawasaNo => 'No DAWASA connection';

  @override
  String get waterTank => 'Water storage tank';

  @override
  String get approxArea => 'Approximate area';

  @override
  String get approxAreaNote =>
      'Exact location is shared when your viewing is confirmed';

  @override
  String get videoTour => 'Video tour';

  @override
  String get videoError => 'Video couldn\'t load';

  @override
  String get noLongerAvailable => 'This room is no longer available';

  @override
  String get amenityTiles => 'Tiles';

  @override
  String get amenityGypsum => 'Gypsum ceiling';

  @override
  String get amenityFence => 'Fence';

  @override
  String get amenityParking => 'Parking';

  @override
  String get amenityPrivateToilet => 'Private toilet';

  @override
  String get amenityKitchen => 'Kitchen';

  @override
  String get amenityWardrobe => 'Wardrobe';

  @override
  String get amenityAc => 'Air conditioning';

  @override
  String get amenityCeilingFan => 'Ceiling fan';

  @override
  String get amenitySecurityGuard => 'Security guard';

  @override
  String get loginTitle => 'Log in with your phone';

  @override
  String get loginSubtitle => 'We\'ll send you a 6-digit code by SMS';

  @override
  String get phoneLabel => 'Phone number';

  @override
  String get phoneHint => '07XX XXX XXX';

  @override
  String get invalidPhone => 'Enter a valid Tanzanian mobile number';

  @override
  String get sendCode => 'Send code';

  @override
  String get otpTitle => 'Enter the code';

  @override
  String otpSubtitle(String phone) {
    return 'Sent to $phone';
  }

  @override
  String get verify => 'Verify';

  @override
  String get resendCode => 'Resend code';

  @override
  String resendIn(int seconds) {
    return 'Resend in ${seconds}s';
  }

  @override
  String get invalidCode => 'Wrong code. Please try again';

  @override
  String get codeExpired => 'This code has expired. Request a new one';

  @override
  String get tooManyAttempts => 'Too many attempts. Request a new code';

  @override
  String get rateLimited => 'Please wait before requesting another code';

  @override
  String get favouritesTitle => 'Saved rooms';

  @override
  String get noFavourites => 'Tap the heart on a room to save it here';

  @override
  String get loginToSave => 'Log in to save rooms';

  @override
  String get unavailable => 'Not available';

  @override
  String get settingsTitle => 'Settings';

  @override
  String get language => 'Language';

  @override
  String get account => 'Account';

  @override
  String loggedInAs(String phone) {
    return 'Logged in as $phone';
  }

  @override
  String get logIn => 'Log in';

  @override
  String get logOut => 'Log out';

  @override
  String get languageSwahili => 'Kiswahili';

  @override
  String get languageEnglish => 'English';

  @override
  String get navScout => 'Scout';

  @override
  String get requestStatusNew => 'New';

  @override
  String get requestStatusAssigned => 'Assigned';

  @override
  String get requestStatusVisited => 'Visited';

  @override
  String get requestStatusSubmitted => 'Submitted';

  @override
  String get requestStatusApproved => 'Approved';

  @override
  String get requestStatusRejected => 'Rejected';

  @override
  String get errorNotScout => 'Only scouts can use Scout Mode.';

  @override
  String get errorRequestRateLimited =>
      'You have sent too many requests today. Please try again tomorrow.';

  @override
  String get offlineBanner => 'You\'re offline. Showing saved data.';
}
