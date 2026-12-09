#pragma once
#include "embedded_svm30_classifier.h"
#if defined(SMART_COFFEE_SVM10_LINEAR36) && SMART_COFFEE_SVM10_LINEAR36
namespace EmbeddedLinear36 {
constexpr uint8_t kFeatures=36;
class Capture {
 public:
  Capture(){reset();}
  void reset(){total_=0;bad_=false;}
  bool add(const uint16_t*,uint8_t,EmbeddedSvm30::Phase,uint8_t);
  bool complete() const{return !bad_ && total_==300;}
  bool features(float*) const;
 private:
  uint16_t purge_[3][5],base_[3];
  int32_t sum_[3][10];
  int16_t end_[3][10],change_[3][10],first_[3];
  uint16_t total_;bool bad_;
};
EmbeddedSvm30::RoastClass predict(const float*,float* margin=nullptr);
}
#endif
