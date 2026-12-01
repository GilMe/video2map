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
