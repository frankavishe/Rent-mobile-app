import 'package:dalali/features/listings/models.dart';
import 'package:flutter_test/flutter_test.dart';

import 'helpers.dart';

void main() {
  test('ListingCard parses contract JSON and builds location tag', () {
    final card = ListingCard.fromJson(cardJson(id: 7));
    expect(card.id, 7);
    expect(card.rentTsh, 150000);
    expect(card.neighborhood.slug, 'sinza-mori');
    expect(card.locationTag, 'Sinza Mori · 3 mins from Shekilango Rd');
    expect(card.verifiedAt, isNotNull);
  });

  test('ListingDetail parses media, utilities and approx location', () {
    final detail = ListingDetail.fromJson({
      ...detailJson(),
      'media': [
        {'id': 1, 'kind': 'video', 'url': 'http://x/v.mp4', 'thumbnail_url': 'http://x/p.jpg', 'order': 0},
        {'id': 2, 'kind': 'photo', 'url': 'http://x/a.jpg', 'thumbnail_url': null, 'order': 1},
      ],
    });
    expect(detail.media.first.kind, MediaKind.video);
    expect(detail.media.last.kind, MediaKind.photo);
    expect(detail.lukuMeter, 'own');
    expect(detail.approxLat, -6.777);
  });

  test('ListingFilter query, validity and equality', () {
    const f = ListingFilter(neighborhoods: {'sinza-mori', 'kinondoni-studio'}, types: {'master'}, maxRent: 150000);
    expect(f.toQuery(), {
      'neighborhood': 'kinondoni-studio,sinza-mori',
      'type': 'master',
      'max_rent': 150000,
    });
    expect(f.activeCount, 3);
    expect(const ListingFilter(minRent: 200, maxRent: 100).isValid, isFalse);
    expect(const ListingFilter(types: {'a', 'b'}), const ListingFilter(types: {'b', 'a'}));
    expect(const ListingFilter().isEmpty, isTrue);
  });
}
