"""Clicks every node and hovers every arrow of the built page in headless Chrome."""
import html
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from build import DIAGRAMS, PAGE, find_chrome, load  # noqa: E402

SCRIPT = '''<script>setTimeout(() => {
  const $ = (s) => document.querySelector(s), result = { nodes: 0, edges: 0, problems: [] };
  try {
    const { views } = JSON.parse($('#data').textContent);
    for (const tab of Object.keys(views)) {
      $(`[data-tab=${tab}]`).click();
      for (const name of Object.keys(views[tab].nodes)) {
        $(`#canvas [data-id="${name}"]`).dispatchEvent(new MouseEvent('click', { bubbles: true }));
        result.nodes++;
        if ($('#panel').hidden || $('#panel h2').textContent !== name || !$('#panel .link') || !$('.edge.related')
            || decodeURIComponent(location.hash) !== `#${tab}/${name}`) result.problems.push(`${tab} click ${name}`);
      }
      $('#panel .close').click();
      if (!$('#panel').hidden || $('.has-selection')) result.problems.push(`${tab} close`);
      views[tab].edges.forEach((edge, i) => {
        result.edges++;
        const hit = $(`.hit[data-hit="${i}"]`);
        const lit = [.5, .3, .7, .15, .85].some((part) => {
          const p = hit.getPointAtLength(hit.getTotalLength() * part).matrixTransform(hit.getScreenCTM());
          document.elementFromPoint(p.x, p.y).dispatchEvent(
            new PointerEvent('pointermove', { bubbles: true, clientX: p.x, clientY: p.y }));
          return $(`.edge[data-edge="${i}"]`).classList.contains('hovered');
        });
        if (!lit) result.problems.push(`${tab} hover ${edge.from} -> ${edge.to}`);
      });
      const before = $('#canvas svg').getAttribute('viewBox');
      $('#zoom-in').click();
      if ($('#canvas svg').getAttribute('viewBox') === before) result.problems.push(`${tab} zoom`);
      $('#fit').click();
      if ($('#canvas svg').getAttribute('viewBox') !== before) result.problems.push(`${tab} fit`);
    }
  } catch (error) { result.problems.push(String(error)); }
  document.title = 'RESULT ' + JSON.stringify(result);
}, 300)</script></body>'''


@unittest.skipUnless(find_chrome(), 'Chrome or Chromium is not installed')
class PageTest(unittest.TestCase):
    def test_every_node_and_arrow_responds(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            page = Path(folder) / 'page.html'
            page.write_text(PAGE.read_text(encoding='utf-8').replace('</body>', SCRIPT), encoding='utf-8')
            dom = subprocess.run(
                [find_chrome(), '--headless=new', '--disable-gpu', '--force-prefers-reduced-motion', f'--user-data-dir={folder}/profile',
                 '--window-size=1600,1000', '--virtual-time-budget=8000', '--dump-dom', page.as_uri()],
                capture_output=True, text=True, timeout=60, check=True).stdout
        result = json.loads(html.unescape(re.search(r'<title>RESULT (.*?)</title>', dom).group(1)))
        diagrams = [load(name) for name, _ in DIAGRAMS.values()]
        self.assertEqual(result['problems'], [])
        self.assertEqual(result['nodes'], sum(len(d['nodes']) for d in diagrams))
        self.assertEqual(result['edges'], sum(len(d['arrows']) for d in diagrams))


if __name__ == '__main__':
    unittest.main()
