"""Regenerates the world-map outline embedded in viewer.html (the `const LAND = "..."` line).

Source: Natural Earth 1:110m land polygons (public domain), e.g.
https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_110m_land.geojson
Usage: python make_world_map.py ne_110m_land.geojson   (prints the SVG path to paste into viewer.html)

Projection must match `xy()` in viewer.html: equirectangular, map seam at longitude LON0 (in the Pacific, so the
Americas sit on the left and Asia/Australia on the right like the board), latitudes LAT_TOP..LAT_BOTTOM
stretched to the W x H view box.
"""
import json
import sys

W, H, LON0, LAT_TOP, LAT_BOTTOM = 1000, 560, -168, 75, -58


def clip(ring, keep_left):
    """Sutherland-Hodgman clip of a lon/lat ring against the seam meridian LON0."""
    inside = (lambda p: p[0] < LON0) if keep_left else (lambda p: p[0] >= LON0)
    out = []
    for a, b in zip(ring, ring[1:] + ring[:1]):
        if inside(b):
            if not inside(a):
                out.append(cross(a, b))
            out.append(b)
        elif inside(a):
            out.append(cross(a, b))
    return out


def cross(a, b):
    """Return the point where the segment from a to b crosses the seam meridian LON0."""
    t = (LON0 - a[0]) / (b[0] - a[0])
    return [LON0, a[1] + t * (b[1] - a[1])]


def to_path(ring, shift):
    """Project a lon/lat ring, shifted by `shift` degrees, to view-box coordinates and return it as an SVG path.

    Consecutive duplicate points are dropped; a ring left with fewer than 3 points returns an empty string.
    """
    pts, last = [], None
    for lon, lat in ring:
        p = (round((lon + shift - LON0) / 360 * W, 1), round((LAT_TOP - lat) / (LAT_TOP - LAT_BOTTOM) * H, 1))
        if p != last:
            pts.append(p)
            last = p
    if len(pts) < 3:
        return ''
    return 'M' + 'L'.join(f'{x:g},{y:g}' for x, y in pts) + 'Z'


def main():
    """Read the GeoJSON file named on the command line and print the combined SVG path, leaving out Antarctica."""
    features = json.load(open(sys.argv[1], encoding='utf-8'))['features']
    parts = []
    for f in features:
        for ring in f['geometry']['coordinates'][:1]:  # outer ring only; 110m land has no meaningful holes
            if max(lat for _, lat in ring) < LAT_BOTTOM:  # Antarctica
                continue
            parts.append(to_path(clip(ring, keep_left=False), 0))
            parts.append(to_path(clip(ring, keep_left=True), 360))  # the part west of the seam wraps to the right edge
    print(''.join(parts))


if __name__ == '__main__':
    main()
