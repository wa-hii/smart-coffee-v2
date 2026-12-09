// Nextion NX4827T043_011 V7 pTestRun waveform contract.
// Pure C++11 to permit host-side replay without an Arduino or running valve.
#pragma once

#include <stdint.h>

namespace NextionV7 {
// pTestRun is page 6, and waveform "s0" has component ID 10 and 4 channels.
// Traces are raw ADC scaled for visualization, NOT SVM class probabilities.
static constexpr uint8_t kTestRunWaveformComponent = 10;
static constexpr uint8_t kWaveformChannels = 4;
// Four channels correspond exactly to the sensors used in SVM30 features.
// ch0 TGS822, ch1 TGS2602, ch2 TGS816, ch3 MQ8.
static constexpr uint8_t kWaveformSensorIndices[kWaveformChannels] = {0, 6, 9, 7};
static constexpr uint8_t kStatusSlots = 8;

// ADS1115 readings are bounded to 0..32767 for this visualization only.
// The model accumulator ALWAYS receives the original, unscaled ADC readings.
inline uint8_t waveformPoint(uint16_t adc) {
  return static_cast<uint8_t>((adc > 32767u ? 32767u : adc) >> 7);
}
// pDataRun: s0, page 3, component 11, 4 traces, 216 x 79 px.
// Display-only scaling to the chart height. Fixed full-scale ADC range.
static constexpr uint8_t kDataRunWaveformComponent = 11;
static constexpr uint8_t kDataRunWaveformHeight = 79;
inline uint8_t dataWaveformPoint(uint16_t adc) {
  const uint32_t v = adc > 32767u ? 32767u : adc;
  return static_cast<uint8_t>((v * (kDataRunWaveformHeight - 1u) + 16383u) / 32767u);
}
class DataWaveQueue {
  uint8_t points_[kWaveformChannels] = {};
  uint8_t pending_ = 0;
  uint8_t tick_ = 0;
public:
  void reset() { pending_ = 0; tick_ = 0; }
  bool waveTick() { return (tick_++ & 1u) == 0; }
  void cache(const uint16_t* adc, uint8_t valid) {
    if (!adc) { pending_=0; return; }
    pending_ = valid & 0x0F;
    for (uint8_t ch=0; ch<kWaveformChannels; ++ch)
      points_[ch] = dataWaveformPoint(adc[kWaveformSensorIndices[ch]]);
  }
  bool peek(uint8_t& channel, uint8_t& point) const {
    for (uint8_t ch=0; ch<kWaveformChannels; ++ch)
      if (pending_ & (1u << ch)) { channel=ch; point=points_[ch]; return true; }
    return false;
  }
  void sent(uint8_t channel) { if(channel<kWaveformChannels) pending_ &= static_cast<uint8_t>(~(1u<<channel)); }
};
}  // namespace NextionV7
