#pragma once
#include "embedded_svm30_classifier.h"
#if defined(SMART_COFFEE_SVM10_TRIPLE) && SMART_COFFEE_SVM10_TRIPLE
namespace EmbeddedLda36 {
static constexpr uint8_t kChannels=9, kFeatures=36;
static constexpr uint8_t kCycles=10;
class Capture {
 public:
  Capture(){reset();}
  void reset();
  bool add(const uint16_t *adc, uint8_t cycle, EmbeddedSvm30::Phase phase, uint8_t index);
  bool complete() const {return !bad_ && total_==300;}
  bool features(float out[kFeatures]) const;
 private:
  uint16_t scratch_[kChannels][5];
  uint16_t baseline_[kChannels][kCycles];
  float mean_[kChannels][kCycles], std_[kChannels][kCycles];
  uint16_t total_;
  bool bad_;
};
EmbeddedSvm30::RoastClass predict(const float *x, float *margin=nullptr);
}
#endif
