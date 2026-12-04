import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../l10n/app_localizations.dart';
import '../auth/auth_providers.dart';
import '../listings/models.dart';
import 'name_dialog.dart';

/// "Book a viewing" bar under a listing's details. Anonymous users log in first and
/// users without a name are asked for one, then the slot picker opens.
class BookViewingButton extends ConsumerWidget {
  const BookViewingButton({super.key, required this.listing});

  final ListingDetail listing;

  Future<void> _open(BuildContext context, WidgetRef ref) async {
    final user = await ref.read(authProvider.future).catchError((_) => null);
    if (!context.mounted) return;
    if (user == null) {
      final loggedIn = await context.push<bool>('/login');
      if (loggedIn != true || !context.mounted) return;
    }
    if (!await ensureName(context, ref) || !context.mounted) return;
    await context.push<bool>('/listing/${listing.card.id}/book');
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
        child: FilledButton.icon(
          key: const ValueKey('book-viewing'),
          style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(48)),
          onPressed: () => _open(context, ref),
          icon: const Icon(Icons.event_available_outlined),
          label: Text(AppLocalizations.of(context).viewingBook),
        ),
      ),
    );
  }
}
