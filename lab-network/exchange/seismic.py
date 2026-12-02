"""Read source-linked seismic station metadata and short, open waveform segments."""

from datetime import datetime, timedelta, timezone
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
import httpx


@lru_cache(maxsize=1)
def seismic_registry():
    return json.loads(
        (Path(__file__).resolve().parents[1] / "registry" / "fdsn.json").read_bytes()
    )


async def seismic_observation(
    center: str,
    repository: str,
    network: str,
    station: str,
    channel: str = "",
    location: str = "",
    start_utc: str = "",
    seconds: int = 30,
) -> dict:
    """Read registered FDSN channel metadata, or a 1–120s MiniSEED segment when start_utc and channel are supplied. Identifiers come from provider_coverage. Returns the raw download URL and SHA-256."""
    if not re.fullmatch(r"[A-Z0-9]{1,8}", network) or not re.fullmatch(
        r"[A-Z0-9]{1,8}", station
    ):
        raise ValueError("Use exact network and station codes")
    services = (
        seismic_registry()["centers"]
        .get(center, {})
        .get("repositories", {})
        .get(repository)
    )
    if services is None:
        raise ValueError("Unknown registered center or repository")
    params = {"network": network, "station": station}
    if (
        channel
        and not re.fullmatch(r"[A-Z0-9]{3}", channel)
        or not re.fullmatch(r"[A-Z0-9]{0,2}", location)
    ):
        raise ValueError("Use exact channel and location codes")
    if channel:
        params["channel"] = channel
    if location:
        params["location"] = location
    if start_utc:
        if not channel or not 1 <= seconds <= 120:
            raise ValueError("Waveforms require a channel and 1–120 seconds")
        t = datetime.fromisoformat(start_utc.replace("Z", "+00:00"))
        if t.tzinfo is None:
            raise ValueError("Supply a UTC offset")
        t = t.astimezone(timezone.utc)
        params.update(
            location=location or "--",
            starttime=t.strftime("%Y-%m-%dT%H:%M:%S"),
            endtime=(t + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%S"),
        )
        url = services.get("fdsnws-dataselect-1")
    else:
        params.update(level="channel", format="text")
        url = services.get("fdsnws-station-1")
    base = {"center": center, "repository": repository, "source": url}
    if not url:
        return {**base, "status": "service_unlisted"}
    try:
        async with (
            httpx.AsyncClient(timeout=12, follow_redirects=True) as client,
            client.stream("GET", url, params=params) as response,
        ):
            base["source"] = str(response.url)
            if response.status_code in (204, 404):
                return {
                    **base,
                    "status": "no_data" if response.status_code == 204 else "not_found",
                }
            if response.status_code in (401, 403):
                return {**base, "status": "access_required"}
            response.raise_for_status()
            raw = bytearray()
            async for part in response.aiter_bytes():
                raw.extend(part)
                if len(raw) > 4_000_000:
                    raise ValueError("Oversized response")
        if start_utc:
            if len(raw) < 48 or bytes(raw[6:7]) not in (b"D", b"R", b"Q", b"M"):
                raise ValueError("Unsupported waveform record")
            ident = [
                bytes(raw[a:b]).decode("ascii").strip()
                for a, b in ((18, 20), (8, 13), (13, 15), (15, 18))
            ]
            if ident != [network, station, location, channel]:
                raise ValueError("Unexpected trace")
            return {
                **base,
                "status": "ok",
                "kind": "MiniSEED 2 waveform",
                "first_trace": ident,
                "bytes": len(raw),
                "sha256": sha256(raw).hexdigest(),
                "units": "instrument counts; obtain response metadata before physical calibration",
            }
        lines = raw.decode().splitlines()
        if not lines or not lines[0].lstrip("# ").startswith(
            "Network|Station|Location|Channel|"
        ):
            raise ValueError("Expected FDSN channel text")
        rows = [r for r in lines[1:] if r and not r.startswith("#")]
        if any(r.split("|")[:2] != [network, station] for r in rows):
            raise ValueError("Mismatched station")
        return {
            **base,
            "status": "ok" if rows else "no_data",
            "kind": "station metadata",
            "header": lines[0],
            "count": len(rows),
            "sample": rows[:5],
        }
    except (httpx.HTTPError, ValueError, UnicodeError):
        return {**base, "status": "unavailable"}
