#include <iostream>
#include <iomanip>
#include "src/kernel_ridge_capture.h"
int main() {
 KernelRidge::Capture c;
 for(int i=0;i<300;++i){uint16_t v[10]; for(int j=0;j<10;++j){unsigned u;if(!(std::cin>>u)||u>32767)return 2;v[j]=u;} int t=i%30; if(!c.add(v,i/30+1,t>=25,t<25?t+1:t-24))return 3;}
 float s[3]={};int r=c.predict(s);
 std::cout<<r<<" "<<std::setprecision(9)<<s[0]<<" "<<s[1]<<" "<<s[2]<<"\n";
}
