class AppUser {
  const AppUser({
    required this.id,
    required this.phone,
    required this.fullName,
    required this.role,
    required this.preferredLanguage,
  });

  final int id;
  final String phone;
  final String fullName;
  final String role;
  final String preferredLanguage;

  factory AppUser.fromJson(Map<String, dynamic> json) => AppUser(
        id: json['id'] as int,
        phone: json['phone'] as String,
        fullName: (json['full_name'] ?? '') as String,
        role: (json['role'] ?? 'tenant') as String,
        preferredLanguage: (json['preferred_language'] ?? 'sw') as String,
      );

  Map<String, dynamic> toJson() => {
        'id': id,
        'phone': phone,
        'full_name': fullName,
        'role': role,
        'preferred_language': preferredLanguage,
      };
}

class OtpRequestResult {
  const OtpRequestResult({required this.phone, required this.expiresIn, required this.resendIn});

  /// Normalized E.164 phone (+255…), to be sent back on verify.
  final String phone;
  final int expiresIn;
  final int resendIn;

  factory OtpRequestResult.fromJson(Map<String, dynamic> json) => OtpRequestResult(
        phone: json['phone'] as String,
        expiresIn: json['expires_in'] as int,
        resendIn: json['resend_in'] as int,
      );
}

class AuthSession {
  const AuthSession({required this.access, required this.refresh, required this.user});

  final String access;
  final String refresh;
  final AppUser user;

  factory AuthSession.fromJson(Map<String, dynamic> json) => AuthSession(
        access: json['access'] as String,
        refresh: json['refresh'] as String,
        user: AppUser.fromJson(json['user'] as Map<String, dynamic>),
      );
}

/// Loose client-side check for a Tanzanian mobile number (06x/07x); the server
/// does the authoritative normalization.
bool isValidTzMobile(String input) {
  final digits = input.replaceAll(RegExp(r'[\s\-()]'), '');
  return RegExp(r'^(?:\+?255|0)?[67]\d{8}$').hasMatch(digits);
}
