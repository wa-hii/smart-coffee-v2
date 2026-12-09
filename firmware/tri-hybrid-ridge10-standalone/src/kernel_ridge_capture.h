#pragma once
#include <stdint.h>
#include <math.h>
#include "kernel_ridge_model.h"
namespace KernelRidge {
#ifdef __AVR__
#define TR_READ(a,i) pgm_read_float_far(pgm_get_far_address(TorRidgeModel::a)+4UL*(uint32_t)(i))
#else
#define TR_READ(a,i) TorRidgeModel::a[(i)]
#endif
class Capture {
 uint16_t raw_[3][30];
 float sum_[45]={};
 uint16_t count_=0;bool bad_=false;
 static uint16_t med5(const uint16_t *p) {
  uint16_t q[5];for(uint8_t i=0;i<5;++i){uint16_t v=p[i];uint8_t j=i;while(j&&q[j-1]>v){q[j]=q[j-1];--j;}q[j]=v;}return q[2];
 }
 void cycle(){
  for(uint8_t s=0;s<3;++s){
   const uint16_t b=med5(raw_[s]+20);const float den=b?float(b):1.0f;
   uint16_t amp=1;for(uint8_t t=0;t<30;++t){int32_t delta=(int32_t)raw_[s][t]-b;uint16_t mag=(uint16_t)(delta<0?-delta:delta);if(mag>amp)amp=mag;}
   float *f=sum_+15*s;uint32_t v=0;for(uint8_t t=25;t<30;++t)v+=raw_[s][t];
   const float collect=float(v)/5.0f,dc=collect-float(b);
   f[0]+=b;f[1]+=collect;f[2]+=dc;f[3]+=dc/den;f[12]+=dc/float(amp);
   for(uint8_t k=0;k<4;++k){v=0;for(uint8_t t=5*k;t<5*k+5;++t)v+=raw_[s][t];float d=float(v)/5.0f-float(b);f[4+k]+=d/den;f[8+k]+=d/float(amp);}
   float slope=float(raw_[s][29])-float(raw_[s][25]);f[13]+=slope/den;f[14]+=slope/float(amp);
  }
 }
 public:
 void reset(){count_=0;bad_=false;for(uint8_t j=0;j<45;++j)sum_[j]=0;}
 bool complete()const{return !bad_&&count_==300;}
 bool add(const uint16_t *adc,uint8_t c,bool collecting,uint8_t index){
  uint8_t t=count_%30;
  if(bad_||count_>=300||!adc||c!=count_/30+1||collecting!=(t>=25)||index!=(t<25?t+1:t-24)){bad_=true;return false;}
  for(uint8_t j=0;j<10;++j)if(adc[j]>32767){bad_=true;return false;}
  const uint8_t ch[3]={0,3,7};
  for(uint8_t j=0;j<3;++j)raw_[j][t]=adc[ch[j]];
  if(t==29&&c>=2)cycle();
  ++count_;return true;
 }
 float feature(uint8_t j)const{return sum_[j]/9.0f;}
 int8_t predict(float scores[3])const{
  for(uint8_t c=0;c<3;++c)scores[c]=0;
  if(!complete())return -1;
  for(uint8_t c=0;c<3;++c)scores[c]=TR_READ(bias,c);
  for(uint8_t j=0;j<45;++j){float z=(feature(j)-TR_READ(mu,j))/TR_READ(sd,j);if(!isfinite(z))return -1;z=z>8?8:z<-8?-8:z;for(uint8_t c=0;c<3;++c)scores[c]+=TR_READ(W,(uint16_t)c*45+j)*z;}
  float mean=(scores[0]+scores[1]+scores[2])/3.0f,norm=0;
  for(uint8_t c=0;c<3;++c){scores[c]-=mean;norm+=scores[c]*scores[c];}
  norm=sqrtf(norm);if(!isfinite(norm)||norm<=1e-12f)return -1;
  for(uint8_t c=0;c<3;++c)scores[c]/=norm;
  int8_t best=0;for(uint8_t c=1;c<3;++c)if(scores[c]>scores[best])best=c;
  for(uint8_t c=0;c<3;++c)if(c!=best&&fabsf(scores[best]-scores[c])<=1e-6f)return -1;
  return best;
 }
};
#undef TR_READ
}
