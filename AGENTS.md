# Rules for AI agents

This repository holds the C4 diagrams of Teevo: C1 (System Context) and C2 (Container).
**The content is data. To change a diagram, edit only the files in `diagrams/`.**

## Workflow

1. Edit `diagrams/*.json`.
2. Run `python3 build.py --check`. Fix every message; each one names the item and the remedy.
3. Run `python3 build.py`, then open the changed PNG and look at it. The check cannot judge whether it looks good.
4. Run `python3 -m unittest discover tests`.
5. Show the user the changed PNG and `git status`. Ask before every commit and every push.
6. Commit the data together with the generated files, then publish as described below.

`build.py` needs Python 3.10 or newer and no packages. The PNG files need Chrome or Chromium; `--no-png` skips them,
but then they are out of date, so say so. If the build prints `ERROR`, nothing was written: fix the data and run it again.

## Publish

The page is public at https://haodq4.github.io/teevo-architecture/. GitHub Pages serves `index.html` from the root of
`main`, so a push to `main` publishes it. There is no build on GitHub: **a push without a fresh `python3 build.py`
leaves the old diagram online.**

    git add -A
    git commit -m "feat: add the report service to C2"
    git push

- Commit messages are in English: `feat:` for content, `fix:` for corrections, `docs:` for documentation.
  Do not add AI attribution.
- Never force push.
- The page updates a few minutes after the push. Compare it with the local file before reporting success:

      curl -s https://haodq4.github.io/teevo-architecture/ | cmp - index.html && echo published

- Links can open a diagram or a node: `#c1`, `#c2`, `#c2/unichat-be`.

## Files

| Path | Content | Edit? |
|---|---|---|
| `diagrams/c1-context.json` | C1: nodes, arrows | Yes |
| `diagrams/c2-container.json` | C2: zones, nodes, arrows | Yes |
| `diagrams/details.json` | Text of the detail panel, one entry per node name, shared by C1 and C2 | Yes |
| `c4/icons/` | One SVG per icon; white technology icons in `tech/` | To add an icon |
| `c4/render.py` | Colours, sizes, drawing | Only to change the look |
| `c4/check.py` | Validation rules | Only to change a rule; add a test |
| `c4/web/` | Page: `index.html`, `styles.css`, `app.js` | Only to change the page |
| `index.html`, `teevo-c4-*.png` | **Generated** | Never by hand |

## Data format

Coordinates are pixels, x grows to the right, y grows down. `box` and `view` are `[x, y, width, height]`.

**Node**
`{"name": "Redis", "kind": "store", "box": [380, 1092, 190, 82], "type": "In-memory", "text": ["Phiên đăng nhập"], "icon": "redis"}`

- `name`: unique, also the key in `details.json` and in `from`/`to`.
- `kind`: `person` (user), `system` (Teevo in C1), `container` (a service we build), `store` (data), `external` (someone else's system). It sets the colour.
- `type`: the text in brackets. Containers use `Container: <technology>`. Leave it out for `person`.
- `text`: one string per line, at most two short lines.
- `icon`: file name in `c4/icons/` without `.svg`, for example `redis` or `tech/react`.

**Arrow**
`{"from": "unichat-be", "to": "Redis", "path": "M720,616 V1012 H475 V1090", "label": ["Phiên"], "label_at": [600, 1005], "style": "data"}`

- Direction: from the caller to the callee, or along the data flow.
- `path`: `M` start, then only `H` (horizontal) and `V` (vertical). Start on the edge of the source; stop 2 px before the edge of the target.
- `label`: one string per line, protocol in brackets, such as `Gửi push [HTTPS]`. `label_at` is the baseline of the first line, `label_align` is `start`, `middle` (default) or `end`.
- `style`: `data` (light line) for arrows to data stores; leave it out for all others.
- `detail_label`: text for the detail panel when it differs from `label`, or when the arrow has no label.
- Several nodes sharing one line: `from` or `to` is a list, `"arrowhead": false` marks the pieces without a head. See the chat platforms in C2.

**Zone** (C2): `{"title": "Dữ liệu", "box": [...], "style": "internal"}`; `external` is for things outside Teevo.

**Details**: `{"notes": ["...", "..."]}`, one short sentence per string.

## Common changes

- **Add a service:** pick free space in the right zone, add the node, its arrows, and an entry in `details.json`.
- **Move a node:** change `box`, then the ends of all its arrows. The check lists the arrows left behind.
- **Rename a node:** change `name`, every `from`/`to`, and the key in `details.json`. A node in both C1 and C2 changes in both.
- **Remove a node:** remove the node, its arrows and its entry in `details.json`.
- **New technology or brand icon:** add an SVG with a `viewBox` and no script. Technology icons are white (`fill="#fff"`), for example from Simple Icons.

## Decisions by the owner, do not undo

- Only C1 and C2. No C3 and no C4.
- No infrastructure: no proxies, gateways, Kubernetes or log storage.
- No legend, no "not drawn" notes, no `[Person]` text, no "staging only" wording.
- Text in the diagrams is Vietnamese with English technical terms. The toolbar is English. Code and comments are English.
- Clicking a node highlights its routes and does not zoom.
- **This repository is public.** Never write secrets, tokens, IP addresses, internal host names, versions in production,
  database or bucket names, security thresholds, open problems or customer data.
- Draw only what the source code or configuration confirms. If unsure, ask the user.
