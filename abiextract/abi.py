"""Keccak-256 digests and ABI entry parsing."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Iterator

MASK64 = (1 << 64) - 1

_ROUND_CONSTANTS = (
    0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
    0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
    0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
    0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
    0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
    0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008,
)

_ROTATIONS = (
    (0, 36, 3, 41, 18),
    (1, 44, 10, 45, 2),
    (62, 6, 43, 15, 61),
    (28, 55, 25, 21, 56),
    (27, 20, 39, 8, 14),
)

_RATE = 136


def _rotl(value: int, shift: int) -> int:
    if shift == 0:
        return value
    return ((value << shift) | (value >> (64 - shift))) & MASK64


def _permute(state: list[int]) -> None:
    for rnd in range(24):
        column = [state[x] ^ state[x + 5] ^ state[x + 10] ^ state[x + 15] ^ state[x + 20] for x in range(5)]
        delta = [column[(x - 1) % 5] ^ _rotl(column[(x + 1) % 5], 1) for x in range(5)]
        for index in range(25):
            state[index] ^= delta[index % 5]
        lanes = [0] * 25
        for x in range(5):
            for y in range(5):
                lanes[y + 5 * ((2 * x + 3 * y) % 5)] = _rotl(state[x + 5 * y], _ROTATIONS[x][y])
        for x in range(5):
            for y in range(5):
                keep = lanes[(x + 1) % 5 + 5 * y]
                mix = lanes[(x + 2) % 5 + 5 * y]
                state[x + 5 * y] = (lanes[x + 5 * y] ^ (~keep & mix)) & MASK64
        state[0] ^= _ROUND_CONSTANTS[rnd]


def keccak256(payload: bytes) -> bytes:
    """Return the Keccak-256 digest used by Ethereum tooling."""
    padded = bytearray(payload)
    padded.append(0x01)
    while len(padded) % _RATE:
        padded.append(0x00)
    padded[-1] |= 0x80
    state = [0] * 25
    for offset in range(0, len(padded), _RATE):
        block = padded[offset:offset + _RATE]
        for index in range(_RATE // 8):
            state[index] ^= int.from_bytes(block[index * 8:(index + 1) * 8], "little")
        _permute(state)
    return b"".join(lane.to_bytes(8, "little") for lane in state[:4])


def canonical_type(param: dict[str, Any]) -> str:
    kind = str(param.get("type", ""))
    if not kind.startswith("tuple"):
        return kind
    inner = ",".join(canonical_type(part) for part in param.get("components") or [])
    return f"({inner}){kind[5:]}"


def signature(entry: dict[str, Any]) -> str:
    parts = ",".join(canonical_type(param) for param in entry.get("inputs") or [])
    return f"{entry.get('name', '')}({parts})"


def load_abi(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        payload = payload.get("abi", [])
    if not isinstance(payload, list):
        raise ValueError("expected a JSON array or an object with an abi key")
    return [item for item in payload if isinstance(item, dict)]


def entries(abi: Iterable[dict[str, Any]], kind: str) -> Iterator[dict[str, Any]]:
    for entry in abi:
        if entry.get("type") == kind:
            yield entry


def function_selectors(abi: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    records = []
    for entry in entries(abi, "function"):
        sig = signature(entry)
        digest = keccak256(sig.encode("utf-8")).hex()[:8]
        records.append({"kind": "function", "name": entry.get("name", ""), "signature": sig, "hash": digest})
    return records


def event_topics(abi: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    records = []
    for entry in entries(abi, "event"):
        sig = signature(entry)
        digest = keccak256(sig.encode("utf-8")).hex()
        records.append({"kind": "event", "name": entry.get("name", ""), "signature": sig, "hash": digest})
    return records


def collect(abi, want_selectors: bool = True, want_events: bool = True) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    if want_selectors:
        records.extend(function_selectors(abi))
    if want_events:
        records.extend(event_topics(abi))
    records.sort(key=lambda row: (row["kind"], row["signature"]))
    return records
