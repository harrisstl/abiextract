"""Canonical signatures, keccak-256 selectors, and event topics for ABI JSON."""

from __future__ import annotations

import json
from pathlib import Path

__all__ = [
    "canonical_type",
    "keccak256",
    "load_abi",
    "selectors",
    "signature",
    "topics",
]

MASK = (1 << 64) - 1
RATE = 136

ROUND_CONSTANTS = (
    0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
    0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
    0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
    0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
    0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
    0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008,
)

ROTATIONS = (
    (0, 36, 3, 41, 18),
    (1, 44, 10, 45, 2),
    (62, 6, 43, 15, 61),
    (28, 55, 25, 21, 56),
    (27, 20, 39, 8, 14),
)


def _rotl(value: int, shift: int) -> int:
    if shift == 0:
        return value & MASK
    return ((value << shift) | (value >> (64 - shift))) & MASK


def _permute(state: list[int]) -> list[int]:
    for constant in ROUND_CONSTANTS:
        columns = [
            state[x] ^ state[x + 5] ^ state[x + 10] ^ state[x + 15] ^ state[x + 20]
            for x in range(5)
        ]
        delta = [columns[(x - 1) % 5] ^ _rotl(columns[(x + 1) % 5], 1) for x in range(5)]
        for x in range(5):
            for y in range(5):
                state[x + 5 * y] ^= delta[x]
        lanes = [0] * 25
        for x in range(5):
            for y in range(5):
                lanes[y + 5 * ((2 * x + 3 * y) % 5)] = _rotl(state[x + 5 * y], ROTATIONS[x][y])
        for x in range(5):
            for y in range(5):
                here = lanes[x + 5 * y]
                nxt = lanes[(x + 1) % 5 + 5 * y]
                nxt2 = lanes[(x + 2) % 5 + 5 * y]
                state[x + 5 * y] = here ^ ((~nxt) & nxt2)
        state[0] ^= constant
    return state


def keccak256(data: bytes) -> bytes:
    padded = bytearray(data)
    padded.append(0x01)
    while len(padded) % RATE:
        padded.append(0x00)
    padded[-1] |= 0x80
    state = [0] * 25
    for offset in range(0, len(padded), RATE):
        block = padded[offset:offset + RATE]
        for lane in range(RATE // 8):
            state[lane] ^= int.from_bytes(block[lane * 8:(lane + 1) * 8], "little")
        _permute(state)
    return b"".join(state[lane].to_bytes(8, "little") for lane in range(4))


def canonical_type(entry: dict) -> str:
    kind = entry.get("type", "")
    if kind.startswith("tuple"):
        parts = ",".join(canonical_type(part) for part in entry.get("components", []))
        return "(" + parts + ")" + kind[len("tuple"):]
    return kind


def signature(entry: dict) -> str:
    types = ",".join(canonical_type(item) for item in entry.get("inputs", []))
    return entry.get("name", "") + "(" + types + ")"


def load_abi(path: str | Path) -> list[dict]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        payload = payload.get("abi", [])
    if not isinstance(payload, list):
        raise ValueError("abi payload must be a list or an object with an abi list")
    return payload


def selectors(abi: list[dict]) -> list[dict]:
    rows = []
    for entry in abi:
        if entry.get("type", "function") != "function":
            continue
        sig = signature(entry)
        digest = keccak256(sig.encode("utf-8")).hex()
        rows.append({
            "kind": "function",
            "name": entry.get("name", ""),
            "signature": sig,
            "hash": "0x" + digest[:8],
        })
    return rows


def topics(abi: list[dict]) -> list[dict]:
    rows = []
    for entry in abi:
        if entry.get("type") != "event":
            continue
        sig = signature(entry)
        rows.append({
            "kind": "event",
            "name": entry.get("name", ""),
            "signature": sig,
            "hash": "0x" + keccak256(sig.encode("utf-8")).hex(),
        })
    return rows
