import 'package:dalali/core/formatters.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('formats shillings with thousands separators', () {
    expect(formatTsh(150000), 'TSh 150,000');
    expect(formatTsh(80000), 'TSh 80,000');
    expect(formatTsh(1200000), 'TSh 1,200,000');
  });
}
