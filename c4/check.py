"""Validates the data files. Every message says what is wrong and how to fix it, so an edit can be corrected quickly."""
import json
import re

from .geometry import (PATH_PATTERN, TOUCH_TOLERANCE, box_contains, boxes_overlap, path_points, path_segments,
                       point_in_box, segment_box, segment_crosses_box)
from .render import ARROW_COLOR, ICON_DIR, NODE_FILL, ZONE_STYLE, text_shift

DIAGRAM_KEYS = ({'title', 'view', 'nodes', 'arrows'}, {'zones', 'boundary'})
ZONE_KEYS = ({'title', 'box', 'style'}, set())
NODE_KEYS = ({'name', 'kind', 'box'}, {'type', 'text', 'icon', 'icon_row'})
ARROW_KEYS = ({'from', 'to', 'path'}, {'label', 'label_at', 'label_align', 'detail_label', 'style', 'arrowhead'})
DETAIL_KEYS = ({'notes'}, set())

AVERAGE_CHARACTER_WIDTH = 0.52  # share of the font size, measured on Inter
SENSITIVE = {
    'an IP address': re.compile(r'(?<![\w.])\d{1,3}(?:\.\d{1,3}){3}(?![\w.])'),
    'an internal host name': re.compile(r'(?i)\b(?:[\w-]+\.)+teevo\.vn|\b[\w-]+(?:\.[\w-]+)*\.(?:local|internal|svc)\b'),
    'a credential': re.compile(r'(?i)(?:password|passwd|secret|token|api[_-]?key)\s*[:=]\s*\S+|token-\w+:\w{20,}|glpat-\S+'),
}


def as_list(value):
    return value if isinstance(value, list) else [value]


def text_width(content, size):
    return len(content) * size * AVERAGE_CHARACTER_WIDTH


def key_errors(where, item, keys):
    required, optional = keys
    missing, unknown = required - item.keys(), item.keys() - required - optional
    return ([f'{where}: missing {sorted(missing)}'] if missing else []) + (
        [f'{where}: unknown {sorted(unknown)}, allowed are {sorted(required | optional)}'] if unknown else [])


def label_box(arrow):
    x, y = arrow['label_at']
    width = max(text_width(line, 12) for line in arrow['label'])
    left = {'start': x, 'middle': x - width / 2, 'end': x - width}[arrow.get('label_align', 'middle')]
    return [left, y - 9, width, 11 + 15 * (len(arrow['label']) - 1)]


def arrow_name(index, arrow):
    return f'arrow {index} ({" + ".join(as_list(arrow["from"]))} -> {" + ".join(as_list(arrow["to"]))})'


def check_structure(diagram):
    errors = key_errors('diagram', diagram, DIAGRAM_KEYS)
    if errors:
        return errors
    names = [node.get('name') for node in diagram['nodes']]
    for zone in diagram.get('zones', []):
        errors += key_errors(f'zone "{zone.get("title")}"', zone, ZONE_KEYS)
        if zone.get('style') not in ZONE_STYLE:
            errors.append(f'zone "{zone.get("title")}": style must be one of {sorted(ZONE_STYLE)}')
    for name in sorted({str(n) for n in names if names.count(n) > 1}):
        errors.append(f'node "{name}": the name is used twice, names must be unique')
    for node in diagram['nodes']:
        where = f'node "{node.get("name")}"'
        errors += key_errors(where, node, NODE_KEYS)
        if node.get('kind') not in NODE_FILL:
            errors.append(f'{where}: kind must be one of {sorted(NODE_FILL)}')
        for icon in ([node['icon']] if 'icon' in node else []) + node.get('icon_row', []):
            if not (ICON_DIR / f'{icon}.svg').is_file():
                errors.append(f'{where}: icon "{icon}" not found, add c4/icons/{icon}.svg')
    for index, arrow in enumerate(diagram['arrows']):
        problems = key_errors(f'arrow {index}', arrow, ARROW_KEYS)
        errors += problems
        if problems:
            continue
        where = arrow_name(index, arrow)
        for name in as_list(arrow['from']) + as_list(arrow['to']):
            if name not in names:
                errors.append(f'{where}: there is no node named "{name}"')
        if not PATH_PATTERN.fullmatch(arrow['path']):
            errors.append(f'{where}: path must look like "M10,20 H50 V80" (M, then only H and V)')
        if ('label' in arrow) != ('label_at' in arrow):
            errors.append(f'{where}: label and label_at must be used together')
        if arrow.get('label_align', 'middle') not in ('start', 'middle', 'end'):
            errors.append(f'{where}: label_align must be start, middle or end')
        if arrow.get('style', 'call') not in ARROW_COLOR:
            errors.append(f'{where}: style must be one of {sorted(ARROW_COLOR)}')
    return errors


def check_nodes(diagram):
    errors = []
    nodes = diagram['nodes']
    for i, node in enumerate(nodes):
        where, box = f'node "{node["name"]}"', node['box']
        if not box_contains(diagram['view'], box):
            errors.append(f'{where}: outside the view {diagram["view"]}, move it or enlarge "view"')
        errors += [f'{where}: overlaps node "{other["name"]}"' for other in nodes[i + 1:] if boxes_overlap(box, other['box'])]
        for zone in diagram.get('zones', []):
            if boxes_overlap(box, zone['box']) and not box_contains(zone['box'], box):
                errors.append(f'{where}: sticks out of zone "{zone["title"]}", resize one of them')
        room = box[2] - 2 * text_shift(node) - 8
        lines = [(node['name'], 15), (f'[{node.get("type", "")}]', 11)] + [(line, 12.5) for line in node.get('text', [])]
        errors += [f'{where}: "{line}" is about {text_width(line, size):.0f} wide but only {room:.0f} fits, shorten it or widen the box'
                   for line, size in lines if text_width(line, size) > room]
        needed = 22 + (16 if 'type' in node else 0) + 16 * len(node.get('text', [])) + (
            25 if 'icon' in node and node['kind'] == 'container' else 0) + (34 if 'icon_row' in node else 0)
        if needed > box[3]:
            errors.append(f'{where}: the content needs a height of {needed}, the box has {box[3]}')
    return errors


def endpoint_is_connected(diagram, index, point, names):
    """An arrow ends on one of its nodes, on another arrow (shared trunk) or on the edge of a zone (all nodes in it)."""
    def touches(box):
        return point_in_box(point, box, TOUCH_TOLERANCE)

    if any(touches(node['box']) for node in diagram['nodes'] if node['name'] in names):
        return True
    if any(touches(segment_box(segment)) for i, other in enumerate(diagram['arrows']) if i != index
           for segment in path_segments(other['path'])):
        return True
    return len(names) > 1 and any(touches(zone['box']) for zone in diagram.get('zones', []))


def check_arrows(diagram):
    errors = []
    arrows, nodes = diagram['arrows'], diagram['nodes']
    labels = [(i, label_box(arrow)) for i, arrow in enumerate(arrows) if 'label' in arrow]
    for index, arrow in enumerate(arrows):
        where, points = arrow_name(index, arrow), path_points(arrow['path'])
        for end, point in (('from', points[0]), ('to', points[-1])):
            if not endpoint_is_connected(diagram, index, point, as_list(arrow[end])):
                errors.append(f'{where}: the path does not touch its "{end}" node at {point[0]:g},{point[1]:g}')
        for node in nodes:
            if any(segment_crosses_box(segment, node['box'], 3) for segment in path_segments(arrow['path'])):
                errors.append(f'{where}: the path runs through node "{node["name"]}", route it around')
    for position, (index, box) in enumerate(labels):
        where = f'{arrow_name(index, arrows[index])}: label "{" ".join(arrows[index]["label"])}"'
        if not box_contains(diagram['view'], box):
            errors.append(f'{where} is outside the view')
        errors += [f'{where} covers node "{node["name"]}", change label_at' for node in nodes if boxes_overlap(box, node['box'])]
        errors += [f'{where} covers the label of arrow {other}, change label_at'
                   for other, other_box in labels[position + 1:] if boxes_overlap(box, other_box)]
        errors += [f'{where} sits on the line of {arrow_name(i, other)}, change label_at' for i, other in enumerate(arrows)
                   if any(segment_crosses_box(segment, box, 2) for segment in path_segments(other['path']))]
    return errors


def check_details(diagrams, details):
    names = {node['name'] for diagram in diagrams.values() for node in diagram['nodes']}
    errors = [f'details.json: no entry for node "{name}", add one' for name in sorted(names - details.keys())]
    errors += [f'details.json: entry "{name}" matches no node, rename or remove it' for name in sorted(details.keys() - names)]
    for name, detail in details.items():
        errors += key_errors(f'details.json "{name}"', detail, DETAIL_KEYS)
    return errors


def check_sensitive(name, data):
    content = json.dumps(data, ensure_ascii=False)
    return [f'{name}: contains {what} ("{match.group(0)[:12]}..."), remove it, the page may be shared'
            for what, pattern in SENSITIVE.items() for match in pattern.finditer(content)]


def check_all(diagrams, details):
    """Return a list of messages; an empty list means the data is valid."""
    errors = check_sensitive('details.json', details)
    for file_name, diagram in diagrams.items():
        found = check_sensitive(file_name, diagram)
        structure = check_structure(diagram)
        # Layout checks need a valid structure
        found += structure or check_nodes(diagram) + check_arrows(diagram)
        errors += [f'{file_name}: {message}' if not message.startswith(file_name) else message for message in found]
        if structure:
            return errors
    return errors + check_details(diagrams, details)
