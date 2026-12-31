"""Draws one diagram (a dict loaded from diagrams/*.json) as an SVG string."""
import re
from html import escape
from pathlib import Path

from .geometry import rounded_path

ICON_DIR = Path(__file__).parent / 'icons'

NODE_FILL = {
    'person': '#10335a',
    'system': '#1560a8',
    'container': '#2a6db3',
    'store': '#1d4f80',
    'external': '#69747f',
}
ZONE_STYLE = {
    'internal': dict(fill='#eef4fa', stroke='#cfdeed', text='#2c5d8f'),
    'external': dict(fill='#f4f5f7', stroke='#dde1e5', text='#5c6670'),
}
ARROW_COLOR = {'call': '#4a5968', 'data': '#93a5b6'}
HOVER_COLOR = '#0aa5ff'
ICON_SIZE = 30
LINE_HEIGHT = 16


def icon_centre_offset(node):
    """Distance from the left edge of a node to the centre of its side icon."""
    if node['kind'] == 'person':
        return min(30, node['box'][3] / 2)
    return 28 if node['kind'] == 'store' else 29


def text_shift(node):
    """How far the text moves right to make room for a side icon."""
    if 'icon' not in node or node['kind'] == 'container':
        return 0
    return 23 if node['kind'] == 'external' else 14


def text(x, y, content, size, color, weight=400, anchor='middle', attributes=''):
    return (f'<text{attributes} x="{x:g}" y="{y:g}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" '
            f'fill="{color}">{escape(content)}</text>')


def icon(name, centre_x, centre_y, size=ICON_SIZE):
    """Inline an icon file. Ids and st* classes are prefixed so icons cannot affect each other."""
    svg = (ICON_DIR / f'{name}.svg').read_text(encoding='utf-8').strip()
    prefix = name.replace('/', '-')
    svg = re.sub(r'\bid="', f'id="{prefix}-', svg)
    svg = svg.replace('url(#', f'url(#{prefix}-').replace('href="#', f'href="#{prefix}-')
    svg = re.sub(r'\bst(\d)', rf'{prefix}-st\1', svg)
    root = re.match(r'<svg[^>]*>', svg).group(0)
    placed = re.sub(r'\s(width|height|x|y)="[^"]*"', '', root)
    position = f'<svg x="{centre_x - size / 2:g}" y="{centre_y - size / 2:g}" width="{size}" height="{size}"'
    return placed.replace('<svg', position, 1) + svg[len(root):]


def render_zone(zone):
    x, y, width, height = zone['box']
    style = ZONE_STYLE[zone['style']]
    return (f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="14" fill="{style["fill"]}" stroke="{style["stroke"]}"/>'
            f'<text x="{x + 16}" y="{y + 23}" font-size="11.5" font-weight="600" letter-spacing="1.1" '
            f'fill="{style["text"]}">{escape(zone["title"].upper())}</text>')


def render_node(node):
    x, y, width, height = node['box']
    kind, name, lines = node['kind'], node['name'], node.get('text', [])
    radius = height / 2 if kind == 'person' else 10
    parts = [f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="{radius:g}" fill="{NODE_FILL[kind]}" filter="url(#shadow)"/>']
    text_x = x + width / 2 + text_shift(node)

    if 'icon' in node and kind != 'container':
        parts.append(icon(node['icon'], x + icon_centre_offset(node), y + height / 2))
    if 'icon_row' in node:
        step = 36
        first = text_x - (len(node['icon_row']) - 1) * step / 2
        parts += [icon(n, first + i * step, y + height - 27, 26) for i, n in enumerate(node['icon_row'])]
        height -= 34  # the text is centred in the space above the row

    type_height = LINE_HEIGHT if 'type' in node else 0
    text_height = 15 + type_height + len(lines) * LINE_HEIGHT + (4 if lines else 0)
    if 'icon' in node and kind == 'container':  # technology icon centred above the name
        size = 26 if height > 120 else 20
        top = y + (height - text_height - size - 5) / 2
        parts.append(icon(node['icon'], text_x, top + size / 2, size))
        text_height -= size + 5  # moves the text down by half of the icon row

    baseline = y + (height - text_height) / 2 + 13
    parts.append(text(text_x, baseline, name, 15, '#fff', 600))
    if 'type' in node:
        parts.append(text(text_x, baseline + LINE_HEIGHT, f'[{node["type"]}]', 11, '#fff', attributes=' fill-opacity=".8"'))
    parts += [text(text_x, baseline + 20 + type_height + i * LINE_HEIGHT, line, 12.5, '#fff') for i, line in enumerate(lines)]
    label = escape(name, quote=True)
    return f'<g class="node" data-id="{label}" tabindex="0" role="button" aria-label="{label}">' + ''.join(parts) + '</g>'


def render_arrow(arrow, index):
    style = arrow.get('style', 'call')
    marker = f' marker-end="url(#arrow-{style})"' if arrow.get('arrowhead', True) else ''
    return (f'<path class="edge" data-edge="{index}" d="{rounded_path(arrow["path"])}" fill="none" '
            f'stroke="{ARROW_COLOR[style]}" stroke-width="1.5" stroke-linejoin="round"{marker}/>')


def render_label(arrow, index):
    if 'label' not in arrow:
        return ''
    x, y = arrow['label_at']
    halo = (f' class="label" data-edge="{index}" stroke="#fff" stroke-width="5" stroke-linejoin="round" paint-order="stroke"')
    return ''.join(text(x, y + i * 15, line, 12, '#34424f', anchor=arrow.get('label_align', 'middle'), attributes=halo)
                   for i, line in enumerate(arrow['label']))


def render_defs():
    def marker(name, color):
        return (f'<marker id="arrow-{name}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" '
                f'orient="auto"><path d="M0,1 L10,5 L0,9z" fill="{color}"/></marker>')

    markers = ''.join(marker(name, color) for name, color in {**ARROW_COLOR, 'hover': HOVER_COLOR}.items())
    return (f'<defs>{markers}<filter id="shadow" x="-10%" y="-20%" width="120%" height="150%">'
            '<feDropShadow dx="0" dy="2" stdDeviation="3" flood-color="#0c2440" flood-opacity=".2"/></filter></defs>')


def render_diagram(diagram):
    x, y, width, height = diagram['view']
    parts = [render_defs(), f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="#fff"/>']
    if 'boundary' in diagram:
        bx, by, bw, bh = diagram['boundary']
        parts.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="16" fill="#fff" stroke="#6f9cc9" '
                     'stroke-width="1.4" stroke-dasharray="7 5"/>')
    parts += [render_zone(zone) for zone in diagram.get('zones', [])]
    parts += [render_arrow(arrow, i) for i, arrow in enumerate(diagram['arrows'])]
    parts += [render_node(node) for node in diagram['nodes']]
    parts += [render_label(arrow, i) for i, arrow in enumerate(diagram['arrows'])]
    parts.append(text(x + 20, y + 30, diagram['title'], 20, '#10263c', 600, 'start'))
    return (f'<svg viewBox="{x} {y} {width} {height}" role="img" aria-label="{escape(diagram["title"], quote=True)}" '
            'xmlns="http://www.w3.org/2000/svg" font-family="Inter,system-ui,sans-serif">' + ''.join(parts) + '</svg>')
