#!/usr/bin/env python3
"""Generate an STL for kitchen-tape-holder.

A wall/cupboard-mounted masking-tape dispenser, filament-lean (modelled on a
commercial saddle holder rather than a solid spindle):

  * NO full peg. The roll hangs on a SADDLE -- partial arc posts that grip the
    core from the inside at the top (load-bearing) and the bottom (anti-swing).
    The core's whole centre is left open, so you see the wall straight through.
  * a TEAR FIN below the roll to tear tape against (no blade),
  * a small central TRUNK behind the roll carrying two countersunk mount holes
    (hidden behind the roll, in the open core window -- no arms reach out to the
    corners).

Coordinate system (right-handed), modelled in PRINT orientation:

    +Z : up off the build plate. The saddle arcs rise in +Z; everything stands
         directly on the bed (z = 0), so the build-plate face is the wall face.
    +X : across the wall (left/right). The part is symmetric about x = 0.
    +Y : up the wall. In use the part is rotated +90 deg about X so that -Y
         becomes "down": the tear fin and bottom arc are at -Y; the open core
         faces up at +Y.

So the saddle prints as vertical arc walls with no support. The user mounts it
by rotating it so the build-plate face is flat on the wall.

All geometry constants are at the top of this file; the tape dimensions are
exposed on the CLI so prints can be tuned to a measured roll. See --help.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

from build123d import (
    Axis,
    Box,
    Compound,
    Cone,
    Cylinder,
    Polygon,
    Solid,
    export_stl,
    extrude,
)

# === Tape roll (CLI-overridable; defaults = standard 24 mm masking tape) =====
TAPE_OD_MM = 115.0  # roll outer diameter (use the largest roll you'll load)
TAPE_CORE_ID_MM = 76.0  # cardboard core inner diameter (3" core)
TAPE_WIDTH_MM = 24.0  # roll width along its axis

# === Saddle (the partial arcs the roll hangs on, in place of a peg) =========
SADDLE_CLEAR_MM = 1.0  # radial gap between arc outer face and the core (per side)
SADDLE_WALL_MM = 4.0  # radial thickness of the arc shell
SADDLE_FLANGE_MM = 1.5  # back-stop flange: how far it stands proud of the core
SADDLE_BACK_CLEAR_MM = 3.0  # how far the roll seats proud of the wall face
SADDLE_TOP_HALF_DEG = 55.0  # top (load-bearing) arc half-angle about +Y
SADDLE_BOT_HALF_DEG = 28.0  # bottom (anti-swing) arc half-angle about -Y

# === Retention lip (front of the top arc; keeps the roll from walking off) ===
LIP_PROUD_MM = 1.5  # how far the lip stands proud of the arc face
LIP_THK_MM = 2.0  # axial thickness of the retaining shoulder
LIP_LEADIN_MM = 4.0  # lead-in chamfer above the shoulder (eases reload)
LIP_GAP_MM = 2.0  # gap between roll front and the lip shoulder

# === Trunk / mounting =======================================================
BACKPLATE_THK_MM = 6.0  # thickness of the wall-facing base (trunk, arcs, fin)
TRUNK_W_MM = 18.0  # trunk width in X (hosts the mount holes)
TRUNK_MARGIN_MM = 7.0  # trunk reach in Y beyond the outermost mount hole
MOUNT_OFFSET_MM = 26.0  # mount-hole offset from centre in Y (cap; clamped to core)
MOUNT_INSET_MM = 3.0  # keep holes this far inside the arc inner radius
FRAME_BEAM_W_MM = 10.0  # width of the trunk->fin tie beam

# === Tear fin (sharp ridge runs parallel to the roll axis = across the tape) =
TEAR_GAP_MM = 3.0  # gap between roll OD and the tear ridge
TEAR_FIN_HEIGHT_MM = 12.0  # ridge height beyond the roll OD (in -Y)
TEAR_FIN_HALF_MM = 18.0  # half-width of the fin base (in X)
TEAR_FRONT_MM = 6.0  # how far the ridge projects past the tape width (in +Z)

# === Nail / screw holes =====================================================
NAIL_HOLE_DIA_MM = 4.5  # through-hole (nail or #8 screw)
NAIL_CSK_DIA_MM = 9.0  # countersink major diameter
NAIL_CSK_DEPTH_MM = 3.0  # countersink depth

# === Boolean robustness =====================================================
# OCCT booleans choke on coincident faces and only show it after STL export.
# Every cut/fuse that touches a parent face gets this overshoot so the Boolean
# never has to resolve two coplanar faces.
_FACE_OVERLAP_MM = 0.4

DEFAULT_OUTPUT = "kitchen-tape-holder.stl"


# ----------------------------------------------------------------------------
# Geometry helpers
# ----------------------------------------------------------------------------


def _as_part(shape):
    """Re-wrap a bare ``Solid`` as a ``Compound``.

    build123d collapses any fuse that yields a single solid down to a bare
    ``Solid``, which then can't be used as a ``+``/``-`` operand again. Wrapping
    keeps the algebra operators working regardless of how a Boolean resolved.
    """
    return Compound([shape]) if isinstance(shape, Solid) else shape


def _ring(*, r_out: float, r_in: float, h: float, z0: float):
    """Annular cylinder spanning z = z0 .. z0 + h."""
    return (Cylinder(r_out, h) - Cylinder(r_in, h)).translate((0.0, 0.0, z0 + h / 2.0))


def _ring_cone(*, ro_b, ro_t, ri_b, ri_t, h: float, z0: float):
    """Conical shell (frustum) spanning z = z0 .. z0 + h."""
    return (Cone(ro_b, ro_t, h) - Cone(ri_b, ri_t, h)).translate(
        (0.0, 0.0, z0 + h / 2.0)
    )


def _sector(solid, *, theta_deg: float, half_deg: float):
    """Keep only the angular wedge of ``solid`` centred on ``theta_deg``.

    Intersecting a full ring/cone with a wide pie wedge yields a clean arc: the
    ring supplies the curved faces, the wedge supplies the two flat radial ends.
    """
    big = 400.0  # larger than any radius in play, so the wedge never clips a face
    a0 = math.radians(theta_deg - half_deg)
    a1 = math.radians(theta_deg + half_deg)
    wedge = extrude(
        Polygon(
            (0.0, 0.0),
            (big * math.cos(a0), big * math.sin(a0)),
            (big * math.cos(a1), big * math.sin(a1)),
            align=None,
        ),
        70.0,
    ).translate((0.0, 0.0, -1.0))
    return _as_part(solid & wedge)


def _saddle_arc(
    *,
    theta: float,
    half: float,
    r_in: float,
    r_out: float,
    r_flange: float,
    z_flange_top: float,
    z_shaft_top: float,
    lip: bool,
    lip_bottom: float = 0.0,
    r_lip: float = 0.0,
):
    """One partial arc post the roll hangs on.

    Built as concentric rings sliced to a wedge: a bearing shaft the core rides
    on, a back-stop flange (stands proud of the core so the roll seats a few mm
    off the wall), and -- on the top arc only -- a front retaining lip with a
    lead-in ramp.
    """
    arc = _ring(r_out=r_out, r_in=r_in, h=z_shaft_top, z0=0.0)  # bearing shaft
    arc += _ring(r_out=r_flange, r_in=r_in, h=z_flange_top, z0=0.0)  # back stop
    if lip:
        arc += _ring(r_out=r_lip, r_in=r_in, h=LIP_THK_MM, z0=lip_bottom)
        arc += _ring_cone(
            ro_b=r_lip,
            ro_t=r_out,
            ri_b=r_lip - SADDLE_WALL_MM,
            ri_t=r_in,
            h=LIP_LEADIN_MM,
            z0=lip_bottom + LIP_THK_MM,
        )
    return _sector(arc, theta_deg=theta, half_deg=half)


def _beam(*, p0, p1, w: float):
    """A flat z = 0 .. BACKPLATE_THK_MM bar linking two points (a tie strut)."""
    (x0, y0), (x1, y1) = p0, p1
    length = math.hypot(x1 - x0, y1 - y0)
    angle = math.degrees(math.atan2(y1 - y0, x1 - x0))
    return _as_part(
        Box(length, w, BACKPLATE_THK_MM)
        .rotate(Axis.Z, angle)
        .translate((0.5 * (x0 + x1), 0.5 * (y0 + y1), BACKPLATE_THK_MM / 2.0))
    )


def _tear_fin(*, half_od: float, front_z: float):
    """Triangular fin below the roll whose apex ridge runs along +Z.

    The ridge is parallel to the roll axis (across the tape width), the correct
    orientation to tear a strip. It stands on the bed (z = 0) so it prints and
    mounts on its own footprint, and projects forward past the tape width.
    """
    y_tear = -(half_od + TEAR_GAP_MM)
    y_base = y_tear - TEAR_FIN_HEIGHT_MM
    profile = Polygon(
        (-TEAR_FIN_HALF_MM, y_base),
        (TEAR_FIN_HALF_MM, y_base),
        (0.0, y_tear),
        align=None,
    )
    return _as_part(extrude(profile, front_z + TEAR_FRONT_MM))


def _nail_hole(*, x: float, y: float):
    """Through-hole with a front-face countersink, as a cutter solid."""
    shaft = Cylinder(
        NAIL_HOLE_DIA_MM / 2.0, BACKPLATE_THK_MM + 2.0 * _FACE_OVERLAP_MM
    ).translate((x, y, BACKPLATE_THK_MM / 2.0))
    csk = Cone(
        NAIL_HOLE_DIA_MM / 2.0, NAIL_CSK_DIA_MM / 2.0, NAIL_CSK_DEPTH_MM
    ).translate((x, y, BACKPLATE_THK_MM - NAIL_CSK_DEPTH_MM / 2.0))
    return _as_part(shaft + csk)


# ----------------------------------------------------------------------------
# Assembly
# ----------------------------------------------------------------------------


def build_part(*, tape_od: float, tape_core_id: float, tape_width: float):
    """Build the tape-holder solid from the tape dimensions."""
    half_od = tape_od / 2.0
    core_r = tape_core_id / 2.0

    # Saddle radii: the core rides on r_out; the flange/lip stand proud of it.
    r_out = core_r - SADDLE_CLEAR_MM
    r_in = r_out - SADDLE_WALL_MM
    r_flange = core_r + SADDLE_FLANGE_MM
    r_lip = r_out + LIP_PROUD_MM

    # Axial layout (Z): roll seats a touch proud of the wall, lip past its front.
    z_flange_top = BACKPLATE_THK_MM + SADDLE_BACK_CLEAR_MM
    front_z = z_flange_top + tape_width
    lip_bottom = front_z + LIP_GAP_MM
    z_shaft_top = lip_bottom

    mount_off = max(8.0, min(MOUNT_OFFSET_MM, r_in - MOUNT_INSET_MM))
    trunk_half = max(mount_off + TRUNK_MARGIN_MM, r_in + 2.0)
    y_base = -(half_od + TEAR_GAP_MM) - TEAR_FIN_HEIGHT_MM

    # All additive features. They connect through the central trunk, so fusing
    # them in one n-ary union always resolves to a single solid -- chaining `+`
    # would briefly see a disjoint feature (e.g. the fin before its tie beam)
    # and degrade to a ShapeList that never re-merges.
    parts = [
        _saddle_arc(  # top arc: load-bearing, with retaining lip
            theta=90.0,
            half=SADDLE_TOP_HALF_DEG,
            r_in=r_in,
            r_out=r_out,
            r_flange=r_flange,
            z_flange_top=z_flange_top,
            z_shaft_top=z_shaft_top,
            lip=True,
            lip_bottom=lip_bottom,
            r_lip=r_lip,
        ),
        _saddle_arc(  # bottom arc: anti-swing
            theta=-90.0,
            half=SADDLE_BOT_HALF_DEG,
            r_in=r_in,
            r_out=r_out,
            r_flange=r_flange,
            z_flange_top=z_flange_top,
            z_shaft_top=z_shaft_top,
            lip=False,
        ),
        Box(TRUNK_W_MM, 2.0 * trunk_half, BACKPLATE_THK_MM).translate(
            (0.0, 0.0, BACKPLATE_THK_MM / 2.0)
        ),  # trunk: central wall pad spanning both arc roots, carries the holes
        _tear_fin(half_od=half_od, front_z=front_z),  # tear edge below the roll
        _beam(  # tie beam from the trunk down to the fin
            p0=(0.0, -trunk_half + 2.0), p1=(0.0, y_base), w=FRAME_BEAM_W_MM
        ),
    ]
    part = parts[0].fuse(*parts[1:])

    # Two mount holes on the centre line, hidden behind the roll in the open core.
    cutter = _nail_hole(x=0.0, y=mount_off).fuse(_nail_hole(x=0.0, y=-mount_off))
    return _as_part(part.cut(cutter))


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
    print(f"  Output               : {args.output}")
    print()

    solid = build_part(
        tape_od=args.tape_od,
        tape_core_id=args.tape_core_id,
        tape_width=args.tape_width,
    )

    out_path = args.output
    if out_path.parent and str(out_path.parent) not in ("", "."):
        out_path.parent.mkdir(parents=True, exist_ok=True)
    export_stl(solid, str(out_path))
    print(f"Wrote STL: {out_path}")


if __name__ == "__main__":
    main()
