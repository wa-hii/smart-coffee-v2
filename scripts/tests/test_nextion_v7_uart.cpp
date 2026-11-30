#include <cassert>
#include <cstdio>
#include <string>
#include "nextion_transport.h"
#include "nextion_v7_contract.h"

static std::string lastEvent;
static void onEvent(const char *value) { lastEvent = value ? value : ""; }

int main() {
  HardwareSerial uart;
  NextionTransport nextion(uart);
  nextion.begin(9600);
  assert(uart.baud() == 9600);
  assert(NextionV7::kTestRunWaveformComponent == 10);
  assert(NextionV7::kWaveformChannels == 4);
  assert(NextionV7::kWaveformSensorIndices[0] == 0);
  assert(NextionV7::kWaveformSensorIndices[1] == 6);
  assert(NextionV7::kWaveformSensorIndices[2] == 9);
  assert(NextionV7::kWaveformSensorIndices[3] == 7);
  assert(NextionV7::kStatusSlots == 8);
  assert(NextionV7::waveformPoint(0) == 0);
  assert(NextionV7::waveformPoint(127) == 0);
  assert(NextionV7::waveformPoint(128) == 1);
  assert(NextionV7::waveformPoint(16384) == 128);
  assert(NextionV7::waveformPoint(32767) == 255);
  assert(NextionV7::waveformPoint(65535) == 255);

  uart.setAvailableForWrite(17);
  assert(!nextion.tryWaveformPoint(10, 0, 255));
  assert(uart.sent().empty());  // Never send a partial Nextion command.
  uart.setAvailableForWrite(18);
  assert(nextion.tryWaveformPoint(10, 0, 255));
  assert(uart.sent() == std::string("add 10,0,255\xff\xff\xff", 15));
  uart.clear();
  nextion.command("cle 10,255");
  assert(uart.sent() == std::string("cle 10,255\xff\xff\xff", 13));
  uart.clear();

  // 900 synthetic ADC frames x four channels exercise bounds/framing.
  // This does not generate a physical SVM test or activate a valve.
  for (int i = 0; i < 900; ++i) {
    for (uint8_t channel = 0; channel < 4; ++channel) {
      uint16_t adc = static_cast<uint16_t>(((i + channel) * 109) % 40000);
      uint8_t mapped = NextionV7::waveformPoint(adc);
      assert(nextion.tryWaveformPoint(10, channel, mapped));
    }
  }
  const std::string frames = uart.sent();
  assert(frames.find("add 10,0,") == 0);
  int terminators = 0;
  for (size_t i = 0; i + 2 < frames.size(); ++i) {
    if (static_cast<unsigned char>(frames[i]) == 255 &&
        static_cast<unsigned char>(frames[i+1]) == 255 &&
        static_cast<unsigned char>(frames[i+2]) == 255) {
      ++terminators;
      i += 2;
    }
  }
  assert(terminators == 3600);
  uart.clear();

  uart.feed("EVT:AI_START\r\n");
  nextion.poll(onEvent);
  assert(lastEvent == "EVT:AI_START");
  lastEvent.clear();
  uart.feed(uint8_t(0x88));
  uart.feed(uint8_t(0xFF));
  uart.feed(uint8_t(0xFF));
  uart.feed(uint8_t(0xFF));
  nextion.poll(onEvent);
  assert(lastEvent == "EVT:HMI_READY");

  // Progress and status also require a free TX FIFO.
  uart.clear();
  uart.setAvailableForWrite(0);
  assert(!nextion.tryProgress("jAI", 34));
  assert(!nextion.tryText("tEta", "EST. REMAINING 10:00"));
  assert(uart.sent().empty());
  uart.setAvailableForWrite(64);
  assert(nextion.tryProgress("jAI", 34));
  assert(nextion.tryText("tEta", "EST. REMAINING 10:00"));
  assert(uart.sent().find("jAI.val=34") == 0);

  std::puts("NEXTION_V7_UART_SIM_PASS waveform=4x900 points, FIFO drop, "
            "9600 baud, progress, EVT:AI_START, HMI_READY");
  return 0;
}
