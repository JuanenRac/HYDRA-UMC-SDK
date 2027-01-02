// =============================================================================
// HYDRA-UMC-SDK - Global stop, sign-in and command sequence of the Go client
// Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
// GPL-3.0-or-later - see LICENSE
// =============================================================================

package hydraumc

import "encoding/json"

// StaleSequenceError: a motion command older than one already received (409). It was not applied; do not send it again.
type StaleSequenceError struct {
	APIError
	LastSeq *int64
}

// GlobalStopLatchedError: the global stop is on (423); nothing moves until an administrator releases it.
type GlobalStopLatchedError struct{ APIError }

// RobotDisabledError: the robot is in safe mode (423); only stop, disable and enable work on it.
type RobotDisabledError struct {
	APIError
	RobotID *int
}

// Unwrap lets errors.As see these errors as an *APIError too.
func (e *StaleSequenceError) Unwrap() error     { return &e.APIError }
func (e *GlobalStopLatchedError) Unwrap() error { return &e.APIError }
func (e *RobotDisabledError) Unwrap() error     { return &e.APIError }

// StopAllResult is the answer of POST /api/stop-all. Success is false when any robot could not be stopped.
type StopAllResult struct {
	Success      bool             `json:"success"`
	StoppedCount int              `json:"stoppedCount"`
	FailedCount  int              `json:"failedCount"`
	Persisted    bool             `json:"persisted"`
	Announced    *bool            `json:"announced,omitempty"`
	Robots       []map[string]any `json:"robots"`
}

// StopReleaseResult is the answer of POST /api/stop-all/release.
type StopReleaseResult struct {
	Success   bool `json:"success"`
	Announced bool `json:"announced"`
}

// Session is the answer of login and refresh. The server changes the refresh token on each use.
type Session struct {
	Token        string `json:"token"`
	RefreshToken string `json:"refreshToken"`
	Role         string `json:"role"`
}

// String never shows the tokens.
func (s Session) String() string { return "Session{role: " + s.Role + "}" }

// StopAllRequest builds POST /api/stop-all.
func StopAllRequest() ServerRequest { return ServerRequest{Method: "POST", Path: "/api/stop-all"} }

// StopAllReleaseRequest builds POST /api/stop-all/release (administrators).
func StopAllReleaseRequest() ServerRequest {
	return ServerRequest{Method: "POST", Path: "/api/stop-all/release"}
}

// LoginRequest builds POST /api/login; totp is empty when there is no second factor.
func LoginRequest(username, password, totp string) (ServerRequest, error) {
	if username == "" || password == "" {
		return ServerRequest{}, &ServerRequestError{"username and password must be non-empty"}
	}
	body := map[string]any{"username": username, "password": password}
	if totp != "" {
		body["totp"] = totp
	}
	return ServerRequest{Method: "POST", Path: "/api/login", Body: body}, nil
}

// RefreshRequest builds POST /api/refresh.
func RefreshRequest(refreshToken string) (ServerRequest, error) {
	if refreshToken == "" {
		return ServerRequest{}, &ServerRequestError{"refreshToken must be non-empty"}
	}
	return ServerRequest{Method: "POST", Path: "/api/refresh", Body: map[string]any{"refreshToken": refreshToken}}, nil
}

// SequencedCommandRequest is CommandRequestWith with the number of a motion command (from 1 up), so the server refuses one
// that arrives after a newer one.
func SequencedCommandRequest(robotID int, command string, params map[string]any, o CommandOptions, seq int64) (ServerRequest, error) {
	if seq < 1 {
		return ServerRequest{}, &ServerRequestError{"seq must be a whole number from 1 up"}
	}
	request, err := CommandRequestWith(robotID, command, params, o)
	if err != nil {
		return ServerRequest{}, err
	}
	request.Body["seq"] = seq
	return request, nil
}

// ParseStopAll decodes the answer of the global stop; an answer without "success" is not a confirmed stop.
func ParseStopAll(body []byte) (StopAllResult, error) {
	var raw map[string]json.RawMessage
	var result StopAllResult
	if json.Unmarshal(body, &raw) != nil || raw["success"] == nil || raw["stoppedCount"] == nil || raw["failedCount"] == nil ||
		json.Unmarshal(body, &result) != nil || result.StoppedCount < 0 || result.FailedCount < 0 {
		return StopAllResult{}, &ServerResponseError{"stop-all answer cannot be read"}
	}
	return result, nil
}

// ParseSession decodes the answer of login and refresh.
func ParseSession(body []byte) (Session, error) {
	var session Session
	if json.Unmarshal(body, &session) != nil || session.Token == "" {
		return Session{}, &ServerResponseError{"sign-in answer has no 'token'"}
	}
	return session, nil
}

// StopAll stops every robot of the server. Check Success and FailedCount: a robot may not have stopped.
func (c *ServerClient) StopAll() (StopAllResult, error) {
	raw, err := c.send(StopAllRequest())
	if err != nil {
		return StopAllResult{}, err
	}
	return ParseStopAll(raw)
}

// StopAllRelease releases the global stop (administrators).
func (c *ServerClient) StopAllRelease() (StopReleaseResult, error) {
	raw, err := c.send(StopAllReleaseRequest())
	if err != nil {
		return StopReleaseResult{}, err
	}
	var result StopReleaseResult
	if json.Unmarshal(raw, &result) != nil {
		return StopReleaseResult{}, &ServerResponseError{"stop release answer cannot be read"}
	}
	return result, nil
}

func (c *ServerClient) signIn(request ServerRequest, err error) (Session, error) {
	if err != nil {
		return Session{}, err
	}
	raw, err := c.send(request)
	if err != nil {
		return Session{}, err
	}
	session, err := ParseSession(raw)
	if err == nil {
		c.Token = session.Token
	}
	return session, err
}

// Login signs in; the access token is used by the next calls.
func (c *ServerClient) Login(username, password, totp string) (Session, error) {
	return c.signIn(LoginRequest(username, password, totp))
}

// Refresh renews the access token; keep the new refresh token.
func (c *ServerClient) Refresh(refreshToken string) (Session, error) {
	return c.signIn(RefreshRequest(refreshToken))
}
