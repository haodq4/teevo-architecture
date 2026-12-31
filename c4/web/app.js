(() => {
  const { views, details } = JSON.parse(document.getElementById('data').textContent);
  const byId = (id) => document.getElementById(id);
  const canvas = byId('canvas');
  const panel = byId('panel');
  const search = byId('search');
  const DRAG_THRESHOLD = 6; // px; a shorter movement is a click

  let tab;
  let svg;
  let viewBox;
  let selected = null;
  let mode = 'pan';
  let animation;

  const edges = () => views[tab].edges;

  function element(tag, content, className) {
    const node = document.createElement(tag);
    if (content != null) node.textContent = content;
    if (className) node.className = className;
    return node;
  }

  // ---------- Zoom and pan ----------

  function setViewBox(box) {
    viewBox = box;
    svg.setAttribute('viewBox', box.join(' '));
  }

  function animateTo(target) {
    cancelAnimationFrame(animation);
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
      setViewBox(target);
      return;
    }
    const from = [...viewBox];
    const start = performance.now();
    const step = (now) => {
      const progress = Math.min(1, Math.max(0, (now - start) / 350));
      const eased = 1 - (1 - progress) ** 3;
      setViewBox(from.map((value, i) => value + (target[i] - value) * eased));
      if (progress < 1) animation = requestAnimationFrame(step);
    };
    animation = requestAnimationFrame(step);
  }

  function zoom(factor, centre) {
    cancelAnimationFrame(animation);
    const [x, y, width, height] = viewBox;
    const full = views[tab].view[2];
    const scale = Math.min(full * 1.5, Math.max(250, width * factor)) / width;
    const cx = centre?.x ?? x + width / 2;
    const cy = centre?.y ?? y + height / 2;
    setViewBox([cx - (cx - x) * scale, cy - (cy - y) * scale, width * scale, height * scale]);
  }

  // ---------- Selection ----------

  /** Routes of a node: edge indexes, and [node, label] pairs for both directions without repeats. */
  function routesOf(name) {
    const indexes = [];
    const outgoing = [];
    const incoming = [];
    edges().forEach((edge, index) => {
      const isSource = edge.from.includes(name);
      const isTarget = edge.to.includes(name);
      if (isSource || isTarget) indexes.push(index);
      if (isSource) edge.to.forEach((other) => outgoing.push([other, edge.label]));
      if (isTarget) edge.from.forEach((other) => incoming.push([other, edge.label]));
    });
    const unique = (pairs) => pairs.filter(([other, label], i) =>
      (label || !pairs.some(([o, l]) => o === other && l))
      && pairs.findIndex(([o, l]) => o === other && l === label) === i);
    return { indexes, outgoing: unique(outgoing), incoming: unique(incoming) };
  }

  function showPanel(name, routes) {
    const node = views[tab].nodes[name];
    const detail = details[name];
    const close = element('button', 'Đóng', 'close');
    close.onclick = clearSelection;
    panel.replaceChildren(close, element('h2', name), element('p', node.type, 'node-type'));

    const notes = detail.notes.length ? detail.notes : [node.text].filter(Boolean);
    if (notes.length) {
      const list = element('ul');
      list.append(...notes.map((note) => element('li', note)));
      panel.append(list);
    }
    for (const [title, links] of [['Gọi, gửi tới', routes.outgoing], ['Nhận từ', routes.incoming]]) {
      if (!links.length) continue;
      panel.append(element('h3', title));
      links.forEach(([other, label]) => {
        const button = element('button', other, 'link');
        if (label) button.append(element('small', label));
        button.onclick = () => select(other);
        panel.append(button);
      });
    }
    panel.hidden = false;
    panel.scrollTop = 0;
  }

  function select(name) {
    selected = name;
    const routes = routesOf(name);
    const related = new Set([name, ...[...routes.outgoing, ...routes.incoming].map(([other]) => other)]);
    svg.classList.add('has-selection');
    svg.querySelectorAll('.node').forEach((node) => {
      node.classList.toggle('related', related.has(node.dataset.id));
      node.classList.toggle('selected', node.dataset.id === name);
    });
    svg.querySelectorAll('[data-edge]').forEach((item) => {
      item.classList.toggle('related', routes.indexes.includes(Number(item.dataset.edge)));
    });
    showPanel(name, routes);
    search.value = name;
    updateAddress();
  }

  function clearSelection() {
    selected = null;
    svg.classList.remove('has-selection');
    svg.querySelectorAll('.related, .selected').forEach((item) => item.classList.remove('related', 'selected'));
    panel.hidden = true;
    panel.replaceChildren();
    search.value = '';
    updateAddress();
  }

  // ---------- Hover ----------

  const isSubset = (a, b) => a.every((item) => b.includes(item));
  /** A shared trunk and its branches belong to the same route. */
  const sameRoute = (a, b) => (isSubset(a.from, b.from) && isSubset(a.to, b.to))
    || (isSubset(b.from, a.from) && isSubset(b.to, a.to));

  function hoveredEdges(event) {
    const target = !pointers.size && event.target.closest?.('.hit, .label');
    if (!target) return [];
    const all = edges();
    const index = Number(target.dataset.hit ?? target.dataset.edge);
    const source = all[index].from.join();
    // Lines from the same source can lie on top of each other
    const under = document.elementsFromPoint(event.clientX, event.clientY)
      .filter((item) => item.dataset?.hit && all[item.dataset.hit].from.join() === source)
      .map((item) => Number(item.dataset.hit));
    const base = [index, ...under];
    return all.map((_, i) => i).filter((i) => base.some((b) => b === i || sameRoute(all[b], all[i])));
  }

  function highlight(indexes) {
    svg.querySelectorAll('[data-edge]').forEach((item) => {
      item.classList.toggle('hovered', indexes.includes(Number(item.dataset.edge)));
    });
  }

  // ---------- Tabs ----------

  /** The address holds the tab and the selected node, so a link opens the same view. */
  function updateAddress() {
    history.replaceState(null, '', `#${tab}${selected ? `/${encodeURIComponent(selected)}` : ''}`);
  }

  function addHitAreas() {
    svg.querySelectorAll('.edge').forEach((edge) => {
      const hit = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      hit.setAttribute('class', 'hit');
      hit.setAttribute('d', edge.getAttribute('d'));
      hit.dataset.hit = edge.dataset.edge;
      edge.after(hit);
    });
  }

  function showTab(id, name) {
    cancelAnimationFrame(animation);
    tab = id;
    canvas.innerHTML = views[tab].svg;
    svg = canvas.firstElementChild;
    setViewBox([...views[tab].view]);
    addHitAreas();
    document.querySelectorAll('[data-tab]').forEach((button) => {
      button.setAttribute('aria-pressed', button.dataset.tab === tab);
    });
    const names = Object.keys(views[tab].nodes).sort((a, b) => a.localeCompare(b, 'vi'));
    search.replaceChildren(new Option('Find component…', ''), ...names.map((item) => new Option(item, item)));
    clearSelection();
    if (name in views[tab].nodes) select(name);
  }

  function openAddress() {
    const [id, name = ''] = location.hash.slice(1).split('/');
    let decoded = '';
    try {
      decoded = decodeURIComponent(name);
    } catch {
      // A damaged link opens the tab without a selection
    }
    showTab(id in views ? id : 'c2', decoded);
  }

  // ---------- Events ----------

  const pointers = new Map();
  let travelled = 0;
  let pinchDistance = 0;

  canvas.addEventListener('wheel', (event) => {
    event.preventDefault();
    const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM().inverse());
    zoom(Math.exp(Math.max(-60, Math.min(60, event.deltaY)) * 0.003), point);
  }, { passive: false });

  canvas.addEventListener('pointerdown', (event) => {
    if (!pointers.size) travelled = 0;
    pointers.set(event.pointerId, [event.clientX, event.clientY]);
    pinchDistance = 0;
  });

  addEventListener('pointermove', (event) => {
    const last = pointers.get(event.pointerId);
    if (!last) return;
    const dx = event.clientX - last[0];
    const dy = event.clientY - last[1];
    travelled += Math.abs(dx) + Math.abs(dy);
    pointers.set(event.pointerId, [event.clientX, event.clientY]);
    if (pointers.size === 2) {
      const [a, b] = [...pointers.values()];
      const distance = Math.hypot(a[0] - b[0], a[1] - b[1]);
      if (pinchDistance && distance) zoom(pinchDistance / distance);
      pinchDistance = distance;
      return;
    }
    if (travelled < DRAG_THRESHOLD || mode === 'select') return;
    cancelAnimationFrame(animation);
    canvas.classList.add('dragging');
    const scale = svg.getScreenCTM().a;
    setViewBox([viewBox[0] - dx / scale, viewBox[1] - dy / scale, viewBox[2], viewBox[3]]);
  });

  for (const type of ['pointerup', 'pointercancel']) {
    addEventListener(type, (event) => {
      pointers.delete(event.pointerId);
      pinchDistance = 0;
      canvas.classList.remove('dragging');
    });
  }

  canvas.addEventListener('click', (event) => {
    if (travelled >= DRAG_THRESHOLD) return;
    const node = event.target.closest('.node');
    if (node) select(node.dataset.id);
    else if (selected) clearSelection();
  });
  canvas.addEventListener('keydown', (event) => {
    const node = event.target.closest('.node');
    if (!node || !['Enter', ' '].includes(event.key)) return;
    event.preventDefault();
    select(node.dataset.id);
  });
  canvas.addEventListener('pointermove', (event) => highlight(hoveredEdges(event)));
  canvas.addEventListener('pointerleave', () => highlight([]));
  addEventListener('keydown', (event) => {
    if (event.key === 'Escape') clearSelection();
  });
  addEventListener('hashchange', openAddress);

  document.querySelectorAll('[data-tab]').forEach((button) => {
    button.onclick = () => showTab(button.dataset.tab);
  });
  document.querySelectorAll('[data-mode]').forEach((button) => {
    button.onclick = () => {
      mode = button.dataset.mode;
      canvas.classList.toggle('text-mode', mode === 'select');
      document.querySelectorAll('[data-mode]').forEach((item) => item.setAttribute('aria-pressed', item === button));
      if (mode === 'pan') getSelection().removeAllRanges();
    };
  });
  search.onchange = () => (search.value ? select(search.value) : clearSelection());
  byId('zoom-in').onclick = () => zoom(0.75);
  byId('zoom-out').onclick = () => zoom(1.33);
  byId('fit').onclick = () => {
    clearSelection();
    animateTo([...views[tab].view]);
  };

  openAddress();
})();
