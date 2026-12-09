from pathlib import Path
import joblib,numpy as np,subprocess,json
p=Path('adaptive-krr10/mq8_20261209');d=Path('tri-hybrid-ridge10');a=np.load(p/'training_snapshot.npz')
q=joblib.load(p/'mq8_candidate.joblib');X=a['F'][:,q['sensors']][:,:,q['pack']].reshape(-1,45)
z=np.clip(q['scaler'].transform(X),-8,8);s=q['model'].predict(z);s-=s.mean(1,keepdims=True);s/=np.linalg.norm(s,axis=1,keepdims=True)
rows=[]
for i,adc in enumerate(a['A']):
 raw=adc.transpose(1,2,0).reshape(300,10).astype(int)
 inp='\n'.join(' '.join(map(str,row)) for row in raw)
 r=subprocess.run([str((d/'native_krr10.exe').resolve())],input=inp,text=True,capture_output=True,check=True).stdout.split()
 score=np.array(list(map(float,r[1:])));pred=int(r[0]);expected=int(s[i].argmax())
 assert pred==expected,(i,pred,expected)
 rows.append(dict(i=i,pred=q['labels'][pred],actual=str(a['y'][i]),max_score_error=float(np.max(abs(score-s[i])))))
assert max(r['max_score_error'] for r in rows)<.001
r=subprocess.run([str((d/'native_krr10.exe').resolve())],input='0 '*2990,text=True,capture_output=True);assert r.returncode!=0
report=dict(n=len(rows),match=len(rows),max_score_error=max(r['max_score_error'] for r in rows),training_fit_correct=sum(r['pred']==r['actual'] for r in rows),rows=rows)
(d/'native_parity.json').write_text(json.dumps(report,indent=2))
print('NATIVE_PARITY',report['match'],report['n'],'max_error',report['max_score_error'],'in_sample_correct',report['training_fit_correct'])
