"""One place that talks to the backend (routes are listed in BACKEND.md)."""
from __future__ import annotations

from urllib.parse import quote

import requests


class ApiError(Exception):
    """status 0 means the server could not be reached."""

    def __init__(self, status: int, message: str, details: list[str] | None = None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.details = details or []


class _Patient:
    def __init__(self, api: "ApiClient"):
        self._api = api

    def screen(self):
        return self._api.request("GET", "/api/patient/screen")

    def done(self, run_key: str):
        return self._api.request("POST", f"/api/patient/steps/{_key(run_key)}/done")

    def help(self, run_key: str):
        return self._api.request("POST", f"/api/patient/steps/{_key(run_key)}/help")

    def reply(self, text: str):
        return self._api.request("POST", "/api/patient/reply", {"text": text})

    def approve(self, contact_id: str):
        return self._api.request("POST", f"/api/patient/contacts/{_key(contact_id)}/approve")

    def remove(self, contact_id: str):
        return self._api.request("POST", f"/api/patient/contacts/{_key(contact_id)}/remove")


class _Caregiver:
    def __init__(self, api: "ApiClient"):
        self._api = api

    def routine(self):
        return self._api.request("GET", "/api/caregiver/routine")

    def save_routine(self, steps: list[dict]):
        return self._api.request("PUT", "/api/caregiver/routine", {"steps": steps})

    def contacts(self):
        return self._api.request("GET", "/api/caregiver/contacts")

    def add_contact(self, name: str, phone: str):
        return self._api.request("POST", "/api/caregiver/contacts", {"name": name, "phone": phone})

    def alerts(self):
        return self._api.request("GET", "/api/caregiver/alerts")

    def events(self):
        return self._api.request("GET", "/api/caregiver/events")

    def ack(self, alert_id: str):
        return self._api.request("POST", f"/api/caregiver/alerts/{_key(alert_id)}/ack")

    def rate(self, alert_id: str, necessary: bool):
        return self._api.request("POST", f"/api/caregiver/alerts/{_key(alert_id)}/rate", {"necessary": necessary})


def _key(value: str) -> str:
    return quote(str(value), safe="")  # same as encodeURIComponent for the ids we use


class ApiClient:
    def __init__(self, base_url: str, token: str = "", timeout: float = 10, session=None):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self.session = session or requests
        self.patient = _Patient(self)
        self.caregiver = _Caregiver(self)

    def health(self):
        return self.request("GET", "/api/health")

    def request(self, method: str, path: str, body=None):
        headers = {"Cache-Control": "no-store"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        try:
            res = self.session.request(
                method, self.base_url + path, headers=headers, json=body, timeout=self.timeout
            )
        except requests.RequestException:
            raise ApiError(0, "No connection.") from None
        try:
            data = res.json()
        except ValueError:  # empty or non-JSON body
            data = None
        if not 200 <= res.status_code < 300:
            data = data if isinstance(data, dict) else {}
            raise ApiError(res.status_code, data.get("error") or "Something went wrong.", data.get("details") or [])
        return data
