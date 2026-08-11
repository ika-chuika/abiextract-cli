# abiextract-cli

Pull function selectors and event topics out of an ABI JSON file without a node
or a web3 library. The tool reads the ABI, hashes every canonical signature with
Keccak-256, and prints the result as a table or as JSON.

## Quick start

```console
$ pip install git+https://github.com/ika-chuika/abiextract-cli
$ abiextract token.abi.json --selectors
a9059cbb  function transfer(address,uint256)
70a08231  function balanceOf(address)
```

Save the rows and list them later:

```console
$ abiextract token.abi.json --save --db selectors.sqlite3
stored 3 rows in selectors.sqlite3
$ abiextract --list --db selectors.sqlite3
```

## How it works

1. `abiextract.abi.load_abi` reads the file and accepts either a bare JSON array
   or an artifact object that keeps the array under an `abi` key.
2. Each `function` and `event` entry is rendered to its canonical signature, and
   tuple components expand into nested parentheses.
3. `keccak256` hashes the signature bytes. Function hashes are cut to the four
   byte selector, event hashes keep all 32 bytes as the topic.
4. Records are sorted by kind and signature, so repeated runs stay diffable.

## Options

| Flag | Meaning |
| --- | --- |
| `--selectors` | print function selectors only |
| `--events` | print event topics only |
| `--json` | emit a JSON array instead of a table |
| `--save` | write rows into the database given by `--db` |
| `--list` | print rows already stored in `--db` |

Exit codes: `0` when records were printed, `1` when the ABI holds no functions
or events, `2` for a missing file, unreadable JSON, or a missing `--db`.

## Output format

With `--json` each record looks like this:

```json
[
  {
    "kind": "function",
    "name": "transfer",
    "signature": "transfer(address,uint256)",
    "hash": "a9059cbb"
  }
]
```

## Project layout

- `abiextract/abi.py` holds Keccak-256 and ABI signature parsing
- `abiextract/store.py` owns the SQLite table behind `--save` and `--list`
- `abiextract/cli.py` parses arguments and renders output
- `tests/test_abiextract.py` covers digests, parsing, storage, and the CLI

## Development and tests

```console
python -m unittest discover -s tests -v
```

There are no third-party dependencies; Python 3.10 or newer is enough.
