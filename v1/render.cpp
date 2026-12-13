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
const V one={1,1,1},warm={1,.62,.264},cool={.83,.93,1.07},up={0,0,1};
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
 t=f/24.f;light=sm((t-10.49f)*1.53f);disp=sm((t-8.76f)*1.32f);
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
inline Ray cast(V o,V d,float far=70.f,float start=.00018f){
 Ray r={o,start,d,0,far,~0u,0,0,{},0,0,0,~0u};rtcIntersect1(scene,&r,nullptr);return r;
}
V normal(Ray&r){
 Norm a=norms[r.prim];V n=(a.a*(1-r.u-r.v)+a.b*r.u+a.c*r.v).unit();
 return n.dot(r.d)>0?n*(-1.f):n;
}
V env(V p,V d){
 if(d.x>0.03f){
  float f=(2.95f-p.x)/d.x;V a=p+d*f;
  if(f>0&&a.y<-.69f&&a.y>-4.78f&&a.z<2.42f&&a.z>.04f){
   float win=sm((fabsf(frac((-a.y-.67f)/.95f)-.5f)-.435f)*26.f);
   return cool*((1-win*.91f)*(.42f+sm(a.z-.3f)*.63f));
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
  if(m.tex==12){a=x+floorf(y/.188f)*8.631f;b=y+z;}
  float v=grain(a,b)*(m.tex==12?.89f:1.64f);return c*V{1+v*.86f,1+v,1+v*1.23f};
 }
 case 4:{float a=x*203,b=(y+z)*230;return c*(.95f+noise(a,b)*.69f)+one*(.15f*sm((noise(a*2,b*2)-.36f)*11));}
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
 if(y>-.64f&&z>1.036&&z<1.69&&x>-1.66f&&t>5.85f) shade-=.33f*sm((z-1.21f)*4)*sm((t-5.85f)*2);
 V L=V{1.07,.958,.819}*(.246f+.214f*side+.103f*n.z-.034f*n.y)+V{1,.87,.73}*(.12f*sat(1-z*.57f));
 L=L+cool*((.27f+1.18f*facing)*window*shade)+V{1,.879,.728}*(2.58f*ray*max(0.f,.813f*n.x-.38f*n.y+.46f*n.z));
 if(x>2.95f)L=L+cool*1.07f;
 if(x>1.12f) L=L+cool*(.89f*sm((x-1.12f)*.54f)*(.38f+.62f*sm((2.49f-z)*1.16f)));
 if(z<.01f)L=L*(.78f+.27f*sm((-y-.45f)*1.77f));
 if(y>-.65f&&z>.89f&&x>-1.66f&&x<2.91f&&light>0){
  float h=x>.31f&&x<1.36f?1.612f:1.501f;
  if(z<h+.01f)L=L+warm*(light*.517f*cove(p,n,h,-.172)*sm((h+.01f-z)*24.f));
 }
 if(x>-2.43&&x<-1.66&&z>.85&&z<1.708&&y>-.61){
  float h=z>1.325?1.687f:1.315f;
  L=L*.69f+warm*(light*.457f*cove(p,n,h,-.26));
 }
 if(x>-1.66f&&x<-.49f&&z>1.50f&&z<2.66f&&y>-.39f){
  float h=z>2.077?2.616f:2.05f;
  L=L*.64f+warm*(disp*(.235f*cove(p,n,h,-.106f)+.126f));
 }
 if(x<-2.412f&&z<2.32f&&y>-.78f&&z>.04f)L=L*.74f;
 return L*(.056f+.944f*ao);
}
V shade(Ray r,float ao,int depth=0){
 V d=r.d;
 if(r.geom==~0u)return env(r.o,d);
 V p=r.o+d*r.f,n=normal(r);M m=mats[ids[r.prim]];
 int k=m.tex;
 if(k==10)return cool*(3.2f+d.z*2);
 if(k==8){
  if(p.z>2.68)return warm*6.f;
  if(p.z>1.92)return warm*(.22f+9*disp);
  if(p.z>1.2)return warm*(.24f+7*light);
  return warm*1.98f;
 }
 if(k==11)return m.col*1.06f;
 if(k==5){
  float a=.031f*sinf(p.x*89.76f+.28f)+.014f*noise(p.x*42,p.z*27);
  n=(n+V{a,0,.021f*noise(p.x*62,p.z*22)}).unit();
 }
 if(k==6){
  float q=(p.x+1.66f)*493.3f;
  n=(n+V{.14f*sinf(q),0,.001f}).unit();
 }
 float nv=sat(-d.dot(n));
 V reflected=d+n*(2*nv);
 if(k==6||k==7){
  float f=.032f+.88f*powf(1-nv,5);
  V through={.27,.148,.069};
  if(depth<7){
   V dir=d;
   if(k==6)dir=(d+V{.014f*sinf((p.x+1.66f)*493.3f),0,0}).unit();
   if(k==7)dir=(d-n*(.018f+.062f*sq(1-nv))).unit();
   Ray a=cast(p+dir*(k==6?.009f:.0047f),dir);
   float shadow=.88f;
   if(a.geom!=~0u&&k==6){
     V q=a.o+a.d*a.f;
     shadow=.63f+.36f*sm(min(q.x+1.63f,-.516f-q.x)*12)*sm(frac((q.z-1.53f)/.558f)*6);
   }
   through=shade(a,shadow,depth+1);
   if(k==6)through=through*V{.993,.966,.929}*(.963f+.053f*cosf((p.x+1.66f)*493.3f));
  }
  V ref=env(p,reflected);
  if(k==7){
   float a=sat(1-nv);
   if(p.z>2.095f&&p.z<2.208f)ref=ref+warm*(.68f+1.89f*disp);
   f=.052f+.76f*a*a*a;
   float streak=expf(-sq((reflected.x-.79f)*12))+expf(-sq((reflected.x+.694f)*17));
   ref=ref*.79f+one*(streak*.62f);
   if(depth<4)ref=ref+warm*(disp*(1.01f*sm((reflected.z-.49f)*2.7f)+streak*.85f+2.67f*expf(-sq((reflected.z-.825f)*34))));
   through=through*(.97f-.28f*a);
  }
  if(k==6)f=.04f+.118f*sq(sinf((p.x+1.66f)*493.3f))+.27f*powf(1-nv,4);
  if(k==6){
   float q=(p.x+1.66f)*493.3f;
   float stripe=powf(.5f+.5f*cosf(q),9);
   return through*(.954f-f*.45f)+ref*(f*.39f)+warm*(stripe*(.037f+disp*.061f));
  }
  return through*(1-f)+ref*f;
 }
 V col=basecolor(m,p,n)*ilum(p,n,ao);
 if(m.spec>.001){
  float spec=m.spec+(1-m.spec)*(k==12?.16f:.26f)*powf(1-nv,5);
  V ref=env(p,reflected);
  if(depth<1&&(m.spec>=.09f||k==12)){
   Ray a=cast(p+n*.00031f,reflected);
   if(a.geom!=~0u){
    V q=shade(a,.77f,depth+1);
    ref=k==12?mix(ref*.52f,q,.21f):q;
   }
  }
  if(k==12)spec*=.48f;
  else if(k==4)spec*=.325f;
  else if(k==5)spec*=.71f;
  else if(k==9)spec*=.87f;
  else if(m.col.x<.05f)spec*=.235f;
  else if(m.spec<.05f)spec*=.34f;
  else spec*=.58f;
  if(k==9&&m.spec>.4){
    ref=ref*(m.col*1.56f+one*.25f);
    if(m.spec>.7f)ref=ref+one*(1.87f*expf(-sq((reflected.x-.845f)*12))+1.8f*expf(-sq((reflected.x+.841f)*18)));
  }
  if(k==5)ref=ref+warm*(light*.19f*sm((p.z-1.17f)*3));
  col=mix(col,ref*(.48f+.52f*ao),spec);
 }
 if(p.x>3.6f)col=mix(col,cool*2.24f,.62f);
 return col;
}
struct Pixel{V n;float z,a;int id;};
int W,H,ns;V eye,F,X,Y;
V dir(float x,float y){return (F+X*(x-W*.5f)+Y*(H*.5f-y)).unit();}
float ambient(V p,V n,U seed){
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
   if(k!=6&&k!=7&&k!=11)occ+=1/(1+hit.f*2.92f);
  }
 }
 float vis=sq(1-1.00f*occ/ns);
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
void frame(int f,const char* path,float sx=0,float sy=0,float clip=0){
 double start=omp_get_wtime();build(f);auto shot=cam[f];
 eye=shot.pos;F=(shot.aim-eye).unit();X=F.cross(up).unit();Y=X.cross(F).unit();F=F*(H*shot.lens/36);
 // Optional off-axis film gate. Only camera rays use the front cut.
 const V forward=F.unit();
 if(sx!=0||sy!=0)F=F+X*sx+Y*sy;
 auto primaryRay=[&](V d){
   if(clip<=0)return cast(eye,d);
   const float cosine=max(.00001f,d.dot(forward));
   return cast(eye,d,500.f/cosine,clip/cosine);
 };
 int size=W*H;vector<Pixel> buf(size);vector<float> tmp(size);vector<V> col(size);
 #pragma omp parallel for schedule(dynamic,4)
 for(int y=0;y<H;y++)for(int x=0;x<W;x++){
  int i=y*W+x;V d=dir(x+.5f,y+.5f);Ray r=primaryRay(d);Pixel &p=buf[i];p.z=r.f;p.a=1;p.id=-1;
  if(r.geom!=~0u){
   p.id=ids[r.prim];p.n=normal(r);int k=mats[p.id].tex;
   if(k!=11&&k!=6&&k!=7&&k!=10&&k!=8)p.a=ambient(eye+d*r.f,p.n,i+19727u);
  }
 }
 for(int j=0;j<4;j++){
  int stride=(j&1)?W:1,rad=j<2?3:5;
  #pragma omp parallel for
  for(int y=0;y<H;y++)for(int x=0;x<W;x++){
   int i=y*W+x;auto &p=buf[i];float sum=0,w=0;int step=1;
   for(int s=-rad;s<=rad;s+=step){
    int k=i+stride*s;if(k<0||k>=size)continue;
    auto &q=buf[k];float diff=abs(q.z-p.z)/(.006f+p.z*.0049f);
    float weight=sat((q.n.dot(p.n)-.72f)*3.572f)/(1+.12f*s*s+diff*diff);
    sum+=weight*((j&1)?tmp[k]:q.a);w+=weight;
   }
   float v=w>.001?sum/w:p.a;
   if(j&1)p.a=v;else tmp[i]=v;
  }
 }
 #pragma omp parallel for schedule(dynamic,4)
 for(int y=0;y<H;y++)for(int x=0;x<W;x++){
  int i=y*W+x;auto &p=buf[i];
  auto edge=[&](int k){return k>=0&&k<size&&(buf[k].id!=p.id||fabsf(buf[k].z-p.z)>.017f||buf[k].n.dot(p.n)<.978f);};
  bool aa=(p.id>=0&&(mats[p.id].tex==6||mats[p.id].tex==7||mats[p.id].tex==5||mats[p.id].tex==4))||edge(i-1)||edge(i+1)||edge(i-W)||edge(i+W);
  int samples=aa?4:1;V c={};
  for(int j=0;j<samples;j++){
   V d=dir(x+(aa?(.125f+.25f*j):.5f),y+(aa?(.125f+.25f*((j*3+1)%4)):.5f));
   Ray r=primaryRay(d);float a=p.a;
   if(r.geom!=~0u&&ids[r.prim]!=p.id)a=.68f;
   c=c+shade(r,a);
  }
  col[i]=c/float(samples);
 }
 vector<V> glow(size),scratch(size);vector<unsigned char> out(size*3);
 #pragma omp parallel for
 for(int i=0;i<size;i++)glow[i]=col[i]*sat((col[i].x-1.025f)*.9f);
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
  swap(scratch,glow);
 }
 #pragma omp parallel for
 for(int i=0;i<size;i++){
  int x=i%W,y=i/W;float v=1-.13f*(sq(2.f*x/W-1)+sq(2.f*y/H-1));
  V c=(col[i]+glow[i]*.127f)*v;
  float grain=(randf(i+f*size)-.5f)*2.3f;
  for(int j=0;j<3;j++)out[3*i+j]=(unsigned char)clamp(film((&c.x)[j])*255+.5f+grain,.0f,255.f);
 }
 FILE* fp=fopen(path,"wb");fprintf(fp,"P6\n%d %d\n255\n",W,H);fwrite(out.data(),1,out.size(),fp);fclose(fp);
 rtcReleaseScene(scene);fprintf(stderr,"%d  %.2fs\n",f,omp_get_wtime()-start);
}
int main(int argc,char** argv){
 load();device=rtcNewDevice("threads=8");W=atoi(argv[1]);H=W*16/9;ns=atoi(argv[2]);
 for(int j=3;j<argc;j++){
 int a=atoi(argv[j]),b=a;sscanf(argv[j],"%d-%d",&a,&b);
 for(int k=a;k<=b;k++){char path[128];sprintf(path,"frames/%03d.ppm",k);frame(k,path);}
 }
 return 0;
}
