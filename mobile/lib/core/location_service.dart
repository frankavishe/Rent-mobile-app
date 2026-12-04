import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:geolocator/geolocator.dart';

/// A GPS fix taken at a moment that matters (e.g. recording start, FR-012).
class LocationFix {
  const LocationFix({
    required this.lat,
    required this.lng,
    required this.accuracyM,
    required this.timestamp,
    this.isMocked = false,
  });

  final double lat;
  final double lng;
  final double accuracyM;
  final DateTime timestamp;
  final bool isMocked;

  /// Worse than 100 m: ask the scout to wait for a better fix (FR-012).
  bool get isPoor => accuracyM > 100;

  Map<String, dynamic> toJson() => {
        'lat': lat,
        'lng': lng,
        'accuracy_m': accuracyM,
        'timestamp': timestamp.toIso8601String(),
        'is_mocked': isMocked,
      };

  factory LocationFix.fromJson(Map<String, dynamic> json) => LocationFix(
        lat: (json['lat'] as num).toDouble(),
        lng: (json['lng'] as num).toDouble(),
        accuracyM: (json['accuracy_m'] as num).toDouble(),
        timestamp: DateTime.parse(json['timestamp'] as String),
        isMocked: json['is_mocked'] as bool? ?? false,
      );
}

enum LocationProblem { serviceOff, denied, deniedForever, timeout }

class LocationUnavailable implements Exception {
  const LocationUnavailable(this.problem);

  final LocationProblem problem;

  @override
  String toString() => 'LocationUnavailable($problem)';
}

/// Device location behind an interface so widget tests use a fake (Constitution VI).
abstract class LocationService {
  /// Asks for permission if needed. Throws [LocationUnavailable].
  Future<LocationFix> currentFix();
}

class GeolocatorLocationService implements LocationService {
  @override
  Future<LocationFix> currentFix() async {
    if (!await Geolocator.isLocationServiceEnabled()) {
      throw const LocationUnavailable(LocationProblem.serviceOff);
    }
    var permission = await Geolocator.checkPermission();
    if (permission == LocationPermission.denied) {
      permission = await Geolocator.requestPermission();
    }
    if (permission == LocationPermission.deniedForever) {
      throw const LocationUnavailable(LocationProblem.deniedForever);
    }
    if (permission == LocationPermission.denied) {
      throw const LocationUnavailable(LocationProblem.denied);
    }
    try {
      final p = await Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(
          accuracy: LocationAccuracy.best,
          timeLimit: Duration(seconds: 20),
        ),
      );
      return LocationFix(
        lat: p.latitude,
        lng: p.longitude,
        accuracyM: p.accuracy,
        timestamp: p.timestamp,
        isMocked: p.isMocked,
      );
    } on Exception {
      throw const LocationUnavailable(LocationProblem.timeout);
    }
  }
}

final locationServiceProvider = Provider<LocationService>((ref) => GeolocatorLocationService());
