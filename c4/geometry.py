"""Helpers for boxes ([x, y, width, height]) and for arrow paths made of M, H and V commands."""
import re

PATH_PATTERN = re.compile(r'M-?[\d.]+,-?[\d.]+(?: [HV]-?[\d.]+)+')
TOUCH_TOLERANCE = 4


def path_points(path):
    """'M10,20 H50 V80' -> [(10, 20), (50, 20), (50, 80)]"""
    points = []
    x = y = 0.0
    for command, value in re.findall(r'([MHV])(-?[\d.,-]+)', path):
        if command == 'M':
            x, y = map(float, value.split(','))
        elif command == 'H':
            x = float(value)
        else:
            y = float(value)
        points.append((x, y))
    return points


def path_segments(path):
    points = path_points(path)
    return list(zip(points, points[1:]))


def rounded_path(path, radius=9):
    """The same path with rounded elbows."""
    points = path_points(path)
    if len(points) < 3:
        return path

    def towards(start, end):
        length = abs(end[0] - start[0]) + abs(end[1] - start[1])
        if not length:
            return start
        ratio = min(radius, length / 2) / length
        return start[0] + (end[0] - start[0]) * ratio, start[1] + (end[1] - start[1]) * ratio

    out = f'M{points[0][0]:g},{points[0][1]:g}'
    for before, corner, after in zip(points, points[1:], points[2:]):
        enter, leave = towards(corner, before), towards(corner, after)
        out += f' L{enter[0]:g},{enter[1]:g} Q{corner[0]:g},{corner[1]:g} {leave[0]:g},{leave[1]:g}'
    return out + f' L{points[-1][0]:g},{points[-1][1]:g}'


def boxes_overlap(a, b):
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def box_contains(outer, inner):
    return (outer[0] <= inner[0] and outer[1] <= inner[1]
            and inner[0] + inner[2] <= outer[0] + outer[2] and inner[1] + inner[3] <= outer[1] + outer[3])


def point_in_box(point, box, margin=0):
    return (box[0] - margin <= point[0] <= box[0] + box[2] + margin
            and box[1] - margin <= point[1] <= box[1] + box[3] + margin)


def segment_box(segment):
    (x1, y1), (x2, y2) = segment
    return [min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1)]


def segment_crosses_box(segment, box, inset=0):
    """True when an axis-aligned segment enters the box shrunk by inset on every side."""
    shrunk = [box[0] + inset, box[1] + inset, box[2] - 2 * inset, box[3] - 2 * inset]
    return boxes_overlap(segment_box(segment), shrunk)
