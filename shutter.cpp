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
int main(int argc,char**argv){
 load();device=rtcNewDevice("threads=3");W=1080;H=1920;
 for(int f=atoi(argv[1]);f<=atoi(argv[2]);f++){
  char a[128],b[128];sprintf(a,"frames/%03d.ppm",f);sprintf(b,"prints/%03d.ppm",f);
  while(true){auto fp=fopen(a,"rb");if(fp){fseek(fp,0,SEEK_END);bool complete=ftell(fp)==17+3*W*H;fclose(fp);if(complete)break;}usleep(150000);}
  FILE *fp=fopen(a,"rb");fseek(fp,17,SEEK_SET);
  vector<rgb> raw(W*H),img(W*H);
  if(fread(raw.data(),3,W*H,fp)!=size_t(W*H))abort();
  fclose(fp);
  build(f);int before=max(f-1,0),after=min(f+1,359);
  if(f==198||f==276)before=f;
  if(f==197||f==275)after=f;
  View v(cam[f]),prev(cam[before]),next(cam[after]);
  vector<int> group;group.reserve(ids.size());
  for(auto&p:parts)if(poses[f][p.group].scale.x>0)group.insert(group.end(),p.tri.size(),p.group);
  const int G=3;int width=W/G,height=H/G;
  vector<V> field(width*height);
  #pragma omp parallel for schedule(dynamic,8)
  for(int y=0;y<height;y++)for(int x=0;x<width;x++){
   V d=(v.z*v.l+v.x*((x+.5f)*G-W/2)-v.y*((y+.5f)*G-H/2)).unit();
   Ray r=cast(v.e,d);
   if(r.geom==~0u)continue;
   int i=group[r.prim];V p=v.e+d*r.f;auto aa=poses[f][i],bb=poses[before][i],cc=poses[after][i];
   if(bb.scale.x==0||cc.scale.x==0||aa.scale.z==0||aa.scale.y==0)continue;
   V vel=(next.project(transform(p,aa,cc))-prev.project(transform(p,aa,bb)))*(.46f/(after-before));
   float len=sqrtf(vel.len2());field[y*width+x]=vel*min(1.f,21.f/(len+.001f));
  }
  #pragma omp parallel for
  for(int y=0;y<H;y++)for(int x=0;x<W;x++){
   int k=y*W+x;V v=field[(y/G)*width+(x/G)];
   float len=sqrtf(v.len2());if(len<.86f){img[k]=raw[k];continue;}
   int ns=clamp(int(len*1.35f)+1,3,26);V c={};
   for(int j=0;j<ns;j++){
    float q=(j+.5f)/ns-.5f;
    float px=clamp(x+q*v.x,0.f,W-1.0001f),py=clamp(y+q*v.y,0.f,H-1.0002f);
    int h=int(py)*W+int(px);float a=frac(px),b=frac(py);
    c=c+mix(mix(raw[h].asV(),raw[h+1].asV(),a),mix(raw[h+W].asV(),raw[h+W+1].asV(),a),b);
   }
   c=c/ns+one*.5f;img[k]={(unsigned char)c.x,(unsigned char)c.y,(unsigned char)c.z};
  }
  rtcReleaseScene(scene);fp=fopen(b,"wb");fprintf(fp,"P6\n%d %d\n255\n",W,H);fwrite(img.data(),3,W*H,fp);fclose(fp);
  fprintf(stderr,"%d\n",f);
 }
}
