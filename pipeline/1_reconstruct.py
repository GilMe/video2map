import pycolmap, time, sys, os
R = sys.argv[1]; db = R + '/db.db'
if os.path.exists(db): os.remove(db)
t = time.time()
eo = pycolmap.FeatureExtractionOptions(); eo.num_threads = 4; eo.use_gpu = False; eo.sift.max_num_features = 3000
pycolmap.extract_features(db, R + '/images', camera_mode=pycolmap.CameraMode.PER_FOLDER, extraction_options=eo, device=pycolmap.Device.cpu)
print('features', round(time.time() - t), flush=True)
mo = pycolmap.FeatureMatchingOptions(); mo.num_threads = 4; mo.use_gpu = False
pycolmap.match_exhaustive(db, matching_options=mo, device=pycolmap.Device.cpu)
print('matching', round(time.time() - t), flush=True)
os.makedirs(R + '/sparse', exist_ok=True)
po = pycolmap.IncrementalPipelineOptions(); po.num_threads = 4
recs = pycolmap.incremental_mapping(db, R + '/images', R + '/sparse', options=po)
print('mapping', round(time.time() - t), flush=True)
for k, r in recs.items(): print('MODEL', k, r.summary().replace('\n', ' | '), flush=True)
print('DONE', flush=True)
