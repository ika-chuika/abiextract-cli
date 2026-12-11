"""Tests for digests, ABI parsing, storage, and the CLI."""

import json
import tempfile
import unittest
from pathlib import Path

from abiextract.abi import collect, function_selectors, keccak256, load_abi, signature
from abiextract.cli import main
from abiextract.store import SelectorStore

SAMPLE_ABI = [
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
        "type": "function",
        "name": "balanceOf",
        "inputs": [{"name": "owner", "type": "address"}],
        "outputs": [{"name": "", "type": "uint256"}],
    },
    {
        "type": "event",
        "name": "Transfer",
        "inputs": [
            {"name": "from", "type": "address", "indexed": True},
            {"name": "to", "type": "address", "indexed": True},
            {"name": "value", "type": "uint256", "indexed": False},
        ],
    },
    {"type": "constructor", "inputs": []},
]


class KeccakTest(unittest.TestCase):
    def test_empty_input(self):
        digest = keccak256(b"").hex()
        self.assertEqual(digest, "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470")

    def test_transfer_selector(self):
        self.assertEqual(keccak256(b"transfer(address,uint256)").hex()[:8], "a9059cbb")


class SignatureTest(unittest.TestCase):
    def test_plain_signature(self):
        self.assertEqual(signature(SAMPLE_ABI[0]), "transfer(address,uint256)")

    def test_tuple_components(self):
        entry = {
            "type": "function",
            "name": "fill",
            "inputs": [
                {
                    "type": "tuple",
                    "name": "order",
                    "components": [
                        {"type": "uint256", "name": "id"},
                        {"type": "address", "name": "maker"},
                    ],
                }
            ],
        }
        self.assertEqual(signature(entry), "fill((uint256,address))")


class LoadAbiTest(unittest.TestCase):
    def test_missing_abi_key_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "artifact.json"
            path.write_text(json.dumps({"contractName": "Token"}), encoding="utf-8")
            self.assertEqual(load_abi(path), [])

    def test_non_array_payload_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "broken.json"
            path.write_text(json.dumps("not an abi"), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_abi(path)


class CollectTest(unittest.TestCase):
    def test_kinds_and_names(self):
        records = collect(SAMPLE_ABI)
        self.assertEqual({row["kind"] for row in records}, {"function", "event"})
        self.assertEqual({row["name"] for row in records}, {"transfer", "balanceOf", "Transfer"})

    def test_selectors_only(self):
        rows = function_selectors(SAMPLE_ABI)
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(len(row["hash"]) == 8 for row in rows))

    def test_tuple_selector_hash_length(self):
        entry = {
            "type": "function",
            "name": "fill",
            "inputs": [
                {
                    "type": "tuple",
                    "name": "order",
                    "components": [{"type": "uint256", "name": "id"}],
                }
            ],
        }
        rows = function_selectors([entry])
        self.assertEqual(rows[0]["signature"], "fill((uint256))")
        self.assertEqual(len(rows[0]["hash"]), 8)


class StoreTest(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "selectors.sqlite3"
            with SelectorStore(path) as store:
                written = store.save(collect(SAMPLE_ABI), source="token.abi.json")
                self.assertEqual(written, 3)
                self.assertEqual(store.count(), 3)
            with SelectorStore(path) as store:
                rows = store.all()
            self.assertEqual(len(rows), 3)
            self.assertEqual(rows[0]["source"], "token.abi.json")

    def test_save_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "selectors.sqlite3"
            records = collect(SAMPLE_ABI)
            with SelectorStore(path) as store:
                store.save(records, source="token.abi.json")
                store.save(records, source="token.abi.json")
                self.assertEqual(store.count(), 3)


class CliTest(unittest.TestCase):
    def _write_abi(self, directory):
        path = Path(directory) / "token.abi.json"
        path.write_text(json.dumps(SAMPLE_ABI), encoding="utf-8")
        return path

    def test_selectors_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(main([str(self._write_abi(tmp)), "--selectors"]), 0)

    def test_json_output_and_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            abi = self._write_abi(tmp)
            db = Path(tmp) / "store.sqlite3"
            self.assertEqual(main([str(abi), "--json", "--save", "--db", str(db)]), 0)
            self.assertEqual(main(["--list", "--db", str(db)]), 0)

    def test_missing_file(self):
        self.assertEqual(main(["/nonexistent/token.abi.json"]), 2)


if __name__ == "__main__":
    unittest.main()
