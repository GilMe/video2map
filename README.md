# video2map

Proof of concept: turn a walkthrough video of a home into a map you can walk around in a browser.

## How it works

1. Frames are pulled from the walkthrough videos with ffmpeg (about three per second).
2. `pipeline/1_reconstruct.py` runs structure from motion (COLMAP, through `pycolmap`) on the frames. It gives a camera position for every frame and a sparse 3D point cloud. It runs on a CPU; 310 frames took about half an hour on four cores.
3. `pipeline/2_align.py` finds the floor, turns the cloud so the walls line up with the axes, sets the scale from desk height, and draws top-down plots.
4. `pipeline/3_wall_mosaics.py` projects the frames onto each wall plane using the camera positions, giving one straightened photo per wall.
5. Claude reads the plots and frames and writes `layout.json`: the measured room, the wall photos, and furniture as simple shapes.
6. `index.html` loads `layout.json` and builds a first-person scene from it (three.js), with collisions and a floor plan.

The pipeline scripts are a record of what was run, with paths and wall positions specific to this room; they are not a general tool yet.

`layout.json` is a workshop reconstructed this way from two phone videos. `sample_layout.json` is an invented multi-room apartment that shows rooms and doorways; copy it over `layout.json` to view it.

The workshop layout points at photos in `textures/`, made from the video frames. That folder is not committed, so without it the walls fall back to plain colours.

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
| `furniture[]` | Box with corner `x`,`z`, footprint `w`,`d`, height `h`, optional `y` (height off the floor), `color`, optional `glow` (unshaded, for lights), optional `shape` (`desk`, `chair` with `back` n/s/e/w, `stool`), optional `image` (a photo drawn on the two largest upright faces), optional `hidden` (blocks walking but draws nothing). Thin boxes work for windows, doors and pictures. The `name` shows when you look at the object |
| `spawn` | Start position `x`,`z` and `yawDeg` (0 looks towards -z, -90 towards +x) |
| `wallHeight`, `wallColor` | Applied to every wall |

Walls are generated from room edges, so rooms that share an edge share a wall.
