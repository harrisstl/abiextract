# abiextract

Pulls 4-byte function selectors and 32-byte event topics out of an ABI JSON
file without touching a node or a web3 library. Everything is stdlib, including
a small keccak-256 so the hashes match what the chain actually uses.

## what it does

- reads a plain ABI array, or an artifact with an `abi` key
- builds canonical signatures, so `tuple` inputs expand to `(uint256,address)`
- functions become `0x` plus 8 hex chars, events keep the full 32 bytes
- `--db` drops rows into sqlite so you can query them later
- anonymous events still get a topic hash, the ABI flag is ignored

## usage

```sh
python -m abiextract.cli token.abi.json --selectors
python -m abiextract.cli token.abi.json --events --format json
python -m abiextract.cli token.abi.json --db build/abi.sqlite3
```

Sample output:

```
0x70a08231  balanceOf(address)                function
0x18160ddd  totalSupply()                     function
0xa9059cbb  transfer(address,uint256)         function
```

No `--selectors` or `--events` flag means both lists get printed.

## sqlite

The store keeps `kind`, `name`, `signature`, `hash`, and `source`, keyed on
`(kind, signature, source)`, so re-running over the same artifact updates rows
instead of duplicating them.

```sh
sqlite3 build/abi.sqlite3 "select hash, signature from entries where kind='event'"
```

## caveats

- keccak-256 is pure python and slow on huge ABIs, fine for normal artifacts
- `fallback`, `receive`, and `constructor` entries are skipped on purpose
- overloaded names share a name but never a signature, both rows survive
- no 4-byte collision detection

## tests

```sh
python -m unittest discover -s tests
```
