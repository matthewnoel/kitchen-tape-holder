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

## Design history (so you don't "re-discover" rejected designs)

The part has been deliberately stripped down for filament. Earlier versions are
gone but their lessons aren't — don't reintroduce them:

1. **Full-core spinning peg + solid slab backplate** (~250 cm³). A cantilever
   peg the roll slid onto, behind a rectangular slab.
2. **Same peg + open strut frame** (~138 cm³). The slab became a strut frame.
3. **No peg, a partial saddle, + a central marker cradle** (~43 cm³), modelled
   on a commercial holder.
4. **Current: same saddle, marker dropped** (~35 cm³). This is the live design.

If you find yourself wanting a full cylindrical peg, a solid backplate, or a
side-mounted marker tube, that ground has been covered and rejected for weight.

The in-core **marker cradle was tried and removed**: it was a floating
horizontal tube on a narrow pedestal (an unprintable cantilever with a curved
overhang underside), its snap slot was narrower than the marker so the fit was
dubious, and a pen holder is out of scope anyway — the goal is a cheap fleet of
these, one per tape colour. Don't add a marker/pen holder back.

## Non-obvious geometry decisions (current saddle design)

- **Modelled in print orientation, not in-use orientation.** Everything stands
  on the bed at `z = 0` and rises in `+Z`, so the saddle arcs print as vertical
  walls with no support and the build-plate face *is* the wall face. In use the
  part is rotated +90° about X. So in the model `-Y` is in-use "down": the tear
  fin and bottom arc live at `-Y`, the open core faces up at `+Y`. Don't reorient
  it to stand the way it hangs.

- **No peg — the roll hangs on a partial saddle.** Instead of a full cylinder
  the roll slides onto, two arc segments (`_saddle_arc` via `_sector`) grip the
  core from the inside: a wide top arc (`SADDLE_TOP_HALF_DEG`, load-bearing,
  the roll hangs on it) and a narrow bottom arc (`SADDLE_BOT_HALF_DEG`,
  anti-swing). Their outer face is `SADDLE_CLEAR_MM` inside the core radius so
  the roll drops over and spins. This is the single biggest filament lever —
  a full peg was ~67 cm³; the two arcs are a few.

- **Arcs are made by intersecting a full ring with a pie wedge** (`_sector`).
  The ring supplies the curved faces, the wedge's two straight edges supply the
  radial ends. Keep `half_deg < ~70` so the wedge triangle stays valid, and keep
  `big` in `_sector` larger than any radius in play.

- **The roll is trapped axially by a back flange + a front lip, both only on the
  arcs.** The flange (`SADDLE_FLANGE_MM`, stands *proud* of the core, in the
  `z = 0 .. z_flange_top` band behind the roll) stops the roll sliding to the
  wall and seats it `SADDLE_BACK_CLEAR_MM` proud. The lip (`LIP_*`, with a
  lead-in cone) at the arc front stops it walking off. The roll is rigid, so
  trapping the top arc axially traps the whole roll.

- **Centered in X, not in Y.** The part is symmetric about `x = 0`. It is not
  centered in Y — the saddle axis is the Y origin, the open core faces +Y, the
  tear fin hangs at -Y.

- **The trunk is the hub everything fuses through.** A small central pad
  (`z = 0 .. BACKPLATE_THK_MM`) reaching both arc roots in Y, carrying the two
  mount holes and the tie beam to the fin. Because every feature connects
  through it, the assembly is built with a single n-ary `fuse(*parts)` —
  **don't** chain `+`; a chained add briefly sees a disjoint feature (e.g. the
  fin before its beam) and silently degrades to a `ShapeList` that never
  re-merges (see `_as_part` for the related single-solid quirk).

- **Two mount holes on the centre line, hidden in the open core.** They sit
  below the roll's Z-band so heads can't rub it, and at `r < core` so the roll's
  open centre exposes them for a screwdriver. The load is symmetric about the
  centre line, so a vertical pair is enough; drive them with the roll off, then
  hang it.

- **The tear fin and the saddle stand on their own footprints at `z = 0`.** No
  backplate backs them — each is self-supporting on the bed and tied to the
  trunk. If you add a feature, make sure it either stands on the bed or is tied
  to the trunk, or it'll float.
