// A request is not sent again after its caller gave up, renewals are shared and
// a confirmation knows every robot that will move.

import 'dart:async';

import 'package:hydra_umc_app_common/hydra_umc_app_common.dart';
import 'package:test/test.dart';

class _Expired implements HttpTransport {
  final List<HttpRequestData> seen = [];

  @override
  Future<HttpResponseData> send(HttpRequestData request) async {
    seen.add(request);
    return request.headers['Authorization'] == 'Bearer new'
        ? const HttpResponseData(200, '{}')
        : const HttpResponseData(401, '{}');
  }

  @override
  void close() {}
}

HydraApiCore _client(HttpTransport transport, TokenRenewer renewer) => HydraApiCore(
      baseUrl: 'http://hydra:3000',
      transport: transport,
      clientHeader: 'test/1',
      controllerIdOf: () => 'ctl-1',
    )
      ..authToken = 'old'
      ..tokenRenewer = renewer;

void main() {
  test('a command is not sent after its caller was told it failed', () async {
    final transport = _Expired();
    final renewed = Completer<String?>();
    final client = _client(transport, () => renewed.future);
    await expectLater(
        client.postRobotCommand(1, {'command': 'play'}, timeout: const Duration(milliseconds: 50)),
        throwsA(isA<TimeoutException>()));
    renewed.complete('new');
    await Future<void>.delayed(const Duration(milliseconds: 50));
    expect(transport.seen.length, 1);
  });

  test('requests refused at the same time share one renewal', () async {
    final transport = _Expired();
    var renewals = 0;
    final client = _client(transport, () async {
      renewals += 1;
      await Future<void>.delayed(const Duration(milliseconds: 20));
      return 'new';
    });
    await Future.wait([client.getSettings(), client.getSystemMetrics()]);
    expect(renewals, 1);
    expect(transport.seen.length, 4);
  });

  test('a combined robot is named with the chosen one', () {
    expect(robotsMovedBy(1, {'combinedWith': [2]}), [1, 2]);
    expect(robotsMovedBy(3, const {}), [3]);
  });
}
