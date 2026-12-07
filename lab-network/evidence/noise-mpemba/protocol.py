"""Frozen acquisition design. Site 0 is the left tensor factor in the analysis."""

import hashlib
import itertools
import json
import math
import os
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
SEED = 120630
DEVICES = {
    "ibm_fez": (120, math.pi / 2),
    "ibm_kingston": (240, 1.35),
    "ibm_marrakesh": (120, math.pi / 2),
}
BASES = ["".join(x) for x in itertools.product("XYZ", repeat=2)]
PATTERNS = BASES + ["XZ", "ZX", "YY"]
NAMES = ("delta_S2", "delta_S1", "C1")


def offline():
    """Fail before DNS resolution or an outgoing connection, including in dependencies."""

    def audit(event, args):
        if event in {
            "socket.connect",
            "socket.getaddrinfo",
            "socket.gethostbyname",
            "socket.gethostbyaddr",
            "socket.sendto",
            "socket.sendmsg",
        }:
            raise RuntimeError(f"offline experiment blocked {event}")

    sys.addaudithook(audit)


def canonical(obj):
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_file(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        try:
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
        finally:
            name = tmp.name
    os.replace(name, path)


def save_raw(path, packet):
    write_file(
        path,
        canonical({"payload_sha256": digest(canonical(packet)), "payload": packet})
        + b"\n",
    )


def compact_masks(axis, count, rng):
    # Each 25-slot block realizes the exact distribution of observable flip signs.
    # Permute the sites, then sample an actual Pauli conditional on each sign.
    pool = [(a, b) for a in range(5) for b in range(5)]
    flips = []
    while len(flips) < count:
        flips.extend(pool[i] for i in rng.permutation(25))
    rng.shuffle(flips)
    masks = []
    for signs in flips[:count]:
        word = ""
        for basis, sign in zip(axis, signs):
            if sign == 0:
                word += rng.choice([p for p in "XYZ" if p != basis])
            else:
                word += "I" if rng.integers(8) < 7 else basis
        masks.append(word)
    return masks


def design(device, pairs, triples, channel="compact"):
    """Return entries in fixed randomized submission order. Bit c[w*j+i] is site i of slot j."""
    if channel not in {"compact", "enumerated"}:
        raise ValueError("unknown channel design")
    cycles, _ = DEVICES[device]
    rng = np.random.default_rng([SEED, list(DEVICES).index(device)])
    rows = []

    def add(protocol, state, late, axes, shots, depth=0, masks=None):
        rows.append(
            {
                "id": len(rows),
                "protocol": protocol,
                "state": state,
                "late": late,
                "axes": axes,
                "shots": shots,
                "cycles": depth,
                "masks": masks,
            }
        )

    for basis in BASES:
        masks = compact_masks(basis, len(pairs), rng)
        for state in "AB":
            axes = [basis] * len(pairs)
            add(1, state, False, axes, 512)
            if channel == "compact":
                add(1, state, True, axes, 512, masks=masks)
            else:
                for identities in (2, 1, 0):
                    words = [
                        a + b
                        for a, b in itertools.product("IXYZ", repeat=2)
                        if (a + b).count("I") == identities
                    ]
                    per_site = [rng.permutation(words).tolist() for _ in pairs]
                    for joint in zip(*per_site, strict=True):
                        add(1, state, True, axes, 4 * 7**identities, masks=list(joint))
    for late in (False, True):
        depth = cycles if late else 0
        for shift in range(12):
            axes = [
                PATTERNS[(j + shift) % 12] + "XYZ"[(j + shift) % 3]
                for j in range(len(triples))
            ]
            add(2, "marginals", late, axes, 160, depth)
        add(2, "bare_X", late, ["XXX"] * len(triples), 160, depth)
    add(2, "extra_CZ_foil", False, ["XXX"] * len(triples), 160)
    return [rows[i] for i in rng.permutation(len(rows))]
