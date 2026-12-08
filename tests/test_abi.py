import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from abiextract.abi import canonical_type, keccak256, load_abi, selectors, signature, topics
from abiextract.cli import main
from abiextract.store import AbiStore

TOKEN_ABI = [
    {
        "type": "function",
        "name": "balanceOf",
        "inputs": [{"name": "owner", "type": "address"}],
        "outputs": [{"name": "", "type": "uint256"}],
    },
    {
        "type": "function",
        "name": "transfer",
        "inputs": [
            {"name": "to", "type": "address"},
            {"name": "amount", "type": "uint256"},
        ],
        "outputs": [{"name": "", "type": "bool"}],
    },
    {
        "type": "event",
        "name": "Transfer",
        "inputs": [
            {"name": "from", "type": "address", "indexed": True},
            {"name": "to", "type": "address", "indexed": True},
            {"name": "value", "type": "uint256", "indexed": False},
        ],
        "anonymous": False,
    },
    {"type": "constructor", "inputs": [{"name": "supply", "type": "uint256"}]},
]


class KeccakTest(unittest.TestCase):
    def test_empty_vector(self):
        self.assertEqual(
            keccak256(b"").hex(),
            "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470",
        )

    def test_transfer_selector(self):
        self.assertEqual(keccak256(b"transfer(address,uint256)").hex()[:8], "a9059cbb")


class SignatureTest(unittest.TestCase):
    def test_plain_signature(self):
        self.assertEqual(signature(TOKEN_ABI[1]), "transfer(address,uint256)")

    def test_tuple_expands(self):
        entry = {
            "name": "fill",
            "type": "function",
            "inputs": [{"type": "tuple", "components": [{"type": "uint256"}, {"type": "address"}]}],
        }
        self.assertEqual(canonical_type(entry["inputs"][0]), "(uint256,address)")

    def test_nested_tuple_array(self):
        entry = {
            "type": "tuple[]",
            "components": [
                {"type": "address"},
                {"type": "tuple", "components": [{"type": "bytes32"}]},
            ],
        }
        self.assertEqual(canonical_type(entry), "(address,(bytes32))[]")

    def test_overloads_keep_distinct_signatures(self):
        abi = [
            {"type": "function", "name": "send", "inputs": [{"type": "address"}]},
            {"type": "function", "name": "send", "inputs": [{"type": "address"}, {"type": "uint256"}]},
        ]
        rows = selectors(abi)
        self.assertEqual(len(rows), 2)
        self.assertNotEqual(rows[0]["signature"], rows[1]["signature"])
        self.assertNotEqual(rows[0]["hash"], rows[1]["hash"])


class ExtractTest(unittest.TestCase):
    def test_selectors_skip_constructor(self):
        rows = selectors(TOKEN_ABI)
        self.assertEqual(
            [row["signature"] for row in rows],
            ["balanceOf(address)", "transfer(address,uint256)"],
        )
        self.assertTrue(all(row["hash"].startswith("0x") for row in rows))

    def test_event_topic_is_full_width(self):
        rows = topics(TOKEN_ABI)
        self.assertEqual(len(rows), 1)
        self.assertEqual(
            rows[0]["hash"],
            "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef",
        )

    def test_load_artifact_wrapper(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "token.abi.json"
            path.write_text(json.dumps({"abi": TOKEN_ABI}), encoding="utf-8")
            self.assertEqual(len(load_abi(path)), 4)


class StoreTest(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "abi.sqlite3"
            with AbiStore(db) as store:
                self.assertEqual(store.save(selectors(TOKEN_ABI), "token.abi.json"), 2)
            with AbiStore(db) as store:
                rows = store.load("function")
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["name"], "balanceOf")


class CliTest(unittest.TestCase):
    def test_text_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "token.abi.json"
            path.write_text(json.dumps(TOKEN_ABI), encoding="utf-8")
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                self.assertEqual(main([str(path), "--selectors"]), 0)
            self.assertIn("transfer(address,uint256)", buffer.getvalue())

    def test_missing_file_exits_two(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["/nope/missing.abi.json", "--selectors"]), 2)


if __name__ == "__main__":
    unittest.main()
