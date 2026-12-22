# **Diagram generator**

Builds the animated dark-mode SVG diagrams used in the root README and the gate docs. The script uses only the Python standard library and writes plain SVG with CSS animation, so the diagrams play inside a GitHub `<img>` embed.

## **Usage**

```bash
python3 tools/diagrams/build_all.py
```

The script rewrites all 19 SVG files in place. Run it after editing any spec file, then review the result with `git diff --stat`.

## **Files**

| **File**          | Purpose                                                                               |
| ----------------- | ------------------------------------------------------------------------------------- |
| **build_all.py**  | Maps each diagram to its output folders and writes the files                          |
| **svgkit.py**     | Drawing engine: zones, nodes, icons, routed edges, step badges, legend, animation CSS |
| **specs_a.py**    | A1 component diagram and request sequence                                             |
| **specs_b.py**    | A4 traffic, B2 trust boundary, D3 design and failure workflow, D4 claims boundary     |
| **specs_c.py**    | C1 deployment, state machine and trust boundaries, D1 evidence pipeline               |
| **specs_root.py** | Root network diagram and workflow chart                                               |
| **render.py**     | Optional: renders an SVG to PNG with headless Chrome for a visual check               |

## **How the animation works**

Every edge and node carries a step number. A bright overlay pulses in step order, rests for one slot, then repeats. Base edges keep a slow marching-dash flow. The page uses no script, and `prefers-reduced-motion` turns the animation off.

## **Adding or changing a diagram**

1. Add or edit a function in a `specs_*.py` file. Use `Dia(...)`, then `.zone()`, `.node()` and `.edge()`.
2. Add a row to `JOBS` in `build_all.py` with the output folder and file name.
3. Run `python3 tools/diagrams/build_all.py`.
4. Optional preview: `python3 tools/diagrams/render.py diagrams/network-diagram.svg preview.png 1300 960`.
5. Embed the SVG in the doc with `![alt text](diagrams/name.svg)`.

Node icons are set with `icon="name"` on `.node()`. The available names are in the `ICONS` table in `svgkit.py`.
