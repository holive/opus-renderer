// Standalone Story still integrator. Reuse the renderer's scene loader, BVH,
// interpolated mesh normals, camera, texture math and linear HDR sampler.
#define main opus_legacy_main
#include "../render.cpp"
#undef main
extern "C" void rtcReleaseDevice(P);

namespace pt {
constexpr float pi=3.14159265f;
float exposure=1.42f,windowPower=4.05f,ledPower=1.10f;
int bounces=3;
float sunPower=.95f;
struct RNG {
 U h;
 float next(){h+=0x9e3779b9u; return randf(h);}
};
struct Sample { float albedo,gx,gy,rough; };
vector<Sample> wood;
int rows,cols;
void readWood(){
 ifstream f("oak.bin",ios::binary);
 if(!f)return;
 f.read((char*)&rows,4); f.read((char*)&cols,4);
 if(rows<1||cols<1||rows>16384||cols>16384)throw runtime_error("invalid wood dimensions");
 wood.resize(size_t(cols)*rows);
 if(!f.read((char*)wood.data(),wood.size()*sizeof(Sample)))throw runtime_error("incomplete material");
}
Sample oak(float u,float v){
 if(wood.empty())return {1+grain(v,u),0,0,.45f};
 float x=frac(u)*cols,y=frac(v)*rows;
 return wood[(int(y)%rows)*cols+int(x)%cols];
}
struct Surface {
 V p,n,base;
 float rough,f0;
 int id,k;
};
struct Frame {
 V a,b,c;
 Frame(V n):c(n){a=n.cross(abs(n.z)<.94f?up:V{1,0,0}).unit();b=n.cross(a);}
 V hemisphere(float u,float v)const{
  u=sat(u);float rad=sqrtf(u),ang=2*pi*v;
  return (a*cosf(ang)+b*sinf(ang))*rad+c*sqrtf(1-u);
 }
};
inline V capped(V a,float limit){
 float v=max({a.x,a.y,a.z});
 return v>limit?a*(limit/v):a;
}
inline bool miss(Ray h){return h.geom==~0u||mats[ids[h.prim]].tex==10;}
inline V sky(V d){
 // A light woven shade on the rear opening reduces reflected sky glare.
 V L=dome.sample(d)*V{.75f,.993f,1.285f};
 float rear=sm((-d.y-.48f)*4.15f);
 return mix(capped(L,6.5f),capped(L,.57f)*.43f+cool*.169f,rear)*windowPower;
}
inline bool finiteRGB(V a){
 U bits[3];memcpy(bits,&a,12);
 for(U b:bits)if((b&0x7f800000u)==0x7f800000u)return false;
 return true;
}
Surface surface(Ray h,bool detail=true){
 int id=ids[h.prim];M m=mats[id];int k=m.tex;
 V p=h.o+h.d*h.f,n=normal(h),c=m.col;
 float rough=.48f,f0=.038f;
 if(k==2||k==3||k==12){
  if(k==12)c=c*V{1.13f,1.115f,1.082f};
  else c=c*V{1,.934f,.872f};
  if(detail){
   bool floor=k==12;
   bool cross=k==3||abs(n.z)>.6f;
   float u=cross?p.y+p.z:abs(n.y)>.6f?p.x:p.y;
   float v=cross?p.x:p.z;
   float offset=floor?randf((int)floorf(-p.y/.188f)):0;
   Sample s=oak(u/.71f+.7f*offset,v/2.19f+offset);
   if(floor){
    float seam=abs(p.y-.188f*roundf(p.y/.188f));
    float pixel=max(.0008f,h.f/sqrtf(F.len2())/max(.22f,-h.d.z));
    c=c*(1-.26f*min(1.f,.0013f/pixel)*sm(1-seam/pixel));
   }
   c=c*(1+(s.albedo-1)*(floor?.79f:1.07f));
   V t=cross?V{0,1,0}:abs(n.y)>.6f?V{1,0,0}:V{0,1,0};
   n=(n+(t*s.gx+(cross?V{1,0,0}:up)*s.gy)*.68f).unit();
   rough=s.rough+(floor?.025f:-.035f);
  }
 }else if(k==5){
  c=c*V{.956f,1.29f,1.346f};rough=.097f;f0=.088f;
  if(detail)n=(n+V{.053f*noise(p.x*64,p.z*9)+.018f*noise(p.x*142,p.z*28),0,.026f*noise(p.x*33,p.z*18)}).unit();
 }else if(k==4){
  c=c*.56f;rough=.084f;f0=.096f;
  if(detail){
   float u=p.x,v=p.z+p.y;
   float phase=u*2.08f-v*1.33f+noise(u*7,v*6)*.33f+noise(u*41,v*32)*.097f+noise(u*136,v*127)*.026f;
   float vein=sm((.012f-abs(frac(phase)-.5f))*110)*sm(7*noise(u*9,v*7));
   c=c*(1+.65f*noise(u*353,v*344))+V{.52,.49,.46}*(vein+.37f*sm(22*(noise(u*225,v*216)-.409f)));
   n=(n+V{noise(u*67,v*40),noise(u*41,v*25),0}*.006f).unit();
  }
 }else if(k==9){
  rough=id==12?.066f:.289f;
  f0=id==12?.85f:.52f;
  c=c*.115f;
  if(detail){
   float line=noise(p.x*9+p.y*12,p.z*832);
   n=(n+up*(line*.009f)).unit();rough+=.038f*line+.033f*noise(p.x*10,p.z*11);
  }
 }else if(k==1){rough=.76f;f0=.012f;if(detail)c=c*(1+.033f*noise(p.x*150+p.y*165,p.z*113+p.y*97));}
 else if(k==0){
  if(id==5){c=c*V{.908f,.985f,1.117f};rough=.367f;}
  if(id==7){rough=.4f;c=c*.88f;}
  if(id==14){rough=.068f;f0=.104f;}
  if(id==8||id==10){rough=.305f;f0=.053f;}
  if(id==23||id==24){rough=.076f;f0=.062f;}
  if(id>=26&&id<=31){f0=.016f;c=c*1.43f;}
 }
 if(detail&&k!=1){
  float film=noise(p.x*16+p.y*12,p.z*12+p.y*6);
  rough+=film*.048f;
  if(k==9||id==14||id==5){
   auto w=wearAt(p.x+p.y,p.z,h.f/sqrtf(F.len2()));
   rough+=w.oil*.10f+w.scratch*.11f;
  }
 }
 return {p,n,c,clamp(rough,.034f,.91f),f0,id,k};
}
struct Line {float a,b,y,z,power;V color;};
const V strip={1,.622f,.341f},ceilingRGB={1,.971,.933};
Line lights[]={
 {-3.17,2.71,-1.03,2.692,.248,ceilingRGB},{-3.17,2.71,-1.49,2.692,.255,ceilingRGB},
 {-1.656,.31,-.17,1.492,.317,strip},{.31,1.36,-.17,1.607,.323,strip},{1.36,2.89,-.17,1.475,.321,strip},
 {-2.407,-1.68,-.26,1.68,.245,strip},{-2.407,-1.68,-.26,1.308,.208,strip},
 {-1.625,-.526,-.141,2.610,.465,strip},{-1.625,-.526,-.141,2.048,.496,strip}
};
inline V emit(V p){return p.z>2.68f?ceilingRGB*23:strip*(p.z<1?3:19*ledPower);}
inline float visible(V o,V d,float t){
 if(t<.0006f)return 0;
 float pass=1;
 for(int j=0;j<5;j++){
  Ray h=cast(o,d,t);
  if(miss(h))return pass;
  int k=mats[ids[h.prim]].tex;
  if(k==8)return pass;
  if(k!=6&&k!=7)return 0;
  float step=h.f+.005f;
  pass*=.91f;o=o+d*step;t-=step;
  if(t<.001f)return pass;
 }
 return 0;
}
// Sample an elongated emitter in angular space along its length. The
// inverse-square term cancels the Jacobian except for the radial distance.
inline V lineLight(Surface s,Line L,float u){
 V p=s.p;
 float dz=L.z-p.z,dy=L.y-p.y;
 if(dz<=.0001f)return {};
 float radius=sqrtf(dz*dz+dy*dy+.000035f);
 float lo=atan2f(L.a-p.x,radius),hi=atan2f(L.b-p.x,radius);
 float dx=radius*tanf(mix(lo,hi,u));
 V dir=V{dx,dy,dz};float len=sqrtf(dir.len2());dir=dir/len;
 float nl=s.n.dot(dir);
 if(nl<=0)return {};
 float pass=visible(p+s.n*.00024f,dir,len-.0008f);
 return L.color*(pass*nl*dir.z*L.power*ledPower*(hi-lo)/(pi*radius));
}
inline V direct(Surface s,RNG& rng,bool primary){
 V p=s.p,n=s.n,result={};
 if(s.k==8)return {};
 // Two openings are sampled by area, with the geometry term converted
 // to solid angle. Test occlusion all the way to the exterior.
 bool side=rng.next()<.72f;
 V target=side?V{2.925f,-.682f-rng.next()*5.14f,.06f+2.375f*rng.next()}:V{.33f+rng.next()*2.64f,-6.04f,.14f+2.24f*rng.next()};
 V d=target-p;float r2=d.len2();d=d.unit();
 float nd=n.dot(d),w=side?d.x:-d.y;
 if(nd>0&&w>0){
  float pdfInv=(side?5.14f*2.375f/.72f:2.64f*2.24f/.28f);
  float pass=visible(p+n*.00038f,d,60);
  if(pass>0)result=sky(d)*min(2.45f,pass*nd*w*pdfInv/(pi*r2));
 }
 // The broad directional component is sampled through the actual windows.
 if(sunPower>0){
  V solar=V{.84f,-.31f+.076f*(rng.next()-.5f),.415f+.082f*(rng.next()-.5f)}.unit();
  float w=n.dot(solar);
  if(w>0&&p.z+(.385f)*(2.91f-p.x)<2.6f)
   result=result+V{1,.922f,.857f}*(sunPower*w*visible(p+n*.0003f,solar,34.f));
 }
 if(p.z<2.68f&&p.y<-.325f){
  int j=rng.next()<.5f;
  result=result+lineLight(s,lights[j],rng.next())*2;
 }
 if(light>.01f&&p.z>.81f&&p.y>-.77f){
  if(p.x<-1.66f&&p.z<1.69f)result=result+lineLight(s,lights[p.z>1.325f?5:6],rng.next());
  if(p.x>=-1.66f&&p.z<1.628f){
   for(int j=2;j<5;j++)if(p.x>lights[j].a-.91f&&p.x<lights[j].b+.91f)
     result=result+lineLight(s,lights[j],rng.next());
  }
  if(p.x>-1.666f&&p.x<-.485f&&p.z>1.5f&&p.y>-.424f)
   result=result+lineLight(s,lights[p.z>2.077f?7:8],rng.next());
 }
 return finiteRGB(result)?capped(result,primary?16:6):V{};
}
V irradiance(Surface s,RNG& rng,int steps){
 V sum={},beta=one;
 for(int j=0;j<=steps;j++){
  sum=sum+direct(s,rng,j==0)*beta;
  if(j==steps)break;
  V d=Frame(s.n).hemisphere(rng.next(),rng.next());
  V o=s.p+s.n*.00032f;
  Ray h=cast(o,d);
  for(int l=0;l<4&&!miss(h);l++){
   int k=mats[ids[h.prim]].tex;
   if(k!=6&&k!=7)break;
   o=h.o+d*(h.f+.0062f);h=cast(o,d);beta=beta*.91f;
  }
  if(miss(h))break; // sky and LED hits already estimated with explicit light sampling
  s=surface(h,false);
  if(s.k==8||s.k==6||s.k==7)break;
  beta=beta*s.base*(1-s.f0);
  if(luminance(beta)<.009f)break;
 }
 return sum;
}
inline V reflect(V d,V n){return d-n*(2*d.dot(n));}
inline V mirrorRadiance(V p,V d,RNG& rng){
 Ray h=cast(p,d);
 for(int j=0;j<3&&!miss(h);j++){
  int k=mats[ids[h.prim]].tex;
  if(k!=6&&k!=7)break;
  h=cast(h.o+d*(h.f+.0064f),d);
 }
 if(miss(h))return sky(d);
 Surface s=surface(h,false);
 if(s.k==8)return emit(s.p);
 if(s.k==9||s.k==4||s.id==14){
  V r=reflect(d,s.n);
  Ray b=cast(s.p+s.n*.00039f,r);
  if(miss(b))return sky(r)*s.f0;
  if(mats[ids[b.prim]].tex==8)return emit(b.o+r*b.f)*s.f0;
 }
 // One explicit light sample and a diffuse tail for glossy paths.
 return s.base*(V{.113f,.115f,.107f}+direct(s,rng,false)*.72f);
}
inline V glossy(Surface s,V d,RNG& rng){
 float nv=sat(-s.n.dot(d));
 if(nv<=.0001f)return {};
 float a=s.rough*s.rough;
 float u=rng.next(),v=rng.next();
 float st2=u*a*a/max(.000001f,1-u+a*a*u);
 V h=Frame(s.n).hemisphere(st2,v);
 V reflected=reflect(d,h);
 float nl=s.n.dot(reflected),vh=-d.dot(h),nh=s.n.dot(h);
 if(nl<=0||vh<=0)return {};
 auto g=[a](float w){return 2*w/(w+sqrtf(a*a+(1-a*a)*w*w));};
 float weight=g(nl)*g(nv)*vh/max(.00001f,nv*nh);
 V l=mirrorRadiance(s.p+s.n*.0004f,reflected,rng);
 V value=l*(fresnel(s.f0,vh)*weight);
 if(!finiteRGB(value))return {};
 return capped(value,s.k==9?7:s.k==5?.78f:s.k==4||s.id==14?1.25f:.38f);
}
struct Layer { Surface s; V view,glass,through;float z;};
Layer trace(V d,RNG& rng){
 V o=eye,trans=one,ref={};
 Ray h=cast(o,d);
 float z=h.f;
 for(int b=0;b<7&&!miss(h);b++){
  int k=mats[ids[h.prim]].tex;
  if(k!=6&&k!=7)break;
  V p=h.o+d*h.f,n=normal(h);
  float wave=sinf(493.3f*(p.x+1.66f));
  if(k==6)n=(n+V{.0038f*wave,0,0}).unit();
  float mu=sat(-n.dot(d)),fr=fresnel(.041f,mu);
  V r=reflect(d,n);
  V rad={};
  int samples=k==6?8:3;
  for(int i=0;i<samples;i++)rad=rad+mirrorRadiance(p+n*.00041f,r,rng);
  rad=rad/float(samples);
  if(k==7){
   // Thin blown glass highlights from the long shelf lights.
   float shine=gaussian(r.z-.41f,.037f)+.27f*gaussian(r.z-.9f,.024f);
   rad=rad+strip*(disp*shine*3.45f);
  }
  if(k==6)rad=capped(rad,.77f)*.65f;
  ref=ref+trans*rad*fr;
  trans=trans*V{.995f,.989f,.977f}*(1-fr);
  d=k==6?(d+V{.0016f*wave,0,0}).unit():(d-n*(.011f+.029f*sq(1-mu))).unit();
  o=p+d*(k==6?.00645f/max(.41f,mu):.0038f);
  h=cast(o,d);z=sqrtf((o-eye).len2())+h.f;
 }
 if(miss(h))return {{{},{},one,0,0,-1,10},d,ref+trans*sky(d),{},70};
 auto s=surface(h);
 if(s.k==8)return {s,d,ref+trans*emit(s.p),{},z};
 return {s,d,ref,trans,z};
}
struct Pixel7 {V n,albedo,add,base;float z,rough;int id;};
vector<Pixel7> guide;
vector<V> diff,spec;
void primary(int spp){
 #pragma omp parallel for schedule(dynamic,2)
 for(int y=0;y<H;y++)for(int x=0;x<W;x++){
  int i=y*W+x;RNG rng{hash32(i+8263)};
  Layer q=trace(dir(x+.5f,y+.5f),rng);
  Surface s=q.s;
  guide[i]={s.n,s.base*q.through,q.glass,q.through,q.z,s.rough,s.id};
  if(s.k==10||s.k==8)continue;
  V a={},b={};
  int nr=s.k==1?max(1,spp/6):s.k==4||s.k==5||s.k==9||s.id==14?spp*2:max(2,spp/2);
  for(int j=0;j<spp;j++)a=a+irradiance(s,rng,bounces);
  for(int j=0;j<nr;j++)b=b+glossy(s,q.view,rng);
  diff[i]=finiteRGB(a)?a*((1-s.f0)/spp):V{.32f,.29f,.27f};
  spec[i]=finiteRGB(b)?b/float(nr):V{};
 }
}
// Edge-guided à trous filtering of illumination, keeping material texture
// outside the filter. Stop rough reflections earlier than diffuse transport.
void clean(vector<V>& src,bool mirror){
 vector<V> temp(W*H);
 for(int step=1;step<=(mirror?4:8);step*=2){
  for(int axis:{0,1}){
   #pragma omp parallel for
   for(int y=0;y<H;y++)for(int x=0;x<W;x++){
    int i=y*W+x;auto &p=guide[i];
    if(p.id<0||p.rough==0){temp[i]=src[i];continue;}
    V sum=src[i]*6;float total=6;
    for(int e:{-2,-1,1,2}){
     int dx=axis?0:e*step,dy=axis?e*step:0;
     if(x+dx<0||x+dx>=W||y+dy<0||y+dy>=H)continue;
     int j=i+dx+W*dy;auto &q=guide[j];
     if(p.id!=q.id)continue;
     float w=sat(1-(1-p.n.dot(q.n))*(mirror?60:12));
     float dz=(p.z-q.z)/(.002f+p.z*(.0023f+.0024f*step));
     w*=((abs(e)==1)?4.f:1.f)/(1+dz*dz);
     if(step>=2){
      float d=(luminance(src[i])-luminance(src[j]));
      float tol=(mirror?.042f:.108f)+.27f*luminance(src[i]);
      w/=1+sq(d/tol);
     }
     total+=w;sum=sum+src[j]*w;
    }
    float blend=mirror?sm((p.rough-.04f)*9/step+.18f):1;
    temp[i]=mix(src[i],sum/total,blend);
   }
   src.swap(temp);
  }
 }
}
float curve(float x){
 x=max(0.f,x-.002f);
 float v=x*(1.72f*x+.19f)/(1.59f*x*x+.91f*x+.18f);
 return powf(sat(v),.454545f);
}
void finish(const string& out){
 vector<V> col(W*H),tmp(W*H);
 for(int i=0;i<W*H;i++)col[i]=(guide[i].albedo*diff[i]+spec[i]*guide[i].base+guide[i].add)*exposure;
 for(int i=0;i<W*H;i++)tmp[i]=capped(col[i]*sm((luminance(col[i])-1.32f)*.55f),6.f);
 vector<V> buf(W*H);
 for(int pass=0;pass<6;pass++){
  int s=1<<(pass/2+1);
  #pragma omp parallel for
  for(int y=0;y<H;y++)for(int x=0;x<W;x++){
   V sum={};
   for(int j=-2;j<=2;j++){
    int u=clamp(x+(pass%2?0:j*s),0,W-1),v=clamp(y+(pass%2?j*s:0),0,H-1);
    sum=sum+tmp[u+W*v]*(j==0?6.f:abs(j)==1?4.f:1.f);
   }
   buf[y*W+x]=sum/16;
  }
  tmp.swap(buf);
 }
 ofstream file(out,ios::binary); file<<"P6\n"<<W<<" "<<H<<"\n255\n";
 for(int i=0;i<W*H;i++){
  float a=2.f*(i%W)/W-1,b=2.f*(i/W)/H-1;
  V c=(col[i]+tmp[i]*.068f)*(1-.091f*(a*a+b*b));
  if(!finiteRGB(c))throw runtime_error("invalid output");
  float grain=(randf(i+71381)-.5f)*1.65f;
  for(float f:{c.x,c.y,c.z})file.put((unsigned char)clamp(255*curve(f)+grain+.5f,0.f,255.f));
 }
 if(!file)throw runtime_error("write failed");
}
}
int main(int argc,char** argv){
 using namespace pt;
 if(argc<5)return 64;
 W=atoi(argv[1]);H=W*16/9;int spp=atoi(argv[2]),f=atoi(argv[3]);
 if(W<64||W>4320||spp<1||spp>4096||f<0||f>=360)return 64;
 if(argc>5)exposure=stof(argv[5]);
 if(argc>6)windowPower=stof(argv[6]);
 if(argc>7)ledPower=stof(argv[7]);
 if(argc>10)sunPower=stof(argv[10]);
 if(argc>8)bounces=stoi(argv[8]);
 double start=omp_get_wtime();
 if(bounces<0||bounces>12||W%9||windowPower<0||ledPower<0||exposure<=0||sunPower<0)return 64;
 if(!ifstream("env.pfm")||!ifstream("k.bin"))return 66;
 dome.load("env.pfm",1,argc>9?stof(argv[9]):10);
 if(!getenv("OPUS_NO_WOOD"))readWood();
 load();device=rtcNewDevice("threads=8");build(f);
 auto shot=cam[f];eye=shot.pos;F=(shot.aim-eye).unit();X=F.cross(up).unit();Y=X.cross(F).unit();F=F*(H*shot.lens/36);
 guide.resize(W*H);diff.resize(W*H);spec.resize(W*H);
 primary(spp);
 cerr<<"trace "<<omp_get_wtime()-start<<endl;
 clean(diff,false);clean(spec,true);
 finish(argv[4]);rtcReleaseScene(scene);rtcReleaseDevice(device);
 cerr<<"total "<<omp_get_wtime()-start<<endl;
}
