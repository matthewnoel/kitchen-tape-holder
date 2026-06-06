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

A wall/cupboard-mounted masking-tape dispenser: the roll slides onto a hollow
cantilever peg and spins; tape tears against a fin below the roll (no blade); a
drop-in tube beside the roll holds a permanent marker cap-up. Mount by nailing
or screwing the backplate to the wall through the three countersunk holes.

With the default roll (standard 24 mm masking tape, 76 mm core, 115 mm OD):

```sh
.venv/bin/python generate.py
```

Tune it to a measured roll (and marker) for a tighter print — measure your
*largest* roll's outer diameter:

```sh
.venv/bin/python generate.py \
  --tape-od 108 --tape-core-id 76 --tape-width 25 \
  --marker-dia 14 --output my-tape-holder.stl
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
