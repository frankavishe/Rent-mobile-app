import 'package:flutter_test/flutter_test.dart';

// Deliberate failure to check the CI failure email. Delete with the ci/email-check branch.
void main() {
  test('CI email check (deliberate failure)', () {
    expect(1, 2);
  });
}
