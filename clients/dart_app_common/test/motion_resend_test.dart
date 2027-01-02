import 'package:hydra_umc_app_common/src/http_transport.dart';
import 'package:hydra_umc_app_common/src/stop_all_result.dart';
import 'package:test/test.dart';

class _Expired implements HttpTransport {
  int sent = 0;

  @override
  Future<HttpResponseData> send(HttpRequestData request) async {
    sent++;
    return HttpResponseData(sent == 1 ? 401 : 200, '{}');
  }

  @override
  void close() {}
}

HttpRequestData _command(String command) => HttpRequestData('POST', 'http://h/api/robot/1/command',
    headers: {'Authorization': 'Bearer old'}, body: '{"command":"$command"}');

Future<int> _sends(String command, {bool resendMotion = false}) async {
  final inner = _Expired();
  await RenewingTransport(inner, () => () async => 'new', resendMotion: resendMotion).send(_command(command));
  return inner.sent;
}

void main() {
  test('a motion command is not sent again after a renewal', () async {
    expect(await _sends('play'), 1);
    expect(await _sends('jog'), 1);
  });

  test('a stop, a pause and a disable are sent again', () async {
    for (final command in ['stop', 'pause', 'disable']) {
      expect(await _sends(command), 2, reason: command);
    }
  });

  test('the repetition of motion can be switched on', () async {
    expect(await _sends('play', resendMotion: true), 2);
  });

  test('no robot is not a confirmed global stop', () {
    expect(StopAllResult.fromRobots(const []).success, isFalse);
  });
}
