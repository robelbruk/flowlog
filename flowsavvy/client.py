"""A thin, dependency-light client for the FlowSavvy REST API.

Auth is a Pro API key sent as an HTTP Bearer token. Every method maps to one
endpoint in the OpenAPI spec (public.json); pagination and error surfacing are
handled here so callers work with plain dicts.

Datetime conventions (from the spec):
  * Event/fixed-time-task start/end use LOCAL time, no offset: "YYYY-MM-DDThh:mm:ss".
  * The item's `timeZone` field (IANA id or "Floating") decides how that local
    time is interpreted.
  * `modifiedAfter` / `lastModified` / `dateCreated` are UTC: "YYYY-MM-DDThh:mm:ssZ".
"""

from __future__ import annotations

import os
from typing import Any, Iterator, Optional

import requests

BASE_URL = "https://my.flowsavvy.app"


class FlowSavvyError(RuntimeError):
    """Raised when the API returns a non-2xx response.

    The response body is included in the message because FlowSavvy returns
    useful validation detail on 400s.
    """

    def __init__(self, status_code: int, message: str):
        super().__init__(f"FlowSavvy API {status_code}: {message}")
        self.status_code = status_code


class FlowSavvyClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = BASE_URL,
        timeout: float = 30.0,
    ):
        api_key = api_key or os.environ.get("FLOWSAVVY_API_KEY")
        if not api_key:
            raise ValueError(
                "No API key found. Put FLOWSAVVY_API_KEY in .env (or your "
                "environment), or pass api_key=... explicitly."
            )
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._session = requests.Session()
        self._session.headers.update(
            {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}
        )

    # ---- low level -------------------------------------------------------
    def _request(self, method: str, path: str, *, params=None, json=None) -> Any:
        # Drop None-valued query params so callers can pass them freely.
        if params:
            params = {k: v for k, v in params.items() if v is not None}
        resp = self._session.request(
            method,
            f"{self.base_url}{path}",
            params=params or None,
            json=json,
            timeout=self.timeout,
        )
        if not resp.ok:
            raise FlowSavvyError(resp.status_code, resp.text.strip() or resp.reason)
        if resp.status_code == 204 or not resp.content:
            return None
        return resp.json()

    # ---- items (events & tasks) -----------------------------------------
    def list_items(self, **params) -> dict:
        """One page of items. Supports itemType, completed, listId, calendarId,
        query, modifiedAfter, pageToken, limit (see spec)."""
        return self._request("GET", "/api/items", params=params)

    def iter_items(self, **params) -> Iterator[dict]:
        """Every item across all pages, following nextPageToken."""
        while True:
            page = self.list_items(**params)
            for item in page.get("items") or []:
                yield item
            token = page.get("nextPageToken")
            if not token:
                break
            params = {**params, "pageToken": token}

    def get_item(self, item_id: str, occurrence_date: Optional[str] = None) -> dict:
        return self._request(
            "GET", f"/api/items/{item_id}", params={"occurrenceDate": occurrence_date}
        )

    def delete_item(
        self,
        item_id: str,
        occurrence_date: Optional[str] = None,
        scope: Optional[str] = None,
    ) -> None:
        self._request(
            "DELETE",
            f"/api/items/{item_id}",
            params={"occurrenceDate": occurrence_date, "scope": scope},
        )

    def create_task(self, task: dict) -> dict:
        return self._request("POST", "/api/tasks", json={"itemType": "task", **task})

    def create_event(self, event: dict) -> dict:
        return self._request("POST", "/api/events", json={"itemType": "event", **event})

    def update_task(
        self,
        task_id: str,
        task: dict,
        occurrence_date: Optional[str] = None,
        scope: Optional[str] = None,
    ) -> dict:
        # PUT replaces the whole task; get it first, mutate, send it all back.
        return self._request(
            "PUT",
            f"/api/tasks/{task_id}",
            params={"occurrenceDate": occurrence_date, "scope": scope},
            json={"itemType": "task", **task},
        )

    def update_event(
        self,
        event_id: str,
        event: dict,
        occurrence_date: Optional[str] = None,
        scope: Optional[str] = None,
    ) -> dict:
        return self._request(
            "PUT",
            f"/api/events/{event_id}",
            params={"occurrenceDate": occurrence_date, "scope": scope},
            json={"itemType": "event", **event},
        )

    def complete_task(self, task_id: str, occurrence_date: Optional[str] = None) -> dict:
        return self._request(
            "POST",
            f"/api/tasks/{task_id}/complete",
            params={"occurrenceDate": occurrence_date},
        )

    def uncomplete_task(self, task_id: str) -> None:
        self._request("POST", f"/api/tasks/{task_id}/uncomplete")

    # ---- schedule --------------------------------------------------------
    def get_schedule(self, start_date: str, end_date: str) -> dict:
        """Rendered schedule blocks in [start_date, end_date] (max 31 days),
        dates as yyyy-MM-dd in the user's settings time zone."""
        return self._request(
            "GET",
            "/api/schedule",
            params={"startDate": start_date, "endDate": end_date},
        )

    def recalculate(self, reschedule_past_tasks: bool = False) -> None:
        """Re-run the auto-scheduler. Call after creating/updating/deleting items."""
        self._request(
            "POST",
            "/api/recalculate",
            params={"reschedulePastTasks": "true" if reschedule_past_tasks else "false"},
        )

    # ---- reference data --------------------------------------------------
    def list_calendars(self) -> dict:
        return self._request("GET", "/api/calendars")

    def list_lists(self) -> dict:
        return self._request("GET", "/api/lists")

    def list_scheduling_hours(self) -> dict:
        return self._request("GET", "/api/scheduling-hours")
