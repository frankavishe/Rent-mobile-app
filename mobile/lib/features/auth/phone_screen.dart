import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api_client.dart';
import '../../l10n/app_localizations.dart';
import 'auth_repository.dart';
import 'models.dart';

/// Step 1 of login. Pops with `true` once the user has logged in.
class PhoneScreen extends ConsumerStatefulWidget {
  const PhoneScreen({super.key});

  @override
  ConsumerState<PhoneScreen> createState() => _PhoneScreenState();
}

class _PhoneScreenState extends ConsumerState<PhoneScreen> {
  final _controller = TextEditingController();
  String? _error;
  bool _sending = false;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final t = AppLocalizations.of(context);
    final input = _controller.text.trim();
    if (!isValidTzMobile(input)) {
      setState(() => _error = t.invalidPhone);
      return;
    }
    setState(() {
      _error = null;
      _sending = true;
    });
    try {
      final result = await ref.read(authRepositoryProvider).requestOtp(input);
      if (!mounted) return;
      await _openOtp(result);
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _error = switch (e.code) {
            'invalid_phone' => t.invalidPhone,
            'otp_rate_limited' => t.rateLimited,
            'network' => t.offline,
            _ => t.loadError,
          });
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  Future<void> _openOtp(OtpRequestResult result) async {
    final uri = Uri(path: '/login/otp', queryParameters: {
      'phone': result.phone,
      'resend': '${result.resendIn}',
    });
    final loggedIn = await context.push<bool>(uri.toString());
    if (loggedIn == true && mounted) context.pop(true);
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
          Text(t.loginTitle, style: theme.textTheme.headlineSmall),
          const SizedBox(height: 8),
          Text(t.loginSubtitle, style: theme.textTheme.bodyMedium),
          const SizedBox(height: 24),
          TextField(
            key: const ValueKey('phone-field'),
            controller: _controller,
            keyboardType: TextInputType.phone,
            autofocus: true,
            inputFormatters: [FilteringTextInputFormatter.allow(RegExp(r'[0-9+ ]'))],
            decoration: InputDecoration(
              labelText: t.phoneLabel,
              hintText: t.phoneHint,
              prefixIcon: const Icon(Icons.phone_outlined),
              errorText: _error,
              border: const OutlineInputBorder(),
            ),
            onSubmitted: (_) => _submit(),
          ),
          const SizedBox(height: 16),
          FilledButton(
            key: const ValueKey('send-code'),
            onPressed: _sending ? null : _submit,
            child: _sending
                ? const SizedBox.square(dimension: 20, child: CircularProgressIndicator(strokeWidth: 2))
                : Text(t.sendCode),
          ),
        ],
      ),
    );
  }
}
