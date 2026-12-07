import 'package:flutter/material.dart';

import '../../l10n/app_localizations.dart';
import 'models.dart';

/// Opens the lease full screen. With [onSign], a Sign button is shown once the tenant has
/// scrolled to the end (or at once for a short text).
Future<T?> openLease<T>(
  BuildContext context,
  LeaseInfo lease, {
  Future<void> Function(BuildContext context)? onSign,
}) => Navigator.of(context).push<T>(
  MaterialPageRoute(builder: (_) => LeaseScreen(lease: lease, onSign: onSign)),
);

class LeaseScreen extends StatelessWidget {
  const LeaseScreen({super.key, required this.lease, this.onSign});

  final LeaseInfo lease;
  final Future<void> Function(BuildContext context)? onSign;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(t.leaseTitle)),
      body: LeaseView(lease: lease, onSign: onSign),
    );
  }
}

/// The lease text with a Kiswahili/English toggle that starts on the app language.
class LeaseView extends StatefulWidget {
  const LeaseView({super.key, required this.lease, this.onSign});

  final LeaseInfo lease;
  final Future<void> Function(BuildContext context)? onSign;

  @override
  State<LeaseView> createState() => _LeaseViewState();
}

class _LeaseViewState extends State<LeaseView> {
  final _scroll = ScrollController();
  String? _language;
  bool _readToEnd = false;

  @override
  void initState() {
    super.initState();
    _scroll.addListener(_checkEnd);
    WidgetsBinding.instance.addPostFrameCallback((_) => _checkEnd());
  }

  @override
  void dispose() {
    _scroll.dispose();
    super.dispose();
  }

  void _checkEnd() {
    if (_readToEnd || !_scroll.hasClients) return;
    final position = _scroll.position;
    if (position.pixels >= position.maxScrollExtent - 24) {
      setState(() => _readToEnd = true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final language = _language ??
        (Localizations.localeOf(context).languageCode == 'sw' ? 'sw' : 'en');
    final onSign = widget.onSign;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
          child: SegmentedButton<String>(
            key: const ValueKey('lease-lang-toggle'),
            segments: [
              ButtonSegment(value: 'sw', label: Text(t.languageSwahili)),
              ButtonSegment(value: 'en', label: Text(t.languageEnglish)),
            ],
            selected: {language},
            onSelectionChanged: (s) => setState(() => _language = s.first),
          ),
        ),
        Expanded(
          child: SingleChildScrollView(
            controller: _scroll,
            padding: const EdgeInsets.all(16),
            child: SelectableText(
              widget.lease.body(language),
              key: const ValueKey('lease-text'),
              style: theme.textTheme.bodyMedium?.copyWith(height: 1.5),
            ),
          ),
        ),
        if (onSign != null)
          SafeArea(
            top: false,
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  if (!_readToEnd)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 8),
                      child: Text(
                        t.leaseScrollToSign,
                        textAlign: TextAlign.center,
                        style: theme.textTheme.bodySmall,
                      ),
                    ),
                  FilledButton(
                    key: const ValueKey('lease-sign'),
                    style: FilledButton.styleFrom(
                      minimumSize: const Size.fromHeight(48),
                    ),
                    onPressed: _readToEnd ? () => onSign(context) : null,
                    child: Text(t.leaseSign),
                  ),
                ],
              ),
            ),
          ),
      ],
    );
  }
}
