"""
BVBS curved-bar length checker.

Formulas (BVBS guideline v3.1, BF2D examples 4/5: r400 + w90 -> arc 628):
    arc length      L     = r * a * pi / 180      (r = inner radius, a = opening angle in degrees)
    angle for L     a     = L * 180 / (pi * r)
    radius for L    r     = L * 180 / (pi * a)
    total length    Ltot  = sum(l legs) + sum(arc lengths)

For comparison, the bar-axis (centreline) arc length uses r + d/2 instead of r.

Usage:
    python bvbs_length.py "BF2D@...@Gr8444@w81@C94@" ["BF2D@..."]
    python bvbs_length.py --file export.abs
    python bvbs_length.py --length 12000 --radius 8444      -> angle
    python bvbs_length.py --length 12000 --angle 81         -> radius
    python bvbs_length.py --radius 8444 --angle 81          -> length
"""
import argparse
import math


def arc_length(radius, angle_deg):
    return radius * math.radians(abs(angle_deg))


def angle_for_length(length, radius):
    return math.degrees(length / radius)


def radius_for_length(length, angle_deg):
    return length / math.radians(abs(angle_deg))


def parse_line(line):
    parts = [p for p in line.strip().split("@") if p]
    header_len = None
    diameter = None
    geometry = []
    in_header = in_geom = False

    for part in parts:
        first = part[0]
        if first.isupper():
            in_header = first == "H"
            in_geom = first == "G"
            if in_header or in_geom:
                part = part[1:]  # strip block letter, e.g. "Gr8444" -> "r8444"
            if not part:
                continue
        if in_header:
            if part[0] == "l" and header_len is None:
                header_len = float(part[1:])
            elif part[0] == "d" and diameter is None:
                diameter = float(part[1:])
        elif in_geom:
            geometry.append((part[0], float(part[1:]) if len(part) > 1 else 0.0))

    return header_len, diameter, geometry


def geometry_length(geometry, diameter=0.0):
    """Returns (length with inner radius, length with axis radius, description of segments)."""
    total_inner = total_axis = 0.0
    segments = []
    i = 0
    while i < len(geometry):
        key, value = geometry[i]
        if key == "l":
            total_inner += value
            total_axis += value
            segments.append(f"l{value:g}")
        elif key == "r":
            # The first w after r is the arc opening angle; any further w is a transition bend.
            angle = geometry[i + 1][1] if i + 1 < len(geometry) and geometry[i + 1][0] == "w" else 0.0
            inner = arc_length(value, angle)
            axis = arc_length(value + diameter / 2.0, angle)
            total_inner += inner
            total_axis += axis
            segments.append(f"arc r{value:g} w{angle:g} = {inner:.1f} (axis {axis:.1f})")
            i += 1
        i += 1
    return total_inner, total_axis, segments


def check_line(line):
    header_len, diameter, geometry = parse_line(line)
    inner, axis, segments = geometry_length(geometry, diameter or 0.0)
    print(line.strip())
    for s in segments:
        print(f"    {s}")
    print(f"    header l       : {header_len:g}" if header_len is not None else "    header l       : -")
    print(f"    geometry length: {inner:.1f}  (axis: {axis:.1f})")
    if header_len is not None:
        print(f"    difference     : {inner - header_len:+.1f}")
    radii = [v for k, v in geometry if k == "r"]
    if header_len is not None and len(radii) == 1 and not any(k == "l" and v for k, v in geometry):
        print(f"    angle needed for l{header_len:g} with r{radii[0]:g}: {angle_for_length(header_len, radii[0]):.5f}")
    print()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("lines", nargs="*")
    p.add_argument("--file")
    p.add_argument("--length", type=float)
    p.add_argument("--radius", type=float)
    p.add_argument("--angle", type=float)
    a = p.parse_args()

    if a.length and a.radius:
        print(f"angle  = {angle_for_length(a.length, a.radius):.5f} deg")
    elif a.length and a.angle:
        print(f"radius = {radius_for_length(a.length, a.angle):.2f} mm")
    elif a.radius and a.angle:
        print(f"length = {arc_length(a.radius, a.angle):.2f} mm")

    lines = list(a.lines)
    if a.file:
        with open(a.file, encoding="utf-8", errors="replace") as f:
            lines += [l for l in f if l.strip()]
    for line in lines:
        check_line(line)


if __name__ == "__main__":
    main()
