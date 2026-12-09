"""Passive SVM10 capture, independent of RF host inference. Never sends UART commands."""
from pathlib import Path
from datetime import datetime, timezone
import csv,json,math,os,re,time,uuid
BUILD='toraja-tgs822-svm10-20261207'
KRR_BUILD='toraja-krr10-relative-20261208'
ADAPT_BUILD='adaptive-krr10-tor-ming-20261208'
WAVEFIX_BUILD='adaptive-krr10-tor-ming-wavefix-20261209'
TRI_BUILD='tri-hybrid-ridge10-tor-ming-20261209'
BUILDS=(BUILD,KRR_BUILD,ADAPT_BUILD,WAVEFIX_BUILD,TRI_BUILD)
ADC=['adc_'+x for x in 'tgs822 mq135 mq3 tgs2611 tgs2620 tgs2600 tgs2602 mq8 tgs813 tgs816'.split()]
FIELDS=['host_timestamp','timestamp','run_id','phase','sample_idx',*ADC,'temperature','humidity']
def stamp(): return datetime.now(timezone.utc).isoformat()
def info_write(path, info):
    temp=path.with_suffix('.tmp')
    with temp.open('w',encoding='utf8') as f:
        json.dump(info,f,indent=2); f.write('\n'); f.flush(); os.fsync(f.fileno())
    temp.replace(path)
class Capture:
    def __init__(self,root):
        self.root=Path(root); self.root.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.active=False
        # A previous interrupted run stays separate, never marked complete.
        for p in self.root.glob('*/manifest.json'):
            m=json.loads(p.read_text())
            if m.get('status')=='CAPTURING':
                m.update(status='INCOMPLETE',reason='receiver_restarted',samples=None)
                info_write(p,m)
    def start(self,obj):
        if self.active:self.abort('new_start')
        token=obj.get('ai_session_token')
        if not (obj.get('fw_build_id') in BUILDS and obj.get('mode')=='ai_test' and obj.get('cycles_total')==10 and obj.get('purge_s')==25 and obj.get('collect_s')==5 and obj.get('total_samples_expected')==300 and isinstance(token,str) and re.fullmatch('[0-9A-Fa-f]{8}',token)):
            return {'status':'SVM10_START_REJECTED'}
        name=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')+'_'+token+'_'+uuid.uuid4().hex[:6]
        self.path=self.root/name;self.path.mkdir(mode=0o700)
        self.meta=dict(status='CAPTURING',firmware_build_id=obj["fw_build_id"],session_token=token,started_utc=stamp(),origin_assumed='TOR_MING' if obj['fw_build_id'] in (ADAPT_BUILD,WAVEFIX_BUILD,TRI_BUILD) else 'TOR',actual_roast=None,actual_origin=None,roast_predicted=None,samples=0,expected_samples=300)
        self.csvfile=(self.path/'adc.partial.csv').open('x',newline='',encoding='utf8')
        self.rawfile=(self.path/'serial.ndjson').open('x',encoding='utf8')
        self.writer=csv.DictWriter(self.csvfile,fieldnames=FIELDS);self.writer.writeheader()
        self.rows=0;self.last_ts=-1;self.sum=0;self.complete_event=False;self.active=True;self.last_activity=time.monotonic();self.paused=False
        info_write(self.path/'manifest.json',self.meta)
        self.log(obj)
        return {'status':'SVM10_CAPTURE_STARTED','path':str(self.path)}
    def log(self,obj):
        self.rawfile.write(json.dumps({'host_timestamp':stamp(),'frame':obj},allow_nan=False)+'\n')
        self.rawfile.flush()
    def finish(self,status,reason=None):
        self.csvfile.flush();os.fsync(self.csvfile.fileno());self.csvfile.close()
        self.rawfile.flush();os.fsync(self.rawfile.fileno());self.rawfile.close()
        if status=='COMPLETE':(self.path/'adc.partial.csv').rename(self.path/'adc.csv')
        self.meta.update(status=status,reason=reason,samples=self.rows,finished_utc=stamp())
        info_write(self.path/'manifest.json',self.meta);self.active=False
        return {'status':'SVM10_'+status,'rows':self.rows,'path':str(self.path)}
    def abort(self,reason):
        return self.finish('INCOMPLETE',reason) if self.active else None
    def receive(self,obj):
        self.last_activity=time.monotonic()
        try:
            self.log(obj)
            e=obj.get('event')
            if e in ('FW_HELLO','ACQ_STOP','ACQ_TIMING_FAULT','AI_RESULT_UNAVAILABLE'):return self.abort(e)
            if e=='ACQ_PAUSE':self.paused=True;return {'status':'SVM10_PAUSED'}
            if e=='ACQ_RESUME':self.paused=False;return {'status':'SVM10_RESUMED'}
            if e=='PHASE_CHANGE':return {'status':'SVM10_PHASE'}
            if e=='ACQ_COMPLETE':
                if self.complete_event or self.rows!=300 or obj.get('cycles')!=10 or obj.get('total_samples')!=300:return self.abort('invalid_completion')
                self.complete_event=True;return {'status':'SVM10_WAIT_RESULT'}
            if e in ('TOR_KRR10_RESULT','ADAPTIVE_KRR10_RESULT','TRI_RIDGE10_RESULT'):
                pred=obj.get('roast'); scores=obj.get('scores')
                expected_builds,expected_origin={'TOR_KRR10_RESULT':((KRR_BUILD,),'TOR'),'ADAPTIVE_KRR10_RESULT':((ADAPT_BUILD,WAVEFIX_BUILD),'TOR_MING'),'TRI_RIDGE10_RESULT':((TRI_BUILD,),'TOR_MING')}[e]
                if self.meta['firmware_build_id'] not in expected_builds or not self.complete_event or obj.get('samples')!=300 or obj.get('origin_assumed')!=expected_origin or obj.get('confidence','missing') is not None:return self.abort('krr_result_contract_mismatch')
                if pred=='N/A':
                    if scores is not None:return self.abort('krr_invalid_scores')
                elif pred not in ('light','medium','dark') or not isinstance(scores,list) or len(scores)!=3 or any(type(v) not in (float,int) or not math.isfinite(v) or abs(v)>1.00001 for v in scores):return self.abort('krr_invalid_scores')
                elif abs(sum(scores))>0.00001 or abs(sum(v*v for v in scores)-1)>0.00002 or ('light','medium','dark')[max(range(3),key=lambda i:scores[i])]!=pred:return self.abort('krr_score_label_mismatch')
                self.meta.update(roast_predicted=pred,scores=scores,confidence=None,model={'TOR_KRR10_RESULT':'kernel_ridge_tor','ADAPTIVE_KRR10_RESULT':'adaptive_kernel_ridge_tor_ming','TRI_RIDGE10_RESULT':'tri_hybrid_ridge10_tor_ming'}[e],origin_assumed=expected_origin)
                return self.finish('COMPLETE')
            if e=='TOR_TGS822_SVM_RESULT':
                if self.meta['firmware_build_id']!=BUILD:return self.abort('wrong_model_result')
                pred=obj.get('roast');v=obj.get('mean_collecting')
                if not self.complete_event or obj.get('samples')!=300 or obj.get('origin_assumed')!='TOR' or pred not in ('light','medium','dark','N/A') or type(v) not in (int,float) or not math.isfinite(v) or abs(v-self.sum/50)>0.06:return self.abort('result_contract_mismatch')
                self.meta.update(roast_predicted=pred,mean_collecting=v,confidence=None)
                return self.finish('COMPLETE')
            if e is not None:return self.abort('unexpected_event:'+str(e))
            i=self.rows;pos=i%30;phase='purging' if pos<25 else 'collecting'
            if self.complete_event or i>=300 or (obj.get('cycle'),obj.get('phase'),obj.get('sample_idx'))!=(i//30+1,phase,pos+1 if pos<25 else pos-24):return self.abort('sequence_mismatch')
            ts=obj.get('timestamp')
            if type(ts) is not int or not self.last_ts<ts<=0xffffffff:return self.abort('timestamp_invalid')
            vals={k:obj.get(k) for k in ADC}
            if any(type(v) is not int or not 0<=v<=32767 for v in vals.values()):return self.abort('adc_invalid')
            t=obj.get('temperature_c');h=obj.get('humidity_rh')
            if any(v is not None and (type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi) for v,lo,hi in [(t,-60,125),(h,0,100)]):return self.abort('environment_invalid')
            self.writer.writerow(dict(host_timestamp=stamp(),timestamp=ts,run_id=i//30+1,phase=phase,sample_idx=obj['sample_idx'],temperature=t,humidity=h,**vals))
            self.csvfile.flush();os.fsync(self.csvfile.fileno());self.last_ts=ts;self.rows+=1
            if phase=='collecting':self.sum+=vals['adc_tgs822']
            return {'status':'SVM10_SAMPLE','rows':self.rows}
        except (ValueError,TypeError,KeyError,UnicodeError) as exc:return self.abort(str(exc))
    def timeout(self,now):
        if self.active and now-self.last_activity>(1800 if self.paused else 12):return self.abort('serial_idle_timeout')
