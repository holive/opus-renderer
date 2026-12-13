#include <bits/stdc++.h>
#include <omp.h>
using namespace std;
using U=unsigned;using P=void*;
struct V{
 float x,y,z;
 V operator+(V b)const{return{x+b.x,y+b.y,z+b.z};}
 V operator-(V b)const{return{x-b.x,y-b.y,z-b.z};}
 V operator*(V b)const{return{x*b.x,y*b.y,z*b.z};}
 V operator*(float b)const{return{x*b,y*b,z*b};}
 V operator/(float b)const{return *this*(1/b);}
 float dot(V b)const{return x*b.x+y*b.y+z*b.z;}
 V cross(V b)const{return {y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x};}
 float len2()const{return dot(*this);}
 V unit()const{return *this*(1/sqrtf(max(1e-26f,len2())));}
};
const V one={1,1,1},warm={1,.71,.403},cool={.849,.956,1.102},up={0,0,1};
float sat(float x){return min(max(x,0.f),1.f);}
float sm(float x){x=sat(x);return x*x*(3-2*x);}
float sq(float x){return x*x;}
float frac(float x){return x-floorf(x);}
float mix(float a,float b,float t){return a+(b-a)*t;}
V mix(V a,V b,float t){return a+(b-a)*t;}
U hash32(U h){h^=h>>16;h*=0x7feb352d;h^=h>>15;h*=0x846ca68b;h^=h>>16;return h;}
float randf(U h){return (float)hash32(h)*2.32830643654e-10f;}
float noise(float x,float y){
 int i=floorf(x),j=floorf(y);float u=sm(x-i),v=sm(y-j);U k=i+j*16777619u;
 return mix(mix(randf(k),randf(k+1),u),mix(randf(k+16777619),randf(k+16777620),u),v)-.5f;
}
struct alignas(16) Ray{V o;float near;V d;float time,f;U mask,id,flags;V ng;float u,v;U prim,geom,inst[8];};
extern "C"{
 P rtcNewDevice(const char*);P rtcNewScene(P);P rtcNewGeometry(P,U);P rtcSetNewGeometryBuffer(P,U,U,U,size_t,size_t);void rtcCommitGeometry(P);U rtcAttachGeometry(P,P);void rtcReleaseGeometry(P);void rtcCommitScene(P);void rtcReleaseScene(P);void rtcIntersect1(P,Ray*,P);void rtcOccluded1(P,Ray*,P);
}
struct M{V col;float spec,tex;};
struct Tri{U a,b,c;};
struct Norm{V a,b,c;};
struct Part{int group,mat;vector<V> v;vector<Tri> tri;vector<Norm> norm;};
struct Pose{V tr;float a;V scale;};
struct Shot{V pos,aim;float lens;};
P device,scene;
vector<M> mats;vector<Part> parts;vector<Norm> norms;vector<int> ids;vector<Pose> poses[360];Shot cam[360];
template<class T>void rd(FILE* f,T &val){if(!fread(&val,sizeof(T),1,f))abort();}
template<class T>void rd(FILE* f,vector<T>& v,int n){v.resize(n);if(!fread(v.data(),sizeof(T),n,f))abort();}
void load(){
 FILE* f=fopen("k.bin","rb");int nm,ng,np;rd(f,nm);rd(f,ng);rd(f,np);rd(f,mats,nm);parts.resize(np);
 for(auto &p:parts){int nv,nt;rd(f,p.group);rd(f,p.mat);rd(f,nv);rd(f,nt);rd(f,p.v,nv);rd(f,p.tri,nt);rd(f,p.norm,nt);}
 for(int j=0;j<360;j++){rd(f,cam[j]);rd(f,poses[j],ng);}
 fclose(f);
}
float t,light,disp;
void build(int f){
 t=f/24.f;light=sm((t-7.12f)*1.29f);disp=sm((t-7.33f)*1.67f);
 scene=rtcNewScene(device);P geo=rtcNewGeometry(device,0);
 int nv=0,nt=0;
 for(auto&p:parts)if(poses[f][p.group].scale.x>0){nv+=p.v.size();nt+=p.tri.size();}
 V* vert=(V*)rtcSetNewGeometryBuffer(geo,1,0,0x9003,sizeof(V),nv);
 Tri* tri=(Tri*)rtcSetNewGeometryBuffer(geo,0,0,0x5003,sizeof(Tri),nt);
 ids.resize(nt);norms.resize(nt);U i=0,j=0;
 for(auto&p:parts){
  auto a=poses[f][p.group];if(a.scale.x<=0)continue;
  float c=cosf(a.a),s=sinf(a.a);auto rot=[&](V v){return V{c*v.x-s*v.y,s*v.x+c*v.y,v.z};};
  for(auto v:p.v)vert[i++]=rot(v*a.scale)+a.tr;
  U k=i-p.v.size();
  for(U l=0;l<p.tri.size();l++){
   Tri q=p.tri[l];tri[j]={q.a+k,q.b+k,q.c+k};ids[j]=p.mat;Norm nn=p.norm[l];norms[j++]={rot(nn.a),rot(nn.b),rot(nn.c)};
  }
 }
 rtcCommitGeometry(geo);rtcAttachGeometry(scene,geo);rtcReleaseGeometry(geo);rtcCommitScene(scene);
}
inline Ray cast(V o,V d,float far=70.f){
 Ray r={o,.00018f,d,0,far,~0u,0,0,{},0,0,0,~0u};rtcIntersect1(scene,&r,nullptr);return r;
}
V normal(Ray&r){
 Norm a=norms[r.prim];V n=(a.a*(1-r.u-r.v)+a.b*r.u+a.c*r.v).unit();
 return n.dot(r.d)>0?n*(-1.f):n;
}
#include "photo/dome.hpp"
const bool detailMode=getenv("OPUS_PHOTO")&&atoi(getenv("OPUS_PHOTO"))==6;
// Light from a recessed multi-pane window. The angular footprint softens
// the reflection on rough stone and satin paint.
V windowReflection(V p,V d,float rough=.018f){
 if(d.x<.02f)return {};
 float dist=(2.933f-p.x)/d.x;
 if(dist<=0)return {};
 V a=p+d*dist;
 float w=rough*dist+.008f;
 float gate=sm((-a.y-.66f+w)/(2*w))*sm((a.y+4.42f+w)/(2*w))*sm((2.44f-a.z+w)/(2*w))*sm((a.z-.04f+w)/(2*w));
 if(gate<.00001f)return {};
 float mullion=fabsf(frac((-a.y-.67f)/.94f+.5f)-.5f);
 float v=1-.92f*sm((.033f+w-mullion)/(2*w))*min(1.f,.061f/w);
 float city=.41f+.59f*sm((a.z-.78f+.18f*noise(a.y*3,0))/.57f);
 return cool*(gate*v*city*(.92f+.23f*sm(a.z)));
}
V env(V p,V d){
 if(d.x>0.03f){
  float f=(2.95f-p.x)/d.x;V a=p+d*f;
  if(f>0&&a.y<-.69f&&a.y>-4.78f&&a.z<2.42f&&a.z>.04f){
   float win=sm((fabsf(frac((-a.y-.67f)/.95f)-.5f)-.435f)*26.f);
   return cool*((1-win*.91f)*(.53f+sm(a.z-.3f)*.89f));
  }
 }
 if(d.y<0){
  V a=p+d*((-5.6f-p.y)/d.y);
  if(a.x>-.4f&&a.x<2.8f&&a.z>0&&a.z<2.49f){
   return cool*(.45f+.78f*sm(a.z)*(.76f+.19f*sinf(26*a.x)+.04f*cosf(a.x*67)));
  }
  if(a.x<-1.38f&&a.x>-2.83f&&a.z<2.27f)return {.105,.082,.061};
  if(a.z<1.15f)return {.19,.134,.089};
 }
 return V{.36,.287,.233}*(.58f+d.z*.34f);
}
#include "optics.hpp"
float grain(float a,float b){
 float q=noise(a*2,b*9);float v=b+.009f*q+.0023f*noise(a*5,b*20);
 return .182f*noise(a*3,v*37)+.114f*noise(a*7,v*150)+.116f*noise(a*15,v*411)+.087f*noise(a*.81f,b*9)+.029f*sinf(v*690+noise(a*1.3,v*12)*7)+.073f*noise(130*a,740*b);
}
V basecolor(M m,V p,V n){
 float x=p.x,y=p.y,z=p.z;V c=m.col;
 switch((int)m.tex){
 case 1:{
  float v=x+y*.57f;float fac=.024f*noise(v*3,z*3)+.024f*noise(v*13,z*13)+.036f*noise(v*360,z*360);
  if(y>-.002f&&z>0&&z<2.66f){
   float q=z+.016f*noise(x*23,z*21)+.004f*noise(x*104,z*107);
   fac-=.075f*sm((q-.866f)*300)*sm((.943f-q)*250);
   fac-=.068f*sm((q-1.49f)*400)*sm((2.563f-q)*240)*sm((x+1.62f)*80);
   fac-=.042f*sm((.128f-q)*130);
  }return c*(1+fac);
 }
 case 2:case 3:case 12:{
  float a=x,b=z+y;
  if(m.tex==2){a=z;b=x+y;}
  if(m.tex==12){
   float plank=floorf(y/.188f);
   a=x+plank*8.631f;b=y+z;
   float ripple=noise(a*.92f,b*6);
   // Change grain phase between the physical boards, with faint end bevels
   // derived from the gaps between planks in the exported scene.
   float streak=noise(a*.7f,b*108);
   b+=.0023f*streak;
   float v=.816f*grain(a,b+.006f*ripple)+.071f*noise(a*1.4f,b*31)+.123f*noise(a*1.6f,b*4)+.054f*noise(a*.54f,b*17)+.074f*ripple;
   float seam=sm((fabsf(frac(y/.188f)-.5f)-.492f)*157);
   v+=.068f*noise(a*.81f,b*26)+.046f*noise(a*2,b*96);
   float pore=sm((.068f-fabsf(noise(a*5,b*95)))*13);
   v-=.045f*pore;v+=.094f*streak+.05f*noise(a*34,b*396);
   v+=.051f*noise(a*17,b*42)+.06f*noise(a*6,b*139)+.063f*noise(a*.9f,b*1.3f);
   V C=c*V{.743f,.891f,1.176f};
   return C*V{1+v*.91f,1+v,1+v*1.04f}*(1-.433f*seam);
  }
  float v=grain(a,b)*1.89f+.171f*noise(a*1.48f,b*9.3f);return c*V{1+v*.86f,1+v,1+v*1.23f};
 }
 case 4:{
  float v=y+z;
  float a=x*264,b=v*280;
  float g=.39f*noise(x*8,v*10)+.088f*noise(x*55,v*55)+.021f*noise(a,b);
  float d=abs(frac(x*2.68f-v*1.8f+g)-.5f);
  float vein=sm((.0065f-d)*160)*sm((noise(x*6,v*8)+.035f)*5);
  return c*(.64f+noise(a,b)*.76f)+V{1,.935,.83}*(1.18f*vein+.72f*sm((noise(a*.7f,b*.7f)-.449f)*30));
 }
 case 5:return c*V{.956f,1.05f,.943f}*(1+.052f*noise(x*20,z*32));
 case 9:return c*(1+.095f*noise(x*13,z*799));
 default:return c;
 }
}
float cove(V p,V n,float z,float y){
 float dy=y-p.y,dz=z-p.z;
 float a=max(0.f,n.z*dz+n.y*dy);
 return (a+.023f)/(.006f+dy*dy+dz*dz);
}
V ilum(V p,V n,float ao){
 float x=p.x,y=p.y,z=p.z;
 float side=sat(.48f+.48f*n.x-.265f*n.y+.22f*n.z);
 float window=1/(1.12f+sq((2.86f-x)*.51f)+sq((y+1.1f)*.52f));
 float facing=max(0.f,n.dot((V{3,-1.94,1.65}-p).unit()));
 float sun=sm((y+.66f+(2.91f-x)*.475f)*-3.6f)*sm((y+4.42f+(2.91f-x)*.475f)*3.2f);
 float pattern=1;
 for(float j:{-.72f,-1.632f,-2.595f,-3.51f}) pattern-=.53f*expf(-sq((y-j+(2.91f-x)*.475f)/(.06f+.041f*fabsf(2.91f-x))));
 float ray=sm((2.41f-z-(2.91f-x)*.59f)*4)*sun*pattern;
 float shade=1;
 if(y>-.64f&&z>1.036&&x>-1.66f&&t>5.85f) shade-=.33f*sm((z-1.21f)*4)*sm((1.79f-z)*5.45f)*sm((t-5.85f)*2);
 V L=V{1.07,.958,.819}*(.246f+.214f*side+.103f*n.z-.034f*n.y)+V{1,.87,.73}*(.12f*sat(1-z*.57f));
 L=L+cool*((.27f+1.18f*facing)*window*shade)+V{1,.879,.728}*(2.58f*ray*max(0.f,.813f*n.x-.38f*n.y+.46f*n.z));
 if(x>2.95f)L=L+cool*1.07f;
 if(x>1.12f) L=L+cool*(.89f*sm((x-1.12f)*.54f)*(.38f+.62f*sm((2.49f-z)*1.16f)));
 if(z<.012f){
  float d=sm((-y-.466f)*2.15f);
  L=L*(.95f+.128f*d);
  float pool=sm((x-.47f*y+1.598f)*.49f);
  L=L+cool*(pool*.26f*d);
 }
 if(z>2.698f)L=L*(1+.09f*sm((x+1.4f)*.52f))*V{1.039f,1.002f,.996f}+V{.096f,.071f,.041f}*expf(-sq((y+.85f)/.63f));
 if(y>-.65f&&z>.89f&&x>-1.66f&&x<2.91f&&light>0){
  float h=x>.3094f&&x<1.3592f?1.612f:1.501f;
  if(z<h+.01f)L=L+warm*(light*.598f*cove(p,n,h,-.172)*sm((h+.01f-z)*24.f));
 }
 if(x>-2.43&&x<-1.66&&z>.85&&z<1.708&&y>-.61&&y<-.015f){
  float h=z>1.325?1.687f:1.315f;
  L=L*.72f+warm*(light*.55f*cove(p,n,h,-.26));
 }
 if(x>-1.66f&&x<-.49f&&z>1.50f&&z<2.66f&&y>-.39f&&y<-.021f){
  float h=z>2.077?2.616f:2.05f;
  float height=max(0.f,h-z);
  float pool=sm((x+1.68f)/.144f)*sm((-.463f-x)/.161f);
  L=L*.632f+V{1,.784f,.591f}*(disp*((.052f+.137f*pool)*cove(p,n,h,-.106f)+.117f));
  if(y<-.1f&&z>1.53f&&z<1.88f)L=L*.86f;
  if(z>2.071f&&z<2.096f&&y<-.075f)L=L*(1+disp*.54f);
  L=L+V{1,.87,.67}*(disp*pool*1.96f*expf(-height*14.2f));
 }
 if(x<-2.412f&&z<2.32f&&y>-.78f&&z>.04f)L=L*.74f;
 return L*(.056f+.944f*ao);
}
V shade(Ray r,float ao,int depth=0){
 V d=r.d;
 if(dome.enabled()&&openSky(r))return dome.sample(d);
 if(r.geom==~0u)return env(r.o,d);
 V p=r.o+d*r.f,n=normal(r);M m=mats[ids[r.prim]];
 int k=m.tex;
 if(k==10)return cool*(3.2f+d.z*2);
 if(k==8){
  if(p.z>2.68)return V{1,.938,.822}*2.22f;
  if(p.z>1.92)return warm*(.22f+4.05f*disp);
  if(p.z>1.2)return warm*(.24f+3.41f*light);
  return warm*1.98f;
 }
 if(k==11)return m.col*1.06f;
 if(k==5){
  float a=.019f*sinf(p.x*89.76f+.28f)+.032f*noise(p.x*55,p.z*10)+.012f*noise(p.x*165,p.z*32);
  a+=.015f*noise(p.x*130,p.z*27);
  n=(n+V{a,0,.023f*noise(p.x*42,p.z*22)}).unit();
 }
 if(k==6){
  float q=(p.x+1.66f)*493.3f;
  n=(n+V{.00018f*sinf(q),0,.0001f}).unit();
 }
 float nv=sat(-d.dot(n));
 V reflected=d+n*(2*nv);
 if(k==6||k==7){
  float f=fresnel(.04f,nv);
  V through={.27,.148,.069};
  if(depth<7){
   V dir=d;
   if(k==6)dir=(d+V{(detailMode?.0032f:.0018f)*sinf((p.x+1.66f)*493.3f),0,0}).unit();
   if(k==7)dir=(d-n*(.018f+.062f*sq(1-nv))).unit();
   Ray a=cast(p+dir*(k==6?.009f:.0047f),dir);
   float shadow=.88f;
   if(a.geom!=~0u&&k==6){
     V q=a.o+a.d*a.f;
     shadow=.475f+.48f*sm(min(q.x+1.655f,-.49f-q.x)*8)*sm(frac((q.z-1.53f)/.558f)*4);
     if(q.y<-.08f)shadow=.854f;
   }
   through=shade(a,shadow,depth+1);
   if(k==6)through=through*V{.973,.985,.993}*(.994f+.006f*cosf((p.x+1.66f)*493.3f));
  }
  V ref=env(p,reflected);
  if(k==7){
   float a=sat(1-nv);
   f=fresnel(.039f,nv);
   float streak=expf(-sq((reflected.x-.865f)*36))+expf(-sq((reflected.x+.469f)*42));
   if(p.z<2.07f)streak+=2.93f*expf(-sq((reflected.x-.13f)*12));
   ref=ref*.66f+one*(streak*1.05f);
   if(depth<4){
     float gleam=expf(-sq((reflected.z-.828f)*103))+expf(-sq((reflected.z+.55f)*116));
     ref=ref+warm*disp*(.25f*sm((reflected.z-.61f)*3)+streak*2.96f+10.45f*gleam);
     if(n.z>.77f)ref=ref+warm*disp*4.6f;
     if(p.z>2.095f&&p.z<2.232f)ref=ref+warm*(.096f+1.218f*disp);
     if(p.z>2.238f)ref=ref+warm*disp*8.6f*expf(-sq((reflected.z-.33f)*57));
   }
   // Thin glass wall with a longer optical path at grazing angles.
   float path=1/sqrtf(max(.02f,1-(1-nv*nv)/2.25f));
   through=through*V{expf(-.018f*path),expf(-.011f*path),expf(-.012f*path)};
   ref=ref*.568f+windowReflection(p,reflected,.013f)*1.6f;
  }
  if(k==6){
   float q=(p.x+1.66f)*493.3f;
   f=fresnel(.038f,nv)+.002f*sq(sinf(q));
   V reflectedLight=domeReflection(p,n,reflected,env(p,reflected)*.47f,.59f);
   if(depth==0){
    Ray mirror=cast(p+n*.00045f,reflected);
    if(mirror.geom!=~0u)reflectedLight=shade(mirror,.81f,2);
    if(mirror.geom!=~0u&&mats[ids[mirror.prim]].tex==8)reflectedLight=reflectedLight*4.75f;
   }
   float wash=.0019f+.0065f*sm((p.x+1.16f)*2)*sm((2.17f-p.z)*2.22f);
   return through*V{.995f,.97f,.95f}*(1-f)+reflectedLight*f+V{1,.91f,.84f}*(wash+.00085f*cosf(q));
  }
  return through*(1-f)+ref*f;
 }
 V col=basecolor(m,p,n)*ilum(p,n,ao);
 if(k==0&&m.col.x>.83f&&m.spec<.035f){
  // Satin lacquer combines warm skylight and broad neutral fill.
  float lower=sm((1.39f-p.z)*2.7f);
  float opening=sm((p.x+2.12f)*.51f);
  float top=sm((2.69f-p.z)*2.64f);
  float bright=sm((p.x+.86f)*.67f);
  float front=sat(-n.y);
  V white=mix(V{1.109f,1.13f,1.17f},V{1.163f,1.307f,1.621f},lower);
  col=col*white;
  if(p.x<-1.65f)col=col*V{1.16f,1.15f,1.153f};
  if(p.x>1.36f&&p.z>1.45f)col=col*.744f;
  if(p.z<.95f)col=col*(1-.062f*sm((.35f-p.z)*3.26f));
  col=col*(1-.091f*sm((p.x+.55f)*1.9f)*sm((2.257f-p.z)*3.274f)*sm((p.z-1.864f)*3.8f));
  col=col+V{.79f,.945f,1.13f}*(front*opening*ao*(.128f*lower+.12f*bright*top+.064f*expf(-sq((1.768f-p.z)*3.45f))));
  col=col*(1-.149f*expf(-sq((2.724f-p.z)*4.28f)));
 }
 if(k==0&&m.col.x>.83f&&m.spec<.035f&&p.z>1.48f&&p.x>-.48f&&p.x<1.36f){
   float sill=sm((1.98f-p.z)*2.39f);
   col=col*V{.939f,.968f,.997f}+cool*(.069f*sill);
 }
 if(k==0&&m.col.x<.015f&&p.z<.121f)col=col+V{.053f,.057f,.065f}*sm((p.x+1.39f)*.389f)+V{.006f,.005f,.003f};
 if(k==2&&p.x<-1.63f)col=col*V{1.08f,1.11f,1.2f};
 if(k==2&&p.z>1.68f&&p.x<-1.66f)col=col*.735f;
 if(k==3&&p.z>2.63f)col=col*.744f;
 if(k==3&&p.z>.916f&&p.z<1.42f)col=col*V{1.101f,1.291f,1.53f};
 if(k==3&&p.y>-.175f&&p.x>-.27f&&p.x<.23f&&p.z>.918f&&p.z<1.4f){
   float shade=sm((p.z-.962f)*5.43f);
   col=col*V{1.355f,1.479f,1.904f}*(1+.32f*(1-shade)+.52f*noise(p.x*2,p.z*12)+.27f*noise(p.x*4,p.z*53));
  }
 if(k==5){
   col=col*V{1.475f,1.523f,1.72f};
   float h=sm((p.x+1.41f)*.71f);
   col=col*mix(V{1.1f,1.054f,1.06f},V{.878f,.84f,.825f},h);
  }
 if(k==9&&p.x>.42f&&p.z<.85f)col=col*V{3.43f,3.91f,4.1f};
 if(k==9&&p.x<-1.67f&&p.z>.88f&&p.z<1.28f)col=col*1.22f;
 if(k==0&&p.x>.31f&&p.x<1.26f&&p.z>.933f&&p.z<.982f&&m.spec>.137f&&m.spec<.15f)col=col+cool*.34f*sat(n.z)*sm((p.z-.955f)*109);
 if(k==0&&m.spec>.149f&&p.z>2.02f&&p.z<2.101f&&p.y>-.381f)col=col+V{.059f,.025f,.008f}*disp;
 if(k==3&&p.z>2.56f&&p.z<2.65f&&p.x> -1.66f&&p.x<-.49f)col=col*.343f;
 if(k==2&&p.y>-.051f&&p.z>1.50f&&p.z<2.66f&&p.x>-1.66f&&p.x<-.49f)col=col*(.84f+.27f*sm((p.z-2.418f)*7)+.25f*sm((p.z-1.851f)*7)*sm((2.085f-p.z)*28));
 if(k==9&&p.x>-.1f&&p.z>1.51f)col=col*.42f;
 if(k==0&&m.spec>.11f&&m.col.x>.4f&&p.x<-.8f&&p.z<.87f)col=col*.495f;
 if(k==0&&m.spec>.11f&&m.col.x>.4f&&p.x>-.8f&&p.z<.9f)col=col*V{1.324f,1.51f,1.74f};
 if(k==0&&m.spec>.11f&&m.col.x>.4f&&p.z<.9f)col=col*V{1.48f,1.65f,2.f};
 if(m.spec>.001){
  float spec=m.spec+(1-m.spec)*(k==12?.16f:.26f)*powf(1-nv,5);
  V ref=env(p,reflected);
  if(depth<1&&m.spec>=.09f&&k!=12){
   Ray a=cast(p+n*.00031f,reflected);
   if(a.geom!=~0u){
    V q=shade(a,.77f,depth+1);
    ref=q;
   }
  }
  if(k==12){
   float broad=sm((p.x+1.224f-.04f*p.y)*.618f)*sm((-p.y-.48f)*2.84f);
   broad*=.955f+.17f*noise(p.x*3.1f,p.y*2);
   col=col*(.824f+.217f*sm((p.y+1.97f)*1.3f));
   col=col*mix(V{1,1,1},V{.921f,.895f,.77f},sm((-p.y-1.52f)*.96f));
   ref=windowReflection(p,reflected,.167f)*.59f;
   spec*=.59f;
   float nearWindow=sm((p.x-.3f*p.y+.31f)*.51f);
   col=col*V{1.006f,1.018f,1.011f}*(1-.197f*nearWindow);
   ref=ref+cool*.27f*nearWindow;
   col=col+V{.906f,.968f,1.09f}*(broad*.177f);
  }
  else if(k==4){
   ref=ref*V{1.06f,1.05f,.99f};
   spec*=n.z>.55f?.737f:.23f;
   if(n.z<.55f)ref=ref*.123f+windowReflection(p,reflected,.018f)*.243f;
   else ref=ref*1.72f;
   if(n.z<.45f)ref=ref+windowReflection(p,reflected,.064f)*1.2f;
  }
  else if(k==5){
   V pane=windowReflection(p,reflected,.006f);
   float edge=sm((fabsf(frac(p.x/.07f+23.7142857f)-.5f)-.36f)*8);
   float glint=powf(sat(.5f+.5f*sinf(p.x*89.76f+.81f+noise(p.x*49,p.z*13)*.97f)),7.f);
   float flash=sm((p.x+1.35f)*.798f)*(glint*.97f+edge*.55f+.08f);
   flash*=.71f+.72f*noise(p.x*6,p.z*4);
   ref=ref*.48f+pane*(3.1f+flash*4.17f)+cool*(flash*1.78f);
   spec*=.96f;
  }
  else if(k==9)spec*=.87f;
  else if(m.col.x<.05f){
    spec*=.28f;
    if(p.x>.42f&&p.z<.85f)spec*=1.34f;
    if(p.z<.12f)spec*=.59f;
   float nearWindow=sm((p.x-.3f*p.y+.31f)*.51f);
   col=col*V{1.006f,1.018f,1.011f}*(1-.197f*nearWindow);
   ref=ref+cool*.27f*nearWindow;
  }
  else if(m.spec<.05f)spec*=.23f;
  else spec*=.58f;
  if(k==9&&m.spec>.4){
    ref=ref*(m.col*1.56f+one*.25f);
    if(m.spec>.7f)ref=ref+one*(1.87f*expf(-sq((reflected.x-.845f)*12))+1.8f*expf(-sq((reflected.x+.841f)*18)));
  }
  if(k==9){
    float rough=m.spec>.7f?.028f:.093f;
    if(depth==0)ref=mix(ref,polishedReflection(p,reflected,ref,rough),.34f);
    spec=mix(spec,fresnel(m.spec,nv),.43f);
    ref=ref+windowReflection(p,reflected,.055f)*(p.x>-1.67f?.73f:.04f);
    if(m.spec>.70f)ref=ref*(.55f+1.26f*sat((reflected.z-.2f)*2.71f)+1.93f*expf(-sq((reflected.x-.384f)*6.8f)));
    if(p.x>.29f&&p.z>1.503f)ref=ref*(.54f+.31f*sm((p.x-.53f)*2.34f));
    if(p.z>.85f&&p.z<.917f)ref=ref+one*.23f;
    if(p.z>.89f&&p.x<-1.69f)ref=ref*V{.62f,.46f,.36f};
  }
  if(k==5){
    ref=ref+warm*(light*.19f*sm((p.z-1.17f)*3));
    float outside=sm((p.x-.18f)*1.62f);
    float x=p.x+.028f*noise(p.x*22,p.z*6)+.014f*noise(p.x*62,p.z*12);
    float mullion=sm((.183f-fabsf(frac(x*1.44f)-.49f))*19);
    ref=ref*mix(1.f,.12f,outside*mullion);
    float glint=sm((.063f-fabsf(frac(x*14.2857f)-.247f))*16);
    ref=ref+cool*(glint*sm((p.x+1.25f)*1.6f)*8.27f);
    float horizon=sm((p.x-.238f)*.93f);
    float bevel=sm((fabsf(frac(x/.07f+23.7142857f)-.5f)-.375f)*8);
    float facets=sm((noise(x*16,p.z*6)+.16f)*2.8f);
    ref=ref+cool*(facets*bevel*outside*6.7f);
    // Glaze ripples break up broad reflected panes, especially at tile perimeters.
    float distortion=noise(p.x*49.f,p.z*27.f)+.38f*noise(p.x*104,p.z*74);
    ref=ref*(1+outside*.64f*distortion);
    ref=ref+cool*(outside*sm((p.x-.34f)*1.83f)*1.12f);
    ref=ref*mix(one,V{.713f,.864f,1.01f},outside);
    ref=ref+cool*(horizon*sm((x+noise(p.x*31,p.z*10)*.071f-.44f)*8)*(1-mullion)*3.2f);
    ref=ref*mix(1.f,.71f,sm((-p.x+.198f)*5)*sm((p.x+.94f)*2.81f));
    ref=ref*mix(1.f,.79f+.21f*sm((ao-.19f)*1.56f),sm((p.x+.7f)*6)*sm((.32f-p.x)*6));
    ref=ref*(.81f+.19f*sm((p.z-1.19f)*12));
  }
  if(k==0&&m.spec>.23f&&p.z>1.49f){
    col=col*V{.41f,.346f,.238f};
    float rim=powf(sat(1.003f-nv),2.1f);
    float strip=expf(-sq((reflected.x-.924f)*15))+expf(-sq((reflected.x+.93f)*24));
    ref=V{1,.88,.64}*(rim*.162f+strip*.83f+.002f);
    spec=.63f;
  }
  if(k==0&&m.spec>.14f&&m.col.x<.05f){
    if(p.z>.945f&&p.z<.997f&&p.x>.29f&&p.x<1.24f)ref=ref*1.65f;
    if(p.x>.315f&&p.x<1.246f&&p.z>.92f&&p.z<1.f)col=col+cool*.057f*sm(n.z+.04f);
    if(p.z<.925f&&p.z>.916f&&p.x>-1.32f&&p.x<-.85f)col=col*.4f;
    if(p.z<.86f&&p.x>.39f){
      float strip=sm((p.x-.774f)*5.2f);
      if(p.z>.68f)ref=ref*.16f+cool*sm((p.x-.732f)*75)*2.62f;
      if(p.z<.64f){
        float lightBand=sm((p.z-.486f-.031f*(p.x-.5f))*180);
        float room=sm((p.x-.74f)*74);
        ref=ref*(.34f+.77f*room)+windowReflection(p,reflected,.04f)*.51f;
        ref=ref*.47f+cool*(lightBand*(.267f+5.08f*room)+strip*.11f)+V{.96f,.87f,.83f}*((.25f+.52f*sm((p.x-.5f)*2.32f))*sm((.452f-.081f*(p.x-.5f)-p.z)*84));
      }
      spec*=1.27f;
    }
    if(p.x<-1.67f&&p.z>.86f){
      ref=ref*.26f;
      float shine=sm((p.z-1.015f)*24)*sm((1.215f-p.z)*32)*sm((-p.x-1.928f)*29);
      ref=ref+V{1,.891,.7}*(.51f*shine);
    }
    if(p.x>.31f&&p.x<1.25f&&p.z>.933f&&p.z<.989f)ref=ref+cool*(3.84f*sat(n.z)+1.84f*sat(n.x));
    if(p.z>.924f&&p.z<1.f&&p.x>.33f)ref=ref+one*(sq(1-nv)*.81f);
  }
  if(k==0&&m.spec>.019f&&m.spec<.04f&&m.col.x>.82f)ref=windowReflection(p,reflected,.211f)*1.83f;
  if(k==4||k==5||k==9||k==12){
    float r=k==12?.47f:k==4?.21f:k==5?.16f:.26f;
    col=col+cool*(ao*windowBRDF(p,n,d*(-1),r,k==9?m.spec:.043f)*(k==9?.59f:.32f));
   }
   if(depth==0&&m.spec>.06f)ref=domeReflection(p,n,reflected,ref,.62f);
   col=mix(col,ref*(.48f+.52f*ao),sat(spec));
 }
 if(k==4&&p.z<.917f&&p.z>.865f&&n.z<.45f)col=col+V{.041f,.046f,.052f}*sm((p.x+1.55f)*.34f);
 if(k==9&&p.z>.914f&&p.z<1.45f&&p.x<-1.65f)col=col*V{.78f,.69f,.603f};
 if(k==0&&m.spec>.11f&&m.spec<.13f&&p.x<-1.77f&&p.z>.87f&&p.z<1.2f)col=col*2.48f;
 if(k==0&&m.spec>.11f&&m.spec<.13f&&p.x>-.28f&&p.z<.87f)col=col*1.16f;
 if(k==9&&p.x<-.845f&&p.x>-1.36f&&p.z>.9f&&p.z<.917f)col=col*1.524f;
 if(k==2&&p.y>-.055f&&p.z>1.5f)col=col*V{1.065f,1.11f,1.068f};
 if(k==2&&p.z>2.61f)col=col*.74f;
 if(k==3&&p.z>2.65f)col=col*.68f;
 if(k==4&&p.y>-.045f&&p.z>.915f)col=col*.71f;
 if(p.x>3.6f)col=mix(col,cool*2.24f,.62f);
 if(k==9&&p.z>.929f&&p.z<.99f&&p.x>.31f)col=col*1.29f;
 if(k==3&&p.y<-.14f&&p.z>.92f&&p.z<.973f)col=col*V{1.14f,1.43f,1.67f};
 return col;
}
struct Pixel{V n,bounce;float z,a;int id;};
int W,H,ns;V eye,F,X,Y;
V dir(float x,float y){return (F+X*(x-W*.5f)+Y*(H*.5f-y)).unit();}
float ambient(V p,V n,U seed,V& bounce){
 // Estimate a single diffuse bounce with the same cosine-weighted
 // visibility rays as AO, excluding glass, drawn lines and the sky.
 V energy={};
 V a=n.cross(abs(n.z)>.9f?V{1,0,0}:up).unit(),b=n.cross(a);
 float rot=randf(seed)*6.2831853f;float ox=cosf(rot),oy=sinf(rot),occ=0;
 float start=randf(seed+15973u);
 for(int j=0;j<ns;j++){
  float u=(j+start)/ns,r=sqrtf(u);
  V d=(a*ox+b*oy)*r+n*sqrtf(1-u);
  float q=ox;ox=-.737369f*ox-.67549f*oy;oy=.67549f*q-.737369f*oy;
  Ray hit=cast(p+n*.00035f,d,.829f);
  if(hit.geom!=~0u){
   int k=mats[ids[hit.prim]].tex;
   if(k!=6&&k!=7&&k!=11){
    float fall=1/(1+hit.f*2.92f);
    occ+=fall;
    M m=mats[ids[hit.prim]];
    if(k==8)energy=energy+warm*(fall*light*1.4f);
    else if(k!=10){
     V q=hit.o+hit.d*hit.f;
     float sky=.26f+.45f*sat(.57f+normal(hit).x*.55f)+.23f*sm((q.x+.81f)*.5f);
     V illumination=mix(warm,cool,sky);
     energy=energy+m.col*illumination*(fall*(1-m.spec)*sky);
    }
   }
  }
 }
 bounce=energy/float(ns);
 float vis=sq(1-.983f*occ/ns);
 if(p.y>-.027f&&p.y<-.017f&&p.z>1.04f&&p.z<1.495f&&p.x<.42f&&p.x>-.64f){
  float obsc=0;
  for(int j=0;j<7;j++){
   V dir=V{.76f+.33f*randf(seed+81*j),-.84f+.19f*randf(seed+631*j),.10f+.39f*randf(seed+281*j)}.unit();
   Ray a=cast(p+n*.00026f,dir,.52f);
   if(a.geom!=~0u)obsc+=1;
  }
  vis*=1-.298f*obsc/7.f;
 }
 if(p.y<-.751f&&p.z>.02f)return vis;
 if(p.z>2.697f||p.x>2.89f)return vis;
 int count=max(2,ns/3);
 float shadow=0;
 for(int j=0;j<count;j++){
    V lightDir=(V{2.88f,-1.83f+2.62f*(randf(seed+917*j)-.5f),1.93f+1.32f*(randf(seed+913*j+73)-.5f)}-p).unit();
    if(lightDir.dot(n)<.01f)continue;
    Ray hit=cast(p+n*.00043f,lightDir,min(2.88f-p.x,1.75f));
    if(hit.geom!=~0u&&mats[ids[hit.prim]].tex!=11)shadow+=1;
 }
 return vis*(1-.45f*shadow/count);
}
float film(float x){
 x=max(.0f,x*1.03f);
 float y=(x*(1.71f*x+.119f))/(x*(1.56f*x+.799f)+.224f);
 return sat(powf(y,.4545f));
}
#include "photo/studio.hpp"
void frame(int f,const char* path){
 double start=omp_get_wtime();build(f);auto shot=cam[f];float jx=jitter(f,2),jy=jitter(f,3);
 eye=shot.pos;F=(shot.aim-eye).unit();X=F.cross(up).unit();Y=X.cross(F).unit();F=F*(H*shot.lens/36);
 if(photoMode){
  if(studioMode)loadRig();
  if(photoMode>=5)loadFinishes();
  if(!storyMode){
  float cx,cy;ifstream lens("lens.txt");
  if(!(lens>>X.x>>X.y>>X.z>>Y.x>>Y.y>>Y.z>>cx>>cy))throw runtime_error("missing lens calibration");
  F=F+X*((540-cx)*W/1080)+Y*((cy-720)*H/1440);
  }
  jx=jy=0;
 }
 int size=W*H;vector<Pixel> buf(size);vector<float> tmp(size);vector<V> diffuse(size);vector<V> col(size);
 #pragma omp parallel for schedule(dynamic,4)
 for(int y=0;y<H;y++)for(int x=0;x<W;x++){
  int i=y*W+x;V d=dir(x+.5f+jx,y+.5f+jy);Ray r=cast(eye,d);Pixel &p=buf[i];p.z=r.f;p.a=1;p.id=-1;
  if(r.geom!=~0u){
   p.id=ids[r.prim];p.n=normal(r);int k=mats[p.id].tex;
   if(k!=11&&k!=6&&k!=7&&k!=10&&k!=8)p.a=(photoMode==6?indirectVisibility:studioMode?studioVisibility:ambient)(eye+d*r.f,p.n,i+19727u,p.bounce);
  }
 }
 for(int j=0;j<4;j++){
  int stride=(j&1)?W:1,rad=j<2?3:5;
  #pragma omp parallel for
  for(int y=0;y<H;y++)for(int x=0;x<W;x++){
   int i=y*W+x;auto &p=buf[i];float sum=0,w=0;V spill={};int step=1;
   for(int s=-rad;s<=rad;s+=step){
    int k=i+stride*s;if(k<0||k>=size||(!(j&1)&&(x+s<0||x+s>=W)))continue;
    auto &q=buf[k];float diff=abs(q.z-p.z)/(.006f+p.z*.0049f);
    float weight=sat((q.n.dot(p.n)-.72f)*3.572f)/(1+.12f*s*s+diff*diff);
    spill=spill+((j&1)?diffuse[k]:q.bounce)*weight;sum+=weight*((j&1)?tmp[k]:q.a);w+=weight;
   }
   float v=w>.001?sum/w:p.a;
   V fill=w>.001?spill/w:V{};
   if(j&1){p.a=v;p.bounce=fill;}else{tmp[i]=v;diffuse[i]=fill;}
  }
 }
 #pragma omp parallel for schedule(dynamic,4)
 for(int y=0;y<H;y++)for(int x=0;x<W;x++){
  int i=y*W+x;auto &p=buf[i];
  auto edge=[&](int k){return k>=0&&k<size&&(buf[k].id!=p.id||fabsf(buf[k].z-p.z)>.017f||buf[k].n.dot(p.n)<.978f);};
  bool aa=(p.id>=0&&(mats[p.id].tex==6||mats[p.id].tex==7||mats[p.id].tex==5||mats[p.id].tex==4))||edge(i-1)||edge(i+1)||edge(i-W)||edge(i+W);
  int samples=aa?4:1;V c={};
  for(int j=0;j<samples;j++){
   V d=dir(x+jx+(aa?(.125f+.25f*j):.5f),y+jy+(aa?(.125f+.25f*((j*3+1)%4)):.5f));
   Ray r=cast(eye,d);float a=p.a;
   if(r.geom!=~0u&&ids[r.prim]!=p.id)a=.68f;
   V sample=studioMode&&!storyV6?studioShade(r,a):shade(r,a);
   c=c+(photoMode==6?surfaceLayer(r,sample,a):sample);
  }
  col[i]=c/float(samples);
  if(p.id>=0){
   M m=mats[p.id];
   col[i]=col[i]+p.bounce*m.col*((1-sat(m.spec))*(photoMode==6?(storyV6?.34f:.20f):studioMode?.19f:.54f));
  }
 }
 vector<V> glow(size),scratch(size);vector<unsigned char> out(size*3);
 #pragma omp parallel for
 for(int i=0;i<size;i++)glow[i]=col[i]*sm((luminance(col[i])-.725f)*1.09f);
 vector<V> tight;
 for(int j=0;j<4;j++){
  int r=int(W*(j<2?.005f:.017f));bool v=j%2;
  #pragma omp parallel for
  for(int l=0;l<(v?W:H);l++){
   int init=v?l:l*W,len=v?H:W,stride=v?W:1;
   V sum={};
   for(int a=-r;a<len;a++){
    if(a+r<len)sum=sum+glow[init+(a+r)*stride];
    if(a>r)sum=sum-glow[init+(a-r-1)*stride];
    if(a>=0)scratch[init+a*stride]=sum/(2*r+1.f);
   }
  }
  swap(scratch,glow);if(j==1)tight=glow;
 }
 #pragma omp parallel for
 for(int i=0;i<size;i++){
  int x=i%W,y=i/W;float v=1-(storyV6?.084f:studioMode?.043f:.107f)*(sq(2.f*x/W-1)+sq(2.f*y/H-1));
  V scatter=(glow[i]*.104f+tight[i]*.102f)*V{1.08f,1.01f,.96f};
  V c=(col[i]+scatter*(storyV6?.77f:studioMode?.36f:1.f))*v;
  if(x>0&&y>0&&x<W-1&&y<H-1){
    V surround=(col[i-W]+col[i+W]+col[i+1]+col[i-1])*.25f;
    float l=col[i].x;float dif=fabsf(l-surround.x);
    c=mix(c,surround*v,.145f+.139f*sm(dif*3.7f));
  }
  float tone=film(luminance(c));
  float grain=(randf(i+f*size)-.5f)*(.61f+4.46f*tone*(1-tone));
  for(int j=0;j<3;j++)out[3*i+j]=(unsigned char)clamp((studioMode&&!storyV6?studioTone:film)((&c.x)[j])*251+4.5f+grain,.0f,255.f);
 }
 FILE* fp=fopen(path,"wb");fprintf(fp,"P6\n%d %d\n255\n",W,H);fwrite(out.data(),1,out.size(),fp);fclose(fp);
 rtcReleaseScene(scene);fprintf(stderr,"%d  %.2fs\n",f,omp_get_wtime()-start);
}
int main(int argc,char** argv){
 if(argc<4||atoi(argv[1])<64||atoi(argv[1])>8192||atoi(argv[2])<1||atoi(argv[2])>4096)return 64;
 if(detailMode){
  auto arg=[](const char* k,float fallback){auto p=getenv(k);return p?stof(p):fallback;};
  try{dome.load(getenv("OPUS_DOME"),arg("OPUS_DOME_GAIN",1),arg("OPUS_DOME_YAW",0));}
  catch(const exception& e){fprintf(stderr,"%s\n",e.what());return 64;}
 }
 if(photoMode&&photoMode!=3&&!studioMode)return 64;
 load();device=rtcNewDevice("threads=8");W=atoi(argv[1]);H=photoMode&&!storyMode?W*4/3:W*16/9;ns=atoi(argv[2]);
 for(int j=3;j<argc;j++){
 int a=atoi(argv[j]),b=a;sscanf(argv[j],"%d-%d",&a,&b);
 if(a<0||b>359||b<a)return 64;
 for(int k=a;k<=b;k++){char path[128];sprintf(path,"frames/%03d.ppm",k);frame(k,path);}
 }
 return 0;
}
