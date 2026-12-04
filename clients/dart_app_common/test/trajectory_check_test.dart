// =============================================================================
// HYDRA-UMC app common (Dart) - test/trajectory_check_test.dart
// Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
// GPL-3.0-or-later - see LICENSE
//
// The shared vectors of the timing check give the same findings as in Python.
// =============================================================================

import 'dart:convert';
import 'dart:io';

import 'package:hydra_umc_app_common/hydra_umc_app_common.dart';
import 'package:test/test.dart';

void main() {
  final vectors = File('../../conformance/trajectory/timing-vectors.json');

  test('the shared trajectory vectors give the same findings', () {
    final doc = jsonDecode(vectors.readAsStringSync()) as Map<String, dynamic>;
    final cases = doc['cases'] as List<dynamic>;
    expect(cases.length, greaterThanOrEqualTo(15));
    for (final c in cases.cast<Map<String, dynamic>>()) {
      final options = c['options'] as Map<String, dynamic>;
      final found = trajectoryIssues(
        c['points'],
        minStepS: (options['min_step_s'] as num?)?.toDouble() ?? defaultMinStepS,
        maxSpeed: options['max_speed'],
      );
      expect([for (final i in found) [i.index, i.code]], c['expect'], reason: c['name'] as String);
    }
  }, skip: vectors.existsSync() ? false : 'shared vectors not present');

  test('a value that is not finite and a wrong minimum step are refused', () {
    expect(trajectoryIssues([{'t': 0, 'j1': double.infinity}]).single.code, 'not-finite');
    expect(() => trajectoryIssues([{'t': 0}], minStepS: 0), throwsArgumentError);
  });
}
