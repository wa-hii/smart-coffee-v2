from pathlib import Path
import shutil,hashlib,joblib,numpy as np,json
p=Path('adaptive-krr10/mq8_20261209');src=Path('adaptive-krr10-wavefix');dest=Path('tri-hybrid-ridge10')
assert not dest.exists()
obj=joblib.load(p/'mq8_candidate.joblib');m=obj['model'];sc=obj['scaler']
assert tuple(obj['key'])==('822_2611_MQ8','hybrid','ridge',12.) and obj['sensors']==[0,3,7] and obj['pack']==list(range(15)) and obj['labels']==['L','M','D']
def fmt(v):
 s=format(float(v),'.9g')
 return s+('f' if '.' in s or 'e' in s else '.0f')
def arr(name,x):
 a=np.asarray(x,np.float32).ravel();assert np.isfinite(a).all()
 return 'static const float '+name+'['+str(len(a))+'] TR_FLASH = {\n'+',\n'.join(', '.join(fmt(v) for v in a[i:i+12]) for i in range(0,len(a),12))+'\n};\n'
hdr='#pragma once\n#ifdef __AVR__\n#include <avr/pgmspace.h>\n#define TR_FLASH PROGMEM\n#else\n#define TR_FLASH\n#endif\nnamespace TorRidgeModel {\n'+arr('mu',sc.mean_)+arr('sd',sc.scale_)+arr('W',m.coef_)+arr('bias',m.intercept_)+'}\n#undef TR_FLASH\n'
text=(src/'src/main.cpp').read_text(encoding='utf8')
def rep(old,new):
 global text
 assert text.count(old)==1,(old,text.count(old))
 text=text.replace(old,new)
rep('adaptive-krr10-tor-ming-wavefix-20261209','tri-hybrid-ridge10-tor-ming-20261209')
rep('ADAPTIVE_KRR10_RESULT','TRI_RIDGE10_RESULT')
rep('"ADAPT KRR10"','"TRI RIDGE10"')
rep('"ADAPT-KRR10"','"TRI-RIDGE10"')
rep('nextion.text("tPi", "KRR10")','nextion.text("tPi", "RIDGE10")')
rep('"T-%04u AKR %s"','"T-%04u 3R %s"')
cap=Path('tor-ridge10-hybrid/src/kernel_ridge_capture.h').read_text()
for a,b in [('raw_[7][30]','raw_[3][30]'),('105','45'),('s<7','s<3'),('const uint8_t ch[7]={0,3,4,6,7,8,9};','const uint8_t ch[3]={0,3,7};'),('j<7','j<3'),('scores[c]=0;if(!complete())','scores[c]=0;\n  if(!complete())')]:
 assert a in cap,a;cap=cap.replace(a,b)
dest.mkdir()
for d in ('src','lib','include'):shutil.copytree(src/d,dest/d)
(dest/'src/main.cpp').write_text(text,encoding='utf8')
(dest/'src/kernel_ridge_model.h').write_text(hdr,encoding='ascii')
(dest/'src/kernel_ridge_capture.h').write_text(cap,encoding='ascii')
(dest/'platformio.ini').write_text((src/'platformio.ini').read_text().replace('[env:adaptive_krr10_wavefix]','[env:tri_ridge10]'))
shutil.copy2(src/'native_krr10.cpp',dest/'native_krr10.cpp')
for f in ['benchmark.json','manifest.json','mq8_candidate.joblib']:shutil.copy2(p/f,dest/f)
for f in ['sensor.cpp','actuator.cpp','acquisition_timing.h','nextion_v7_contract.h','nextion_transport.cpp']:
 assert (dest/'src'/f).read_bytes()==(src/'src'/f).read_bytes()
print('EXPORTED',dest, 'wavefix and timing preserved',flush=True)
