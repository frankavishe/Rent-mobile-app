// ignore: unused_import
import 'package:intl/intl.dart' as intl;
import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Swahili (`sw`).
class AppLocalizationsSw extends AppLocalizations {
  AppLocalizationsSw([String locale = 'sw']) : super(locale);

  @override
  String get appTitle => 'Dalali';

  @override
  String get navFeed => 'Vyumba';

  @override
  String get navFavourites => 'Vilivyohifadhiwa';

  @override
  String get navSettings => 'Mipangilio';

  @override
  String get feedTitle => 'Vyumba vilivyothibitishwa';

  @override
  String get filters => 'Chuja';

  @override
  String get clearFilters => 'Futa vichujio';

  @override
  String get applyFilters => 'Onyesha matokeo';

  @override
  String get neighborhood => 'Mtaa';

  @override
  String get roomType => 'Aina ya chumba';

  @override
  String get rentRange => 'Kodi ya mwezi (TSh)';

  @override
  String get minRent => 'Kiwango cha chini';

  @override
  String get maxRent => 'Kiwango cha juu';

  @override
  String get minGreaterThanMax => 'Kiwango cha chini hakiwezi kuzidi cha juu';

  @override
  String get typeSingleRoom => 'Chumba cha kawaida';

  @override
  String get typeMaster => 'Chumba cha master';

  @override
  String get typeSelfContained => 'Self-contained';

  @override
  String get typeHouse => 'Nyumba nzima';

  @override
  String perMonth(String amount) {
    return '$amount / mwezi';
  }

  @override
  String advanceMonths(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: 'Kodi ya miezi $count mbele',
      one: 'Kodi ya mwezi 1 mbele',
    );
    return '$_temp0';
  }

  @override
  String get noResults => 'Hakuna vyumba vinavyolingana na vichujio hivi';

  @override
  String get offline => 'Hakuna mtandao au seva haipatikani';

  @override
  String get retry => 'Jaribu tena';

  @override
  String get loadError => 'Kuna tatizo limetokea';

  @override
  String verifiedOn(String date) {
    return 'Kimethibitishwa $date';
  }

  @override
  String get amenities => 'Huduma';

  @override
  String get utilities => 'Umeme na maji';

  @override
  String get lukuOwn => 'Mita ya LUKU yake';

  @override
  String get lukuShared => 'Mita ya LUKU ya pamoja';

  @override
  String get lukuNone => 'Hakuna mita ya LUKU';

  @override
  String get dawasaYes => 'Maji ya DAWASA yameunganishwa';

  @override
  String get dawasaNo => 'Hakuna maji ya DAWASA';

  @override
  String get waterTank => 'Tenki la kuhifadhi maji';

  @override
  String get approxArea => 'Eneo la takriban';

  @override
  String get approxAreaNote =>
      'Mahali halisi hutolewa baada ya miadi ya kuangalia kuthibitishwa';

  @override
  String get videoTour => 'Video ya chumba';

  @override
  String get videoError => 'Video imeshindwa kupakia';

  @override
  String get noLongerAvailable => 'Chumba hiki hakipatikani tena';

  @override
  String get amenityTiles => 'Vigae (tiles)';

  @override
  String get amenityGypsum => 'Dari la gypsum';

  @override
  String get amenityFence => 'Fensi';

  @override
  String get amenityParking => 'Maegesho';

  @override
  String get amenityPrivateToilet => 'Choo cha ndani';

  @override
  String get amenityKitchen => 'Jiko';

  @override
  String get amenityWardrobe => 'Kabati la nguo';

  @override
  String get amenityAc => 'Kiyoyozi (AC)';

  @override
  String get amenityCeilingFan => 'Feni ya darini';

  @override
  String get amenitySecurityGuard => 'Mlinzi';

  @override
  String get loginTitle => 'Ingia kwa namba ya simu';

  @override
  String get loginSubtitle => 'Tutakutumia namba ya siri ya tarakimu 6 kwa SMS';

  @override
  String get phoneLabel => 'Namba ya simu';

  @override
  String get phoneHint => '07XX XXX XXX';

  @override
  String get invalidPhone => 'Weka namba sahihi ya simu ya Tanzania';

  @override
  String get sendCode => 'Tuma namba';

  @override
  String get otpTitle => 'Weka namba ya siri';

  @override
  String otpSubtitle(String phone) {
    return 'Imetumwa kwa $phone';
  }

  @override
  String get verify => 'Thibitisha';

  @override
  String get resendCode => 'Tuma tena';

  @override
  String resendIn(int seconds) {
    return 'Tuma tena baada ya sekunde $seconds';
  }

  @override
  String get invalidCode => 'Namba si sahihi. Jaribu tena';

  @override
  String get codeExpired => 'Namba hii imeisha muda. Omba mpya';

  @override
  String get tooManyAttempts => 'Umejaribu mara nyingi mno. Omba namba mpya';

  @override
  String get rateLimited => 'Tafadhali subiri kabla ya kuomba namba nyingine';

  @override
  String get favouritesTitle => 'Vyumba ulivyohifadhi';

  @override
  String get noFavourites => 'Gusa moyo kwenye chumba ili ukihifadhi hapa';

  @override
  String get loginToSave => 'Ingia ili kuhifadhi vyumba';

  @override
  String get unavailable => 'Hakipatikani';

  @override
  String get settingsTitle => 'Mipangilio';

  @override
  String get language => 'Lugha';

  @override
  String get account => 'Akaunti';

  @override
  String loggedInAs(String phone) {
    return 'Umeingia kama $phone';
  }

  @override
  String get logIn => 'Ingia';

  @override
  String get logOut => 'Toka';

  @override
  String get languageSwahili => 'Kiswahili';

  @override
  String get languageEnglish => 'English';

  @override
  String get navScout => 'Skauti';

  @override
  String get requestStatusNew => 'Mpya';

  @override
  String get requestStatusAssigned => 'Imepangiwa skauti';

  @override
  String get requestStatusVisited => 'Imetembelewa';

  @override
  String get requestStatusSubmitted => 'Imewasilishwa';

  @override
  String get requestStatusApproved => 'Imeidhinishwa';

  @override
  String get requestStatusRejected => 'Imekataliwa';

  @override
  String get errorNotScout =>
      'Ni skauti pekee wanaoweza kutumia Hali ya Skauti.';

  @override
  String get errorRequestRateLimited =>
      'Umetuma maombi mengi leo. Tafadhali jaribu tena kesho.';

  @override
  String get offlineBanner => 'Hauna mtandao. Unaona taarifa zilizohifadhiwa.';

  @override
  String get requestFab => 'Nina Chumba / Nyumba';

  @override
  String get requestTitle => 'Tangaza chumba au nyumba yako';

  @override
  String get requestIntro =>
      'Sogeza ramani ili pini ikae juu ya nyumba. Skauti wa Dalali atakupigia simu na kuja kuitembelea.';

  @override
  String get requestUseMyLocation => 'Tumia mahali nilipo';

  @override
  String get requestLocationUnavailable =>
      'Imeshindikana kupata mahali ulipo. Sogeza ramani hadi kwenye nyumba.';

  @override
  String get requestContactPhone => 'Namba ambayo skauti atapiga';

  @override
  String get requestType => 'Aina (si lazima)';

  @override
  String get requestNote => 'Ujumbe kwa skauti (si lazima)';

  @override
  String get requestNoteHint =>
      'mf. Karibu na Barabara ya Shekilango, geti la bluu';

  @override
  String get requestSubmit => 'Tuma ombi';

  @override
  String get requestSentTitle => 'Ombi limetumwa';

  @override
  String get requestSentBody =>
      'Asante! Skauti wa Dalali atakupigia simu hivi karibuni. Unaweza kufuatilia ombi lako kwenye Mipangilio → Maombi yangu.';

  @override
  String get ok => 'Sawa';

  @override
  String get myRequestsTitle => 'Maombi yangu';

  @override
  String get myRequestsEmpty =>
      'Bado hujatuma ombi lolote. Gusa \"Nina Chumba / Nyumba\" kwenye ukurasa wa mwanzo kutangaza nyumba.';

  @override
  String requestSentOn(String date) {
    return 'Limetumwa $date';
  }

  @override
  String requestRejectionReason(String reason) {
    return 'Sababu: $reason';
  }

  @override
  String requestNumber(int id) {
    return 'Ombi #$id';
  }
}
