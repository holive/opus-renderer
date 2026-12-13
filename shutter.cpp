// Screen-space shutter integration from the animated Blender transforms.
#define main renderer_main
#include "render.cpp"
#undef main
V transform(V p,const Pose &a,const Pose &b){
 float c=cosf(a.a),s=sinf(a.a);p=p-a.tr;
 V local={(p.x*c+p.y*s)/a.scale.x,(p.y*c-p.x*s)/a.scale.y,p.z/a.scale.z};
 c=cosf(b.a);s=sinf(b.a);local=local*b.scale;
 return b.tr+V{c*local.x-s*local.y,s*local.x+c*local.y,local.z};
}
struct View{
 V e,z,x,y;float l;
 View(Shot a){e=a.pos;z=(a.aim-e).unit();x=z.cross(up).unit();y=x.cross(z).unit();l=a.lens*H/36;}
 V project(V p){p=p-e;float q=l/p.dot(z);return {q*x.dot(p),-q*y.dot(p),0};}
};
struct rgb{unsigned char a,b,c;V asV()const{return {float(a),float(b),float(c)};}};
// Previous-frame lookup, camera depth, geometry identity and shutter travel.
// The previous image contains resolved, unblurred RGB, never motion blur.
struct Motion { float px,py,z,previousZ,dx,dy; int id; };
struct History { rgb color; float z; int id; };
#pragma omp declare target
inline float bound(float x,float a,float b){return x<a?a:x>b?b:x;}
inline float channel(rgb p,int c){return c==0?p.a:c==1?p.b:p.c;}
inline rgb pack(float *v){return {(unsigned char)(v[0]+.5f),(unsigned char)(v[1]+.5f),(unsigned char)(v[2]+.5f)};}
inline void resolve(int i,int width,int height,const rgb* raw,const Motion* mv,
                    const History* old,History* out,bool useHistory){
 Motion m=mv[i];
 out[i]={raw[i],m.z,m.id};
 int x=i%width,y=i/width;
 if(!useHistory||m.id<0||x<1||y<1||x>=width-1||y>=height-1||
    !(m.px>=0&&m.px<width-1&&m.py>=0&&m.py<height-1))return;
 int ix=int(m.px),iy=int(m.py);
 float fx=m.px-ix,fy=m.py-iy,weight=0,v[3]={};
 for(int k=0;k<4;k++){
  History h=old[(iy+k/2)*width+ix+(k%2)];
  if(m.id!=h.id || fabsf(h.z-m.previousZ)>.004f+.003f*m.previousZ)continue;
  float w=(k%2?fx:1-fx)*(k/2?fy:1-fy);
  weight+=w;
  for(int c=0;c<3;c++)v[c]+=channel(h.color,c)*w;
 }
 if(weight<.35f)return;
 float delta=0;
 for(int c=0;c<3;c++){
  float low=255,high=0;
  for(int j=-1;j<=1;j++)for(int k=-1;k<=1;k++){
   float u=channel(raw[i+j*width+k],c);
   low=fminf(low,u);high=fmaxf(high,u);
  }
  v[c]=bound(v[c]/weight,low,high);
  delta=fmaxf(delta,fabsf(v[c]-channel(raw[i],c)));
 }
 float blend=.71f*weight/(1+delta*.017f+(fabsf(m.dx)+fabsf(m.dy))*.26f);
 for(int c=0;c<3;c++)v[c]=blend*v[c]+(1-blend)*channel(raw[i],c);
 out[i].color=pack(v);
}
inline void expose(int i,int w,int h,const History* clean,const Motion* mv,rgb* img){
 Motion m=mv[i];float len=sqrtf(m.dx*m.dx+m.dy*m.dy);
 if(len<.86f){img[i]=clean[i].color;return;}
 int count=int(bound(len*1.35f+1,3,26));
 float v[3]={};
 for(int j=0;j<count;j++){
  float t=(j+.5f)/count-.5f;
  float x=bound(i%w+t*m.dx,0,w-1.001f),y=bound(i/w+t*m.dy,0,h-1.001f);
  int k=int(y)*w+int(x);x-=int(x);y-=int(y);
  for(int c=0;c<3;c++){
   float a=(1-x)*channel(clean[k].color,c)+x*channel(clean[k+1].color,c);
   float b=(1-x)*channel(clean[k+w].color,c)+x*channel(clean[k+w+1].color,c);
   v[c]+=((1-y)*a+y*b)/count;
  }
 }
 img[i]=pack(v);
}
#pragma omp end declare target
void develop(int w,int h,const rgb* raw,const Motion* mv,const History* prev,
             History* clean,rgb* img,bool history,bool gpu){
 const int n=w*h;
 if(gpu){
  #pragma omp target data map(to: raw[0:n],mv[0:n],prev[0:n]) map(from: clean[0:n],img[0:n])
  {
   #pragma omp target teams distribute parallel for
   for(int i=0;i<n;i++)resolve(i,w,h,raw,mv,prev,clean,history);
   #pragma omp target teams distribute parallel for
   for(int i=0;i<n;i++)expose(i,w,h,clean,mv,img);
  }
 }else{
  #pragma omp parallel for
  for(int i=0;i<n;i++)resolve(i,w,h,raw,mv,prev,clean,history);
  #pragma omp parallel for
  for(int i=0;i<n;i++)expose(i,w,h,clean,mv,img);
 }
}
int main(int argc,char**argv){
 if(argc!=3)return 64;
 int first=atoi(argv[1]),last=atoi(argv[2]);
 if(first<0||last>359||first>last)return 64;
 bool gpu=false;
 string mode=getenv("OPUS_DEVICE")?getenv("OPUS_DEVICE"):"cpu";
 if(mode=="gpu"||mode=="auto"){
  if(omp_get_num_devices()>0){
   int onHost=1;
   #pragma omp target map(from:onHost)
   {onHost=omp_is_initial_device();}
   gpu=!onHost;
  }
  if(!gpu&&mode=="gpu"){fprintf(stderr,"No active OpenMP offload device\n");return 2;}
 }else if(mode!="cpu"&&mode!="target-test")return 64;
 fprintf(stderr,"Resolve and shutter: %s\n",gpu?"GPU":mode=="target-test"?"OpenMP target test":"CPU");
 load();device=rtcNewDevice("threads=3");W=1080;H=1920;
 int size=W*H;
 vector<History> previous(size),clean(size);
 vector<rgb> raw(size),img(size);
 vector<Motion> field(size);
 for(int f=first;f<=last;f++){
  char file[128];sprintf(file,"frames/%03d.ppm",f);
  ifstream input(file,ios::binary);string header;int w=0,h=0,maximum=0;
  if(!(input>>header>>w>>h>>maximum)||header!="P6"||w!=W||h!=H||maximum!=255||
     input.get()!='\n'||!input.read((char*)raw.data(),size*3)){
    fprintf(stderr,"Invalid or missing %s\n",file);return 1;
  }
  build(f);int before=max(f-1,0),after=min(f+1,359);
  if(f==198||f==276)before=f;
  if(f==197||f==275)after=f;
  View v(cam[f]),prev(cam[before]),next(cam[after]);
  vector<int> group;group.reserve(ids.size());
  for(auto&p:parts)if(poses[f][p.group].scale.x>0)group.insert(group.end(),p.tri.size(),p.group);
  const float jx=jitter(f,2),jy=jitter(f,3);
  #pragma omp parallel for schedule(dynamic,8)
  for(int y=0;y<H;y++)for(int x=0;x<W;x++){
   Motion &m=field[y*W+x];m={};m.id=-1;
   V d=(v.z*v.l+v.x*(x+.5f+jx-W/2)-v.y*(y+.5f+jy-H/2)).unit();
   Ray r=cast(v.e,d);
   if(r.geom==~0u)continue;
   int i=group[r.prim];V p=v.e+d*r.f;auto aa=poses[f][i],bb=poses[before][i],cc=poses[after][i];
   if(aa.scale.x<=0||aa.scale.z<=0||aa.scale.y<=0||bb.scale.x<=0||cc.scale.x<=0)continue;
   V old=transform(p,aa,bb),future=transform(p,aa,cc);
   if((old-prev.e).dot(prev.z)<.001f||(future-next.e).dot(next.z)<.001f)continue;
   V q=prev.project(old),delta=q-v.project(p);
   V vel=(next.project(future)-q)*(.46f/(after-before));
   vel=vel*min(1.f,21.f/(sqrtf(vel.len2())+.001f));
   m={x+delta.x,y+delta.y,(p-v.e).dot(v.z),(old-prev.e).dot(prev.z),vel.x,vel.y,
      i*int(mats.size())+ids[r.prim]};
  }
  bool blend=f!=first&&f!=before&&!getenv("OPUS_NO_HISTORY");
  develop(W,H,raw.data(),field.data(),previous.data(),clean.data(),img.data(),
          blend,gpu||mode=="target-test");
  previous.swap(clean);rtcReleaseScene(scene);
  sprintf(file,"prints/%03d.ppm",f);
  ofstream output(file,ios::binary);
  output<<"P6\n"<<W<<" "<<H<<"\n255\n";
  if(!output.write((char*)img.data(),3*size).flush())return 1;
  fprintf(stderr,"%d\n",f);
 }
}
