#pragma once
#include <stdint.h>
#include "toraja_model.h"
namespace TorajaSvm {
enum Roast : int8_t { INVALID=-1,DARK=0,LIGHT=1,MEDIUM=2 };
inline Roast predict(float value) {
 if (!(value>=0.0f && value<=32767.0f)) return INVALID;
 const float z=(value-TorajaModel::mean)/TorajaModel::scale;
 uint8_t votes[3]={0,0,0};
 const uint8_t a[3]={0,0,1}, b[3]={1,2,2};
 for(uint8_t i=0;i<3;++i) ++votes[ (TorajaModel::w[i]*z+TorajaModel::b[i]>0.0f)?a[i]:b[i] ];
 uint8_t best=0;for(uint8_t i=1;i<3;++i) if(votes[i]>votes[best]) best=i;
 return static_cast<Roast>(best);
}
class Capture {
 uint32_t sum_=0; uint16_t count_=0; bool bad_=false;
 public:
 void reset(){sum_=0;count_=0;bad_=false;}
 bool add(uint16_t adc,uint8_t cycle,bool collecting,uint8_t index){
  uint8_t pos=count_%30;
  if(bad_||count_>=300||adc>32767||cycle!=count_/30+1||collecting!=(pos>=25)||index!=(pos<25?pos+1:pos-24)){bad_=true;return false;}
  if(collecting)sum_+=adc;
  ++count_;return true;
 }
 bool complete()const{return !bad_&&count_==300;}
 float value()const{return complete()?sum_/50.0f:-1.0f;}
};
}
