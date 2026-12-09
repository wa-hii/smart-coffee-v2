#include "embedded_linear36_toraja.h"
#if defined(SMART_COFFEE_SVM10_LINEAR36) && SMART_COFFEE_SVM10_LINEAR36
#include "../private/svm10_relabel_20261201/robust_pipeline_20261203/linear36_avr_model.h"
#include <math.h>
namespace EmbeddedLinear36 {
namespace {
template<class T> float med(const T* v,uint8_t n){T a[10];for(uint8_t i=0;i<n;++i){T x=v[i];uint8_t j=i;while(j&&a[j-1]>x){a[j]=a[j-1];--j;}a[j]=x;}return n%2?float(a[n/2]):(float(a[n/2-1])+float(a[n/2]))*.5f;}
float rd(const float*p){
#ifdef __AVR__
return pgm_read_float(p);
#else
return *p;
#endif
}
float trend(const float*v){return ((v[7]+v[8]+v[9])-(v[0]+v[1]+v[2]))/3.f;}
float sd(const float*v){float m=0,ss=0;for(uint8_t i=0;i<10;++i)m+=v[i];m/=10.f;for(uint8_t i=0;i<10;++i){float d=v[i]-m;ss+=d*d;}return sqrtf(ss/10.f);}
}
bool Capture::add(const uint16_t*a,uint8_t cycle,EmbeddedSvm30::Phase phase,uint8_t index){
 const uint8_t pos=total_%30,cy=total_/30;const bool pur=pos<25;
 if(bad_||!a||total_>=300||cycle!=cy+1||phase!=(pur?EmbeddedSvm30::PURGING:EmbeddedSvm30::COLLECTING)||index!=(pur?pos+1:pos-24)){bad_=true;return false;}
 const uint8_t ix[3]={0,6,9};
 for(uint8_t s=0;s<3;++s){uint16_t v=a[ix[s]];if(v>32767){bad_=true;return false;}
 if(pur){if(pos>=20)purge_[s][pos-20]=v;if(pos==24)base_[s]=uint16_t(med(purge_[s],5));}
 else{int32_t z=int32_t(v)-base_[s];if(pos==25){sum_[s][cy]=0;first_[s]=int16_t(z);}sum_[s][cy]+=z;if(pos==29){end_[s][cy]=int16_t(z);change_[s][cy]=int16_t(z-first_[s]);}}
 }++total_;return true;
}
bool Capture::features(float*out)const{
 if(!out||!complete())return false;
 for(uint8_t s=0;s<3;++s){float m[10],ab[10],n[10];uint8_t lo=0,hi=0;for(uint8_t i=0;i<10;++i){m[i]=float(sum_[s][i])/5.f;ab[i]=fabsf(m[i]);if(sum_[s][i]<sum_[s][lo])lo=i;if(sum_[s][i]>sum_[s][hi])hi=i;}float scale=med(ab,10);if(scale<1.f)scale=1.f;for(uint8_t i=0;i<10;++i)n[i]=m[i]/scale;float*f=out+12*s;f[0]=med(m,10);f[1]=med(end_[s],10);f[2]=med(change_[s],10);f[3]=sd(m);f[4]=trend(m);f[5]=sd(n);f[6]=trend(n);f[7]=n[0];f[8]=n[hi];f[9]=float(lo)/9.f;f[10]=float(hi)/9.f;f[11]=f[2]/scale;}
 return true;
}
EmbeddedSvm30::RoastClass predict(const float*x,float*margin){
 if(!x)return EmbeddedSvm30::INVALID;uint8_t votes[3]={0,0,0},pair=0;float minabs=INFINITY;
 for(uint8_t i=0;i<3;++i)for(uint8_t j=i+1;j<3;++j){float v=rd(&Linear36Model::bias[pair]);for(uint8_t k=0;k<36;++k){if(!isfinite(x[k]))return EmbeddedSvm30::INVALID;v+=((x[k]-rd(&Linear36Model::mean[k]))/rd(&Linear36Model::scale[k]))*rd(&Linear36Model::weights[pair][k]);}if(!isfinite(v))return EmbeddedSvm30::INVALID;if(v>0)++votes[i];else ++votes[j];if(fabsf(v)<minabs)minabs=fabsf(v);++pair;}
 uint8_t best=0;for(uint8_t i=1;i<3;++i)if(votes[i]>votes[best])best=i;if(margin)*margin=minabs;return static_cast<EmbeddedSvm30::RoastClass>(best);
}
}
#endif
