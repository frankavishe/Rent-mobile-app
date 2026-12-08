import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'models.dart';
import 'signs_repository.dart';

/// How long one device counts a sign once (research R4, matches the web cookie).
const signScanWindow = Duration(minutes: 10);

/// Codes this app instance counted recently, with when; opening one again in the window
/// does not count another scan.
final signScanMemoryProvider = Provider<Map<String, DateTime>>((ref) => {});

/// Clock seam for tests.
final signClockProvider = Provider<DateTime Function()>((ref) => DateTime.now);

String normalizeSignCode(String raw) => raw.toUpperCase().replaceAll(RegExp(r'[\s-]'), '');

/// Resolves a sign code, counting one app scan unless counted within [signScanWindow].
final signResolutionProvider = FutureProvider.autoDispose.family<SignResolution, String>((
  ref,
  rawCode,
) async {
  final code = normalizeSignCode(rawCode);
  final memory = ref.read(signScanMemoryProvider);
  final now = ref.read(signClockProvider)();
  final last = memory[code];
  final scan = last == null || now.difference(last) >= signScanWindow;
  final result = await ref.read(signsRepositoryProvider).resolve(code, scan: scan);
  if (scan) memory[code] = now;
  return result;
});
