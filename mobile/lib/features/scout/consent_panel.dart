import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api_client.dart';
import '../../l10n/app_localizations.dart';
import 'assignments_screen.dart';
import 'models.dart';
import 'scout_providers.dart';
import 'scout_repository.dart';
import 'visit_queue.dart';

String consentErrorText(AppLocalizations t, String? code) => switch (code) {
  'network' => t.scoutConsentNeedsConnection,
  'invalid_code' => t.invalidCode,
  'code_expired' => t.codeExpired,
  'too_many_attempts' => t.tooManyAttempts,
  'otp_rate_limited' => t.rateLimited,
  'consent_recorded' => t.errorConsentRecorded,
  _ => scoutErrorText(t, code),
};

/// Step 1 of an assignment: landlord consent by SMS code (needs a connection) or by a
/// photographed paper slip (works offline) (FR-018..FR-020a).
class ConsentPanel extends ConsumerStatefulWidget {
  const ConsentPanel({super.key, required this.assignment, this.draft});

  final Assignment assignment;
  final VisitDraft? draft;

  @override
  ConsumerState<ConsentPanel> createState() => _ConsentPanelState();
}

class _ConsentPanelState extends ConsumerState<ConsentPanel> {
  final _code = TextEditingController();
  ConsentCodeSent? _sent;
  Timer? _timer;
  int _resendLeft = 0;
  bool _busy = false;
  String? _error;

  int get _id => widget.assignment.id;

  @override
  void dispose() {
    _timer?.cancel();
    _code.dispose();
    super.dispose();
  }

  void _startCountdown(int seconds) {
    _timer?.cancel();
    setState(() => _resendLeft = seconds);
    _timer = Timer.periodic(const Duration(seconds: 1), (timer) {
      if (!mounted) {
        timer.cancel();
        return;
      }
      setState(() => _resendLeft--);
      if (_resendLeft <= 0) timer.cancel();
    });
  }

  Future<void> _send() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    final assignments = ref.read(assignmentsProvider.notifier);
    try {
      final sent = await ref.read(scoutRepositoryProvider).sendConsentCode(_id);
      if (!mounted) return;
      setState(() => _sent = sent);
      _startCountdown(sent.resendIn);
      // The request is now "visited" on the server.
      unawaited(assignments.refresh());
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _error = e.code);
      if (e.code == 'consent_recorded') unawaited(assignments.refresh());
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _verify() async {
    final code = _code.text.trim();
    if (code.length != 6) {
      setState(() => _error = 'invalid_code');
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final consent = await ref.read(scoutRepositoryProvider).verifyConsentCode(_id, code);
      await ref.read(assignmentsProvider.notifier).recordConsent(_id, consent);
      if (!mounted) return;
      _timer?.cancel();
      setState(() => _sent = null);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.code);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _removeSlip() async {
    final draft = draftFor(ref, _id)..consentSlipPath = null;
    await ref.read(visitQueueProvider.notifier).save(draft);
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final consent = widget.assignment.consent;
    final slip = widget.draft?.consentSlipPath;
    final uploading = widget.draft?.state == DraftState.uploading;

    if (consent != null) {
      return Column(
        key: const ValueKey('consent-received'),
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(t.scoutConsentReceived),
          Text(
            consent.method == 'sms' ? t.scoutConsentReceivedSms : t.scoutConsentManualPending,
            style: theme.textTheme.bodySmall,
          ),
        ],
      );
    }

    if (slip != null) {
      return Column(
        key: const ValueKey('consent-slip-taken'),
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(t.scoutConsentManualPending),
          const SizedBox(height: 6),
          Wrap(
            spacing: 8,
            children: [
              OutlinedButton.icon(
                key: const ValueKey('consent-slip-retake'),
                onPressed: uploading ? null : () => context.push('/scout/$_id/slip'),
                icon: const Icon(Icons.photo_camera_outlined),
                label: Text(t.scoutSlipRetake),
              ),
              TextButton(
                key: const ValueKey('consent-slip-remove'),
                onPressed: uploading ? null : _removeSlip,
                child: Text(t.scoutSlipRemove),
              ),
            ],
          ),
        ],
      );
    }

    final sent = _sent;
    final canSend = !_busy && _resendLeft <= 0;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(t.scoutConsentMissing),
        const SizedBox(height: 4),
        Text(t.scoutConsentExplain, style: theme.textTheme.bodySmall),
        const SizedBox(height: 8),
        FilledButton.tonalIcon(
          key: const ValueKey('consent-send'),
          onPressed: canSend ? _send : null,
          icon: const Icon(Icons.sms_outlined),
          label: Text(
            _resendLeft > 0
                ? t.resendIn(_resendLeft)
                : sent == null
                ? t.scoutConsentSendCode
                : t.resendCode,
          ),
        ),
        if (sent != null) ...[
          const SizedBox(height: 8),
          Text(t.scoutConsentCodeSent(sent.phone), key: const ValueKey('consent-code-sent')),
          const SizedBox(height: 8),
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: TextField(
                  key: const ValueKey('consent-code'),
                  controller: _code,
                  keyboardType: TextInputType.number,
                  maxLength: 6,
                  inputFormatters: [FilteringTextInputFormatter.digitsOnly],
                  decoration: InputDecoration(
                    labelText: t.scoutConsentCodeLabel,
                    border: const OutlineInputBorder(),
                    counterText: '',
                  ),
                  onSubmitted: (_) => _verify(),
                ),
              ),
              const SizedBox(width: 8),
              FilledButton(
                key: const ValueKey('consent-verify'),
                onPressed: _busy ? null : _verify,
                child: Text(t.verify),
              ),
            ],
          ),
        ],
        if (_error != null) ...[
          const SizedBox(height: 6),
          Text(
            consentErrorText(t, _error),
            key: const ValueKey('consent-error'),
            style: TextStyle(color: theme.colorScheme.error),
          ),
        ],
        const SizedBox(height: 8),
        Text(t.scoutConsentManualHint, style: theme.textTheme.bodySmall),
        OutlinedButton.icon(
          key: const ValueKey('consent-manual'),
          onPressed: uploading ? null : () => context.push('/scout/$_id/slip'),
          icon: const Icon(Icons.description_outlined),
          label: Text(t.scoutConsentManual),
        ),
      ],
    );
  }
}
