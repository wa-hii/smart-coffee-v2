#include "embedded_svm30_classifier.h"
#if defined(SMART_COFFEE_SVM10_DUAL_TORAJA) && SMART_COFFEE_SVM10_DUAL_TORAJA
#if !SMART_COFFEE_SVM10_3S_RETRAINED || EMBEDDED_SVM_CYCLES != 10
#error "Dual profile requires 10-cycle no-MQ8 global model"
#endif
#include "../private/svm10_dual_toraja_20261203/toraja_model.h"
#include <math.h>
namespace EmbeddedSvm30 {
namespace {
namespace T = TorajaSvmParameters;
#ifdef __AVR__
float ff(const float *p) { return pgm_read_float(p); }
uint8_t fb(const uint8_t *p) { return pgm_read_byte(p); }
#else
float ff(const float *p) { return *p; }
uint8_t fb(const uint8_t *p) { return *p; }
#endif
}
RoastClass Classifier::predictToraja(const float raw[kNumFeatures]) {
  static_assert(T::kFeatures==24 && T::kSV<=26,"TOR model dimensions");
  if (!raw) return INVALID;
  float scaled[T::kFeatures];
  for (uint8_t i=0;i<T::kFeatures;++i) {
    const uint8_t index=fb(&T::kFeatureIndices[i]);
    if(index>=kNumFeatures) return INVALID;
    const float scale=ff(&T::kScale[i]);
    if(!isfinite(raw[index]) || !isfinite(scale) || scale<=0) return INVALID;
    scaled[i]=(raw[index]-ff(&T::kMean[i]))/scale;
    if(!isfinite(scaled[i]) || fabsf(scaled[i])>1000000.0f) return INVALID;
  }
  float kernel[T::kSV];
  for(uint8_t sv=0;sv<T::kSV;++sv){
    float squared=0;
    for(uint8_t i=0;i<T::kFeatures;++i){
      const float d=scaled[i]-ff(&T::kSVectors[uint16_t(sv)*T::kFeatures+i]);
      squared+=d*d;
    }
    kernel[sv]=expf(-T::kGamma*squared);
    if(!isfinite(squared) || !isfinite(kernel[sv])) return INVALID;
  }
  uint8_t start[3]={0,0,0},votes[3]={0,0,0},pair=0;
  for(uint8_t i=1;i<3;++i) start[i]=start[i-1]+fb(&T::kNSupport[i-1]);
  if(uint16_t(start[2])+fb(&T::kNSupport[2])!=T::kSV) return INVALID;
  for(uint8_t i=0;i<3;++i)for(uint8_t j=i+1;j<3;++j){
    float score=0;
    for(uint8_t k=0;k<fb(&T::kNSupport[i]);++k){
      const uint8_t sv=start[i]+k;
      score+=ff(&T::kDualCoef[uint16_t(j-1)*T::kSV+sv])*kernel[sv];
    }
    for(uint8_t k=0;k<fb(&T::kNSupport[j]);++k){
      const uint8_t sv=start[j]+k;
      score+=ff(&T::kDualCoef[uint16_t(i)*T::kSV+sv])*kernel[sv];
    }
    score+=ff(&T::kIntercept[pair++]);
    if(!isfinite(score)) return INVALID;
    ++votes[score>0?i:j];
  }
  uint8_t best=0;
  for(uint8_t i=1;i<3;++i) if(votes[i]>votes[best]) best=i;
  return static_cast<RoastClass>(best);
}
}
#endif
