import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../l10n/app_localizations.dart';
import '../auth/auth_providers.dart';
import '../listings/models.dart';
import 'favourites_providers.dart';

/// Heart toggle for a listing. Anonymous users are sent to login first.
class FavouriteHeart extends ConsumerWidget {
  const FavouriteHeart({super.key, required this.listing, this.onImage = true});

  final ListingCard listing;

  /// Drawn over a photo (white on a dark disc) rather than in an app bar.
  final bool onImage;

  Future<void> _toggle(BuildContext context, WidgetRef ref, bool current) async {
    final t = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.maybeOf(context);
    var target = !current;
    if (ref.read(currentUserIdProvider) == null) {
      messenger?.showSnackBar(SnackBar(content: Text(t.loginToSave)));
      final loggedIn = await context.push<bool>('/login');
      if (loggedIn != true) return;
      target = true; // The intent was to save it.
    }
    try {
      await ref.read(favouriteOverridesProvider.notifier).set(listing.id, target);
    } catch (_) {
      messenger?.showSnackBar(SnackBar(content: Text(t.loadError)));
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final saved = ref.watch(favouriteOverridesProvider.select((m) => m[listing.id])) ??
        listing.isFavourite;
    final loggedIn = ref.watch(currentUserIdProvider) != null;
    final isFavourite = loggedIn && saved;
    final icon = Icon(
      isFavourite ? Icons.favorite : Icons.favorite_border,
      color: isFavourite ? Colors.redAccent : (onImage ? Colors.white : null),
    );
    final button = IconButton(
      key: ValueKey('heart-${listing.id}'),
      tooltip: t.navFavourites,
      onPressed: () => _toggle(context, ref, isFavourite),
      icon: icon,
    );
    if (!onImage) return button;
    return DecoratedBox(
      decoration: const BoxDecoration(color: Colors.black38, shape: BoxShape.circle),
      child: button,
    );
  }
}
