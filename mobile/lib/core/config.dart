/// Build-time configuration. Override with
/// `flutter run --dart-define=API_BASE_URL=http://192.168.1.10:8000`.
class AppConfig {
  static const apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://10.0.2.2:8000',
  );
}
