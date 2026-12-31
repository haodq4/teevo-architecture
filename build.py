#!/usr/bin/env python3
"""Build the page and the PNG files from diagrams/*.json.

    python3 build.py            check, then write index.html and the PNG files
    python3 build.py --check    only check the data
    python3 build.py --no-png   skip the PNG files (no Chrome needed)
"""
import argparse
import base64
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from c4.check import as_list, check_all
from c4.render import render_diagram

ROOT = Path(__file__).resolve().parent
WEB = ROOT / 'c4' / 'web'
FONTS = ROOT / 'c4' / 'fonts'
PAGE = ROOT / 'index.html'  # the name GitHub Pages serves
# Tab id -> data file and PNG file
DIAGRAMS = {
    'c1': ('c1-context.json', 'teevo-c4-1-context.png'),
    'c2': ('c2-container.json', 'teevo-c4-2-container.png'),
}
FONT_RANGES = {
    'latin': 'U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+2000-206F, U+20AC, U+2122, '
             'U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD',
    'vietnamese': 'U+0102-0103, U+0110-0111, U+0128-0129, U+0168-0169, U+01A0-01A1, U+01AF-01B0, U+0300-0301, '
                  'U+0303-0304, U+0308-0309, U+0323, U+0329, U+1EA0-1EF9, U+20AB',
}


def load(file_name):
    try:
        return json.loads((ROOT / 'diagrams' / file_name).read_text(encoding='utf-8'))
    except json.JSONDecodeError as error:
        sys.exit(f'diagrams/{file_name}: invalid JSON at line {error.lineno}: {error.msg}')


def font_css():
    """The font is embedded so that the page needs no network access."""
    rules = []
    for subset, unicode_range in FONT_RANGES.items():
        data = base64.b64encode((FONTS / f'inter-{subset}.woff2').read_bytes()).decode()
        rules.append(f"@font-face{{font-family:Inter;font-weight:400 700;src:url(data:font/woff2;base64,{data}) "
                     f"format('woff2');unicode-range:{unicode_range}}}")
    return '\n'.join(rules)


def page_data(diagrams, details, svgs):
    """The data that app.js reads."""
    views = {}
    for tab, (file_name, _) in DIAGRAMS.items():
        diagram = diagrams[file_name]
        views[tab] = {
            'svg': svgs[tab],
            'view': diagram['view'],
            'nodes': {n['name']: {'type': n.get('type', 'Người dùng'), 'text': ' '.join(n.get('text', []))} for n in diagram['nodes']},
            'edges': [{'from': as_list(a['from']), 'to': as_list(a['to']),
                       'label': a.get('detail_label') or ' '.join(a.get('label', []))} for a in diagram['arrows']],
        }
    # "</" would end the script element that holds the data
    return json.dumps({'views': views, 'details': details}, ensure_ascii=False).replace('</', '<\\/')


def build_page(data):
    page = (WEB / 'index.html').read_text(encoding='utf-8')
    for placeholder, content in {
        '/*FONTS*/': font_css(),
        '/*STYLES*/': (WEB / 'styles.css').read_text(encoding='utf-8'),
        '/*APP*/': (WEB / 'app.js').read_text(encoding='utf-8'),
        '/*DATA*/': data,
    }.items():
        if page.count(placeholder) != 1:
            sys.exit(f'c4/web/index.html must contain {placeholder} exactly once')
        page = page.replace(placeholder, content)
    return page


def write_png(chrome, diagram, svg, target):
    _, _, width, height = diagram['view']
    with tempfile.TemporaryDirectory(prefix='teevo-c4-', ignore_cleanup_errors=True) as folder:
        source = Path(folder) / 'diagram.html'
        source.write_text(f'<!DOCTYPE html><meta charset="utf-8"><style>{font_css()}body{{margin:0;width:{width}px}}</style>{svg}',
                          encoding='utf-8')
        image = Path(folder) / 'diagram.png'
        subprocess.run([chrome, '--headless=new', '--disable-gpu', '--hide-scrollbars', f'--user-data-dir={folder}/profile',
                        '--force-device-scale-factor=2', f'--window-size={width},{height}', '--virtual-time-budget=6000',
                        f'--screenshot={image}', source.as_uri()],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60, check=True)
        shutil.move(image, target)


def find_chrome():
    return next(filter(None, map(shutil.which, ('google-chrome', 'chromium', 'chromium-browser', 'chrome'))), None)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--check', action='store_true', help='only check the data')
    parser.add_argument('--no-png', action='store_true', help='skip the PNG files')
    options = parser.parse_args()

    diagrams = {file_name: load(file_name) for file_name, _ in DIAGRAMS.values()}
    details = load('details.json')
    errors = check_all(diagrams, details)
    if errors:
        sys.exit('\n'.join(f'ERROR {error}' for error in errors) + f'\n{len(errors)} error(s), nothing was written')
    print('check: OK')
    if options.check:
        return

    svgs = {tab: render_diagram(diagrams[file_name]) for tab, (file_name, _) in DIAGRAMS.items()}
    PAGE.write_text(build_page(page_data(diagrams, details, svgs)), encoding='utf-8')
    print('written:', PAGE.name)
    if options.no_png:
        return
    chrome = find_chrome()
    if not chrome:
        sys.exit('PNG files not updated: Chrome or Chromium was not found (use --no-png to skip them)')
    for tab, (file_name, png_name) in DIAGRAMS.items():
        write_png(chrome, diagrams[file_name], svgs[tab], ROOT / png_name)
        print('written:', png_name)


if __name__ == '__main__':
    main()
