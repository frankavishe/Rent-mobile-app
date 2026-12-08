import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api_client.dart';
import '../../l10n/app_localizations.dart';
import '../listings/listing_card.dart';
import 'models.dart';
import 'signs_providers.dart';

/// Opened from a gate sign link `/s/<code>` (Phase 6). An available room goes straight
/// to its listing; otherwise explains why and offers nearby rooms or the feed.
class SignScreen extends ConsumerStatefulWidget {
  const SignScreen({super.key, required this.code});

  final String code;

  @override
  ConsumerState<SignScreen> createState() => _SignScreenState();
}

class _SignScreenState extends ConsumerState<SignScreen> {
  bool _left = false;

  void _openListing(int id) {
    if (_left) return;
    _left = true;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) context.go('/listing/$id');
    });
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final result = ref.watch(signResolutionProvider(widget.code));
    return Scaffold(
      appBar: AppBar(title: const Text('Digital Dalali')),
      body: result.when(
        loading: () => _Message(
          key: const ValueKey('sign-loading'),
          title: t.signLoading,
          progress: true,
        ),
        error: (error, _) {
          if (error is ApiException && error.code == 'sign_not_found') {
            return _Message(
              key: const ValueKey('sign-not-found'),
              icon: Icons.qr_code_2,
              title: t.signNotFoundTitle,
              action: const _BrowseButton(),
            );
          }
          return _Message(
            key: const ValueKey('sign-error'),
            icon: Icons.wifi_off,
            title: t.offline,
            action: FilledButton(
              onPressed: () => ref.invalidate(signResolutionProvider(widget.code)),
              child: Text(t.retry),
            ),
          );
        },
        data: (sign) {
          switch (sign.state) {
            case SignState.available:
              _openListing(sign.listingId!);
              return const Center(child: CircularProgressIndicator());
            case SignState.revoked:
              return _Message(
                key: const ValueKey('sign-revoked'),
                icon: Icons.block,
                title: t.signRevokedTitle,
                action: const _BrowseButton(),
              );
            case SignState.unavailable:
              return _Unavailable(sign: sign);
          }
        },
      ),
    );
  }
}

class _Unavailable extends StatelessWidget {
  const _Unavailable({required this.sign});

  final SignResolution sign;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    if (sign.suggestions.isEmpty) {
      return _Message(
        key: const ValueKey('sign-unavailable'),
        icon: Icons.home_work_outlined,
        title: t.signUnavailableTitle,
        body: t.signUnavailableNone,
        action: const _BrowseButton(),
      );
    }
    final theme = Theme.of(context);
    return ListView(
      key: const ValueKey('sign-unavailable'),
      padding: const EdgeInsets.all(16),
      children: [
        Text(t.signUnavailableTitle, style: theme.textTheme.titleLarge),
        const SizedBox(height: 8),
        Text(t.signUnavailableBody),
        const SizedBox(height: 12),
        for (final listing in sign.suggestions)
          ListingCardTile(
            key: ValueKey('sign-suggestion-${listing.id}'),
            listing: listing,
            onTap: () => context.go('/listing/${listing.id}'),
          ),
        const SizedBox(height: 8),
        const _BrowseButton(),
      ],
    );
  }
}

class _BrowseButton extends StatelessWidget {
  const _BrowseButton();

  @override
  Widget build(BuildContext context) => OutlinedButton(
    key: const ValueKey('sign-browse'),
    onPressed: () => context.go('/'),
    child: Text(AppLocalizations.of(context).signBrowseRooms),
  );
}

class _Message extends StatelessWidget {
  const _Message({super.key, this.icon, required this.title, this.body, this.action, this.progress = false});

  final IconData? icon;
  final String title;
  final String? body;
  final Widget? action;
  final bool progress;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (icon != null) Icon(icon, size: 56, color: theme.colorScheme.primary),
            const SizedBox(height: 12),
            Text(title, textAlign: TextAlign.center, style: theme.textTheme.titleMedium),
            if (body != null) ...[const SizedBox(height: 8), Text(body!, textAlign: TextAlign.center)],
            if (progress) ...[const SizedBox(height: 20), const CircularProgressIndicator()],
            if (action != null) ...[const SizedBox(height: 16), action!],
          ],
        ),
      ),
    );
  }
}
