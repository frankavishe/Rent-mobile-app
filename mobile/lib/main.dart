import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'app.dart';
import 'core/preferences.dart';
import 'features/deals/deals_providers.dart';
import 'features/deals/take_room_button.dart';
import 'features/favourites/favourite_heart.dart';
import 'features/financing/financing_panel.dart';
import 'features/landlord_request/request_fab.dart';
import 'features/listings/detail_screen.dart';
import 'features/listings/feed_screen.dart';
import 'features/rent/rent_section.dart';
import 'features/viewings/book_button.dart';
import 'features/viewings/viewing_detail_screen.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final prefs = await SharedPreferences.getInstance();
  runApp(
    ProviderScope(
      overrides: [
        sharedPreferencesProvider.overrideWithValue(prefs),
        // Favourites plug their heart into the listings screens (listings stays independent).
        cardTrailingBuilderProvider.overrideWithValue((listing) => FavouriteHeart(listing: listing)),
        detailFavouriteActionProvider
            .overrideWithValue((listing) => FavouriteHeart(listing: listing, onImage: false)),
        // Landlord requests plug their "Nina Chumba / Nyumba" button into the feed.
        feedFabBuilderProvider.overrideWithValue(() => const RequestFab()),
        // Viewings plug their "Book a viewing" bar into listing detail.
        detailBottomActionProvider.overrideWithValue((listing) => BookViewingButton(listing: listing)),
        // Deals plug "Take this room" / "View my deal" into viewing detail.
        viewingDetailActionProvider.overrideWithValue((viewing) => TakeRoomButton(viewing: viewing)),
        // Rent management plugs its section into My home (deals never imports rent).
        myHomeExtraProvider.overrideWithValue((_) => const RentSection()),
        // Rent-split financing plugs its panel under a deal's payment options (deals never imports financing).
        dealPaymentExtraProvider.overrideWithValue((deal) => FinancingPanel(deal: deal)),
      ],
      child: const DalaliApp(),
    ),
  );
}
