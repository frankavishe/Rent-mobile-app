import 'package:intl/intl.dart';

import '../../l10n/app_localizations.dart';

String listingTypeLabel(AppLocalizations t, String code) => switch (code) {
      'single_room' => t.typeSingleRoom,
      'master' => t.typeMaster,
      'self_contained' => t.typeSelfContained,
      'house' => t.typeHouse,
      _ => code,
    };

String amenityLabel(AppLocalizations t, String code) => switch (code) {
      'tiles' => t.amenityTiles,
      'gypsum' => t.amenityGypsum,
      'fence' => t.amenityFence,
      'parking' => t.amenityParking,
      'private_toilet' => t.amenityPrivateToilet,
      'kitchen' => t.amenityKitchen,
      'wardrobe' => t.amenityWardrobe,
      'ac' => t.amenityAc,
      'ceiling_fan' => t.amenityCeilingFan,
      'security_guard' => t.amenitySecurityGuard,
      _ => code,
    };

String lukuLabel(AppLocalizations t, String code) => switch (code) {
      'own' => t.lukuOwn,
      'shared' => t.lukuShared,
      _ => t.lukuNone,
    };

String formatDate(DateTime date, String locale) {
  try {
    return DateFormat.yMMMd(locale).format(date.toLocal());
  } catch (_) {
    return DateFormat.yMMMd('en').format(date.toLocal());
  }
}
