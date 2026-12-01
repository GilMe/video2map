# video2map

Proof of concept: turn a walkthrough video of a home into a map you can walk around in a browser.

## How it works

1. `./extract_frames.sh tour.mp4` pulls one still per second into `frames/`.
2. Claude reads the frames and writes `layout.json`: rooms as rectangles, door openings, and furniture as boxes, all in metres.
3. `index.html` loads `layout.json` and builds a first-person scene from it (three.js), with collisions and a floor plan.

Step 2 is done by asking Claude Code in this repo, for example: "read the frames in `frames/` and rewrite `layout.json` to match the house". Sizes are estimates unless you give real measurements.

`layout.json` is a workshop reconstructed from a 52-second phone video; its sizes are estimates. `sample_layout.json` is an invented multi-room apartment that shows rooms and doorways; copy it over `layout.json` to view it.

The workshop layout points at photo crops in `textures/`, cut from the video frames. That folder is not committed, so without it those objects fall back to plain colours.

## Run it

```
python3 -m http.server
```

Then open http://localhost:8000. Walk with W A S D or the arrow keys and drag to look. On a phone, the left thumb walks and the right thumb looks.

## layout.json

| Field | Meaning |
| --- | --- |
| `rooms[]` | `name`, top-left corner `x`,`z`, size `w` (along x) and `d` (along z), `floor` colour, optional `planks` for a wood-plank floor |
| `doors[]` | Opening in a wall. `axis` is the direction the wall runs (`x` or `z`), `x`,`z` is the centre of the opening, `w` its width |
| `furniture[]` | Box with corner `x`,`z`, footprint `w`,`d`, height `h`, optional `y` (height off the floor), `color`, optional `glow` (unshaded, for lights), optional `shape` (`desk`, `chair` with `back` n/s/e/w, `stool`), optional `image` (a photo drawn on the two largest upright faces). Thin boxes work for windows, doors and pictures. The `name` shows when you look at the object |
| `spawn` | Start position `x`,`z` and `yawDeg` (0 looks towards -z, -90 towards +x) |
| `wallHeight`, `wallColor` | Applied to every wall |

Walls are generated from room edges, so rooms that share an edge share a wall.
