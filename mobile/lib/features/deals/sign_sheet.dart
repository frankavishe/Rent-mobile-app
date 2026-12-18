import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../l10n/app_localizations.dart';
import 'deals_providers.dart';
import 'labels.dart';

/// Signs the lease: NIDA check, then the 6-digit SMS code. Returns true once signed.
Future<bool?> showSignSheet(BuildContext context, {required int dealId}) =>
    showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => SignSheet(dealId: dealId),
    );

class SignSheet extends ConsumerStatefulWidget {
  const SignSheet({super.key, required this.dealId});

  final int dealId;

  @override
  ConsumerState<SignSheet> createState() => _SignSheetState();
}

class _SignSheetState extends ConsumerState<SignSheet> {
  final _nida = TextEditingController();
  final _code = TextEditingController();
  String? _verifiedName;
  String? _error;
  bool _busy = false;

  @override
  void dispose() {
    _nida.dispose();
    _code.dispose();
    super.dispose();
  }

  Future<void> _run(Future<void> Function() action) async {
    final t = AppLocalizations.of(context);
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await action();
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = dealErrorText(t, e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _checkNida() => _run(() async {
    final started = await ref
        .read(dealActionsProvider)
        .signStart(widget.dealId, _nida.text.trim());
    if (mounted) setState(() => _verifiedName = started.verifiedName);
  });

  Future<void> _sign() => _run(() async {
    await ref.read(dealActionsProvider).sign(widget.dealId, _code.text.trim());
    if (mounted) Navigator.of(context).pop(true);
  });

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final verified = _verifiedName;
    return Padding(
      padding: EdgeInsets.fromLTRB(
        16,
        0,
        16,
        16 + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(t.signSubmit, style: theme.textTheme.titleLarge),
          const SizedBox(height: 16),
          if (verified == null) ...[
            TextField(
              key: const ValueKey('sign-nida'),
              controller: _nida,
              keyboardType: TextInputType.number,
              inputFormatters: [FilteringTextInputFormatter.allow(RegExp(r'[0-9\- ]'))],
              decoration: InputDecoration(
                labelText: t.signNidaLabel,
                helperText: t.signNidaHelp,
                errorText: _error,
                border: const OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 16),
            FilledButton(
              key: const ValueKey('sign-check-nida'),
              style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(48)),
              onPressed: _busy ? null : _checkNida,
              child: Text(t.signCheckNida),
            ),
          ] else ...[
            Text(
              t.signVerifiedAs(verified),
              key: const ValueKey('sign-verified-name'),
            ),
            const SizedBox(height: 16),
            TextField(
              key: const ValueKey('sign-code'),
              controller: _code,
              keyboardType: TextInputType.number,
              maxLength: 6,
              inputFormatters: [FilteringTextInputFormatter.digitsOnly],
              decoration: InputDecoration(
                labelText: t.signCodeLabel,
                errorText: _error,
                border: const OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 8),
            // Enabled only once the full 6-digit code is in.
            ValueListenableBuilder<TextEditingValue>(
              valueListenable: _code,
              builder: (context, value, _) => FilledButton(
                key: const ValueKey('sign-submit'),
                style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(48)),
                onPressed: _busy || value.text.trim().length != 6 ? null : _sign,
                child: Text(t.signSubmit),
              ),
            ),
          ],
        ],
      ),
    );
  }
}
