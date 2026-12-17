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

  @override
  String get cancel => 'Ghairi';

  @override
  String get scoutAssignmentsTitle => 'Kazi zangu';

  @override
  String get scoutAssignmentsEmpty =>
      'Bado huna kazi. Wafanyakazi watakupangia maombi ya wenye nyumba.';

  @override
  String get scoutWaitingUpload => 'Inasubiri kupakiwa';

  @override
  String get scoutUploading => 'Inapakia…';

  @override
  String scoutUploadFailed(String reason) {
    return 'Imeshindikana kupakia: $reason';
  }

  @override
  String get scoutUploadNow => 'Pakia sasa';

  @override
  String scoutNoticeUploaded(int id) {
    return 'Ziara ya ombi #$id imepakiwa.';
  }

  @override
  String scoutNoticeDiscarded(int id) {
    return 'Ombi #$id si lako tena au limefungwa. Ziara iliyohifadhiwa imeondolewa.';
  }

  @override
  String scoutNoticeRemoved(int id) {
    return 'Ombi #$id limepewa mtu mwingine au limefungwa, na limeondolewa kwenye simu hii.';
  }

  @override
  String get scoutNotFound => 'Kazi hii haipatikani tena.';

  @override
  String get scoutLandlordPhone => 'Simu ya mwenye nyumba';

  @override
  String get scoutStepConsent => '1. Ridhaa ya mwenye nyumba';

  @override
  String get scoutConsentMissing => 'Ridhaa bado haijarekodiwa';

  @override
  String get scoutStepRecord => '2. Rekodi video ya kuzunguka';

  @override
  String scoutMediaCount(int videos, int photos) {
    return 'Video $videos kati ya 2, picha $photos';
  }

  @override
  String get scoutOpenCamera => 'Fungua kamera';

  @override
  String get scoutStepChecklist => '3. Jaza orodha ya ukaguzi kisha tuma';

  @override
  String get scoutOpenChecklist => 'Fungua orodha';

  @override
  String get scoutRecord => 'Rekodi';

  @override
  String get scoutStop => 'Simamisha';

  @override
  String get scoutTakePhoto => 'Picha';

  @override
  String get scoutDone => 'Maliza';

  @override
  String scoutRecordingLeft(String time) {
    return 'Zimebaki $time';
  }

  @override
  String get scoutCameraUnavailable => 'Kamera haipatikani.';

  @override
  String get scoutLocationOff =>
      'Washa eneo (location) ili kurekodi. Kila video lazima ionyeshe ilipopigwa.';

  @override
  String get scoutLocationDenied =>
      'Ruhusu Dalali kutumia eneo lako ili kurekodi. Kila video lazima ionyeshe ilipopigwa.';

  @override
  String get scoutLocationTimeout =>
      'Imeshindikana kupata GPS. Simama sehemu ya wazi kisha jaribu tena.';

  @override
  String get scoutGpsPoorTitle => 'Ishara dhaifu ya GPS';

  @override
  String scoutGpsPoorBody(int metres) {
    return 'Eneo lako ni sahihi kwa takriban mita $metres tu. Subiri kidogo upate ishara bora, au rekodi hivyo hivyo.';
  }

  @override
  String get scoutRecordAnyway => 'Rekodi hivyo hivyo';

  @override
  String get scoutMismatchTitle => 'Mbali na alama ya ramani';

  @override
  String scoutMismatchBody(int metres) {
    return 'Uko takriban mita $metres kutoka alama ya mwenye nyumba. Sogea karibu, au eleza kwa nini alama si sahihi.';
  }

  @override
  String get scoutMismatchHint => 'Maelezo';

  @override
  String get scoutContinue => 'Endelea';

  @override
  String get scoutMaxVideos => 'Umerekodi idadi ya juu ya video (2).';

  @override
  String get scoutMaxPhotos => 'Umepiga idadi ya juu ya picha (10).';

  @override
  String get scoutChecklistTitle => 'Orodha ya ukaguzi';

  @override
  String get scoutFieldTitle => 'Kichwa cha tangazo';

  @override
  String get scoutFieldDescription => 'Maelezo';

  @override
  String get scoutFieldLandlordName => 'Jina la mwenye nyumba';

  @override
  String get scoutFieldType => 'Aina';

  @override
  String get scoutFieldNeighborhood => 'Mtaa';

  @override
  String get scoutFieldRent => 'Kodi kwa mwezi (TSh)';

  @override
  String get scoutFieldAdvance => 'Miezi ya kulipa kabla';

  @override
  String get scoutFieldLuku => 'Umeme (LUKU)';

  @override
  String get scoutFieldWater => 'Maji (DAWASA)';

  @override
  String get waterPipedInside => 'Bomba ndani';

  @override
  String get waterSharedTap => 'Bomba la pamoja';

  @override
  String get waterNone => 'Hakuna maji ya DAWASA';

  @override
  String get waterOther => 'Chanzo kingine';

  @override
  String get scoutFieldLandmark => 'Alama ya karibu';

  @override
  String get scoutRequired => 'Inahitajika';

  @override
  String get scoutRentRange => 'Weka kiasi kamili kati ya 10,000 na 10,000,000';

  @override
  String get scoutNeedVideo => 'Rekodi angalau video moja kwanza.';

  @override
  String get scoutSubmitVisit => 'Tuma ziara';

  @override
  String get scoutQueued =>
      'Imehifadhiwa. Itapakiwa mara utakapokuwa mtandaoni.';

  @override
  String get errorConsentRequired =>
      'Rekodi ridhaa ya mwenye nyumba kabla ya kutuma.';

  @override
  String get errorMismatchExplanation =>
      'Ulikuwa mbali na alama. Ongeza maelezo wakati wa kurekodi, kisha tuma tena.';

  @override
  String get errorVideoRequired => 'Rekodi angalau video moja ya kuzunguka.';

  @override
  String get scoutConsentExplain =>
      'Omba ridhaa ya mwenye nyumba. Atapokea SMS yenye msimbo. Akikusomea msimbo huo, anakubali chumba kitangazwe kwenye Digital Dalali. Namba yake ya simu na anwani kamili hubaki siri.';

  @override
  String get scoutConsentSendCode => 'Tuma msimbo wa ridhaa';

  @override
  String scoutConsentCodeSent(String phone) {
    return 'Msimbo umetumwa kwa $phone. Mwombe mwenye nyumba akusomee.';
  }

  @override
  String get scoutConsentCodeLabel => 'Msimbo wa ridhaa';

  @override
  String get scoutConsentReceived => 'Ridhaa imepokelewa';

  @override
  String get scoutConsentReceivedSms => 'Imethibitishwa kwa msimbo wa SMS';

  @override
  String get scoutConsentManualPending =>
      'Ridhaa ya karatasi: picha ya fomu iliyosainiwa imepigwa. Wafanyakazi wataikagua.';

  @override
  String get scoutConsentManual => 'Ridhaa ya karatasi';

  @override
  String get scoutConsentManualHint =>
      'Tumia hii tu kama simu ya mwenye nyumba haipokei SMS: piga picha ya fomu ya ridhaa iliyosainiwa.';

  @override
  String get scoutConsentNeedsConnection =>
      'Kutuma msimbo kunahitaji mtandao. Bila data, tumia ridhaa ya karatasi.';

  @override
  String get scoutSlipTitle => 'Fomu ya ridhaa';

  @override
  String get scoutSlipInstructions =>
      'Weka fomu iliyosainiwa mahali tambarare penye mwanga ili jina na sahihi visomeke.';

  @override
  String get scoutSlipPhotograph => 'Piga picha ya fomu';

  @override
  String get scoutSlipRetake => 'Piga upya';

  @override
  String get scoutSlipRemove => 'Ondoa';

  @override
  String get errorConsentRecorded => 'Ridhaa ya ombi hili tayari imerekodiwa.';

  @override
  String get earningsTitle => 'Mapato yangu';

  @override
  String get earningsPendingTotal => 'Yanasubiri';

  @override
  String get earningsPaidTotal => 'Yamelipwa';

  @override
  String get earningsEmpty =>
      'Bado huna mapato. Unalipwa kwa kila tangazo ambalo wafanyakazi wanaidhinisha kutoka kwenye ziara zako.';

  @override
  String get payoutStatusPending => 'Inasubiri';

  @override
  String get payoutStatusPaid => 'Imelipwa';

  @override
  String earningsApprovedOn(String date) {
    return 'Imeidhinishwa $date';
  }

  @override
  String earningsPaidOn(String date) {
    return 'Imelipwa $date';
  }

  @override
  String get viewingBook => 'Panga kuangalia';

  @override
  String get viewingPickTitle => 'Chagua muda wa kuangalia';

  @override
  String get viewingTimesNote =>
      'Muda ni wa Dar es Salaam. Amana inayorudishwa inakushikilia muda.';

  @override
  String get viewingNoSlots =>
      'Hakuna muda wa kuangalia kwa sasa. Jaribu tena baadaye.';

  @override
  String get viewingPickSlot => 'Chagua muda';

  @override
  String viewingConfirm(String when) {
    return 'Panga $when';
  }

  @override
  String get viewingBookedTitle => 'Umepanga kuangalia';

  @override
  String viewingBookedBody(String when) {
    return 'Tumemjulisha mwenye nyumba akutarajie $when. Utapata SMS ya kukukumbusha kabla ya miadi.';
  }

  @override
  String get myViewingsTitle => 'Miadi yangu ya kuangalia';

  @override
  String get myViewingsUpcoming => 'Inayokuja';

  @override
  String get myViewingsPast => 'Iliyopita';

  @override
  String get myViewingsEmpty =>
      'Bado huna miadi. Fungua chumba kisha bonyeza “Panga kuangalia”.';

  @override
  String get viewingStatusConfirmed => 'Imethibitishwa';

  @override
  String get viewingStatusCancelled => 'Imeghairiwa';

  @override
  String get viewingStatusCancelledStaff => 'Imeghairiwa na Dalali';

  @override
  String get viewingStatusAttended => 'Ulihudhuria';

  @override
  String get viewingStatusNoShow => 'Hukufika';

  @override
  String get viewingCancel => 'Ghairi miadi';

  @override
  String get viewingCancelConfirm =>
      'Ughairi miadi hii? Mwenye nyumba atajulishwa.';

  @override
  String get viewingKeep => 'Iache';

  @override
  String get viewingCancelled => 'Miadi imeghairiwa.';

  @override
  String get viewingLateChange =>
      'Muda umekaribia mno kughairi kwenye app. Tafadhali wasiliana na huduma kwa wateja.';

  @override
  String get viewingExactLocation => 'Mahali halisi';

  @override
  String get viewingLocationLater =>
      'Mahali halisi patatokea hapa siku ya miadi yako.';

  @override
  String get viewingOpenListing => 'Angalia chumba';

  @override
  String get viewingNameTitle => 'Jina lako';

  @override
  String get viewingNameBody =>
      'Mwenye nyumba ataona jina lako ili ajue nani anakuja. Namba yako ya simu inabaki siri.';

  @override
  String get viewingNameLabel => 'Jina kamili';

  @override
  String get viewingNameSave => 'Endelea';

  @override
  String get viewingNameRequired =>
      'Andika jina lako kamili ili upange kuangalia.';

  @override
  String get errorSlotTaken =>
      'Mtu mwingine amechukua muda huo sasa hivi. Chagua mwingine.';

  @override
  String get errorSlotUnavailable =>
      'Muda huo haupatikani tena. Chagua mwingine.';

  @override
  String get errorOverlappingBooking => 'Tayari una miadi muda huo.';

  @override
  String get errorListingAlreadyBooked =>
      'Tayari una miadi inayokuja kwa chumba hiki.';

  @override
  String get errorTooManyBookings =>
      'Una miadi mingi inayokuja. Ghairi mmoja kwanza.';

  @override
  String get errorNotCancellable => 'Miadi hii haiwezi kughairiwa tena.';

  @override
  String get payTitle => 'Lipa amana ya kuangalia';

  @override
  String payAmount(String amount) {
    return 'Amana: $amount';
  }

  @override
  String get payRules =>
      'Utarudishiwa ukighairi mapema au ukifika. Itahesabiwa kwenye kodi ukichukua chumba. Utaipoteza usipofika.';

  @override
  String get payWallet => 'Lipa kwa';

  @override
  String get payPhone => 'Namba ya simu ya kulipia';

  @override
  String get payPhoneInvalid => 'Weka namba ya simu ya Tanzania.';

  @override
  String paySubmit(String amount) {
    return 'Lipa $amount';
  }

  @override
  String get walletMpesa => 'M-Pesa';

  @override
  String get walletAirtel => 'Airtel Money';

  @override
  String get walletMixx => 'Mixx by Yas';

  @override
  String get paymentWaitTitle => 'Thibitisha malipo';

  @override
  String paymentWaitBody(String amount) {
    return 'Angalia simu yako na uweke PIN kulipa $amount. Tunakushikilia muda huu hadi hapo.';
  }

  @override
  String paymentWaitCountdown(String time) {
    return 'Muda uliobaki: $time';
  }

  @override
  String get paymentFailedTitle => 'Malipo hayakukamilika';

  @override
  String get paymentFailedBody => 'Miadi haijawekwa na hakuna pesa iliyokatwa.';

  @override
  String get paymentPickAnother => 'Chagua muda mwingine';

  @override
  String get viewingStatusAwaitingPayment => 'Inasubiri malipo';

  @override
  String get viewingStatusExpired => 'Haikulipwa';

  @override
  String get errorPaymentInProgress =>
      'Maliza au ghairi malipo yako mengine ya amana kwanza.';

  @override
  String get errorPaymentUnavailable =>
      'Huduma ya malipo haipatikani. Jaribu tena baadaye kidogo.';

  @override
  String get errorInvalidPhone =>
      'Weka namba sahihi ya simu ya Tanzania ya kulipia.';

  @override
  String get depositStatusAwaitingPayment => 'Amana: inasubiri malipo';

  @override
  String get depositStatusPaymentFailed => 'Amana: haikulipwa';

  @override
  String get depositStatusHeld => 'Amana imeshikiliwa';

  @override
  String get depositStatusRefundInProgress => 'Inarudishwa';

  @override
  String get depositStatusRefunded => 'Amana imerudishwa';

  @override
  String get depositStatusForfeited => 'Amana imepotea';

  @override
  String get depositStatusCredited => 'Imehesabiwa kwenye kodi';

  @override
  String depositHeldAmount(String amount) {
    return 'Amana iliyoshikiliwa: $amount';
  }

  @override
  String get depositRuleCancel => 'Ukighairi sasa utarudishiwa amana yote.';

  @override
  String get depositRuleAttend =>
      'Fika kuangalia ili urudishiwe amana. Usipofika, utaipoteza.';

  @override
  String get depositsTitle => 'Amana';

  @override
  String get depositsEmpty =>
      'Bado huna amana. Unalipa amana unapopanga kuangalia chumba.';

  @override
  String depositsCreditTotal(String amount) {
    return 'Salio la kodi: $amount';
  }

  @override
  String depositPaidFrom(String wallet, String phone) {
    return '$wallet $phone';
  }

  @override
  String get takeRoom => 'Nachukua chumba hiki';

  @override
  String get viewMyDeal => 'Angalia mkataba wangu';

  @override
  String get dealTitle => 'Mkataba wangu';

  @override
  String get dealRequestedTitle => 'Tunasubiri ofa';

  @override
  String get dealRequestedBody =>
      'Tunakubaliana masharti na mwenye nyumba. Utapata SMS ofa yako ikiwa tayari.';

  @override
  String get dealMonthlyRent => 'Kodi kwa mwezi';

  @override
  String dealRentTotal(String months) {
    return 'Kodi ya miezi $months';
  }

  @override
  String get dealCommission => 'Ada ya huduma';

  @override
  String get dealCredit => 'Salio la kodi';

  @override
  String get dealTotal => 'Jumla ya kulipa';

  @override
  String dealMoveIn(String date) {
    return 'Tarehe ya kuhamia: $date';
  }

  @override
  String dealOfferExpires(String when) {
    return 'Saini na ulipe kabla ya $when';
  }

  @override
  String get dealReadAndSign => 'Soma na usaini';

  @override
  String dealPay(String amount) {
    return 'Lipa $amount';
  }

  @override
  String get dealSignedByYou =>
      'Umesaini mkataba. Lipa sasa ili kushikilia chumba.';

  @override
  String get dealPaymentPending => 'Malipo yako yanashughulikiwa.';

  @override
  String get dealPaymentContinue => 'Angalia malipo';

  @override
  String get dealPaidTitle => 'Tunasubiri mwenye nyumba asaini';

  @override
  String dealPaidBody(String when) {
    return 'Mwenye nyumba atasaini kabla ya $when. Asiposaini, utarudishiwa pesa zako zote.';
  }

  @override
  String dealPaidBodyLender(String when, String lender) {
    return 'Mwenye nyumba atasaini kabla ya $when. Asiposaini, tutarudisha pesa zote kwa $lender.';
  }

  @override
  String get dealClosedTitle => 'Chumba ni chako';

  @override
  String dealReference(String reference) {
    return 'Kumbukumbu: $reference';
  }

  @override
  String dealAmountPaid(String amount) {
    return 'Umelipa: $amount';
  }

  @override
  String get dealOpenLease => 'Fungua mkataba';

  @override
  String get dealExpiredTitle => 'Muda wa ofa umepita';

  @override
  String get dealCancelledTitle => 'Mkataba umesitishwa';

  @override
  String dealRefundInProgress(String amount) {
    return 'Pesa zinarudishwa: $amount';
  }

  @override
  String dealRefunded(String amount) {
    return 'Umerudishiwa: $amount';
  }

  @override
  String get dealStatusRequested => 'Imeombwa';

  @override
  String get dealStatusOffered => 'Ofa iko tayari';

  @override
  String get dealStatusTenantSigned => 'Umesaini';

  @override
  String get dealStatusPaid => 'Imelipwa';

  @override
  String get dealStatusSigned => 'Imesainiwa';

  @override
  String get dealStatusClosed => 'Imekamilika';

  @override
  String get dealStatusExpired => 'Muda umepita';

  @override
  String get dealStatusCancelled => 'Imesitishwa';

  @override
  String get dealPayTitle => 'Lipia chumba';

  @override
  String get dealPayMethod => 'Lipa kwa';

  @override
  String get dealPayBank => 'Uhamisho wa benki';

  @override
  String get dealWaitTitle => 'Tunasubiri malipo';

  @override
  String dealWaitWalletBody(String amount) {
    return 'Angalia simu yako na uweke PIN kulipa $amount.';
  }

  @override
  String dealWaitBankBody(String amount) {
    return 'Hamisha $amount kwenda akaunti hii. Tumia kumbukumbu hii kama ilivyo ili tutambue malipo yako.';
  }

  @override
  String get dealBankName => 'Benki';

  @override
  String get dealBankAccountName => 'Jina la akaunti';

  @override
  String get dealBankAccountNumber => 'Namba ya akaunti';

  @override
  String get dealBankReference => 'Kumbukumbu';

  @override
  String get dealCopied => 'Imenakiliwa';

  @override
  String get dealPaymentFailed =>
      'Malipo hayakufanikiwa. Hakuna pesa iliyokatwa.';

  @override
  String get leaseTitle => 'Mkataba wa pango';

  @override
  String get leaseScrollToSign => 'Soma hadi mwisho ili usaini';

  @override
  String get leaseSign => 'Saini';

  @override
  String get signNidaLabel => 'Namba ya NIDA';

  @override
  String get signNidaHelp => 'Tarakimu 20 za kitambulisho chako cha taifa';

  @override
  String get signCheckNida => 'Hakiki NIDA';

  @override
  String signVerifiedAs(String name) {
    return 'NIDA imethibitishwa: $name. Tumekutumia namba kwa SMS.';
  }

  @override
  String get signCodeLabel => 'Namba ya tarakimu 6';

  @override
  String get signSubmit => 'Saini mkataba';

  @override
  String get signDone => 'Umesaini mkataba';

  @override
  String get myHomeTitle => 'Nyumba yangu';

  @override
  String get myHomeEmpty =>
      'Bado huna mkataba. Baada ya kuangalia chumba, gusa \"Nachukua chumba hiki\".';

  @override
  String get dealNotFound => 'Mkataba huu haupatikani.';

  @override
  String get errorNotAttended =>
      'Unaweza kuchukua chumba baada ya kuhudhuria kukiangalia.';

  @override
  String get errorDealExists =>
      'Tayari una mkataba unaoendelea wa chumba hiki.';

  @override
  String get errorOfferExpired => 'Muda wa ofa hii umepita.';

  @override
  String get errorDealState =>
      'Hili haliwezekani sasa. Vuta chini kuonyesha upya.';

  @override
  String get errorNotSigned => 'Saini mkataba kabla ya kulipa.';

  @override
  String get errorInvalidNida => 'Weka namba ya NIDA yenye tarakimu 20.';

  @override
  String get errorNidaNotFound => 'Namba hiyo ya NIDA haikupatikana.';

  @override
  String get errorNidaMismatch =>
      'Jina la NIDA hii halilingani na jina la akaunti yako.';

  @override
  String get errorIdentityUnavailable =>
      'Uhakiki wa NIDA haupatikani sasa. Jaribu tena baadaye.';

  @override
  String get errorNameRequired => 'Weka jina lako kamili kabla ya kusaini.';

  @override
  String get errorNotVerified => 'Hakiki namba yako ya NIDA kwanza.';

  @override
  String get signLoading => 'Inafungua chumba…';

  @override
  String get signUnavailableTitle => 'Chumba hiki hakipatikani tena';

  @override
  String get signUnavailableBody =>
      'Kimeshapangishwa au kimeondolewa kwenye programu. Vyumba hivi vilivyothibitishwa viko karibu:';

  @override
  String get signUnavailableNone =>
      'Kimeshapangishwa au kimeondolewa kwenye programu.';

  @override
  String get signRevokedTitle => 'Bango hili halitumiki tena';

  @override
  String get signNotFoundTitle => 'Hatukupata bango hili';

  @override
  String get signBrowseRooms => 'Tazama vyumba';

  @override
  String get rentTitle => 'Kodi';

  @override
  String rentNextDue(String amount, String date) {
    return 'Kodi inayofuata: $amount tarehe $date';
  }

  @override
  String rentDueInDays(int days) {
    String _temp0 = intl.Intl.pluralLogic(
      days,
      locale: localeName,
      other: 'Inadaiwa baada ya siku $days',
      one: 'Inadaiwa kesho',
    );
    return '$_temp0';
  }

  @override
  String get rentDueToday => 'Inadaiwa leo';

  @override
  String rentDaysLate(int days) {
    String _temp0 = intl.Intl.pluralLogic(
      days,
      locale: localeName,
      other: 'Imechelewa siku $days',
      one: 'Imechelewa siku 1',
    );
    return '$_temp0';
  }

  @override
  String get rentAllPaid => 'Kodi yote imelipwa. Hakuna kinachodaiwa sasa.';

  @override
  String get rentPay => 'Lipa kodi';

  @override
  String get rentPayTitle => 'Lipa kodi';

  @override
  String get rentStatusActive => 'Inakusanywa';

  @override
  String get rentStatusPaused => 'Imesitishwa';

  @override
  String get rentStatusEnded => 'Imeisha';

  @override
  String get rentPausedNote =>
      'Ukusanyaji wa kodi umesitishwa. Huwezi kulipa kwenye programu kwa sasa.';

  @override
  String get rentEndedNote => 'Ukusanyaji wa kodi umeisha.';

  @override
  String get rentHistory => 'Miezi iliyopita';

  @override
  String get rentHistoryEmpty => 'Bado hakuna miezi iliyopita.';

  @override
  String rentMonthPaid(String date) {
    return 'Imelipwa $date';
  }

  @override
  String get rentMonthPaidOutside => 'Imelipwa nje ya programu';

  @override
  String get rentMonthCancelled => 'Imeghairiwa';

  @override
  String get rentMonthOpen => 'Haijalipwa';

  @override
  String get rentWaitTitle => 'Inasubiri malipo';

  @override
  String get rentPaidTitle => 'Kodi imelipwa';

  @override
  String get rentPaidSnack => 'Kodi imelipwa. Asante!';

  @override
  String get rentPaymentFailed =>
      'Malipo hayakufanikiwa. Pesa yoyote iliyokatwa inarudishwa.';

  @override
  String get errorNotOldest =>
      'Lipa kwanza mwezi wa zamani zaidi ambao haujalipwa.';

  @override
  String get errorTooEarly => 'Mwezi huu hauwezi kulipwa bado.';

  @override
  String get errorRentPaused => 'Ukusanyaji wa kodi wa nyumba hii umesitishwa.';

  @override
  String get errorNotPayable => 'Mwezi huu hauwezi kulipwa.';

  @override
  String get errorPaymentPending => 'Malipo ya mwezi huu tayari yanaendelea.';

  @override
  String get servicesTitle => 'Huduma';

  @override
  String get billFee => 'Ada ya huduma';

  @override
  String get billAmount => 'Kiasi';

  @override
  String get billTotal => 'Jumla';

  @override
  String get statusProcessing => 'Inashughulikiwa';

  @override
  String get statusRefundInProgress => 'Marejesho yanaendelea';

  @override
  String get statusRefunded => 'Imerejeshwa';

  @override
  String get statusAwaitingPayment => 'Inasubiri malipo';

  @override
  String get statusPaymentFailed => 'Malipo hayakufanikiwa';

  @override
  String get statusDelivered => 'Imekamilika';

  @override
  String get servicesBillPayTitle => 'LUKU na bili ya maji';

  @override
  String get servicesBillPayBody =>
      'Nunua tokeni za umeme au lipa bili ya DAWASA kwa pesa ya simu.';

  @override
  String get servicesBillHistory => 'Malipo yangu ya bili';

  @override
  String get billPayTitle => 'Lipa bili';

  @override
  String get billKindLuku => 'LUKU';

  @override
  String get billKindDawasa => 'Maji DAWASA';

  @override
  String get billMeterNumber => 'Namba ya mita';

  @override
  String get billAccountNumber => 'Namba ya akaunti';

  @override
  String get billLookUp => 'Tafuta';

  @override
  String billCustomer(String name) {
    return 'Jina: $name';
  }

  @override
  String billOutstanding(String amount) {
    return 'Deni la bili: $amount';
  }

  @override
  String billAmountRange(String min, String max) {
    return 'Kuanzia $min hadi $max';
  }

  @override
  String billPayButton(String amount) {
    return 'Lipa $amount';
  }

  @override
  String get billPaySheetTitle => 'Lipa kwa pesa ya simu';

  @override
  String get billPayContinue => 'Lipa sasa';

  @override
  String get errorInvalidNumber => 'Hakiki namba kisha ujaribu tena.';

  @override
  String get errorAccountNotFound => 'Hatukupata mita au akaunti hiyo.';

  @override
  String get errorProviderUnavailable =>
      'Huduma ya bili haijibu. Tafadhali jaribu tena baadaye kidogo.';

  @override
  String get errorAmountOutOfRange =>
      'Weka kiasi kilicho ndani ya kiwango kinachoruhusiwa.';

  @override
  String get errorNothingToPay => 'Akaunti hii haina bili ya kulipa.';

  @override
  String get errorLimitReached => 'Unaweza kuhifadhi hadi namba 10.';

  @override
  String get errorDuplicateAccount => 'Namba hii tayari imehifadhiwa.';

  @override
  String get errorBillPaymentPending =>
      'Malipo ya bili hii tayari yanaendelea.';

  @override
  String get errorBillNotPayable => 'Bili hii haiwezi kulipwa tena.';

  @override
  String get billWaitTitle => 'Malipo ya bili';

  @override
  String billWaitApprove(String amount) {
    return 'Thibitisha malipo ya $amount kwenye simu yako.';
  }

  @override
  String get billProcessingBody =>
      'Malipo yamepokelewa. Tunakamilisha na mtoa huduma.';

  @override
  String get billTokenTitle => 'Tokeni yako ya LUKU';

  @override
  String billUnits(String units) {
    return 'Uniti $units';
  }

  @override
  String billReceipt(String receipt) {
    return 'Risiti: $receipt';
  }

  @override
  String get billDawasaPaid => 'Bili ya maji imelipwa';

  @override
  String get billCopyToken => 'Nakili tokeni';

  @override
  String get billTokenCopied => 'Tokeni imenakiliwa';

  @override
  String get billPaymentFailedBody =>
      'Malipo hayakufanikiwa. Hakuna pesa iliyokatwa.';

  @override
  String billRefundInProgressBody(String amount) {
    return 'Hatukuweza kukamilisha ununuzi wako. $amount zako zinarejeshwa.';
  }

  @override
  String billRefundedBody(String amount) {
    return '$amount zako zimerejeshwa kwenye pochi yako.';
  }

  @override
  String get billSaveNumber => 'Hifadhi namba hii';

  @override
  String get billNickname => 'Jina, mfano Nyumbani';

  @override
  String get billSave => 'Hifadhi';

  @override
  String get billNumberSaved => 'Imehifadhiwa';

  @override
  String get billPayAnother => 'Lipa bili nyingine';

  @override
  String get billHistoryEmpty => 'Bado hujalipa bili yoyote.';

  @override
  String get servicesMovingTitle => 'Gari la kuhamia';

  @override
  String get servicesMovingBody =>
      'Kodi Kirikuu au Canter, pamoja na wasaidizi, kuhamisha vitu vyako.';

  @override
  String get servicesMyMoves => 'Safari zangu za kuhamia';

  @override
  String get moveRequestTitle => 'Kodi gari la kuhamia';

  @override
  String get moveSizeLabel => 'Gari';

  @override
  String get moveSizeKirikuu => 'Kirikuu';

  @override
  String get moveSizeKirikuuBody => 'Gari dogo: vitu vya chumba kimoja';

  @override
  String get moveSizeCanter => 'Canter';

  @override
  String get moveSizeCanterBody => 'Gari kubwa: vitu vya nyumba nzima';

  @override
  String get moveDateLabel => 'Siku';

  @override
  String get moveDatePick => 'Chagua siku';

  @override
  String get moveWindowLabel => 'Muda';

  @override
  String get moveWindowMorning => 'Asubuhi';

  @override
  String get moveWindowMidday => 'Mchana';

  @override
  String get moveWindowAfternoon => 'Alasiri';

  @override
  String get movePickupLabel => 'Mahali pa kupakia';

  @override
  String get movePickupNote => 'Maelekezo, mf. geti la bluu nyuma ya msikiti';

  @override
  String get moveDestinationLabel => 'Unakokwenda';

  @override
  String get moveDestinationPrefilled =>
      'Nyumba yako mpya imejazwa. Sogeza ramani kubadilisha.';

  @override
  String get moveDestinationNote => 'Maelekezo ya unakokwenda';

  @override
  String get moveHelpersLabel => 'Wasaidizi';

  @override
  String get moveTenantNote => 'Jambo jingine dereva anapaswa kujua';

  @override
  String get moveSubmit => 'Omba bei';

  @override
  String get moveSizeRequired => 'Chagua gari';

  @override
  String get moveDateRequired => 'Chagua siku';

  @override
  String get moveWindowRequired => 'Chagua muda';

  @override
  String get moveRequestedSnack => 'Ombi limetumwa. Tutakutumia bei.';

  @override
  String get movesEmpty => 'Bado hujaomba gari.';

  @override
  String get moveNew => 'Kodi gari';

  @override
  String get moveDetailTitle => 'Gari la kuhamia';

  @override
  String get moveStatusRequested => 'Inasubiri bei';

  @override
  String get moveStatusQuoted => 'Bei iko tayari';

  @override
  String get moveStatusQuoteExpired => 'Bei imepita muda';

  @override
  String get moveStatusBooked => 'Imethibitishwa';

  @override
  String get moveStatusCompleted => 'Imekamilika';

  @override
  String get moveStatusCancelledTenant => 'Imesitishwa';

  @override
  String get moveStatusCancelledStaff => 'Imesitishwa na Digital Dalali';

  @override
  String get moveWaitingQuoteBody =>
      'Tunatafuta dereva. Utapata bei hapa na kwa SMS.';

  @override
  String moveQuoteExpires(String when) {
    return 'Lipa kabla ya $when';
  }

  @override
  String moveQuoteExpiresIn(String time) {
    return 'Inaisha baada ya $time';
  }

  @override
  String moveAcceptPay(String amount) {
    return 'Kubali na ulipe $amount';
  }

  @override
  String get movePaySheetTitle => 'Lipia gari';

  @override
  String movePayingBody(String amount) {
    return 'Thibitisha malipo ya $amount kwenye simu yako.';
  }

  @override
  String get movePaymentFailed =>
      'Malipo hayakufanikiwa. Unaweza kujaribu tena.';

  @override
  String get moveBookedBody =>
      'Gari lako limethibitishwa. Dereva atakupigia kabla ya kufika.';

  @override
  String get moveMover => 'Dereva';

  @override
  String get moveCopyPhone => 'Nakili namba';

  @override
  String get movePhoneCopied => 'Namba imenakiliwa';

  @override
  String get moveCancel => 'Sitisha safari';

  @override
  String get moveCancelConfirm => 'Sitisha safari hii? Utarudishiwa pesa yote.';

  @override
  String get moveWithdraw => 'Futa ombi';

  @override
  String get moveWithdrawConfirm => 'Futa ombi hili?';

  @override
  String get moveKeep => 'Hapana, endelea';

  @override
  String get moveCancelTooLate =>
      'Muda wa kusitisha kwenye app umepita. Tafadhali wasiliana nasi.';

  @override
  String get moveExpiredBody =>
      'Bei hii imepita muda wake. Unaweza kuomba tena.';

  @override
  String get moveAskAgain => 'Omba tena';

  @override
  String moveCancelReason(String reason) {
    return 'Sababu: $reason';
  }

  @override
  String moveRefundInProgress(String amount) {
    return 'Pesa yako $amount inarudishwa.';
  }

  @override
  String moveRefunded(String amount) {
    return 'Umerudishiwa $amount.';
  }

  @override
  String moveHelpersValue(int count) {
    return 'Wasaidizi $count';
  }

  @override
  String get errorMoveDate => 'Chagua siku kuanzia kesho.';

  @override
  String get errorMovePoint => 'Chagua sehemu zote mbili kwenye ramani.';

  @override
  String get errorQuoteExpired => 'Bei hii imepita muda. Omba bei mpya.';

  @override
  String get errorMoveNotPayable => 'Safari hii haiwezi kulipiwa.';

  @override
  String get errorMovePaymentPending => 'Malipo ya safari hii yanaendelea.';

  @override
  String get errorMoveNotCancellable => 'Safari hii haiwezi kusitishwa.';

  @override
  String get financingTitle => 'Gawa kodi ya awali';

  @override
  String financingIntro(String lender) {
    return '$lender inaweza kulipa mkataba huu sasa na ukailipa kwa awamu.';
  }

  @override
  String financingDisclaimer(String lender) {
    return '$lender ndiye mkopeshaji, si Digital Dalali. Takwimu za mpango zinatoka $lender.';
  }

  @override
  String financingApply(String lender) {
    return 'Omba kwa $lender';
  }

  @override
  String financingSentTitle(String lender) {
    return 'Ombi lako limetumwa kwa $lender.';
  }

  @override
  String financingSentBody(String lender) {
    return '$lender hujibu ndani ya saa 48. Bado unaweza kulipa kawaida.';
  }

  @override
  String financingOfferTitle(String lender) {
    return 'Ofa kutoka $lender';
  }

  @override
  String financingPlanInstalments(int count, String amount) {
    return 'Awamu $count za $amount';
  }

  @override
  String financingPlanTotal(String lender, String amount) {
    return 'Jumla ya kulipa $lender: $amount';
  }

  @override
  String get financingAccept => 'Kubali mpango';

  @override
  String get financingDecline => 'Kataa';

  @override
  String get financingSignFirstTitle => 'Saini mkataba kwanza';

  @override
  String get financingSignFirst =>
      'Soma na usaini mkataba, kisha urudi kukubali mpango.';

  @override
  String financingAcceptedTitle(String lender) {
    return 'Tunasubiri $lender ilipe';
  }

  @override
  String financingAcceptedBody(String lender, String amount) {
    return '$lender imeombwa kulipa $amount. Tutakujulisha malipo yakifika.';
  }

  @override
  String financingFundedTitle(String lender) {
    return 'Imelipwa na $lender';
  }

  @override
  String financingDeclinedTitle(String lender) {
    return '$lender imekataa ombi lako.';
  }

  @override
  String get financingClosedTitle => 'Ombi hili limefungwa.';

  @override
  String get financingPayNormally => 'Bado unaweza kulipa mkataba kawaida.';

  @override
  String get financingWithdraw => 'Ondoa ombi';

  @override
  String get financingIncomeBand => 'Kipato cha mwezi';

  @override
  String get financingIncomeSource => 'Chanzo kikuu cha kipato';

  @override
  String get financingEmployer => 'Mwajiri au biashara (si lazima)';

  @override
  String get financingConsentAgree => 'Ninakubali';

  @override
  String get financingSubmit => 'Tuma ombi';

  @override
  String get incomeBandLt300k => 'Chini ya TSh 300,000';

  @override
  String get incomeBand300k700k => 'TSh 300,000–700,000';

  @override
  String get incomeBand700k1500k => 'TSh 700,000–1,500,000';

  @override
  String get incomeBandGt1500k => 'Zaidi ya TSh 1,500,000';

  @override
  String get incomeSourceSalaried => 'Mshahara';

  @override
  String get incomeSourceBusiness => 'Biashara';

  @override
  String get incomeSourceCasual => 'Vibarua';

  @override
  String get incomeSourceOther => 'Nyingine';

  @override
  String dealPaidByLender(String lender) {
    return 'Imelipwa na $lender. Utailipa $lender kwa masharti yao.';
  }

  @override
  String get dealLenderPaymentPending => 'Tunasubiri mkopeshaji alipe.';

  @override
  String get errorFinancingUnavailable =>
      'Mkopo wa kugawa kodi haupatikani kwa mkataba huu.';

  @override
  String get errorFinancingConsentRequired =>
      'Kubali kwanza kushiriki taarifa zako na mkopeshaji.';

  @override
  String get errorApplicationOpen =>
      'Tayari una ombi lililo wazi kwa mkataba huu.';

  @override
  String get errorLenderUnavailable =>
      'Mkopeshaji hapatikani sasa. Jaribu tena baadaye.';

  @override
  String get errorFinancingNotAcceptable =>
      'Mpango huu hauwezi kukubaliwa tena.';

  @override
  String get errorFinancingNotWithdrawable => 'Ombi hili tayari limefungwa.';
}
