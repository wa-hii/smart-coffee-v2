
from pathlib import Path
import tempfile,json
from rf500_pi_persistent_listener import PersistentHandler,BUILD_ID
from pi_svm10_capture import BUILD,KRR_BUILD,ADAPT_BUILD,WAVEFIX_BUILD,TRI_BUILD,ADC
from pi_labeled_take_data import LabeledTakeRecorder
def forbid(*a,**k):raise AssertionError('unexpected host prediction')
def frame(i):
 t=i%30
 return dict(cycle=i//30+1,phase='purging' if t<25 else 'collecting',sample_idx=t+1 if t<25 else t-24,timestamp=1000*(i+1),temperature_c=30,humidity_rh=60,**{k:14000+t for k in ADC})
with tempfile.TemporaryDirectory() as d:
 h=PersistentHandler(predictor=forbid,archive_dir=Path(d)/'rf',take_data_dir=Path(d)/'take')
 def run(build,result,expected):
  st=dict(event='ACQ_START',mode='ai_test',fw_build_id=build,cycles_total=10,purge_s=25,collect_s=5,total_samples_expected=300,ai_session_token='ABCDEF12')
  for obj in [st,*[frame(i) for i in range(300)],dict(event='ACQ_COMPLETE',cycles=10,total_samples=300),result]:
   cmd,status=h.receive(json.dumps(obj).encode());assert cmd is None
  assert status['status']==expected,status
  if expected=='SVM10_COMPLETE':
   m=json.loads((h.svm.path/'manifest.json').read_text());assert m['firmware_build_id']==build and m['actual_roast'] is None
   assert len((h.svm.path/'adc.csv').read_text().splitlines())==301
  else:assert not (h.svm.path/'adc.csv').exists()
 s=dict(event='TOR_TGS822_SVM_RESULT',samples=300,origin_assumed='TOR',roast='medium',mean_collecting=14027)
 k=dict(event='TOR_KRR10_RESULT',samples=300,origin_assumed='TOR',roast='dark',scores=[-.408248,-.408248,.816497],confidence=None)
 a=dict(k,event='ADAPTIVE_KRR10_RESULT',origin_assumed='TOR_MING')
 run(BUILD,s,'SVM10_COMPLETE');run(KRR_BUILD,k,'SVM10_COMPLETE');run(ADAPT_BUILD,a,'SVM10_COMPLETE')
 run(ADAPT_BUILD,dict(a,roast='N/A',scores=None),'SVM10_COMPLETE')
 run(ADAPT_BUILD,dict(a,roast='medium'),'SVM10_INCOMPLETE');run(ADAPT_BUILD,k,'SVM10_INCOMPLETE')
 run(WAVEFIX_BUILD,a,'SVM10_COMPLETE');run(WAVEFIX_BUILD,dict(a,roast='N/A',scores=None),'SVM10_COMPLETE');run(WAVEFIX_BUILD,k,'SVM10_INCOMPLETE')
 t=dict(a,event='TRI_RIDGE10_RESULT')
 run(TRI_BUILD,t,'SVM10_COMPLETE');run(TRI_BUILD,dict(t,roast='N/A',scores=None),'SVM10_COMPLETE');run(TRI_BUILD,a,'SVM10_INCOMPLETE');run(WAVEFIX_BUILD,t,'SVM10_INCOMPLETE')
 for b in [BUILD_ID,BUILD,KRR_BUILD,ADAPT_BUILD,WAVEFIX_BUILD,TRI_BUILD]:
  st=dict(event='ACQ_START',mode='labeled_data',fw_build_id=b,cycles_total=30,purge_s=25,collect_s=5,total_samples_expected=900,sample_id='M-TOR',origin_code='TOR',roast_level='medium',batch_id='B99',filename='M-TOR_B99.csv')
  r=LabeledTakeRecorder(Path(d)/('take_'+b));r.start(st)
  for i in range(900):assert r.receive(json.dumps(frame(i)).encode())['status']=='LABELED_SAMPLE_ACCEPTED'
  assert r.receive(json.dumps(dict(event='ACQ_COMPLETE',cycles=30,total_samples=900)).encode())['status']=='LABELED_CSV_SAVED_900_VALID'
 print('PASS all 5 AI builds, N/A, wrong model/label rejection, 6 Take Data builds, zero UART TX')
