// =============================================================================
// HYDRA-UMC app common (Dart) - src/play_confirmation.dart
// Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
// GPL-3.0-or-later - see LICENSE
//
// When PLAY asks first. It asks whenever the person left the option on (it is
// on until they turn it off): PLAY always starts at point 1, also from a pause,
// so there is always a trajectory to confirm.
// =============================================================================

/// Whether PLAY must show the confirmation.
bool playNeedsConfirmation({required bool askBeforePlay, required bool robotIsPlaying}) => askBeforePlay;

/// The robots that PLAY, HOME and the other motion commands of [robotId] move: the
/// chosen one and those the server combines with it (`combinedWith`). A
/// confirmation has to name all of them.
List<int> robotsMovedBy(int robotId, Map<String, dynamic> raw) {
  final combined = raw['combinedWith'];
  return <int>{robotId, if (combined is List) ...combined.whereType<int>()}.toList();
}

/// The speed of the robot as a whole percent for the summary; a value that is
/// not a number or is negative is 0.
int playSpeedPercent(double speed) => speed.isNaN || speed.isInfinite || speed < 0 ? 0 : speed.round();

/// The number of recorded points of a robot (0 when the state has none or has damaged data).
int recordedPointsCount(Map<String, dynamic> raw) {
  final points = raw['recordedPoints'];
  return points is List ? points.length : 0;
}
