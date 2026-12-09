from pathlib import Path
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1';os.environ['MKL_NUM_THREADS']='1'
import json,itertools,collections
import numpy as np,joblib
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.kernel_ridge import KernelRidge
from sklearn.metrics import confusion_matrix
P=Path('adaptive-krr10/mq8_20261209');P.mkdir(exist_ok=False)
old=Path('toraja-krr10/adaptive_20261208');tor=Path('adaptive-krr10/tor_optimal_20261208')
base=np.load(old/'training_snapshot.npz');extra=np.load(tor/'training_snapshot.npz')
R=json.loads((old/'manifest.json').read_text());r2=json.loads((tor/'manifest.json').read_text())
sel=np.flatnonzero(extra['group']=='g3');assert len(sel)==7
for i in sel:
 assert r2[i]['adc_sha'] not in {r['adc_sha'] for r in R}
 R.append(r2[i])
a=np.concatenate([base['A'],extra['A'][sel]])
y=np.array([r['roast'] for r in R]);orig=np.array([r['origin'] for r in R]);day=np.array([r['day'] for r in R]);kind=np.array([r['kind'] for r in R])
g=np.where(day=='2026-12-07','g1',np.where(day=='2026-12-08','g2','history'));g[-7:]='g3'
lv=kind=='live';recent=np.isin(g,['g1','g2','g3']);ix=np.arange(len(R));latest=ix[-7:];pre=ix[:-7]
labels=np.array(['L','M','D']);Y=(y[:,None]==labels[None,:]).astype(float)
b=np.median(a[:,:,:,20:25],axis=3);d=a-b[:,:,:,None];rel=d/np.maximum(b[:,:,:,None],1);amp=np.maximum(np.max(abs(d),axis=3),1);sh=d/amp[:,:,:,None]
F=np.stack([b,a[:,:,:,25:].mean(3),d[:,:,:,25:].mean(3),rel[:,:,:,25:].mean(3),rel[:,:,:,0:5].mean(3),rel[:,:,:,5:10].mean(3),rel[:,:,:,10:15].mean(3),rel[:,:,:,15:20].mean(3),sh[:,:,:,0:5].mean(3),sh[:,:,:,5:10].mean(3),sh[:,:,:,10:15].mean(3),sh[:,:,:,15:20].mean(3),sh[:,:,:,25:30].mean(3),rel[:,:,:,-1]-rel[:,:,:,25],sh[:,:,:,-1]-sh[:,:,:,25]],axis=-1)[:,:,1:,:].mean(2)
assert np.allclose(F[:len(pre)],base['F'])
S={'822':[0],'2611':[3],'MQ8':[7],'822_2611':[0,3],'822_MQ8':[0,7],'2611_MQ8':[3,7],'822_2611_MQ8':[0,3,7],'822_2602_MQ8':[0,6,7],'seven':[0,3,4,6,7,8,9]}
packs={'rel':[3,4,5,6,7,13],'shape':[8,9,10,11,12,14],'hybrid':list(range(15))}
X={(s,p):F[:,ss][:,:,fs].reshape(len(R),-1) for s,ss in S.items() for p,fs in packs.items()}
keys=list(itertools.product(S,packs,['ridge','rbf'],[4.,12.]))
def fit(key,tr):
 s,p,algo,boost=key;w=np.where(recent[tr],boost,1.).astype(float)
 for lab in labels:
  z=y[tr]==lab;assert z.any();w[z]/=w[z].sum()
 w*=len(tr)/w.sum();sc=StandardScaler().fit(X[s,p][tr],sample_weight=w);z=np.clip(sc.transform(X[s,p][tr]),-8,8)
 m=Ridge(alpha=8.).fit(z,Y[tr],sample_weight=w) if algo=='ridge' else KernelRidge(alpha=.1,kernel='rbf',gamma=1/z.shape[1]).fit(z,Y[tr],sample_weight=w)
 return sc,m
def pred(key,tr,te):
 sc,m=fit(key,tr);return labels[np.argmax(m.predict(np.clip(sc.transform(X[key[:2]][te]),-8,8)),axis=1)]
def met(t,p):
 cm=confusion_matrix(y[t],p,labels=labels);sup=cm.sum(1);r=np.divide(cm.diagonal(),sup,out=np.zeros(3,float),where=sup>0)
 return dict(n=int(len(t)),correct=int((y[t]==p).sum()),acc=float(round(100*(y[t]==p).mean(),2)),ba=float(round(100*r[sup>0].mean(),2)),cm=cm.tolist())
def select(pool,groups,choices):
 folds=[(pool[g[pool]!=gg],pool[(g[pool]==gg)&lv[pool]]) for gg in groups]
 out=[]
 for key in choices:
  pp=[pred(key,t,v) for t,v in folds];ts=np.concatenate([v for t,v in folds]);m=met(ts,np.concatenate(pp));blocks=[met(v,p) for (t,v),p in zip(folds,pp)]
  out.append(dict(key=key,metric=m,blocks=blocks,preds=np.concatenate(pp).tolist(),rank=[m['ba'],min(x['acc'] for x in blocks),m['acc'],-X[key[:2]].shape[1]]))
 return sorted(out,key=lambda r:r['rank'],reverse=True)
print('DATA',len(R),collections.Counter(zip(orig,y)),flush=True)
# Compare families; locked candidate selection uses only the older two groups.
withmq=[k for k in keys if 7 in S[k[0]]];without=[k for k in keys if 7 not in S[k[0]]]
oldmodel=joblib.load(old/'adaptive_candidate.joblib')
x=X['822_2611','rel'][latest];oldp=labels[np.argmax(oldmodel['model'].predict(np.clip(oldmodel['scaler'].transform(x),-8,8)),axis=1)]
oldmet=met(latest,oldp);print('CURRENT_LOCKED',oldmet,oldp.tolist(),flush=True)
frozen=[]
for name,choices in [('MQ8_ONLY',[k for k in keys if k[0]=='MQ8']),('822_2611',[k for k in keys if k[0]=='822_2611']),('822_MQ8',[k for k in keys if k[0]=='822_MQ8']),('822_2611_MQ8',[k for k in keys if k[0]=='822_2611_MQ8']),('ALL_MQ8',withmq),('NO_MQ8',without),('ALL',keys)]:
 r=select(pre,['g1','g2'],choices)[0];k=tuple(r['key']);p=pred(k,pre,latest);v=dict(family=name,selection=r,forward=met(latest,p),forward_preds=p.tolist());frozen.append(v);print('LOCKED',name,k,r['metric']['acc'],v['forward'],v['forward_preds'],flush=True)
allr=select(ix,['g1','g2','g3'],keys)
for name in S:
 r=next(r for r in allr if r['key'][0]==name);print('SCREEN',name,r['key'],r['metric'],r['blocks'],flush=True)
# Primary full-scope candidate: highest old-only validation performance. The last
# seven labels are a diagnostic, not used to select this specification.
selected=frozen[-1];key=tuple(selected['selection']['key'])
# Also report best MQ8 family as a separate experimental alternative.
mq=next(r for r in frozen if r['family']=='ALL_MQ8')
nested=[]
for grp in ['g1','g2','g3']:
 tr=ix[g!=grp];te=ix[(g==grp)&lv];r=select(tr,[q for q in ['g1','g2','g3'] if q!=grp],keys)[0];pp=pred(tuple(r['key']),tr,te);nested.append((te,pp));print('NESTED',grp,r['key'],met(te,pp),flush=True)
nm=met(np.concatenate([t for t,p in nested]),np.concatenate([p for t,p in nested]))
for name,rec in [('locked',selected),('mq8',mq)]:
 key=tuple(rec['selection']['key']);sc,m=fit(key,ix);p=labels[np.argmax(m.predict(np.clip(sc.transform(X[key[:2]]),-8,8)),axis=1)]
 fixed=next(r for r in allr if tuple(r['key'])==key)
 dp=[]
 for dd in ['2026-12-07','2026-12-08']:
  tr=ix[day!=dd];te=ix[(day==dd)&lv];dp.append((te,pred(key,tr,te)))
 dm=met(np.concatenate([t for t,p in dp]),np.concatenate([p for t,p in dp]))
 rec['fixed_block']=fixed;rec['day_out']=dm;rec['training']=met(ix,p)
 joblib.dump(dict(scaler=sc,model=m,key=key,sensors=S[key[0]],pack=packs[key[1]],labels=labels.tolist()),P/(name+'_candidate.joblib'))
 print('FINAL',name,key,'fixed',fixed['metric'],'day',dm,'fit',rec['training'],flush=True)
np.savez_compressed(P/'training_snapshot.npz',A=a,F=F,y=y,origin=orig,day=day,kind=kind,group=g)
(P/'manifest.json').write_text(json.dumps(R,indent=2))
(P/'benchmark.json').write_text(json.dumps(dict(n=len(R),nconfig=len(keys),current=oldmet,current_preds=oldp.tolist(),frozen=frozen,selected=selected,mq8=mq,nested=nm,screen=allr,latest_order=R[-7:]),indent=2))
print('DONE',P,flush=True)
