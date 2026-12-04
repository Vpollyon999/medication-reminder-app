"""The API client turns every failure into an ApiError, without needing a server."""
import requests

from frontend.api_client import ApiClient, ApiError


class FakeResponse:
    def __init__(self, status, payload=None, bad_json=False):
        self.status_code = status
        self._payload = payload
        self._bad_json = bad_json

    def json(self):
        if self._bad_json:
            raise ValueError("not json")
        return self._payload


class FakeSession:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.calls = response, error, []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        if self.error:
            raise self.error
        return self.response


def test_sends_the_token_and_returns_json():
    session = FakeSession(FakeResponse(200, {"screen": "home"}))
    api = ApiClient("http://x/", token="abc", session=session)
    assert api.patient.screen() == {"screen": "home"}
    method, url, kwargs = session.calls[0]
    assert (method, url) == ("GET", "http://x/api/patient/screen")
    assert kwargs["headers"]["Authorization"] == "Bearer abc"


def test_run_keys_are_encoded_in_the_path():
    session = FakeSession(FakeResponse(200, {}))
    ApiClient("http://x", "t", session=session).patient.done("2026-12-03|morning-tablet")
    assert session.calls[0][1] == "http://x/api/patient/steps/2026-12-03%7Cmorning-tablet/done"


def test_server_errors_become_api_errors_with_details():
    session = FakeSession(FakeResponse(400, {"error": "Invalid input.", "details": ["Step 1: time must be HH:MM."]}))
    try:
        ApiClient("http://x", "t", session=session).caregiver.save_routine([])
        raise AssertionError("expected ApiError")
    except ApiError as err:
        assert err.status == 400
        assert err.message == "Invalid input."
        assert err.details == ["Step 1: time must be HH:MM."]


def test_unreachable_server_is_status_zero():
    session = FakeSession(error=requests.ConnectionError("down"))
    try:
        ApiClient("http://x", "t", session=session).patient.screen()
        raise AssertionError("expected ApiError")
    except ApiError as err:
        assert err.status == 0


def test_non_json_error_body_still_gives_a_message():
    session = FakeSession(FakeResponse(502, bad_json=True))
    try:
        ApiClient("http://x", "t", session=session).health()
        raise AssertionError("expected ApiError")
    except ApiError as err:
        assert err.status == 502
        assert err.message == "Something went wrong."
