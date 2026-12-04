import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../l10n/app_localizations.dart';
import '../auth/auth_providers.dart';

/// Asks for the user's full name (the landlord's alert names who is coming) and saves it.
/// Returns true once a name is saved.
Future<bool> promptForName(BuildContext context, WidgetRef ref) async {
  final saved = await showDialog<bool>(
    context: context,
    builder: (_) => const _NameDialog(),
  );
  return saved == true;
}

/// Makes sure the logged-in user has a name, asking for it when missing.
Future<bool> ensureName(BuildContext context, WidgetRef ref) async {
  final user = ref.read(authProvider).value;
  if (user != null && user.fullName.trim().isNotEmpty) return true;
  return promptForName(context, ref);
}

class _NameDialog extends ConsumerStatefulWidget {
  const _NameDialog();

  @override
  ConsumerState<_NameDialog> createState() => _NameDialogState();
}

class _NameDialogState extends ConsumerState<_NameDialog> {
  final _controller = TextEditingController();
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final t = AppLocalizations.of(context);
    final name = _controller.text.trim();
    if (name.length < 2) {
      setState(() => _error = t.viewingNameRequired);
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref.read(authProvider.notifier).updateFullName(name);
      if (mounted) Navigator.of(context).pop(true);
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _saving = false;
        _error = e.isNetwork ? t.offline : t.loadError;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    return AlertDialog(
      title: Text(t.viewingNameTitle),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(t.viewingNameBody),
          const SizedBox(height: 12),
          TextField(
            key: const ValueKey('viewing-name-field'),
            controller: _controller,
            autofocus: true,
            textCapitalization: TextCapitalization.words,
            maxLength: 120,
            decoration: InputDecoration(
              labelText: t.viewingNameLabel,
              errorText: _error,
            ),
            onSubmitted: (_) => _save(),
          ),
        ],
      ),
      actions: [
        TextButton(
          onPressed: _saving ? null : () => Navigator.of(context).pop(false),
          child: Text(t.cancel),
        ),
        FilledButton(
          key: const ValueKey('viewing-name-save'),
          onPressed: _saving ? null : _save,
          child: Text(t.viewingNameSave),
        ),
      ],
    );
  }
}
