// Latitude-longitude illumination in scene-linear RGB. +Z is up, +X is
// the middle of the image, positive rotation moves that meridian toward +Y.
struct Dome {
 int w=0,h=0;
 float gain=1,turn=0;
 vector<V> pixels;
 bool enabled() const { return !pixels.empty()&&gain>0; }
 void load(const char* path,float intensity,float degrees){
  if(!path||!*path||intensity==0)return;
  ifstream f(path,ios::binary);
  string type;
  float scale;
  if(!(f>>type>>w>>h>>scale)||type!="PF"||scale!=-1||w<2||h<2||
     w!=2*h||w>16384||intensity<0||f.get()!='\n')
    throw runtime_error("Expected 2:1 little-endian RGB PFM from dome_convert.py");
  static_assert(sizeof(V)==12,"PFM requires packed float triplets");
  pixels.resize(size_t(w)*h);
  if(!f.read((char*)pixels.data(),pixels.size()*sizeof(V)))throw runtime_error("Short dome payload");
  turn=degrees/360;gain=intensity;
 }
 V sample(V d) const {
  float x=frac(.5f+atan2f(d.y,d.x)*.1591549431f-turn)*w-.5f;
  float y=clamp((.5f+asinf(clamp(d.z,-1.f,1.f))*.318309886f)*h-.5f,0.f,float(h-1));
  int i=floorf(x),j=int(y),a=(i+w)%w,b=(a+1)%w;
  auto row=[&](int k){return mix(pixels[k*w+a],pixels[k*w+b],x-i);};
  return mix(row(j),row(min(j+1,h-1)),y-j)*gain;
 }
} dome;
inline bool openSky(Ray h){return h.geom==~0u||mats[ids[h.prim]].tex==10;}
inline V domeReflection(V p,V n,V d,V local,float weight){
 if(!dome.enabled()||d.dot(n)<=0)return local;
 Ray h=cast(p+n*.0005f,d);
 return openSky(h)?mix(local,dome.sample(d),weight):local;
}
