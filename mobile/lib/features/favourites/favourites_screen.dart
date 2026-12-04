import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api_client.dart';
import '../../l10n/app_localizations.dart';
import '../auth/auth_providers.dart';
import '../listings/listing_card.dart';
import 'favourite_heart.dart';
import 'favourites_providers.dart';

class FavouritesScreen extends ConsumerWidget {
  const FavouritesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final loggedIn = ref.watch(currentUserIdProvider) != null;
    final favourites = ref.watch(favouritesProvider);
    return Scaffold(
      appBar: AppBar(title: Text(t.favouritesTitle)),
      body: !loggedIn
          ? _Message(
              icon: Icons.lock_outline,
              text: t.loginToSave,
              action: FilledButton(
                key: const ValueKey('favourites-login'),
                onPressed: () => context.push<bool>('/login'),
                child: Text(t.logIn),
              ),
            )
          : RefreshIndicator(
              onRefresh: () => ref.refresh(favouritesProvider.future),
              child: favourites.when(
                data: (items) => items.isEmpty
                    ? _Message(icon: Icons.favorite_border, text: t.noFavourites)
                    : ListView.builder(
                        physics: const AlwaysScrollableScrollPhysics(),
                        padding: const EdgeInsets.symmetric(vertical: 6),
                        itemCount: items.length,
                        itemBuilder: (context, i) {
                          final item = items[i];
                          return ListingCardTile(
                            key: ValueKey('favourite-${item.listing.id}'),
                            listing: item.listing,
                            dimmed: !item.available,
                            trailing: item.available
                                ? FavouriteHeart(listing: item.listing)
                                : _UnavailableChip(listingId: item.listing.id),
                            onTap: item.available
                                ? () => context.push('/listing/${item.listing.id}')
                                : null,
                          );
                        },
                      ),
                loading: () => const Center(child: CircularProgressIndicator()),
                error: (error, _) => _Message(
                  icon: Icons.wifi_off,
                  text: error is ApiException && error.isNetwork ? t.offline : t.loadError,
                  action: FilledButton(
                    onPressed: () => ref.invalidate(favouritesProvider),
                    child: Text(t.retry),
                  ),
                ),
              ),
            ),
    );
  }
}

/// Shown on saved rooms that are no longer available; tapping removes them.
class _UnavailableChip extends ConsumerWidget {
  const _UnavailableChip({required this.listingId});

  final int listingId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    return InputChip(
      label: Text(t.unavailable),
      onDeleted: () async {
        try {
          await ref.read(favouriteOverridesProvider.notifier).set(listingId, false);
        } catch (_) {
          // Stays in the list; the user can retry.
        }
      },
    );
  }
}

class _Message extends StatelessWidget {
  const _Message({required this.icon, required this.text, this.action});

  final IconData icon;
  final String text;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    return ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      children: [
        const SizedBox(height: 120),
        Icon(icon, size: 56, color: Theme.of(context).colorScheme.outline),
        const SizedBox(height: 12),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 32),
          child: Text(text, textAlign: TextAlign.center, style: Theme.of(context).textTheme.titleMedium),
        ),
        if (action != null) ...[const SizedBox(height: 12), Center(child: action!)],
      ],
    );
  }
}
