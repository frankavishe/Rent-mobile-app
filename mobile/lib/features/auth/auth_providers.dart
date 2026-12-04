import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/token_storage.dart';
import 'auth_repository.dart';
import 'models.dart';

/// The logged-in user, or null when anonymous.
class AuthNotifier extends AsyncNotifier<AppUser?> {
  @override
  Future<AppUser?> build() async {
    ref.listen(sessionExpiryProvider, (_, _) => state = const AsyncData(null));
    final storage = ref.read(tokenStorageProvider);
    if (await storage.readTokens() == null) return null;
    final cached = await storage.readUserJson();
    try {
      final user = await ref.read(authRepositoryProvider).me();
      await storage.writeUserJson(jsonEncode(user.toJson()));
      return user;
    } on ApiException catch (e) {
      if (e.statusCode == 401) {
        await storage.clear();
        return null;
      }
      // Offline or server error: trust the cached user until the next request.
      return cached == null ? null : AppUser.fromJson(jsonDecode(cached) as Map<String, dynamic>);
    }
  }

  Future<void> signIn(AuthSession session) async {
    final storage = ref.read(tokenStorageProvider);
    await storage.writeTokens(Tokens(access: session.access, refresh: session.refresh));
    await storage.writeUserJson(jsonEncode(session.user.toJson()));
    state = AsyncData(session.user);
  }

  Future<void> signOut() async {
    await ref.read(tokenStorageProvider).clear();
    state = const AsyncData(null);
  }

  /// Re-reads `/me` without going through a loading state (app resume), so role changes
  /// such as a revoked scout role apply without a restart. Best effort.
  Future<void> refreshMe() async {
    if (state.value == null) return;
    try {
      final user = await ref.read(authRepositoryProvider).me();
      await ref.read(tokenStorageProvider).writeUserJson(jsonEncode(user.toJson()));
      state = AsyncData(user);
    } on ApiException {
      // Offline: keep the current user. An expired session is handled by sessionExpiryProvider.
    }
  }

  /// Saves the user's full name (needed before booking a viewing). Throws [ApiException].
  Future<void> updateFullName(String fullName) async {
    final user = await ref.read(authRepositoryProvider).updateMe(fullName: fullName.trim());
    await ref.read(tokenStorageProvider).writeUserJson(jsonEncode(user.toJson()));
    state = AsyncData(user);
  }

  /// Saves the language choice on the server; best effort (local choice wins).
  Future<void> syncLanguage(String code) async {
    if (state.value == null) return;
    try {
      final user = await ref.read(authRepositoryProvider).updateMe(preferredLanguage: code);
      await ref.read(tokenStorageProvider).writeUserJson(jsonEncode(user.toJson()));
      state = AsyncData(user);
    } on ApiException {
      // Ignore: the language is still applied locally.
    }
  }
}

final authProvider = AsyncNotifierProvider<AuthNotifier, AppUser?>(AuthNotifier.new);

/// Id of the logged-in user (null when anonymous); handy for `select`-free watching.
final currentUserIdProvider = Provider<int?>((ref) => ref.watch(authProvider).value?.id);
