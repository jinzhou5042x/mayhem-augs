"""Riot Live Client Data API: the local player's champion and level."""
from __future__ import annotations

import json
import ssl
import urllib.request

BASE = "https://127.0.0.1:2999/liveclientdata/"
# The game serves this loopback-only endpoint with a self-signed certificate.
_TLS = ssl.create_default_context()
_TLS.check_hostname = False
_TLS.verify_mode = ssl.CERT_NONE
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=_TLS))


def _get(path: str):
    with _OPENER.open(BASE + path, timeout=2) as res:
        return json.load(res)


def own_player(name: str, players: list[dict]) -> tuple[str | None, int]:
    """(internal champion alias, level) of the local player; every other entry is ignored."""
    for p in players:
        if name and name in (p.get("riotId"), p.get("summonerName"), p.get("riotIdGameName")):
            raw = p.get("rawChampionName") or ""
            return raw.rsplit("_", 1)[-1] or p.get("championName"), int(p.get("level") or 0)
    return None, 0


def current() -> tuple[str, str | None, int] | None:
    """(game mode, champion alias, level), or None when no game is running."""
    try:
        mode = _get("gamestats").get("gameMode", "")
        return mode, *own_player(_get("activeplayername"), _get("playerlist"))
    except (OSError, ValueError, AttributeError):
        return None
