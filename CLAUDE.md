# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A single-file Python CLI (`generate.py`) that uses `build123d` to produce STLs.
All geometry is parameterized via named constants at the top of `generate.py`; a
subset is exposed via argparse — see `--help`. Default STL output, written to
CWD, is `kitchen-tape-holder.stl`.

This repo was scaffolded by Partwright. The freshly generated `generate.py`
builds a placeholder cube so the repo runs out of the box; the real part
geometry is implemented in `build_part`.

## Coordinate system

Right-handed:

- **+X** — first in-plane axis
- **+Y** — second in-plane axis
- **+Z** — vertical, up off the build plate

The part is centered in X and Y unless a geometry decision says otherwise. Most
geometry decisions in `generate.py` only make sense with this convention in
mind.

## Python environment caveat

The README uses `uv` because some local Homebrew Python installs have a broken
`pyexpat` that makes `python -m venv` fail at `ensurepip`. `uv` sidesteps this
by managing its own Python. Don't restructure `generate.py` to "work around" a
broken interpreter — use `uv` to get a clean Python 3.12.

## Code style

Python is formatted with [black](https://black.readthedocs.io/) (pinned in
`requirements-dev.txt`). Run `.venv/bin/black generate.py` after edits — black
is the source of truth, so don't hand-align constants or wrap lines manually.

## Boolean-robustness conventions

OCCT booleans are flaky when an operation must resolve two coincident faces, and
the artifacts only show up after STL export. When you add a feature that cuts or
fuses to a face of the parent solid, give the cutter a small overshoot (a
`_FACE_OVERLAP_MM`-style tab) so the Boolean never resolves a coincident face.

## Non-obvious geometry decisions

- **Modelled in print orientation, not in-use orientation.** The peg rises in
  +Z so it prints vertically with no support. In use the part is rotated +90°
  about X (backplate vertical on the wall, peg horizontal). So in the model
  `-Y` is in-use "down": the tear fin lives at `-Y`, the marker opening at `+Y`.
  Don't "fix" the part to stand up the way it hangs — that would put the
  cantilever peg on its side and need support.

- **Not centered in X.** The default convention is centered in X and Y, but the
  marker tube is an explicit geometry decision that breaks X symmetry: the
  backplate is extended in +X to underlie and fuse the marker tube, while the
  peg/roll stay at X=0. (It is also not centered in Y — the tear fin and marker
  make a centered Y meaningless; the peg axis is the Y origin.)

- **Peg root is reinforced with a conical hub, not a fillet.** The peg prints
  vertically, so the in-use cantilever load pulls in tension across a layer line
  at the root — the weak direction. A normal root fillet can't help here: any
  flare wider than the core radius would block the roll from sliding down. The
  hub deliberately flares *past* the core radius and the roll seats a few mm
  proud of the backplate, resting on (and self-centering against) the hub. This
  is the accepted trade for a strong root; don't replace it with a fillet that
  fits under the core, and don't shrink it to seat the roll flush.

- **Marker bore prints as a horizontal hole → teardrop roof.** With the part in
  print orientation the marker tube axis is horizontal, so a round bore would
  sag at the top. `_marker_holder` unions a 45° gable "peak" above the bore to
  make it self-supporting, clamped (`peak_s`) so the peak stays inside the wall.
  Keep `MARKER_WALL_MM` thick enough that the clamp doesn't flatten the roof for
  large `--marker-dia`.

- **Nail holes sit outside the roll's swept circle.** The backplate height is
  `tape_od + 2*BACKPLATE_MARGIN_MM` specifically so the three countersunk holes
  clear the spinning roll's side face (a proud head would otherwise rub it).
  Holes form a triangle (two peg-side, one marker-side) for anti-rotation and to
  carry the offset marker weight.
