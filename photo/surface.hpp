// Physical-space polish variation. Coverage is attenuated when ridge spacing
// is smaller than the pixel footprint. Finger marks modulate reflection only.
struct Wear { float oil, scratch, haze; };
inline Wear wearAt(float x,float y,float pixel){
 float u=x*5.7f,v=y*5.7f;
 int i=floorf(u),j=floorf(v);
 U seed=hash32((U)i+16777619u*j);
 float dx=(frac(u)-.5f)*.17544f,dy=(frac(v)-.5f)*.17544f;
 float spot=0;
 if(randf(seed)>.68f){
  float a=dx+.024f*(randf(seed+3)-.5f);
  float b=dy+.042f*(randf(seed+7)-.5f);
  float r=sqrtf(sq(a*1.31f)+sq(b+.34f*a));
  if(r<.026f){
   float ridge=cosf(r*10832+noise(x*121,y*132)*2);
   spot=sm((.025f-r)*73)*(.68f+.32f*ridge/(1+sq(pixel*3200)));
  }
 }
 float sigma=max(.00019f,pixel*.63f);
 float line=gaussian(dy+.48f*dx*(randf(seed+73)-.5f)-.021f,sigma);
 float cut=line*sm((.033f-fabsf(dx))*68)*sat(.00024f/sigma)*sm((randf(seed+635)-.78f)*5);
 return {spot,cut,noise(x*12,y*11)+.35f*noise(x*38,y*51)};
}
inline float coatGGX(V n,V eyeDir,V lamp,float rough){
 float nl=sat(n.dot(lamp)),nv=sat(n.dot(eyeDir));
 if(nl*nv<.0001f)return 0;
 V h=(eyeDir+lamp).unit();
 float nh=sat(n.dot(h)),a2=sq(sq(rough))+.031f;
 float D=a2/(3.141593f*sq(1+(a2-1)*nh*nh));
 auto G=[a2](float u){return 2*u/(u+sqrtf(a2+(1-a2)*u*u));};
 return D*fresnel(.04f,eyeDir.dot(h))*G(nl)*G(nv)/(4*nv);
}
V surfaceLayer(Ray h,V lit,float ao){
 if(h.geom==~0u)return lit;
 M m=mats[ids[h.prim]];int k=m.tex;
 bool paint=k==0&&m.spec>=.024f&&m.spec<.075f;
 bool enamel=k==0&&m.spec>.1f;
 if(!paint&&!enamel&&k!=2&&k!=3&&k!=9&&k!=12&&k!=4)return lit;
 V p=h.o+h.d*h.f,n=normal(h);
 if(storyMode){
  if(k==12)lit=lit*V{1.109f,1.027f,.961f};
  if(paint)lit=lit*V{.954f,.931f,.895f};
  if(k==9&&m.spec<.71f)lit=lit*.817f;
  if(k==0&&m.spec>.1f&&m.col.x>.4f)lit=lit*.71f;
 }
 float nv=sat(-n.dot(h.d)),px=h.f/(sqrtf(F.len2())*max(.26f,nv));
 float x=fabsf(n.y)>fabsf(n.x)?p.x:p.y,y=p.z;
 if(fabsf(n.z)>.6f){x=p.x;y=p.y;}
 V source=storyMode?V{2.88,-2.2,1.6}:rig.key;
 V light=(source-p).unit(),view=h.d*(-1);
 float grazing=sq(1-nv);
 if(k==2||k==3||(storyMode&&k==12)){
  float u=k==2?y:x,v=k==2?x:y;
  float strand=noise(u*4,v*72);
  float scatter=noise(u*12,v*234);
  if(storyMode){
   auto cut=veneer(u,v,px,Finish::Oak);
   lit=lit*(1+(k==12?.49f:.73f)*cut.tint);
  }
  float rough=.52f+.158f*strand+.116f*scatter;
  float gloss=coatGGX(n,view,light,rough);
  float sheen=(.044f*strand+.085f*scatter)*(grazing+.27f);
  return lit*(1+sheen)+cool*(ao*gloss*.49f);
 }
 Wear detail=wearAt(x,y,px);
 float rough=clamp((paint?.52f:.245f)+.144f*detail.haze+.22f*detail.oil,.08f,.86f);
 float spec=coatGGX(n,view,light,rough)*ao;
 float reflection=1+(.019f+.047f*grazing)*detail.haze-(paint?.028f:.089f)*detail.oil;
 if(paint){
  float ripple=noise(x*183,y*169);
  reflection+=.019f*ripple;
  spec*=.48f;
 }
 if(k==9){
  float streak=noise(x*8,y*491);
  reflection+=.032f*streak+.064f*detail.haze;
  spec*=1.8f;
 }
 return lit*reflection+cool*(spec+detail.scratch*(.058f+.19f*grazing)+.003f*detail.oil);
}
