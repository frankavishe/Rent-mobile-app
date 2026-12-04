import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'app.dart';
import 'core/preferences.dart';
import 'features/favourites/favourite_heart.dart';
import 'features/listings/detail_screen.dart';
import 'features/listings/feed_screen.dart';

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
      ],
      child: const DalaliApp(),
    ),
  );
}
