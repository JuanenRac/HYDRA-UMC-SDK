package hydraumc

import (
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"reflect"
	"testing"
)

type stopCases struct {
	Requests []struct {
		Name   string
		Call   string
		Args   map[string]any
		Expect struct {
			Method string
			Path   string
			Body   map[string]any
		}
	}
	Errors []struct {
		Name   string
		Status int
		Body   json.RawMessage
		Expect struct {
			Kind    string
			LastSeq int64
			RobotID int `json:"robotId"`
		}
	}
	Responses map[string]json.RawMessage
}

func TestStopRoutesSharedCases(t *testing.T) {
	raw, err := os.ReadFile(filepath.Join("..", "..", "conformance", "server-routes", "cases_stop.json"))
	if err != nil {
		t.Fatal(err)
	}
	var cases stopCases
	if err := json.Unmarshal(raw, &cases); err != nil {
		t.Fatal(err)
	}
	text := func(args map[string]any, name string) string { value, _ := args[name].(string); return value }
	for _, c := range cases.Requests {
		var request ServerRequest
		var err error
		switch c.Call {
		case "stopAll":
			request = StopAllRequest()
		case "stopAllRelease":
			request = StopAllReleaseRequest()
		case "login":
			request, err = LoginRequest(text(c.Args, "username"), text(c.Args, "password"), text(c.Args, "totp"))
		case "refresh":
			request, err = RefreshRequest(text(c.Args, "refreshToken"))
		default:
			params, _ := c.Args["params"].(map[string]any)
			request, err = SequencedCommandRequest(int(c.Args["robotId"].(float64)), text(c.Args, "command"), params, CommandOptions{}, int64(c.Args["seq"].(float64)))
		}
		if err != nil {
			t.Fatalf("%s: %v", c.Name, err)
		}
		var body map[string]any
		if request.Body != nil {
			encoded, _ := json.Marshal(request.Body)
			_ = json.Unmarshal(encoded, &body)
		}
		if request.Method != c.Expect.Method || request.Path != c.Expect.Path || !reflect.DeepEqual(body, c.Expect.Body) {
			t.Errorf("%s: got %s %s %v", c.Name, request.Method, request.Path, body)
		}
	}
	for _, c := range cases.Errors {
		err := ParseAPIError(c.Status, c.Body)
		var stale *StaleSequenceError
		var latched *GlobalStopLatchedError
		var disabled *RobotDisabledError
		ok := false
		switch c.Expect.Kind {
		case "stale-sequence":
			ok = errors.As(err, &stale) && stale.LastSeq != nil && *stale.LastSeq == c.Expect.LastSeq
		case "global-stop-latched":
			ok = errors.As(err, &latched)
		case "robot-disabled":
			ok = errors.As(err, &disabled) && disabled.RobotID != nil && *disabled.RobotID == c.Expect.RobotID
		}
		if !ok {
			t.Errorf("%s: wrong error %#v", c.Name, err)
		}
	}
	result, err := ParseStopAll(cases.Responses["stopAll"])
	if err != nil || result.Success || result.FailedCount != 1 {
		t.Errorf("stop-all answer: %#v %v", result, err)
	}
	if _, err := ParseStopAll([]byte(`{"stoppedCount":1}`)); err == nil {
		t.Error("an answer without success must not count as a stop")
	}
	if session, err := ParseSession(cases.Responses["session"]); err != nil || session.Token != "t-2" {
		t.Errorf("session: %v", err)
	}
	if _, err := SequencedCommandRequest(1, "jog", nil, CommandOptions{}, 0); err == nil {
		t.Error("seq 0 must not be built")
	}
	if _, err := LoginRequest("alice", "", ""); err == nil {
		t.Error("an empty password must not be sent")
	}
	if _, err := RefreshRequest(""); err == nil {
		t.Error("an empty refresh token must not be sent")
	}
}
