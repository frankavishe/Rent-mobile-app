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

  @override
  String get requestFab => 'Nina Chumba / Nyumba';

  @override
  String get requestTitle => 'List your room or house';

  @override
  String get requestIntro =>
      'Move the map so the pin sits on the property. A Dalali scout will call you and visit.';

  @override
  String get requestUseMyLocation => 'Use my location';

  @override
  String get requestLocationUnavailable =>
      'Couldn\'t get your location. Move the map to the property.';

  @override
  String get requestContactPhone => 'Phone the scout should call';

  @override
  String get requestType => 'Type (optional)';

  @override
  String get requestNote => 'Note for the scout (optional)';

  @override
  String get requestNoteHint => 'e.g. Near Shekilango Rd, blue gate';

  @override
  String get requestSubmit => 'Send request';

  @override
  String get requestSentTitle => 'Request sent';

  @override
  String get requestSentBody =>
      'Thank you! A Dalali scout will call you soon. You can follow your request under Settings → My requests.';

  @override
  String get ok => 'OK';

  @override
  String get myRequestsTitle => 'My requests';

  @override
  String get myRequestsEmpty =>
      'You haven\'t sent any requests yet. Tap \"Nina Chumba / Nyumba\" on the home screen to list a property.';

  @override
  String requestSentOn(String date) {
    return 'Sent $date';
  }

  @override
  String requestRejectionReason(String reason) {
    return 'Reason: $reason';
  }

  @override
  String requestNumber(int id) {
    return 'Request #$id';
  }

  @override
  String get cancel => 'Cancel';

  @override
  String get scoutAssignmentsTitle => 'My assignments';

  @override
  String get scoutAssignmentsEmpty =>
      'No assignments yet. Staff will assign landlord requests to you.';

  @override
  String get scoutWaitingUpload => 'Waiting to upload';

  @override
  String get scoutUploading => 'Uploading…';

  @override
  String scoutUploadFailed(String reason) {
    return 'Upload failed: $reason';
  }

  @override
  String get scoutUploadNow => 'Upload now';

  @override
  String scoutNoticeUploaded(int id) {
    return 'Visit for request #$id uploaded.';
  }

  @override
  String scoutNoticeDiscarded(int id) {
    return 'Request #$id is no longer yours or was closed. Its saved visit was removed.';
  }

  @override
  String scoutNoticeRemoved(int id) {
    return 'Request #$id was reassigned or closed and was removed from this phone.';
  }

  @override
  String get scoutNotFound => 'This assignment is no longer available.';

  @override
  String get scoutLandlordPhone => 'Landlord phone';

  @override
  String get scoutStepConsent => '1. Landlord consent';

  @override
  String get scoutConsentMissing => 'Consent not recorded yet';

  @override
  String get scoutStepRecord => '2. Record the walkthrough';

  @override
  String scoutMediaCount(int videos, int photos) {
    return '$videos of 2 videos, $photos photos';
  }

  @override
  String get scoutOpenCamera => 'Open camera';

  @override
  String get scoutStepChecklist => '3. Fill in the checklist and submit';

  @override
  String get scoutOpenChecklist => 'Open checklist';

  @override
  String get scoutRecord => 'Record';

  @override
  String get scoutStop => 'Stop';

  @override
  String get scoutTakePhoto => 'Photo';

  @override
  String get scoutDone => 'Done';

  @override
  String scoutRecordingLeft(String time) {
    return '$time left';
  }

  @override
  String get scoutCameraUnavailable => 'The camera isn\'t available.';

  @override
  String get scoutLocationOff =>
      'Turn on location to record. Every video must show where it was filmed.';

  @override
  String get scoutLocationDenied =>
      'Allow location access for Dalali to record. Every video must show where it was filmed.';

  @override
  String get scoutLocationTimeout =>
      'Couldn\'t get a GPS fix. Move to an open spot and try again.';

  @override
  String get scoutGpsPoorTitle => 'Weak GPS signal';

  @override
  String scoutGpsPoorBody(int metres) {
    return 'Your location is only accurate to about $metres m. Wait a moment for a better fix, or record anyway.';
  }

  @override
  String get scoutRecordAnyway => 'Record anyway';

  @override
  String get scoutMismatchTitle => 'Far from the pin';

  @override
  String scoutMismatchBody(int metres) {
    return 'You are about $metres m from the landlord\'s pin. Move closer, or explain why the pin is wrong.';
  }

  @override
  String get scoutMismatchHint => 'Explanation';

  @override
  String get scoutContinue => 'Continue';

  @override
  String get scoutMaxVideos => 'You\'ve recorded the most videos allowed (2).';

  @override
  String get scoutMaxPhotos => 'You\'ve taken the most photos allowed (10).';

  @override
  String get scoutChecklistTitle => 'Checklist';

  @override
  String get scoutFieldTitle => 'Listing title';

  @override
  String get scoutFieldDescription => 'Description';

  @override
  String get scoutFieldLandlordName => 'Landlord\'s name';

  @override
  String get scoutFieldType => 'Type';

  @override
  String get scoutFieldNeighborhood => 'Neighbourhood';

  @override
  String get scoutFieldRent => 'Monthly rent (TSh)';

  @override
  String get scoutFieldAdvance => 'Months paid in advance';

  @override
  String get scoutFieldLuku => 'Electricity (LUKU)';

  @override
  String get scoutFieldWater => 'Water (DAWASA)';

  @override
  String get waterPipedInside => 'Piped inside';

  @override
  String get waterSharedTap => 'Shared tap';

  @override
  String get waterNone => 'No DAWASA water';

  @override
  String get waterOther => 'Other source';

  @override
  String get scoutFieldLandmark => 'Nearby landmark';

  @override
  String get scoutRequired => 'Required';

  @override
  String get scoutRentRange => 'Enter a whole amount from 10,000 to 10,000,000';

  @override
  String get scoutNeedVideo => 'Record at least one walkthrough video first.';

  @override
  String get scoutSubmitVisit => 'Submit visit';

  @override
  String get scoutQueued => 'Saved. It uploads as soon as you\'re online.';

  @override
  String get errorConsentRequired =>
      'Record the landlord\'s consent before submitting.';

  @override
  String get errorMismatchExplanation =>
      'You were far from the pin. Add an explanation when recording, then submit again.';

  @override
  String get errorVideoRequired => 'Record at least one walkthrough video.';

  @override
  String get scoutConsentExplain =>
      'Ask the landlord to agree to the listing. They get an SMS with a code. By reading the code to you, they agree that the room is listed on Digital Dalali. Their phone number and exact address stay private.';

  @override
  String get scoutConsentSendCode => 'Send consent code';

  @override
  String scoutConsentCodeSent(String phone) {
    return 'Code sent to $phone. Ask the landlord to read it to you.';
  }

  @override
  String get scoutConsentCodeLabel => 'Consent code';

  @override
  String get scoutConsentReceived => 'Consent received';

  @override
  String get scoutConsentReceivedSms => 'Confirmed by SMS code';

  @override
  String get scoutConsentManualPending =>
      'Manual consent: signed slip photographed. Staff will check it.';

  @override
  String get scoutConsentManual => 'Manual consent (paper slip)';

  @override
  String get scoutConsentManualHint =>
      'Only when the landlord\'s phone can\'t get the SMS: photograph the signed consent slip.';

  @override
  String get scoutConsentNeedsConnection =>
      'Sending a code needs a connection. Without data, use manual consent.';

  @override
  String get scoutSlipTitle => 'Consent slip';

  @override
  String get scoutSlipInstructions =>
      'Lay the signed slip flat in good light so the name and signature can be read.';

  @override
  String get scoutSlipPhotograph => 'Photograph slip';

  @override
  String get scoutSlipRetake => 'Retake';

  @override
  String get scoutSlipRemove => 'Remove';

  @override
  String get errorConsentRecorded =>
      'Consent for this request is already recorded.';

  @override
  String get earningsTitle => 'My earnings';

  @override
  String get earningsPendingTotal => 'Pending';

  @override
  String get earningsPaidTotal => 'Paid';

  @override
  String get earningsEmpty =>
      'No earnings yet. You earn a payment for every listing staff approve from your visits.';

  @override
  String get payoutStatusPending => 'Pending';

  @override
  String get payoutStatusPaid => 'Paid';

  @override
  String earningsApprovedOn(String date) {
    return 'Approved $date';
  }

  @override
  String earningsPaidOn(String date) {
    return 'Paid $date';
  }

  @override
  String get viewingBook => 'Book a viewing';

  @override
  String get viewingPickTitle => 'Choose a viewing time';

  @override
  String get viewingTimesNote =>
      'Times are Dar es Salaam time. A refundable deposit holds your time.';

  @override
  String get viewingNoSlots =>
      'No viewing times are available right now. Check again later.';

  @override
  String get viewingPickSlot => 'Pick a time';

  @override
  String viewingConfirm(String when) {
    return 'Book $when';
  }

  @override
  String get viewingBookedTitle => 'Viewing booked';

  @override
  String viewingBookedBody(String when) {
    return 'We\'ve told the landlord to expect you on $when. You\'ll get an SMS reminder before the viewing.';
  }

  @override
  String get myViewingsTitle => 'My viewings';

  @override
  String get myViewingsUpcoming => 'Upcoming';

  @override
  String get myViewingsPast => 'Past';

  @override
  String get myViewingsEmpty =>
      'No viewings yet. Open a room and tap “Book a viewing”.';

  @override
  String get viewingStatusConfirmed => 'Confirmed';

  @override
  String get viewingStatusCancelled => 'Cancelled';

  @override
  String get viewingStatusCancelledStaff => 'Cancelled by Dalali';

  @override
  String get viewingStatusAttended => 'Attended';

  @override
  String get viewingStatusNoShow => 'Missed';

  @override
  String get viewingCancel => 'Cancel viewing';

  @override
  String get viewingCancelConfirm =>
      'Cancel this viewing? The landlord will be told.';

  @override
  String get viewingKeep => 'Keep it';

  @override
  String get viewingCancelled => 'Viewing cancelled.';

  @override
  String get viewingLateChange =>
      'It\'s too close to the viewing to cancel in the app. Please contact support.';

  @override
  String get viewingExactLocation => 'Exact location';

  @override
  String get viewingLocationLater =>
      'The exact location appears here on the day of your viewing.';

  @override
  String get viewingOpenListing => 'View room';

  @override
  String get viewingNameTitle => 'Your name';

  @override
  String get viewingNameBody =>
      'The landlord sees your name so they know who is coming. Your phone number stays private.';

  @override
  String get viewingNameLabel => 'Full name';

  @override
  String get viewingNameSave => 'Continue';

  @override
  String get viewingNameRequired => 'Enter your full name to book a viewing.';

  @override
  String get errorSlotTaken =>
      'Someone just booked that time. Pick another one.';

  @override
  String get errorSlotUnavailable =>
      'That time is no longer available. Pick another one.';

  @override
  String get errorOverlappingBooking =>
      'You already have a viewing at that time.';

  @override
  String get errorListingAlreadyBooked =>
      'You already have an upcoming viewing for this room.';

  @override
  String get errorTooManyBookings =>
      'You have too many upcoming viewings. Cancel one first.';

  @override
  String get errorNotCancellable => 'This viewing can no longer be cancelled.';

  @override
  String get payTitle => 'Pay the viewing deposit';

  @override
  String payAmount(String amount) {
    return 'Deposit: $amount';
  }

  @override
  String get payRules =>
      'You get it back if you cancel in time or attend. It counts toward rent if you take the room. You lose it if you don\'t show up.';

  @override
  String get payWallet => 'Pay with';

  @override
  String get payPhone => 'Phone number to pay from';

  @override
  String get payPhoneInvalid => 'Enter a Tanzanian mobile number.';

  @override
  String paySubmit(String amount) {
    return 'Pay $amount';
  }

  @override
  String get walletMpesa => 'M-Pesa';

  @override
  String get walletAirtel => 'Airtel Money';

  @override
  String get walletMixx => 'Mixx by Yas';

  @override
  String get paymentWaitTitle => 'Confirm the payment';

  @override
  String paymentWaitBody(String amount) {
    return 'Check your phone and enter your PIN to pay $amount. We hold the time for you until then.';
  }

  @override
  String paymentWaitCountdown(String time) {
    return 'Time left: $time';
  }

  @override
  String get paymentFailedTitle => 'Payment not completed';

  @override
  String get paymentFailedBody =>
      'The viewing was not booked and no money was taken.';

  @override
  String get paymentPickAnother => 'Pick another time';

  @override
  String get viewingStatusAwaitingPayment => 'Awaiting payment';

  @override
  String get viewingStatusExpired => 'Not paid';

  @override
  String get errorPaymentInProgress =>
      'Finish or cancel your other deposit payment first.';

  @override
  String get errorPaymentUnavailable =>
      'The payment service is unavailable. Please try again shortly.';

  @override
  String get errorInvalidPhone =>
      'Enter a valid Tanzanian mobile number to pay from.';

  @override
  String get depositStatusAwaitingPayment => 'Deposit: awaiting payment';

  @override
  String get depositStatusPaymentFailed => 'Deposit: not paid';

  @override
  String get depositStatusHeld => 'Deposit held';

  @override
  String get depositStatusRefundInProgress => 'Refund in progress';

  @override
  String get depositStatusRefunded => 'Deposit refunded';

  @override
  String get depositStatusForfeited => 'Deposit lost';

  @override
  String get depositStatusCredited => 'Credited to rent';

  @override
  String depositHeldAmount(String amount) {
    return 'Deposit held: $amount';
  }

  @override
  String get depositRuleCancel =>
      'Cancel now and you get the full deposit back.';

  @override
  String get depositRuleAttend =>
      'Attend the viewing to get your deposit back. If you don\'t show up, you lose it.';

  @override
  String get depositsTitle => 'Deposits';

  @override
  String get depositsEmpty =>
      'No deposits yet. You pay one when you book a viewing.';

  @override
  String depositsCreditTotal(String amount) {
    return 'Rent credit: $amount';
  }

  @override
  String depositPaidFrom(String wallet, String phone) {
    return '$wallet $phone';
  }

  @override
  String get takeRoom => 'Take this room';

  @override
  String get viewMyDeal => 'View my deal';

  @override
  String get dealTitle => 'My deal';

  @override
  String get dealRequestedTitle => 'Waiting for the offer';

  @override
  String get dealRequestedBody =>
      'We are agreeing the terms with the landlord. You will get an SMS when your offer is ready.';

  @override
  String get dealMonthlyRent => 'Monthly rent';

  @override
  String dealRentTotal(String months) {
    return 'Rent for $months months';
  }

  @override
  String get dealCommission => 'Service fee';

  @override
  String get dealCredit => 'Rent credit';

  @override
  String get dealTotal => 'Total to pay';

  @override
  String dealMoveIn(String date) {
    return 'Move-in date: $date';
  }

  @override
  String dealOfferExpires(String when) {
    return 'Sign and pay by $when';
  }

  @override
  String get dealReadAndSign => 'Read and sign';

  @override
  String dealPay(String amount) {
    return 'Pay $amount';
  }

  @override
  String get dealSignedByYou =>
      'You signed the lease. Pay now to hold the room.';

  @override
  String get dealPaymentPending => 'Your payment is being processed.';

  @override
  String get dealPaymentContinue => 'See payment';

  @override
  String get dealPaidTitle => 'Waiting for the landlord to sign';

  @override
  String dealPaidBody(String when) {
    return 'The landlord signs by $when. If they don\'t, you get all your money back.';
  }

  @override
  String dealPaidBodyLender(String when, String lender) {
    return 'The landlord signs by $when. If they don\'t, we return all the money to $lender.';
  }

  @override
  String get dealClosedTitle => 'The room is yours';

  @override
  String dealReference(String reference) {
    return 'Reference: $reference';
  }

  @override
  String dealAmountPaid(String amount) {
    return 'Paid: $amount';
  }

  @override
  String get dealOpenLease => 'Open lease';

  @override
  String get dealExpiredTitle => 'The offer expired';

  @override
  String get dealCancelledTitle => 'The deal was cancelled';

  @override
  String dealRefundInProgress(String amount) {
    return 'Refund in progress: $amount';
  }

  @override
  String dealRefunded(String amount) {
    return 'Refunded: $amount';
  }

  @override
  String get dealStatusRequested => 'Requested';

  @override
  String get dealStatusOffered => 'Offer ready';

  @override
  String get dealStatusTenantSigned => 'Signed by you';

  @override
  String get dealStatusPaid => 'Paid';

  @override
  String get dealStatusSigned => 'Signed';

  @override
  String get dealStatusClosed => 'Closed';

  @override
  String get dealStatusExpired => 'Expired';

  @override
  String get dealStatusCancelled => 'Cancelled';

  @override
  String get dealPayTitle => 'Pay for the room';

  @override
  String get dealPayMethod => 'Pay with';

  @override
  String get dealPayBank => 'Bank transfer';

  @override
  String get dealWaitTitle => 'Waiting for payment';

  @override
  String dealWaitWalletBody(String amount) {
    return 'Check your phone and enter your PIN to pay $amount.';
  }

  @override
  String dealWaitBankBody(String amount) {
    return 'Transfer $amount to this account. Use the reference exactly so we can match your payment.';
  }

  @override
  String get dealBankName => 'Bank';

  @override
  String get dealBankAccountName => 'Account name';

  @override
  String get dealBankAccountNumber => 'Account number';

  @override
  String get dealBankReference => 'Reference';

  @override
  String get dealCopied => 'Copied';

  @override
  String get dealPaymentFailed =>
      'The payment did not go through. No money was taken.';

  @override
  String get leaseTitle => 'Lease';

  @override
  String get leaseScrollToSign => 'Read to the end to sign';

  @override
  String get leaseSign => 'Sign';

  @override
  String get signNidaLabel => 'NIDA number';

  @override
  String get signNidaHelp => 'The 20 digits on your national ID';

  @override
  String get signCheckNida => 'Check NIDA';

  @override
  String signVerifiedAs(String name) {
    return 'NIDA confirmed: $name. We sent you a code by SMS.';
  }

  @override
  String get signCodeLabel => '6-digit code';

  @override
  String get signSubmit => 'Sign the lease';

  @override
  String get signDone => 'You signed the lease';

  @override
  String get myHomeTitle => 'My home';

  @override
  String get myHomeEmpty =>
      'No deals yet. After a viewing, tap \"Take this room\".';

  @override
  String get dealNotFound => 'This deal was not found.';

  @override
  String get errorNotAttended =>
      'You can take a room after you attend its viewing.';

  @override
  String get errorDealExists => 'You already have an open deal for this room.';

  @override
  String get errorOfferExpired => 'This offer has expired.';

  @override
  String get errorDealState => 'This can\'t be done now. Pull down to refresh.';

  @override
  String get errorNotSigned => 'Sign the lease before you pay.';

  @override
  String get errorInvalidNida => 'Enter the 20-digit NIDA number.';

  @override
  String get errorNidaNotFound => 'That NIDA number was not found.';

  @override
  String get errorNidaMismatch =>
      'The name on this NIDA doesn\'t match the name on your account.';

  @override
  String get errorIdentityUnavailable =>
      'NIDA checks are unavailable. Please try again shortly.';

  @override
  String get errorNameRequired => 'Add your full name before signing.';

  @override
  String get errorNotVerified => 'Check your NIDA number first.';

  @override
  String get signLoading => 'Opening the room…';

  @override
  String get signUnavailableTitle => 'This room is no longer available';

  @override
  String get signUnavailableBody =>
      'It has been rented or taken off the app. These verified rooms are nearby:';

  @override
  String get signUnavailableNone => 'It has been rented or taken off the app.';

  @override
  String get signRevokedTitle => 'This sign is no longer active';

  @override
  String get signNotFoundTitle => 'We couldn\'t find this sign';

  @override
  String get signBrowseRooms => 'Browse rooms';

  @override
  String get rentTitle => 'Rent';

  @override
  String rentNextDue(String amount, String date) {
    return 'Next rent: $amount on $date';
  }

  @override
  String rentDueInDays(int days) {
    String _temp0 = intl.Intl.pluralLogic(
      days,
      locale: localeName,
      other: 'Due in $days days',
      one: 'Due tomorrow',
    );
    return '$_temp0';
  }

  @override
  String get rentDueToday => 'Due today';

  @override
  String rentDaysLate(int days) {
    String _temp0 = intl.Intl.pluralLogic(
      days,
      locale: localeName,
      other: '$days days late',
      one: '1 day late',
    );
    return '$_temp0';
  }

  @override
  String get rentAllPaid => 'All rent is paid. Nothing is due right now.';

  @override
  String get rentPay => 'Pay rent';

  @override
  String get rentPayTitle => 'Pay rent';

  @override
  String get rentStatusActive => 'Collecting';

  @override
  String get rentStatusPaused => 'Paused';

  @override
  String get rentStatusEnded => 'Ended';

  @override
  String get rentPausedNote =>
      'Rent collection is paused. You can\'t pay in the app for now.';

  @override
  String get rentEndedNote => 'Rent collection has ended.';

  @override
  String get rentHistory => 'Past months';

  @override
  String get rentHistoryEmpty => 'No past months yet.';

  @override
  String rentMonthPaid(String date) {
    return 'Paid $date';
  }

  @override
  String get rentMonthPaidOutside => 'Paid outside the app';

  @override
  String get rentMonthCancelled => 'Cancelled';

  @override
  String get rentMonthOpen => 'Not paid';

  @override
  String get rentWaitTitle => 'Waiting for payment';

  @override
  String get rentPaidTitle => 'Rent paid';

  @override
  String get rentPaidSnack => 'Rent paid. Thank you!';

  @override
  String get rentPaymentFailed =>
      'The payment did not go through. Any money taken is being refunded.';

  @override
  String get errorNotOldest => 'Pay the oldest unpaid month first.';

  @override
  String get errorTooEarly => 'This month can\'t be paid yet.';

  @override
  String get errorRentPaused => 'Rent collection is paused for this home.';

  @override
  String get errorNotPayable => 'This month can\'t be paid.';

  @override
  String get errorPaymentPending =>
      'A payment for this month is already in progress.';

  @override
  String get servicesTitle => 'Services';

  @override
  String get billFee => 'Service fee';

  @override
  String get billAmount => 'Amount';

  @override
  String get billTotal => 'Total';

  @override
  String get statusProcessing => 'Processing';

  @override
  String get statusRefundInProgress => 'Refund in progress';

  @override
  String get statusRefunded => 'Refunded';

  @override
  String get statusAwaitingPayment => 'Waiting for payment';

  @override
  String get statusPaymentFailed => 'Payment failed';

  @override
  String get statusDelivered => 'Done';

  @override
  String get servicesBillPayTitle => 'LUKU and water bills';

  @override
  String get servicesBillPayBody =>
      'Buy electricity tokens or pay your DAWASA bill with mobile money.';

  @override
  String get servicesBillHistory => 'My bill payments';

  @override
  String get billPayTitle => 'Pay a bill';

  @override
  String get billKindLuku => 'LUKU';

  @override
  String get billKindDawasa => 'DAWASA water';

  @override
  String get billMeterNumber => 'Meter number';

  @override
  String get billAccountNumber => 'Account number';

  @override
  String get billLookUp => 'Look up';

  @override
  String billCustomer(String name) {
    return 'Name: $name';
  }

  @override
  String billOutstanding(String amount) {
    return 'Bill due: $amount';
  }

  @override
  String billAmountRange(String min, String max) {
    return 'From $min to $max';
  }

  @override
  String billPayButton(String amount) {
    return 'Pay $amount';
  }

  @override
  String get billPaySheetTitle => 'Pay with mobile money';

  @override
  String get billPayContinue => 'Pay now';

  @override
  String get errorInvalidNumber => 'Check the number and try again.';

  @override
  String get errorAccountNotFound => 'We couldn\'t find that meter or account.';

  @override
  String get errorProviderUnavailable =>
      'The bill service isn\'t responding. Please try again shortly.';

  @override
  String get errorAmountOutOfRange =>
      'Enter an amount within the allowed range.';

  @override
  String get errorNothingToPay => 'This account has no bill to pay.';

  @override
  String get errorLimitReached => 'You can save up to 10 numbers.';

  @override
  String get errorDuplicateAccount => 'This number is already saved.';

  @override
  String get errorBillPaymentPending =>
      'A payment for this bill is already in progress.';

  @override
  String get errorBillNotPayable => 'This bill can\'t be paid again.';

  @override
  String get billWaitTitle => 'Bill payment';

  @override
  String billWaitApprove(String amount) {
    return 'Approve the payment of $amount on your phone.';
  }

  @override
  String get billProcessingBody =>
      'Payment received. We\'re completing it with the provider.';

  @override
  String get billTokenTitle => 'Your LUKU token';

  @override
  String billUnits(String units) {
    return '$units units';
  }

  @override
  String billReceipt(String receipt) {
    return 'Receipt: $receipt';
  }

  @override
  String get billDawasaPaid => 'Water bill paid';

  @override
  String get billCopyToken => 'Copy token';

  @override
  String get billTokenCopied => 'Token copied';

  @override
  String get billPaymentFailedBody =>
      'The payment didn\'t go through. No money was taken.';

  @override
  String billRefundInProgressBody(String amount) {
    return 'We couldn\'t complete your purchase. Your $amount is being refunded.';
  }

  @override
  String billRefundedBody(String amount) {
    return 'Your $amount has been refunded to your wallet.';
  }

  @override
  String get billSaveNumber => 'Save this number';

  @override
  String get billNickname => 'Name, e.g. Nyumbani';

  @override
  String get billSave => 'Save';

  @override
  String get billNumberSaved => 'Saved';

  @override
  String get billPayAnother => 'Pay another bill';

  @override
  String get billHistoryEmpty => 'No bill payments yet.';

  @override
  String get servicesMovingTitle => 'Moving truck';

  @override
  String get servicesMovingBody =>
      'Book a Kirikuu or Canter, with helpers, to move your things.';

  @override
  String get servicesMyMoves => 'My moves';

  @override
  String get moveRequestTitle => 'Book a moving truck';

  @override
  String get moveSizeLabel => 'Truck';

  @override
  String get moveSizeKirikuu => 'Kirikuu';

  @override
  String get moveSizeKirikuuBody => 'Small truck: a room\'s worth';

  @override
  String get moveSizeCanter => 'Canter';

  @override
  String get moveSizeCanterBody => 'Large truck: a house\'s worth';

  @override
  String get moveDateLabel => 'Day';

  @override
  String get moveDatePick => 'Choose a day';

  @override
  String get moveWindowLabel => 'Time';

  @override
  String get moveWindowMorning => 'Morning';

  @override
  String get moveWindowMidday => 'Midday';

  @override
  String get moveWindowAfternoon => 'Afternoon';

  @override
  String get movePickupLabel => 'Pickup point';

  @override
  String get movePickupNote =>
      'Directions at pickup, e.g. blue gate behind the mosque';

  @override
  String get moveDestinationLabel => 'Destination';

  @override
  String get moveDestinationPrefilled =>
      'Your new home is filled in. Move the map to change it.';

  @override
  String get moveDestinationNote => 'Directions at the destination';

  @override
  String get moveHelpersLabel => 'Helpers';

  @override
  String get moveTenantNote => 'Anything else the mover should know';

  @override
  String get moveSubmit => 'Ask for a quote';

  @override
  String get moveSizeRequired => 'Choose a truck';

  @override
  String get moveDateRequired => 'Choose the day';

  @override
  String get moveWindowRequired => 'Choose a time';

  @override
  String get moveRequestedSnack => 'Request sent. We\'ll send you a quote.';

  @override
  String get movesEmpty => 'No moves yet.';

  @override
  String get moveNew => 'Book a truck';

  @override
  String get moveDetailTitle => 'Moving truck';

  @override
  String get moveStatusRequested => 'Waiting for a quote';

  @override
  String get moveStatusQuoted => 'Quote ready';

  @override
  String get moveStatusQuoteExpired => 'Quote expired';

  @override
  String get moveStatusBooked => 'Booked';

  @override
  String get moveStatusCompleted => 'Completed';

  @override
  String get moveStatusCancelledTenant => 'Cancelled';

  @override
  String get moveStatusCancelledStaff => 'Cancelled by Digital Dalali';

  @override
  String get moveWaitingQuoteBody =>
      'We\'re finding a mover. You\'ll get the quote here and by SMS.';

  @override
  String moveQuoteExpires(String when) {
    return 'Pay before $when';
  }

  @override
  String moveQuoteExpiresIn(String time) {
    return 'Expires in $time';
  }

  @override
  String moveAcceptPay(String amount) {
    return 'Accept and pay $amount';
  }

  @override
  String get movePaySheetTitle => 'Pay for the truck';

  @override
  String movePayingBody(String amount) {
    return 'Approve the payment of $amount on your phone.';
  }

  @override
  String get movePaymentFailed =>
      'The payment didn\'t go through. You can try again.';

  @override
  String get moveBookedBody =>
      'Your truck is booked. The mover will call you before they come.';

  @override
  String get moveMover => 'Mover';

  @override
  String get moveCopyPhone => 'Copy number';

  @override
  String get movePhoneCopied => 'Number copied';

  @override
  String get moveCancel => 'Cancel move';

  @override
  String get moveCancelConfirm =>
      'Cancel this move? You will get a full refund.';

  @override
  String get moveWithdraw => 'Withdraw request';

  @override
  String get moveWithdrawConfirm => 'Withdraw this request?';

  @override
  String get moveKeep => 'Keep it';

  @override
  String get moveCancelTooLate =>
      'It\'s too late to cancel in the app. Please contact support.';

  @override
  String get moveExpiredBody => 'This quote has expired. You can ask again.';

  @override
  String get moveAskAgain => 'Ask again';

  @override
  String moveCancelReason(String reason) {
    return 'Reason: $reason';
  }

  @override
  String moveRefundInProgress(String amount) {
    return 'Your refund of $amount is on its way.';
  }

  @override
  String moveRefunded(String amount) {
    return 'Your $amount has been refunded.';
  }

  @override
  String moveHelpersValue(int count) {
    return '$count helpers';
  }

  @override
  String get errorMoveDate => 'Choose a day from tomorrow.';

  @override
  String get errorMovePoint => 'Pick both places on the map.';

  @override
  String get errorQuoteExpired => 'This quote has expired. Ask for a new one.';

  @override
  String get errorMoveNotPayable => 'This move can\'t be paid.';

  @override
  String get errorMovePaymentPending =>
      'A payment for this move is already in progress.';

  @override
  String get errorMoveNotCancellable => 'This move can\'t be cancelled.';

  @override
  String get financingTitle => 'Split your advance rent';

  @override
  String financingIntro(String lender) {
    return '$lender can pay this deal now and you repay them in instalments.';
  }

  @override
  String financingDisclaimer(String lender) {
    return '$lender is the lender, not Digital Dalali. The plan\'s figures come from $lender.';
  }

  @override
  String financingApply(String lender) {
    return 'Apply with $lender';
  }

  @override
  String financingSentTitle(String lender) {
    return 'Your application was sent to $lender.';
  }

  @override
  String financingSentBody(String lender) {
    return '$lender usually replies within 48 hours. You can still pay normally.';
  }

  @override
  String financingOfferTitle(String lender) {
    return 'Offer from $lender';
  }

  @override
  String financingPlanInstalments(int count, String amount) {
    return '$count instalments of $amount';
  }

  @override
  String financingPlanTotal(String lender, String amount) {
    return 'Total to repay $lender: $amount';
  }

  @override
  String get financingAccept => 'Accept plan';

  @override
  String get financingDecline => 'Decline';

  @override
  String get financingSignFirstTitle => 'Sign the lease first';

  @override
  String get financingSignFirst =>
      'Read and sign the lease, then come back to accept the plan.';

  @override
  String financingAcceptedTitle(String lender) {
    return 'Waiting for $lender to pay';
  }

  @override
  String financingAcceptedBody(String lender, String amount) {
    return '$lender has been asked to pay $amount. We\'ll tell you when it arrives.';
  }

  @override
  String financingFundedTitle(String lender) {
    return 'Paid by $lender';
  }

  @override
  String financingDeclinedTitle(String lender) {
    return '$lender declined your application.';
  }

  @override
  String get financingClosedTitle => 'This application is closed.';

  @override
  String get financingPayNormally => 'You can still pay the deal normally.';

  @override
  String get financingWithdraw => 'Withdraw application';

  @override
  String get financingIncomeBand => 'Monthly income';

  @override
  String get financingIncomeSource => 'Main source of income';

  @override
  String get financingEmployer => 'Employer or business (optional)';

  @override
  String get financingConsentAgree => 'I agree';

  @override
  String get financingSubmit => 'Send application';

  @override
  String get incomeBandLt300k => 'Below TSh 300,000';

  @override
  String get incomeBand300k700k => 'TSh 300,000–700,000';

  @override
  String get incomeBand700k1500k => 'TSh 700,000–1,500,000';

  @override
  String get incomeBandGt1500k => 'Above TSh 1,500,000';

  @override
  String get incomeSourceSalaried => 'Salary';

  @override
  String get incomeSourceBusiness => 'Business';

  @override
  String get incomeSourceCasual => 'Casual work';

  @override
  String get incomeSourceOther => 'Other';

  @override
  String dealPaidByLender(String lender) {
    return 'Paid by $lender. You repay $lender on their terms.';
  }

  @override
  String get dealLenderPaymentPending =>
      'Waiting for the partner lender to pay.';

  @override
  String get errorFinancingUnavailable =>
      'Rent-split financing isn\'t available for this deal.';

  @override
  String get errorFinancingConsentRequired =>
      'Agree to share your details with the lender first.';

  @override
  String get errorApplicationOpen =>
      'You already have an open application for this deal.';

  @override
  String get errorLenderUnavailable =>
      'The lender can\'t be reached right now. Try again later.';

  @override
  String get errorFinancingNotAcceptable =>
      'This plan can\'t be accepted any more.';

  @override
  String get errorFinancingNotWithdrawable =>
      'This application is already closed.';
}
