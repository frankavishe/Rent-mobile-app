import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api_client.dart';
import '../../l10n/app_localizations.dart';
import 'auth_providers.dart';
import 'auth_repository.dart';

/// Step 2 of login. Pops with `true` after a successful verification.
class OtpScreen extends ConsumerStatefulWidget {
  const OtpScreen({super.key, required this.phone, this.resendIn = 60});

  /// Normalized E.164 phone returned by the request step.
  final String phone;
  final int resendIn;

  @override
  ConsumerState<OtpScreen> createState() => _OtpScreenState();
}

class _OtpScreenState extends ConsumerState<OtpScreen> {
  final _controller = TextEditingController();
  Timer? _timer;
  late int _secondsLeft;
  String? _error;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _startCountdown(widget.resendIn);
  }

  @override
  void dispose() {
    _timer?.cancel();
    _controller.dispose();
    super.dispose();
  }

  void _startCountdown(int seconds) {
    _timer?.cancel();
    _secondsLeft = seconds;
    _timer = Timer.periodic(const Duration(seconds: 1), (timer) {
      if (!mounted) return;
      setState(() => _secondsLeft--);
      if (_secondsLeft <= 0) timer.cancel();
    });
  }

  String _message(AppLocalizations t, ApiException e) => switch (e.code) {
        'invalid_code' => t.invalidCode,
        'code_expired' => t.codeExpired,
        'too_many_attempts' => t.tooManyAttempts,
        'otp_rate_limited' => t.rateLimited,
        'network' => t.offline,
        _ => t.loadError,
      };

  Future<void> _verify() async {
    final t = AppLocalizations.of(context);
    final code = _controller.text.trim();
    if (code.length != 6) {
      setState(() => _error = t.invalidCode);
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final session = await ref.read(authRepositoryProvider).verifyOtp(widget.phone, code);
      await ref.read(authProvider.notifier).signIn(session);
      if (mounted) context.pop(true);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = _message(t, e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _resend() async {
    final t = AppLocalizations.of(context);
    setState(() => _error = null);
    try {
      final result = await ref.read(authRepositoryProvider).requestOtp(widget.phone);
      if (mounted) setState(() => _startCountdown(result.resendIn));
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = _message(t, e));
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(),
      body: ListView(
        padding: const EdgeInsets.all(24),
        children: [
          Text(t.otpTitle, style: theme.textTheme.headlineSmall),
          const SizedBox(height: 8),
          Text(t.otpSubtitle(widget.phone), style: theme.textTheme.bodyMedium),
          const SizedBox(height: 24),
          TextField(
            key: const ValueKey('otp-field'),
            controller: _controller,
            keyboardType: TextInputType.number,
            autofocus: true,
            maxLength: 6,
            textAlign: TextAlign.center,
            style: theme.textTheme.headlineSmall?.copyWith(letterSpacing: 8),
            inputFormatters: [FilteringTextInputFormatter.digitsOnly],
            decoration: InputDecoration(
              counterText: '',
              errorText: _error,
              border: const OutlineInputBorder(),
            ),
            onChanged: (value) {
              if (value.length == 6 && !_busy) _verify();
            },
          ),
          const SizedBox(height: 16),
          FilledButton(
            key: const ValueKey('verify'),
            onPressed: _busy ? null : _verify,
            child: _busy
                ? const SizedBox.square(dimension: 20, child: CircularProgressIndicator(strokeWidth: 2))
                : Text(t.verify),
          ),
          const SizedBox(height: 8),
          TextButton(
            key: const ValueKey('resend'),
            onPressed: _secondsLeft > 0 ? null : _resend,
            child: Text(_secondsLeft > 0 ? t.resendIn(_secondsLeft) : t.resendCode),
          ),
        ],
      ),
    );
  }
}
