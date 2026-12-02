# Handoff: train a Gaussian splat on the Mac

Written by the cloud session that built everything in this repo, for a session running locally on the owner's Mac. The cloud machine has no GPU; the Mac does.

## Goal

Make the workshop map properly 3D (the go-karts, desks and shelves have real depth) by training a Gaussian splat of the room and showing it in the existing web viewer.

## Where things stand

- `index.html` + `layout.json` are a working first-person viewer (three.js r128) with collisions and a floor plan. Walls are flat photo mosaics; furniture is simple shapes.
- Structure from motion already worked in the cloud: 310 frames from two phone videos all registered (64,586 points, mean reprojection error 0.56 px). That output is not in the repo and has to be regenerated here.
- Measured room: 6.58 x 6.09 m, 2.8 m ceiling. Scale was set by assuming desk tops are about 0.7 m high; no tape measurement was given.
- `pipeline/` holds the scripts that were run. They have hard-coded assumptions for this room (wall positions in `3_wall_mosaics.py`, the scale argument to `2_align.py`).

## Inputs you need from the owner

The two videos are in the owner's Google Drive, not in this repo (the repo is public, so do not commit videos, frames or textures):

- `20261201_172651.mp4` (52 s, mostly a turn on the spot)
- `20261201_180500.mp4` (86 s, walks around the room)

Both are portrait 1080x1920 HEVC. Ask the owner to download them into a `video/` folder here (already ignored by git if you add it to `.gitignore`).

## Steps

1. Check the hardware first: `sysctl -n machdep.cpu.brand_string`, `sysctl hw.memsize`, `system_profiler SPDisplaysDataType`. An Intel Mac without a usable GPU changes the plan; tell the owner.
2. Extract frames as the cloud run did:
   - `ffmpeg -i video/20261201_180500.mp4 -vf "fps=3,scale=720:-2" -q:v 2 sfm/images/v2/f_%04d.jpg`
   - `ffmpeg -i video/20261201_172651.mp4 -vf "fps=1,scale=720:-2" -q:v 2 sfm/images/v1/f_%04d.jpg`
   For the splat, higher resolution frames (full 1080 wide) will look better if memory allows; the poses scale with the image size.
3. Run structure from motion: `pip install pycolmap`, then `python pipeline/1_reconstruct.py sfm`. It took about 30 minutes on four cloud cores. It writes `sfm/sparse/<n>/`; use the model with 310 registered images.
4. Train a splat from the COLMAP output. The cloud session did not verify which trainers currently work best on a Mac, so check before installing. Candidates it knew of: Brush (wgpu, runs on Metal) and OpenSplat (has an Apple GPU build). Both read a COLMAP dataset (`images/` + `sparse/0/`).
5. Export a `.ply` or `.splat`, and load it in the viewer. The viewer is plain three.js r128 from cdnjs; a splat renderer library for three.js will probably need a newer three.js, so expect to update that. Keep the collision boxes, floor plan and controls from `index.html`; the splat replaces the wall panels and furniture meshes.
6. Line the splat up with the layout. `pipeline/2_align.py` computes the transform from COLMAP coordinates to the room frame (floor at y=0, walls on the axes, metres). Layout coordinates are then `X = 3.28 - x`, `Z = 2.97 - z`.

## Things to know

- People appear in the videos. The owner was told people would be left out; expect ghostly figures in the splat near two of the desks and mention it.
- The first video adds little parallax. If quality is poor, ask the owner for a third video walking close around each kart.
- The published page is a claude.ai artifact fed from `index.html`, `layout.json` and `textures/`. A splat file may be too large for it (16 MB page limit, 15 MB per binary file); a local `python3 -m http.server` works regardless.
- Work on branch `ccr-1524a3bd-44fsb1` unless the owner says otherwise.

## Status when work paused (2 December)

Everything below lives on the owner's Mac in `~/cogumelos/video2map` (not in this repo): videos in `video/`, scripts in `sfm/`, the Brush trainer in `tools/`, a Python environment in `.venv/`.

- **Workshop** (`splat/`): trained to 20,000 steps from 392 frames of the third video, which changed zoom partway (solved with one camera per frame). Viewer scene in `splat/scene.json`.
- **Second space** (`room2b/`): the current best. 1,442 of 1,548 sharp frames registered (`sfm/pick_frames.py`, `sfm/reconstruct_seq.py`), trained 30,000 steps with up to 3.5 million splats. Held-out renders in `room2b/splat/eval_30000` score a mean of 24.9 dB. The viewer default is `export_carved.ply`.
- **Viewer**: `splat.html` in this repo, copied to each `splat/index.html`. Serve a splat folder with `python3 -m http.server <port>` and open it in Chrome. W A S D walks, arrow keys look, Q / E move down / up, 1 / 2 change splat softness, `?ply=` picks a file, `?lod=1` turns on level of detail.

What was learned:

- Seeding the room's planes into the starting point cloud made no measurable difference (tested with held-out frames).
- Using three times as many frames was the big improvement.
- 84% of the trained splats are under 25% opaque, which is why surfaces go see-through up close and veils appear from in-between angles.

Next step that was interrupted: three 7,000-step test trainings on `room2b/ds` comparing the default settings, `--opac-loss-weight 0`, and that plus `--mean-noise-weight 0`, each with `--eval-split-every 16 --eval-save-to-disk`. Compare opacity histograms (`sfm/opaque_surfaces.py` prints one) and held-out scores (`sfm/score_all.py`), then retrain fully with the best. The office end of the second space is poorly covered and needs extra footage.

## Depth-seeded technique (2 December, later)

Developed on the Mac for the second space (`room2b/`), because no NVIDIA GPU is available for the published depth-prior methods. Scripts are in `sfm/` on the Mac.

1. `depth_run.py`: Depth Anything V2 (Base) on every frame, on the Apple GPU. About 0.25 s per frame.
2. `depth_align.py`: per frame, fit `1/z = a*d + b` between the model's relative inverse depth and the SfM points seen in that frame. Typical error 3.2% of distance.
3. `depth_fuse.py`: apply a smooth local correction, lift pixels to 3D, keep a pixel only if at least 3 of 8 neighbouring frames see a surface at the same depth (4% tolerance), thin to 2 cm cubes. Gives 1.57 million surface points against 272,000 from SfM.
4. Train Brush from that cloud with `--max-splats 1000000 --opac-loss-weight 0`.

Findings so far, all on the same 91 held-out frames:

| Model | Held-out score | Median opacity | Fog splats | Streak splats |
| --- | --- | --- | --- | --- |
| 3.5 million cap, sparse start (`splat/`) | 24.89 dB | 9% | 1,246 | 12,613 |
| 1 million cap, sparse start (`splat1m/`) | 24.40 dB | 27% | 999 | 5,398 |
| 1 million cap, 1 million dense start (`splat_dense/`) | 23.08 dB | 33% | 45 | 3,126 |

- A lower splat cap makes splats more opaque; `--opac-loss-weight 0` and `--mean-noise-weight 0` did not.
- Starting full from the dense cloud removes almost all fog but leaves no budget for detail, so path views are softer.
- In progress when the Mac slept: `splat_hybrid/`, starting from 350,000 dense points with a 1 million cap (`room2b/ds_hybrid`). Score it with `sfm/score_all.py` and `sfm/opacity_stats.py`.
- Not yet done: carving with the dense depth maps; a penalty on large splats (`--scale-loss-weight`).
- Plane-fitting to the trained splat and seeding planes from the room box were tried earlier and did not help.
