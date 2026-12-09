#include "embedded_lda36_toraja.h"
#if defined(SMART_COFFEE_SVM10_TRIPLE) && SMART_COFFEE_SVM10_TRIPLE
#include "../private/svm10_relabel_20261201/robust_pipeline_20261203/lda36_avr_model.h"
#include <math.h>
namespace EmbeddedLda36 {
namespace {
template<class T> float median(const T *v, uint8_t n) {
  T a[10];
  for(uint8_t i=0;i<n;++i){ T x=v[i]; uint8_t j=i; while(j && a[j-1]>x){a[j]=a[j-1];--j;} a[j]=x; }
  return n%2 ? float(a[n/2]) : (float(a[n/2-1])+float(a[n/2]))*.5f;
}
float load(const float *p){
#ifdef __AVR__
  return pgm_read_float(p);
#else
  return *p;
#endif
}
}
void Capture::reset(){ total_=0;bad_=false; }
bool Capture::add(const uint16_t *adc, uint8_t cycle, EmbeddedSvm30::Phase phase, uint8_t index){
  const uint8_t pos=total_%30, cy=total_/30;
  const bool purge=pos<25;
  if(bad_ || !adc || total_>=300 || cycle!=cy+1 || phase!=(purge?EmbeddedSvm30::PURGING:EmbeddedSvm30::COLLECTING) || index!=(purge?pos+1:pos-24)){bad_=true;return false;}
  for(uint8_t s=0;s<kChannels;++s){
    const uint16_t v=adc[s<7?s:s+1];
    if(v>32767){bad_=true;return false;}
    if(purge){ if(pos>=20) scratch_[s][pos-20]=v; if(pos==24) baseline_[s][cy]=uint16_t(median(scratch_[s],5)); }
    else {
      scratch_[s][pos-25]=v;
      if(pos==29){
        uint32_t sum=0; for(uint8_t i=0;i<5;++i) sum+=scratch_[s][i];
        const float m=float(sum)/5.f; float ss=0; for(uint8_t i=0;i<5;++i){float d=float(scratch_[s][i])-m;ss+=d*d;}
        mean_[s][cy]=m;std_[s][cy]=sqrtf(ss/5.f);
      }
    }
  }
  ++total_;return true;
}
bool Capture::features(float *out) const{
  if(!out || !complete())return false;
  for(uint8_t s=0;s<kChannels;++s){
    out[4*s]=median(baseline_[s],10);out[4*s+1]=median(mean_[s],10);out[4*s+2]=median(std_[s],10);
    out[4*s+3]=float(baseline_[s][9])-float(baseline_[s][0]);
  }
  return true;
}
EmbeddedSvm30::RoastClass predict(const float *x,float *margin){
  if(!x)return EmbeddedSvm30::INVALID;
  float scores[3];
  for(uint8_t k=0;k<3;++k){float v=load(&Lda36Model::bias[k]);for(uint8_t i=0;i<kFeatures;++i){if(!isfinite(x[i]))return EmbeddedSvm30::INVALID;v+=x[i]*load(&Lda36Model::weights[k][i]);}if(!isfinite(v))return EmbeddedSvm30::INVALID;scores[k]=v;}
  uint8_t best=0;for(uint8_t k=1;k<3;++k)if(scores[k]>scores[best])best=k;
  if(margin){float second=-INFINITY;for(uint8_t k=0;k<3;++k)if(k!=best && scores[k]>second)second=scores[k];*margin=scores[best]-second;}
  return static_cast<EmbeddedSvm30::RoastClass>(best);
}
}
#endif
