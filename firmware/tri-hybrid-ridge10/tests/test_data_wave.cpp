#include <cassert>
#include <cstdio>
#include <string>
#include "nextion_transport.h"
#include "nextion_v7_contract.h"
int main(){
 using namespace NextionV7;
 HardwareSerial uart;NextionTransport n(uart);n.begin(9600);
 DataWaveQueue q;uint16_t adc[10]={};
 assert(dataWaveformPoint(0)==0 && dataWaveformPoint(32767)==78 && dataWaveformPoint(65535)==78);
 uint8_t ch=0,v=0;
 assert(!q.peek(ch,v));n.command("cle 11,255");
 assert(uart.sent()==std::string("cle 11,255\xff\xff\xff",13));uart.clear();
 int sent=0,status=0;
 for(int i=0;i<900;i++){
  for(int j=0;j<10;j++)adc[j]=(i*109+j*200)%32768;
  q.cache(adc,15);
  for(int slot=0;slot<8;slot++){
   if(q.waveTick()&&q.peek(ch,v)){
    assert(ch==sent%4&&v==dataWaveformPoint(adc[kWaveformSensorIndices[ch]]));
    assert(n.tryWaveformPoint(kDataRunWaveformComponent,ch,v));q.sent(ch);sent++;
   }else{assert(n.tryProgress("jCycle",i%101));status++;}
  }
  assert(!q.peek(ch,v));
 }
 assert(sent==3600&&status==3600);
 assert(uart.sent().find("add 11,0,")==0);
 uart.clear();q.reset();q.cache(adc,15);assert(q.peek(ch,v)&&ch==0);
 uart.setAvailableForWrite(17);assert(!n.tryWaveformPoint(11,ch,v));assert(q.peek(ch,v)&&ch==0);assert(uart.sent().empty());
 uart.setAvailableForWrite(64);assert(n.tryWaveformPoint(11,ch,v));q.sent(ch);assert(q.peek(ch,v)&&ch==1);
 q.reset();assert(!q.peek(ch,v));q.cache(adc,4);assert(q.peek(ch,v)&&ch==2);q.sent(ch);assert(!q.peek(ch,v));
 puts("DATA_WAVEFORM_TEST_PASS: 900 frames x 4 traces, 3600 status refreshes, FIFO retry, pause/reset, missing sensor");
}
