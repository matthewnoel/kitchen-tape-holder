# kitchen-tape-holder

A single-file `build123d` CLI that generates printable STLs. Scaffolded by
Partwright.

## Prerequisites

- [uv](https://docs.astral.sh/uv/)

## Environment Setup

```sh
uv venv .venv --python 3.12
uv pip install -r requirements.txt
# optional requirements for code contributors
uv pip install -r requirements-dev.txt
```

## Usage

A wall/cupboard-mounted masking-tape dispenser, kept deliberately light. The
roll hangs on a small **saddle** (two arc posts that grip the core from the
inside) instead of a full peg, so the core stays open; tape tears against a fin
below the roll (no blade). Mount by nailing or screwing it to the wall through
the two countersunk holes — they sit in the open core, hidden behind the roll
once it's loaded. Light enough to print one per tape colour.

With the default roll (standard 24 mm masking tape, 76 mm core, 115 mm OD):

```sh
.venv/bin/python generate.py
```

Tune it to a measured roll for a tighter print — measure your *largest* roll's
outer diameter:

```sh
.venv/bin/python generate.py \
  --tape-od 108 --tape-core-id 76 --tape-width 25 \
  --output my-tape-holder.stl
```

See all options:

```sh
.venv/bin/python generate.py --help
```

## Development

Format the code:

```sh
.venv/bin/black *.py
```
