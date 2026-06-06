#!/usr/bin/env python3
"""Generate an STL for kitchen-tape-holder.

A wall/cupboard-mounted masking-tape dispenser:

  * a flat backplate that nails or screws to the wall,
  * a single hollow cantilever PEG the roll slides onto and spins on,
  * a forward TEAR FIN below the roll to tear tape against (no blade),
  * a drop-in TUBE beside the roll that holds a permanent marker cap-up.

Coordinate system (right-handed), modelled in PRINT orientation:

    +Z : up off the build plate. The peg rises in +Z; the backplate is a slab
         lying flat on the bed (z = 0 .. BACKPLATE_THK_MM).
    +X : backplate width. The marker tube lives off to one side in +X.
    +Y : backplate height. In use the part is rotated +90 deg about X so that
         -Y becomes "down": the tear fin is at -Y, the marker opening at +Y.

So the load-bearing peg prints vertically with no support (its one weak spot is
layer adhesion at the root -- see the root hub below). The user mounts the part
by rotating it so the backplate is vertical against the wall and the peg points
horizontally outward.

All geometry constants are at the top of this file; the tape/marker dimensions
are exposed on the CLI so prints can be tuned to a measured roll. See --help.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from build123d import Axis, Box, Cone, Cylinder, Polygon, export_stl, extrude

# === Tape roll (CLI-overridable; defaults = standard 24 mm masking tape) =====
TAPE_OD_MM = 115.0  # roll outer diameter (use the largest roll you'll load)
TAPE_CORE_ID_MM = 76.0  # cardboard core inner diameter (3" core)
TAPE_WIDTH_MM = 24.0  # roll width along its axis

# === Marker (CLI-overridable; default fits a standard Sharpie) ===============
MARKER_DIA_MM = 14.0  # marker barrel diameter

# === Peg ====================================================================
PEG_CORE_CLEARANCE_MM = 0.75  # radial gap between peg and core (per side)
PEG_WALL_MM = 4.0  # wall thickness of the hollow peg
PEG_SOLID_BASE_MM = 10.0  # solid (un-bored) length at the peg root
ROOT_HUB_MM = 5.0  # conical hub radial add at the peg root
ROOT_HUB_H_MM = 8.0  # conical hub height

# === Retention lip (near the peg tip; keeps the roll from walking off) =======
LIP_PROUD_MM = 1.5  # how far the lip stands proud of the peg radius
LIP_THK_MM = 2.0  # axial thickness of the retaining shoulder
LIP_LEADIN_MM = 4.0  # lead-in chamfer above the shoulder (eases reload)
LIP_GAP_MM = 2.0  # gap between roll top and the lip shoulder

# === Backplate ==============================================================
BACKPLATE_THK_MM = 6.0
BACKPLATE_MARGIN_MM = 18.0  # plate height margin around the roll (per side)
PLATE_LEFT_MARGIN_MM = 14.0  # plate extent in -X beyond the peg hub
PLATE_RIGHT_MARGIN_MM = 8.0  # plate extent in +X beyond the marker tube

# === Tear fin (sharp ridge runs parallel to the peg = across the tape) ======
TEAR_GAP_MM = 3.0  # gap between roll OD and the tear ridge
TEAR_FIN_HEIGHT_MM = 12.0  # ridge height above the fin base (in Y)
TEAR_FIN_HALF_MM = 18.0  # half-width of the fin base (in X)
TEAR_FRONT_MM = 6.0  # how far the ridge projects past the tape width (in Z)

# === Marker holder ==========================================================
MARKER_CLEARANCE_MM = 1.0  # radial slop around the marker
MARKER_WALL_MM = 4.0  # tube wall thickness
MARKER_LEN_MM = 55.0  # cradle length
MARKER_FLOOR_MM = 3.0  # closed-bottom thickness
MARKER_GAP_MM = 5.0  # clearance between roll OD and the tube
MARKER_SINK_MM = 2.0  # how far the tube sinks into the plate (for a clean fuse)

# === Nail / screw holes =====================================================
NAIL_HOLE_DIA_MM = 4.5  # through-hole (nail or #8 screw)
NAIL_CSK_DIA_MM = 9.0  # countersink major diameter
NAIL_CSK_DEPTH_MM = 3.0  # countersink depth
NAIL_INSET_MM = 12.0  # hole inset from the plate edges

# === Boolean robustness =====================================================
# OCCT booleans choke on coincident faces and only show it after STL export.
# Every cut/fuse that touches a parent face gets this overshoot so the Boolean
# never has to resolve two coplanar faces.
_FACE_OVERLAP_MM = 0.4

DEFAULT_OUTPUT = "kitchen-tape-holder.stl"

_SQRT2 = 2.0**0.5


# ----------------------------------------------------------------------------
# Geometry helpers (one feature each)
# ----------------------------------------------------------------------------


def _backplate(*, x_min: float, x_max: float, height: float):
    """Flat mounting slab, z = 0 .. BACKPLATE_THK_MM, centered in Y."""
    width = x_max - x_min
    cx = 0.5 * (x_max + x_min)
    return Box(width, height, BACKPLATE_THK_MM).translate(
        (cx, 0.0, BACKPLATE_THK_MM / 2.0)
    )


def _peg(*, peg_od: float, peg_top: float):
    """Hollow cantilever peg rising from the plate front face to ``peg_top``.

    Bored from the tip down to PEG_SOLID_BASE_MM above the plate so the root
    stays solid (it carries the cantilever load); the tip end is open, which is
    harmless (it faces away from the wall).
    """
    base_z = BACKPLATE_THK_MM - _FACE_OVERLAP_MM  # overshoot into the plate
    peg_len = peg_top - base_z
    outer = Cylinder(peg_od / 2.0, peg_len).translate(
        (0.0, 0.0, 0.5 * (base_z + peg_top))
    )

    bore_bottom = BACKPLATE_THK_MM + PEG_SOLID_BASE_MM
    bore_top = peg_top + _FACE_OVERLAP_MM
    bore = Cylinder(peg_od / 2.0 - PEG_WALL_MM, bore_top - bore_bottom).translate(
        (0.0, 0.0, 0.5 * (bore_bottom + bore_top))
    )
    return outer - bore


def _root_hub(*, peg_od: float):
    """Conical hub at the peg root.

    Doubles as (a) reinforcement where the vertically-printed peg is weakest in
    bending and (b) a centering seat the roll rests against. It necessarily
    flares past the core radius, so the roll seats a few mm proud of the plate
    rather than flush -- an accepted trade (see CLAUDE.md).
    """
    base_z = BACKPLATE_THK_MM - _FACE_OVERLAP_MM
    return Cone(
        peg_od / 2.0 + ROOT_HUB_MM, peg_od / 2.0 - 0.5, ROOT_HUB_H_MM
    ).translate((0.0, 0.0, base_z + ROOT_HUB_H_MM / 2.0))


def _retention_lip(*, peg_od: float, lip_bottom: float):
    """Retaining shoulder + lead-in chamfer near the peg tip."""
    ring = Cylinder(peg_od / 2.0 + LIP_PROUD_MM, LIP_THK_MM).translate(
        (0.0, 0.0, lip_bottom + LIP_THK_MM / 2.0)
    )
    lead_in = Cone(
        peg_od / 2.0 + LIP_PROUD_MM, peg_od / 2.0 - 1.0, LIP_LEADIN_MM
    ).translate((0.0, 0.0, lip_bottom + LIP_THK_MM + LIP_LEADIN_MM / 2.0))
    return ring + lead_in


def _tear_fin(*, half_od: float, tape_width: float):
    """Triangular fin below the roll whose apex ridge runs along +Z.

    The ridge is parallel to the peg axis, i.e. across the tape width, which is
    the correct orientation to tear a strip. It projects forward to cover the
    full tape width plus a little, and overshoots back into the plate to fuse.
    """
    y_tear = -(half_od + TEAR_GAP_MM)
    y_base = y_tear - TEAR_FIN_HEIGHT_MM
    profile = Polygon(
        (-TEAR_FIN_HALF_MM, y_base),
        (TEAR_FIN_HALF_MM, y_base),
        (0.0, y_tear),
        align=None,
    )
    depth = tape_width + TEAR_FRONT_MM + _FACE_OVERLAP_MM
    return extrude(profile, depth).translate(
        (0.0, 0.0, BACKPLATE_THK_MM - _FACE_OVERLAP_MM)
    )


def _marker_holder(*, marker_x: float, outer_r: float, bore_r: float):
    """Drop-in marker tube, axis along Y (vertical in use), open at +Y.

    The tube prints as a horizontal cylinder, so its bore would sag at the top;
    a 45-deg gable peak above the bore makes it self-supporting (teardrop).
    """
    marker_z = BACKPLATE_THK_MM + outer_r - MARKER_SINK_MM
    outer = (
        Cylinder(outer_r, MARKER_LEN_MM)
        .rotate(Axis.X, 90)
        .translate((marker_x, 0.0, marker_z))
    )

    bore_len = MARKER_LEN_MM - MARKER_FLOOR_MM + _FACE_OVERLAP_MM
    bore_cy = 0.5 * (MARKER_FLOOR_MM + _FACE_OVERLAP_MM)  # floor at -Y, open at +Y
    bore = (
        Cylinder(bore_r, bore_len)
        .rotate(Axis.X, 90)
        .translate((marker_x, bore_cy, marker_z))
    )

    # Self-supporting teardrop roof; clamp so the peak stays inside the wall.
    peak_s = min(bore_r, (outer_r - 0.8) / _SQRT2)
    peak = (
        Box(peak_s, bore_len, peak_s)
        .rotate(Axis.Y, 45)
        .translate((marker_x, bore_cy, marker_z + peak_s * (_SQRT2 / 2.0)))
    )
    return outer - (bore + peak)


def _nail_hole(*, x: float, y: float):
    """Through-hole with a front-face countersink, as a cutter solid."""
    shaft = Cylinder(
        NAIL_HOLE_DIA_MM / 2.0, BACKPLATE_THK_MM + 2.0 * _FACE_OVERLAP_MM
    ).translate((x, y, BACKPLATE_THK_MM / 2.0))
    csk = Cone(
        NAIL_HOLE_DIA_MM / 2.0, NAIL_CSK_DIA_MM / 2.0, NAIL_CSK_DEPTH_MM
    ).translate((x, y, BACKPLATE_THK_MM - NAIL_CSK_DEPTH_MM / 2.0))
    return shaft + csk


# ----------------------------------------------------------------------------
# Assembly
# ----------------------------------------------------------------------------


def build_part(
    *, tape_od: float, tape_core_id: float, tape_width: float, marker_dia: float
):
    """Build the tape-holder solid from tape + marker dimensions."""
    half_od = tape_od / 2.0
    peg_od = tape_core_id - 2.0 * PEG_CORE_CLEARANCE_MM
    core_r = tape_core_id / 2.0

    # Where the roll seats on the conical hub (hub radius shrinks to core_r).
    hub_rb = peg_od / 2.0 + ROOT_HUB_MM
    hub_rt = peg_od / 2.0 - 0.5
    z_seat = BACKPLATE_THK_MM + ROOT_HUB_H_MM * (hub_rb - core_r) / (hub_rb - hub_rt)

    lip_bottom = z_seat + tape_width + LIP_GAP_MM
    peg_top = lip_bottom + LIP_THK_MM

    # Marker tube placement (clear of the roll's swept circle, in +X).
    marker_outer_r = (
        marker_dia + 2.0 * MARKER_CLEARANCE_MM + 2.0 * MARKER_WALL_MM
    ) / 2.0
    marker_bore_r = (marker_dia + 2.0 * MARKER_CLEARANCE_MM) / 2.0
    marker_x = half_od + MARKER_GAP_MM + marker_outer_r

    # Plate extents: peg/hub on the left, marker tube on the right.
    x_min = -(peg_od / 2.0 + ROOT_HUB_MM + PLATE_LEFT_MARGIN_MM)
    x_max = marker_x + marker_outer_r + PLATE_RIGHT_MARGIN_MM
    plate_h = tape_od + 2.0 * BACKPLATE_MARGIN_MM

    part = _backplate(x_min=x_min, x_max=x_max, height=plate_h)
    part += _peg(peg_od=peg_od, peg_top=peg_top)
    part += _root_hub(peg_od=peg_od)
    part += _retention_lip(peg_od=peg_od, lip_bottom=lip_bottom)
    part += _tear_fin(half_od=half_od, tape_width=tape_width)
    part += _marker_holder(
        marker_x=marker_x, outer_r=marker_outer_r, bore_r=marker_bore_r
    )

    # Three holes in a triangle: two on the peg side, one on the marker side.
    hy = plate_h / 2.0 - NAIL_INSET_MM
    for hx, hyy in (
        (x_min + NAIL_INSET_MM, hy),
        (x_min + NAIL_INSET_MM, -hy),
        (x_max - NAIL_INSET_MM, hy),
    ):
        part -= _nail_hole(x=hx, y=hyy)

    return part


# ----------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------


def _parse_args():
    p = argparse.ArgumentParser(
        description="Generate an STL for kitchen-tape-holder.",
    )
    p.add_argument(
        "--tape-od",
        type=float,
        default=TAPE_OD_MM,
        metavar="MM",
        help=f"Roll outer diameter. Default: {TAPE_OD_MM}.",
    )
    p.add_argument(
        "--tape-core-id",
        type=float,
        default=TAPE_CORE_ID_MM,
        metavar="MM",
        help=f"Roll core inner diameter. Default: {TAPE_CORE_ID_MM}.",
    )
    p.add_argument(
        "--tape-width",
        type=float,
        default=TAPE_WIDTH_MM,
        metavar="MM",
        help=f"Roll width. Default: {TAPE_WIDTH_MM}.",
    )
    p.add_argument(
        "--marker-dia",
        type=float,
        default=MARKER_DIA_MM,
        metavar="MM",
        help=f"Marker barrel diameter. Default: {MARKER_DIA_MM}.",
    )
    p.add_argument(
        "--output",
        type=Path,
        default=None,
        metavar="PATH",
        help=f"STL output path. Default: {DEFAULT_OUTPUT}.",
    )
    return p.parse_args()


def main():
    args = _parse_args()

    if args.output is None:
        args.output = Path(DEFAULT_OUTPUT)

    print("kitchen-tape-holder — resolved parameters:")
    print(f"  Tape outer diameter  : {args.tape_od} mm")
    print(f"  Tape core inner dia  : {args.tape_core_id} mm")
    print(f"  Tape width           : {args.tape_width} mm")
    print(f"  Marker diameter      : {args.marker_dia} mm")
    print(f"  Output               : {args.output}")
    print()

    solid = build_part(
        tape_od=args.tape_od,
        tape_core_id=args.tape_core_id,
        tape_width=args.tape_width,
        marker_dia=args.marker_dia,
    )

    out_path = args.output
    if out_path.parent and str(out_path.parent) not in ("", "."):
        out_path.parent.mkdir(parents=True, exist_ok=True)
    export_stl(solid, str(out_path))
    print(f"Wrote STL: {out_path}")


if __name__ == "__main__":
    main()
