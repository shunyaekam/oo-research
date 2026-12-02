"""Retrieve bounded, instrument-derived thin-film measurements from the NLR HTEM DB."""

from hashlib import sha256
import json
import math
from urllib.request import Request, urlopen

API = "https://htem-api.nlr.gov/api/"
DATASET_DOI = "10.7799/1407128"
DESCRIPTOR_DOI = "10.1038/sdata.2018.53"
EXAMPLES = "https://github.com/NatLabRockies/htem-api-examples"
MAX_BYTES = 2_000_000
MAX_POINTS = 10_000


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def vector(values):
    return (
        isinstance(values, list)
        and 0 < len(values) <= MAX_POINTS
        and all(finite(value) for value in values)
    )


def htem_sample(sample_id: int) -> dict:
    """Return XRD, XRF and sheet resistance for a public sample when present."""
    if type(sample_id) is not int or not 1 <= sample_id <= 2_147_483_647:
        raise ValueError("Pass a positive integer HTEM sample ID")
    url = API + f"sample/{sample_id}"
    request = Request(url, headers={"Accept": "application/json"})
    with urlopen(request, timeout=12) as response:
        raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("HTEM response exceeds the byte limit")
    return parse_sample(raw, sample_id)


def parse_sample(raw, sample_id):
    sample = json.loads(raw)
    if not isinstance(sample, dict) or sample.get("id") != sample_id:
        raise ValueError("HTEM did not return the requested sample")
    library_id = sample.get("sample_library_id")
    if type(library_id) is not int or library_id <= 0:
        raise ValueError("HTEM did not return a valid sample library ID")

    result = {
        "provider": "National Laboratory of the Rockies HTEM DB",
        "evidence": "instrument_derived_experimental_data",
        "sample_id": sample_id,
        "sample_library_id": library_id,
        "sample_position": sample.get("position"),
        "source": API + f"sample/{sample_id}",
        "library_source": API + f"sample_library/{library_id}",
        "dataset_doi": DATASET_DOI,
        "descriptor_doi": DESCRIPTOR_DOI,
        "units_documentation": EXAMPLES,
        "sha256": sha256(raw).hexdigest(),
        "measurements": {},
    }
    measurements = result["measurements"]
    angle, intensity = sample.get("xrd_angle"), sample.get("xrd_intensity")
    if vector(angle) and vector(intensity) and len(angle) == len(intensity):
        measurements["xrd"] = {
            "x": {"property": "2θ", "unit": "degree", "values": angle},
            "y": {
                "property": "Intensity",
                "unit": "unitless (provider plotting convention)",
                "values": intensity,
            },
        }
        background = sample.get("xrd_background")
        if vector(background) and len(background) == len(angle):
            measurements["xrd"]["background"] = background

    elements, concentration = (
        sample.get("xrf_elements"),
        sample.get("xrf_concentration"),
    )
    if (
        isinstance(elements, list)
        and vector(concentration)
        and len(elements) == len(concentration)
        and all(isinstance(element, str) for element in elements)
    ):
        measurements["xrf"] = {
            "elements": elements,
            "concentration": concentration,
            "unit": None,
            "unit_note": "The JSON provides concentration values without specifying the concentration basis.",
        }

    resistance = sample.get("fpm_sheet_resistance")
    if finite(resistance):
        measurements["four_point_probe"] = {
            "sheet_resistance": resistance,
            "unit": "ohm per square",
        }
    return result
