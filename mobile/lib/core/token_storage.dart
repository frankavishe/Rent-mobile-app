import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

class Tokens {
  const Tokens({required this.access, required this.refresh});

  final String access;
  final String refresh;
}

/// Persists the JWT pair (and a cached copy of the user so the app knows who is
/// logged in while offline).
abstract class TokenStorage {
  Future<Tokens?> readTokens();
  Future<void> writeTokens(Tokens tokens);
  Future<String?> readUserJson();
  Future<void> writeUserJson(String json);
  Future<void> clear();
}

class SecureTokenStorage implements TokenStorage {
  SecureTokenStorage([FlutterSecureStorage? storage])
      : _storage = storage ?? const FlutterSecureStorage();

  final FlutterSecureStorage _storage;

  static const _access = 'auth.access';
  static const _refresh = 'auth.refresh';
  static const _user = 'auth.user';

  @override
  Future<Tokens?> readTokens() async {
    final access = await _storage.read(key: _access);
    final refresh = await _storage.read(key: _refresh);
    if (access == null || refresh == null) return null;
    return Tokens(access: access, refresh: refresh);
  }

  @override
  Future<void> writeTokens(Tokens tokens) async {
    await _storage.write(key: _access, value: tokens.access);
    await _storage.write(key: _refresh, value: tokens.refresh);
  }

  @override
  Future<String?> readUserJson() => _storage.read(key: _user);

  @override
  Future<void> writeUserJson(String json) => _storage.write(key: _user, value: json);

  @override
  Future<void> clear() async {
    await _storage.delete(key: _access);
    await _storage.delete(key: _refresh);
    await _storage.delete(key: _user);
  }
}

/// In-memory storage for tests.
class MemoryTokenStorage implements TokenStorage {
  MemoryTokenStorage({this.tokens, this.userJson});

  Tokens? tokens;
  String? userJson;

  @override
  Future<Tokens?> readTokens() async => tokens;

  @override
  Future<void> writeTokens(Tokens tokens) async => this.tokens = tokens;

  @override
  Future<String?> readUserJson() async => userJson;

  @override
  Future<void> writeUserJson(String json) async => userJson = json;

  @override
  Future<void> clear() async {
    tokens = null;
    userJson = null;
  }
}

final tokenStorageProvider = Provider<TokenStorage>((ref) => SecureTokenStorage());

/// Bumped by the API client when the refresh token is rejected, so the auth
/// state can drop the user without core depending on the auth feature.
class SessionExpiry extends Notifier<int> {
  @override
  int build() => 0;

  void expire() => state++;
}

final sessionExpiryProvider = NotifierProvider<SessionExpiry, int>(SessionExpiry.new);
