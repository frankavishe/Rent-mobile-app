import 'package:dalali/core/token_storage.dart';
import 'package:dalali/features/auth/auth_repository.dart';
import 'package:dalali/features/favourites/favourite_heart.dart';
import 'package:dalali/features/favourites/favourites_repository.dart';
import 'package:dalali/features/favourites/favourites_screen.dart';
import 'package:dalali/features/listings/feed_screen.dart';
import 'package:dalali/features/listings/listings_repository.dart';
import 'package:dalali/features/listings/models.dart';
import 'package:dalali/features/settings/locale_provider.dart';
import 'package:dalali/features/settings/settings_screen.dart';
import 'package:dalali/core/preferences.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'helpers.dart';

MemoryTokenStorage loggedIn() => MemoryTokenStorage(tokens: const Tokens(access: 'a', refresh: 'r'));

GoRouter _router(Widget home) => GoRouter(routes: [
      GoRoute(path: '/', builder: (_, _) => home),
      GoRoute(path: '/login', builder: (_, _) => const Scaffold(body: Text('login screen'))),
      GoRoute(path: '/listing/:id', builder: (_, _) => const Scaffold(body: Text('detail screen'))),
    ]);

List _overrides({
  required TokenStorage storage,
  FakeFavouritesRepository? favourites,
  FakeAuthRepository? auth,
  List<ListingCard> cards = const [],
}) =>
    [
      tokenStorageProvider.overrideWithValue(storage),
      authRepositoryProvider.overrideWithValue(auth ?? FakeAuthRepository()),
      favouritesRepositoryProvider.overrideWithValue(favourites ?? FakeFavouritesRepository()),
      listingsRepositoryProvider.overrideWithValue(FakeListingsRepository(cards: cards)),
      cardTrailingBuilderProvider.overrideWithValue((l) => FavouriteHeart(listing: l)),
    ];

FavouriteItem item(int id, {bool available = true}) => FavouriteItem(
      listing: ListingCard.fromJson(cardJson(id: id, favourite: true)),
      available: available,
      createdAt: null,
    );

void main() {
  testWidgets('anonymous heart tap goes to login', (tester) async {
    final favourites = FakeFavouritesRepository();
    await tester.pumpWidget(testRouterApp(
      _router(const FeedScreen()),
      overrides: _overrides(
        storage: MemoryTokenStorage(),
        favourites: favourites,
        cards: [ListingCard.fromJson(cardJson(id: 1))],
      ),
    ));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('heart-1')));
    await tester.pumpAndSettle();
    expect(find.text('login screen'), findsOneWidget);
    expect(favourites.added, isEmpty);
  });

  testWidgets('logged-in heart toggles save and remove', (tester) async {
    final favourites = FakeFavouritesRepository();
    await tester.pumpWidget(testRouterApp(
      _router(const FeedScreen()),
      overrides: _overrides(
        storage: loggedIn(),
        favourites: favourites,
        cards: [ListingCard.fromJson(cardJson(id: 1))],
      ),
    ));
    await tester.pumpAndSettle();
    expect(find.byIcon(Icons.favorite_border), findsOneWidget);

    await tester.tap(find.byKey(const ValueKey('heart-1')));
    await tester.pumpAndSettle();
    expect(favourites.added, [1]);
    expect(find.byIcon(Icons.favorite), findsOneWidget);

    await tester.tap(find.byKey(const ValueKey('heart-1')));
    await tester.pumpAndSettle();
    expect(favourites.removed, [1]);
    expect(find.byIcon(Icons.favorite_border), findsOneWidget);
  });

  testWidgets('failed save reverts the heart', (tester) async {
    await tester.pumpWidget(testRouterApp(
      _router(const FeedScreen()),
      overrides: _overrides(
        storage: loggedIn(),
        favourites: FakeFavouritesRepository(failWrites: true),
        cards: [ListingCard.fromJson(cardJson(id: 1))],
      ),
    ));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('heart-1')));
    await tester.pumpAndSettle();
    expect(find.byIcon(Icons.favorite_border), findsOneWidget);
    expect(find.text('Something went wrong'), findsOneWidget);
  });

  testWidgets('favourites screen asks anonymous users to log in', (tester) async {
    await tester.pumpWidget(testRouterApp(
      _router(const FavouritesScreen()),
      overrides: _overrides(storage: MemoryTokenStorage()),
    ));
    await tester.pumpAndSettle();
    expect(find.text('Log in to save rooms'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('favourites-login')));
    await tester.pumpAndSettle();
    expect(find.text('login screen'), findsOneWidget);
  });

  testWidgets('favourites screen shows empty state', (tester) async {
    await tester.pumpWidget(testRouterApp(
      _router(const FavouritesScreen()),
      overrides: _overrides(storage: loggedIn()),
    ));
    await tester.pumpAndSettle();
    expect(find.text('Tap the heart on a room to save it here'), findsOneWidget);
  });

  testWidgets('favourites screen lists saved rooms and flags unavailable ones', (tester) async {
    tester.view.physicalSize = const Size(800, 2400);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final favourites = FakeFavouritesRepository(items: [item(1), item(2, available: false)]);
    await tester.pumpWidget(testRouterApp(
      _router(const FavouritesScreen()),
      overrides: _overrides(storage: loggedIn(), favourites: favourites),
    ));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('favourite-1')), findsOneWidget);
    expect(find.byKey(const ValueKey('favourite-2')), findsOneWidget);
    expect(find.text('Not available'), findsOneWidget);

    // Unavailable rooms don't open; available ones do.
    await tester.tap(find.byKey(const ValueKey('favourite-2')));
    await tester.pumpAndSettle();
    expect(find.text('detail screen'), findsNothing);

    // Removing the unavailable room drops it from the list.
    await tester.tap(find.byTooltip('Delete'));
    await tester.pumpAndSettle();
    expect(favourites.removed, [2]);
    expect(find.byKey(const ValueKey('favourite-2')), findsNothing);

    await tester.tap(find.byKey(const ValueKey('favourite-1')));
    await tester.pumpAndSettle();
    expect(find.text('detail screen'), findsOneWidget);
  });

  group('settings', () {
    Future<SharedPreferences> prefs() async {
      SharedPreferences.setMockInitialValues({});
      return SharedPreferences.getInstance();
    }

    testWidgets('switches language and saves it', (tester) async {
      final p = await prefs();
      final auth = FakeAuthRepository();
      await tester.pumpWidget(testRouterApp(
        _router(const SettingsScreen()),
        overrides: [
          ..._overrides(storage: loggedIn(), auth: auth),
          sharedPreferencesProvider.overrideWithValue(p),
        ],
      ));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('language-en')));
      await tester.pumpAndSettle();
      expect(p.getString('locale'), 'en');
      expect(auth.updatedLanguages, ['en']);
      final container = ProviderScope.containerOf(tester.element(find.byType(SettingsScreen)));
      expect(container.read(localeProvider).languageCode, 'en');
    });

    testWidgets('shows phone and logs out', (tester) async {
      final storage = loggedIn();
      await tester.pumpWidget(testRouterApp(
        _router(const SettingsScreen()),
        overrides: [
          ..._overrides(storage: storage),
          sharedPreferencesProvider.overrideWithValue(await prefs()),
        ],
      ));
      await tester.pumpAndSettle();
      expect(find.text('Logged in as +255712345678'), findsOneWidget);
      await tester.scrollUntilVisible(find.byKey(const ValueKey('settings-logout')), 100);
      await tester.tap(find.byKey(const ValueKey('settings-logout')));
      await tester.pumpAndSettle();
      expect(storage.tokens, isNull);
      expect(find.byKey(const ValueKey('settings-login')), findsOneWidget);
    });
  });
}
