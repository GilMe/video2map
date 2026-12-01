import numpy as np, cv2, pycolmap, sys, os, json
R = sys.argv[1]; d = np.load(R + '/aligned.npz', allow_pickle=True)
Q, K, names = d['Q'], d['K'], list(d['names']); x0, z0, down, fh, yaw, sc = d['x0'], d['z0'], d['down'], float(d['floor_h']), float(d['yaw']), float(d['sc'])
y = Q[:, 1]; hi = Q[(y > 1.0) & (y < 2.6)]
def peak(v, lo, hi_):
    h, e = np.histogram(v[(v > lo) & (v < hi_)], 60); i = h.argmax(); return (e[i] + e[i + 1]) / 2
wx0, wx1 = peak(hi[:, 0], -3.6, -2.9), peak(hi[:, 0], 2.9, 3.6); wz0, wz1 = peak(hi[:, 2], -3.5, -2.8), peak(hi[:, 2], 2.6, 3.4)
wx0, wx1, wz0, wz1 = -3.30, 3.28, -3.12, 2.97
print('walls x', round(wx0, 2), round(wx1, 2), 'z', round(wz0, 2), round(wz1, 2), 'size', round(wx1 - wx0, 2), round(wz1 - wz0, 2))
Hc = np.percentile(y, 99.9); print('ceiling est', round(Hc, 2))
# desk-top clusters
m = (y > 0.62) & (y < 0.80) & (Q[:, 0] > wx0 + 0.75) & (Q[:, 0] < wx1 - 0.75) & (Q[:, 2] > wz0 + 0.8) & (Q[:, 2] < wz1 - 0.6)
g = np.zeros((80, 80), np.uint8); ix = ((Q[m, 0] + 4) * 10).astype(int); iz = ((Q[m, 2] + 4) * 10).astype(int); np.add.at(g, (iz, ix), 1)
b = cv2.morphologyEx((g >= 2).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
n, lab, st, cen = cv2.connectedComponentsWithStats(b)
for i in range(1, n):
    if st[i, 4] >= 25: print('desk cluster x', st[i, 0] / 10 - 4, (st[i, 0] + st[i, 2]) / 10 - 4, 'z', st[i, 1] / 10 - 4, (st[i, 1] + st[i, 3]) / 10 - 4, 'cells', st[i, 4])
# aligned -> world(sfm) transform
c, s = np.cos(yaw), np.sin(yaw)
B = np.stack([x0, -down, z0]); Ry = np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]]); A = sc * Ry @ B; boff = sc * Ry @ np.array([0, fh, 0])
Ainv = np.linalg.inv(A)
best = max(os.listdir(R + '/sparse'), key=lambda q: pycolmap.Reconstruction(f'{R}/sparse/{q}').num_reg_images())
rec = pycolmap.Reconstruction(f'{R}/sparse/{best}')
cams = []
for im in rec.images.values():
    if not im.has_pose: continue
    t = im.cam_from_world() if callable(im.cam_from_world) else im.cam_from_world
    cam = rec.cameras[im.camera_id]; f = cam.params[0]
    Rc = np.array(t.rotation.matrix()); Tc = np.array(t.translation)
    Ra = Rc @ Ainv; Ta = Tc - Ra @ boff          # x_cam = Ra * Xa + Ta
    cams.append((im.name, Ra, Ta, f, -Ra.T @ Ta))
json.dump({'wx0': wx0, 'wx1': wx1, 'wz0': wz0, 'wz1': wz1}, open(R + '/walls.json', 'w'))
PPM = 220; Hw = 2.8
def mosaic(name, origin, udir, normal, length, yrange=(0, Hw), vdir=np.array([0, 1.0, 0]), flipv=True, keep=None, cp=4):
    W, Hh = int(length * PPM), int((yrange[1] - yrange[0]) * PPM)
    uu, vv = np.meshgrid((np.arange(W) + 0.5) / PPM, (np.arange(Hh) + 0.5) / PPM)
    if flipv: vv = (yrange[1] - yrange[0]) - vv
    X = origin[None, None, :] + uu[..., None] * udir + (yrange[0] + vv[..., None]) * vdir
    bestw = np.zeros((Hh, W), np.float32); out = np.zeros((Hh, W, 3), np.uint8)
    for nm, Ra, Ta, f, cen in cams:
        if (cen - origin) @ normal < 0.4 or (keep and not keep(nm)): continue
        Xc = X @ Ra.T + Ta; zc = Xc[..., 2]
        with np.errstate(divide='ignore', invalid='ignore'):
            px = f * Xc[..., 0] / zc + 360; py = f * Xc[..., 1] / zc + 640
        ok = (zc > 0.3) & (px > 20) & (px < 700) & (py > 20) & (py < 1260)
        if ok.mean() < 0.02: continue
        ray = X - cen; dist = np.linalg.norm(ray, axis=-1); cosang = np.abs(ray @ normal) / dist
        edge = np.minimum(np.minimum(px - 20, 700 - px) / 340, np.minimum(py - 20, 1260 - py) / 620).clip(0, 1)
        w = np.where(ok, cosang ** cp * (0.3 + edge) / (0.15 + dist ** 2), 0).astype(np.float32)
        w = cv2.blur(w, (61, 61))
        w = np.where(ok, w, 0)
        upd = w > bestw
        if upd.sum() < 500: continue
        img = cv2.imread(f'{R}/images/{nm}')
        samp = cv2.remap(img, px.astype(np.float32), py.astype(np.float32), cv2.INTER_LINEAR)
        out[upd] = samp[upd]; bestw[upd] = w[upd]
    cv2.imwrite(f'{R}/tex_{name}.jpg', out, [cv2.IMWRITE_JPEG_QUALITY, 88]); print(name, W, Hh, 'coverage', round(float((bestw > 0).mean()), 2))
E = np.array
if len(sys.argv) < 3:
    # each wall seen from inside, u running left->right for the viewer
    mosaic('bench', E([wx0, 0, wz0]), E([1.0, 0, 0]), E([0, 0, 1.0]), wx1 - wx0)          # top wall z=wz0, viewer faces -z
    mosaic('window', E([wx1, 0, wz1]), E([-1.0, 0, 0]), E([0, 0, -1.0]), wx1 - wx0)       # bottom wall, viewer faces +z
    mosaic('green', E([wx0, 0, wz1]), E([0, 0, -1.0]), E([1.0, 0, 0]), wz1 - wz0)         # left wall x=wx0, viewer faces -x
    mosaic('kart', E([wx1, 0, wz0]), E([0, 0, 1.0]), E([-1.0, 0, 0]), wz1 - wz0)          # right wall, viewer faces +x

else:
    k = lambda nm: nm.startswith('v2') and 52 <= int(nm[-8:-4]) <= 80
    mosaic('kart_low', E([wx1, 0, wz0 + 1.3]), E([0, 0, 1.0]), E([-1.0, 0, 0]), 2.0, yrange=(0, 1.3), keep=k, cp=1)
