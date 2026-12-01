import pycolmap, numpy as np, cv2, sys, json, os
R = sys.argv[1]; scale_hint = float(sys.argv[2]) if len(sys.argv) > 2 else None
best = max(os.listdir(R + '/sparse'), key=lambda d: pycolmap.Reconstruction(f'{R}/sparse/{d}').num_reg_images())
rec = pycolmap.Reconstruction(f'{R}/sparse/{best}')
print('model', best, 'images', rec.num_reg_images(), 'points', rec.num_points3D())
for cid, c in rec.cameras.items(): print('camera', cid, c.model, c.width, c.height, np.round(c.params, 1))
P = np.array([p.xyz for p in rec.points3D.values() if p.track.length() >= 3 and p.error < 2.0])
C = np.array([p.color for p in rec.points3D.values() if p.track.length() >= 3 and p.error < 2.0])
ims = sorted(rec.images.values(), key=lambda i: i.name)
ims = [i for i in ims if i.has_pose]
cfw = [(i.cam_from_world() if callable(i.cam_from_world) else i.cam_from_world) for i in ims]
Rm = [np.array(t.rotation.matrix()) for t in cfw]; T = [np.array(t.translation) for t in cfw]
cen = np.array([-r.T @ t for r, t in zip(Rm, T)])
down = np.mean([r.T @ np.array([0, 1, 0]) for r in Rm], axis=0); down /= np.linalg.norm(down)
# refine with floor plane: RANSAC among points far along "down"
h = P @ down; lo = P[h > np.percentile(h, 70)]
rng = np.random.default_rng(0); bestn, bestc = None, -1
for _ in range(3000):
    a, b, c = lo[rng.choice(len(lo), 3, replace=False)]; n = np.cross(b - a, c - a); nn = np.linalg.norm(n)
    if nn < 1e-9: continue
    n /= nn
    if n @ down < 0: n = -n
    if n @ down < 0.9: continue
    d = (lo - a) @ n; cnt = (np.abs(d) < 0.01 * np.ptp(h)).sum()
    if cnt > bestc: bestc, bestn, besta = cnt, n, a
down = bestn; floor_h = besta @ down
up = -down
# basis: up -> Y
x0 = np.cross(up, [0.3, 0.5, 0.8]); x0 /= np.linalg.norm(x0); z0 = np.cross(x0, up)
def tf(X): return np.stack([X @ x0, floor_h - X @ down, X @ z0], 1)   # y = height above floor
Q, K = tf(P), tf(cen)
# yaw: sharpest axis-aligned histograms
def sharp(a):
    c, s = np.cos(a), np.sin(a); u = Q[:, 0] * c - Q[:, 2] * s; v = Q[:, 0] * s + Q[:, 2] * c
    return sum((np.histogram(w, 200)[0].astype(float) ** 2).sum() for w in (u, v))
angs = np.linspace(0, np.pi / 2, 181); a = angs[np.argmax([sharp(x) for x in angs])]
c, s = np.cos(a), np.sin(a)
def rot(X): return np.stack([X[:, 0] * c - X[:, 2] * s, X[:, 1], X[:, 0] * s + X[:, 2] * c], 1)
Q, K = rot(Q), rot(K)
camh = np.median(K[:, 1]); print('median camera height (sfm units)', camh)
hh = Q[:, 1] / camh
hist, edges = np.histogram(hh[(hh > -0.2) & (hh < 2.2)], 48)
for e, n in zip(edges, hist): print(f'{e:5.2f} {"#" * int(60 * n / hist.max())}')
sc = scale_hint if scale_hint else 1.45 / camh
Q, K = Q * sc, K * sc
np.savez(R + '/aligned.npz', Q=Q, C=C, K=K, names=[i.name for i in ims], x0=x0, z0=z0, down=down, floor_h=floor_h, yaw=a, sc=sc)
def plot(mask, name, ppm=90):
    x, z = Q[:, 0], Q[:, 2]; x0_, x1_ = np.percentile(x, [0.5, 99.5]); z0_, z1_ = np.percentile(z, [0.5, 99.5])
    x0_, z0_ = np.floor(x0_ - 0.5), np.floor(z0_ - 0.5); W, Hh = int((np.ceil(x1_ + 0.5) - x0_) * ppm), int((np.ceil(z1_ + 0.5) - z0_) * ppm)
    img = np.full((Hh, W, 3), 255, np.uint8)
    for gx in range(int(x0_), int(x0_ + W / ppm) + 1):
        cv2.line(img, (int((gx - x0_) * ppm), 0), (int((gx - x0_) * ppm), Hh), (210, 210, 210), 1); cv2.putText(img, str(gx), (int((gx - x0_) * ppm) + 2, 14), 0, 0.5, (0, 0, 200), 1)
    for gz in range(int(z0_), int(z0_ + Hh / ppm) + 1):
        cv2.line(img, (0, int((gz - z0_) * ppm)), (W, int((gz - z0_) * ppm)), (210, 210, 210), 1); cv2.putText(img, str(gz), (2, int((gz - z0_) * ppm) - 2), 0, 0.5, (0, 0, 200), 1)
    for (px, py, pz), col in zip(Q[mask], C[mask]):
        u, v = int((px - x0_) * ppm), int((pz - z0_) * ppm)
        if 0 <= u < W and 0 <= v < Hh: cv2.circle(img, (u, v), 2, tuple(int(k) for k in col[::-1]), -1)
    for j in range(len(K)):
        u, v = int((K[j, 0] - x0_) * ppm), int((K[j, 2] - z0_) * ppm)
        cv2.circle(img, (u, v), 2, (0, 0, 255) if 'v2' in ims[j].name else (255, 0, 255), -1)
        if j % 15 == 0: cv2.putText(img, ims[j].name[:2] + ims[j].name[-8:-4], (u + 3, v), 0, 0.35, (0, 0, 120), 1)
    cv2.imwrite(f'{R}/{name}.png', img); print(name, W, Hh)
y = Q[:, 1]
plot(np.ones(len(Q), bool), 'top_all'); plot((y > 0.55) & (y < 0.95), 'top_desk'); plot(y > 1.3, 'top_high'); plot(y < 0.15, 'top_floor')
