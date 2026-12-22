"""Public (token-protected) guest/family page and API."""

from __future__ import annotations

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant

from .const import API_URL, DOMAIN, GUEST_PAGE_URL, SHORT_PAGE_URL
from .manager import ActionError, Manager

HEADERS = {
    "Cache-Control": "no-store",
    "X-Robots-Tag": "noindex, nofollow",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}


def _mgr(hass: HomeAssistant) -> Manager | None:
    return hass.data.get(DOMAIN, {}).get("manager")


def _ip(request: web.Request) -> str:
    return request.remote or "unknown"


class GuestPageView(HomeAssistantView):
    """Serves the same static page for every token (it holds no secrets)."""

    url = GUEST_PAGE_URL + "/{token}"
    name = "beacon_access:page"
    requires_auth = False

    def __init__(self, html: str) -> None:
        self._html = html

    async def get(self, request: web.Request, token: str) -> web.Response:
        return web.Response(text=self._html, content_type="text/html", headers=HEADERS)


class ShortPageView(GuestPageView):
    """Same page at the short address /b/<code>."""

    url = SHORT_PAGE_URL + "/{token}"
    name = "beacon_access:page_short"


class StateView(HomeAssistantView):
    url = API_URL + "/{token}/state"
    name = "beacon_access:state"
    requires_auth = False

    async def get(self, request: web.Request, token: str) -> web.Response:
        hass = request.app["hass"]
        mgr = _mgr(hass)
        if mgr is None:
            return web.json_response({"error": "Unavailable"}, status=503, headers=HEADERS)
        try:
            link = mgr.find_link(token, _ip(request))
        except ActionError as err:
            return web.json_response({"error": err.message}, status=err.status, headers=HEADERS)
        return web.json_response(mgr.view_for_link(link), headers=HEADERS)


class ActionView(HomeAssistantView):
    url = API_URL + "/{token}/action"
    name = "beacon_access:action"
    requires_auth = False

    async def post(self, request: web.Request, token: str) -> web.Response:
        hass = request.app["hass"]
        mgr = _mgr(hass)
        if mgr is None:
            return web.json_response({"error": "Unavailable"}, status=503, headers=HEADERS)
        try:
            link = mgr.find_link(token, _ip(request))
            try:
                body = await request.json()
            except ValueError:
                raise ActionError("Bad request")
            if not isinstance(body, dict):
                raise ActionError("Bad request")
            message = await mgr.async_perform(
                link,
                str(body.get("device", "")),
                str(body.get("action", "")),
                value=body.get("value"),
            )
        except ActionError as err:
            return web.json_response({"error": err.message}, status=err.status, headers=HEADERS)
        return web.json_response(
            {"ok": True, "message": message, **mgr.view_for_link(link)}, headers=HEADERS
        )
