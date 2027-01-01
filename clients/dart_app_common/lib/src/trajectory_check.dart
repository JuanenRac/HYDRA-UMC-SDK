// =============================================================================
// HYDRA-UMC app common (Dart) - lib/src/trajectory_check.dart
// Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
// GPL-3.0-or-later - see LICENSE
//
// The timing check of a timed trajectory, with the same rules as the Python client
// on the shared cases of conformance/trajectory/timing-vectors.json. Nothing is
// repaired: a trajectory with a finding is refused whole.
// =============================================================================

/// The most points a trajectory may have.
const int maxTrajectoryPoints = 10000;

/// A step of this many seconds or less is refused.
const double defaultMinStepS = 1e-3;

/// One finding: the index of the later point of a pair (-1 for the whole list)
/// and a stable code.
class TrajectoryIssue {
  const TrajectoryIssue(this.index, this.code);

  final int index;
  final String code;

  @override
  String toString() => '[$index, $code]';
}

/// Every finding of a decoded JSON list of points; an empty list means the timing
/// is valid. [maxSpeed] is a number for every axis or a map with one number per
/// axis, in axis units per second.
List<TrajectoryIssue> trajectoryIssues(
  Object? points, {
  double minStepS = defaultMinStepS,
  Object? maxSpeed,
}) {
  if (!minStepS.isFinite || minStepS <= 0) {
    throw ArgumentError.value(minStepS, 'minStepS', 'must be a finite number above zero');
  }
  if (points is! List) return const [TrajectoryIssue(-1, 'not-a-list')];
  if (points.isEmpty || points.length > maxTrajectoryPoints) {
    return const [TrajectoryIssue(-1, 'too-many-points')];
  }
  // A limit that cannot be compared would switch the speed check off without a word.
  if (maxSpeed != null) {
    final limits = maxSpeed is Map ? maxSpeed.values : [maxSpeed];
    if (!limits.every((limit) => limit is num && limit.isFinite && limit > 0)) {
      return const [TrajectoryIssue(-1, 'bad-limit')];
    }
  }
  final issues = <TrajectoryIssue>[];
  List<String>? axes;
  Map<String, num>? previous;
  for (var index = 0; index < points.length; index++) {
    final raw = points[index];
    if (raw is! Map || !raw.containsKey('t') || raw.length < 2) {
      issues.add(TrajectoryIssue(index, 'bad-point'));
      previous = null;
      continue;
    }
    if (!raw.values.every((v) => v is num && v.isFinite)) {
      issues.add(TrajectoryIssue(index, 'not-finite'));
      previous = null;
      continue;
    }
    final point = <String, num>{for (final e in raw.entries) '${e.key}': e.value as num};
    final pointAxes = point.keys.where((k) => k != 't').toList()..sort();
    if (axes == null) {
      axes = pointAxes;
    } else if (axes.length != pointAxes.length || !pointAxes.every(axes.contains)) {
      issues.add(TrajectoryIssue(index, 'mixed-axes'));
      previous = null;
      continue;
    }
    if (point['t']! < 0) issues.add(TrajectoryIssue(index, 'negative-time'));
    final before = previous;
    if (before != null) {
      final step = point['t']! - before['t']!;
      if (step < 0) {
        issues.add(TrajectoryIssue(index, 'time-not-increasing'));
      } else if (step <= minStepS) {
        issues.add(TrajectoryIssue(index, 'zero-duration'));
      } else if (maxSpeed != null && _tooFast(point, before, step, axes, maxSpeed)) {
        issues.add(TrajectoryIssue(index, 'too-fast'));
      }
    }
    previous = point;
  }
  final known = axes;
  if (maxSpeed is Map && known != null && maxSpeed.keys.any((axis) => !known.contains(axis))) {
    issues.add(const TrajectoryIssue(-1, 'bad-limit')); // a limit for an axis that does not exist limits nothing
  }
  return issues;
}

bool _tooFast(Map<String, num> point, Map<String, num> previous, num step, List<String> axes, Object maxSpeed) {
  for (final axis in axes) {
    final limit = maxSpeed is Map ? maxSpeed[axis] : maxSpeed;
    if (limit is num && (point[axis]! - previous[axis]!).abs() / step > limit) return true;
  }
  return false;
}
