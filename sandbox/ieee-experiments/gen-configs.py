import json
import sys
sys.path.insert(0, '../..')
from src.Model802_11 import Model802_11


sigma=9e-6
MIN_STAS=2
MAX_STAS=25
pifs=[0.01, 0.025, 0.050]
dists=['Poisson', 'constant']
dists=['constant']
sim_time=60*10 # 10 minutes
#
tifs=[10, 50, 100]
tifs=[tif*sigma for tif in tifs]


if __name__ == '__main__':
    ref = None
    with open('configRef802_11.json') as json_file:
    	ref = json.load(json_file)

    for stas in range(MIN_STAS, MAX_STAS+1):
        for pif in pifs:
            for tif in tifs:
                for dist in dists:
                    sce = dict(ref)
                    sce['n'] = stas
                    sce['Pif'] = pif
                    sce['Tif'] = tif
                    sce['arrival_dist'] = dist
                    sce['max_time'] = sim_time

                    # Create the 802.11 model to derive numerically p and tau
                    model_conf = dict(sce)
                    del model_conf['max_time']
                    model = Model802_11(**model_conf)
                    sce['p'] = model.p
                    sce['tau'] = model.tau


                    fname = f'conf-{stas}stas-{pif}pif-{tif}tif-{dist}dist.json'
                    fname = f'gen-confs/{fname}'
                    with open(fname, 'w') as outfile:
                        json.dump(sce, outfile)

  
