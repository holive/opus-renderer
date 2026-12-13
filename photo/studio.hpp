// Material-driven still renderer. Studio rig data is in metres, scene linear RGB.
const int photoMode=getenv("OPUS_PHOTO")?atoi(getenv("OPUS_PHOTO")):0;
const bool studioMode=photoMode>=4&&photoMode<=6;
const bool storyMode=studioMode&&getenv("OPUS_STORY")&&atoi(getenv("OPUS_STORY"))==1;
const bool storyV6=storyMode&&photoMode==6;
struct Rig {
 V key,ceiling,stripStart,stripEnd,stripColor,fill;
 float power,stripPower,skyYaw;
};
Rig rig;
void loadRig(){
 ifstream in("rig.txt");
 auto readV=[&](V& v){in>>v.x>>v.y>>v.z;};
 readV(rig.key);readV(rig.ceiling);readV(rig.stripStart);readV(rig.stripEnd);
 readV(rig.stripColor);readV(rig.fill);
 if(!(in>>rig.power>>rig.stripPower>>rig.skyYaw))throw runtime_error("invalid light rig");
}
float studioTone(float x){
 x=max(0.f,x-.0027f);
 return powf(x/cbrtf(1+x*x*x),1/2.2f);
}
inline float gaussian(float x,float w){return expf(-sq(x/w));}
inline float stripDistance(V p){
 V a=rig.stripEnd-rig.stripStart;
 return sqrtf((p-rig.stripStart-a*sat(a.dot(p-rig.stripStart)/max(1.e-7f,a.len2()))).len2());
}
float studioVisibility(V p,V n,U seed,V& bounce){
 V a=n.cross(fabsf(n.z)>.92f?V{1,0,0}:up).unit(),b=n.cross(a);
 float rot=randf(seed)*6.2831853f,xx=cosf(rot),yy=sinf(rot),occ=0;
 float start=randf(seed+1199);
 V energy={};
 for(int i=0;i<ns;i++){
  float u=(i+start)/ns;
  V d=(a*xx+b*yy)*sqrtf(u)+n*sqrtf(1-u);
  float t=xx;xx=-.737369f*xx-.67549f*yy;yy=.67549f*t-.737369f*yy;
  Ray h=cast(p+n*.00042f,d,1.36f);
  if(h.geom==~0u)continue;
  M m=mats[ids[h.prim]];
  if(m.tex==6||m.tex==7)continue;
  float fall=1/(1+3.85f*h.f);
  occ+=fall;
  V q=h.o+d*h.f;
  float k=.38f+.62f*sat(normal(h).dot((rig.key-q).unit()));
  if(m.tex==8)energy=energy+m.col*fall*2.4f;
  else energy=energy+m.col*(k*fall*(1-.71f*m.spec));
 }
 bounce=energy/ns;
 int count=max(3,ns/3);float shade=0;
 for(int i=0;i<count;i++){
  V target=i%2?rig.key:rig.ceiling;
  target=target+V{randf(seed+767*i)-.5f,randf(seed+837*i+98)-.5f,randf(seed+83*i+5)-.5f}*(i%2?1.12f:.45f);
  V d=target-p;float far=sqrtf(d.len2());d=d.unit();
  if(d.dot(n)<=0)continue;
  Ray h=cast(p+n*.0004f,d,far);
  if(h.geom!=~0u){int k=mats[ids[h.prim]].tex;if(k!=6&&k!=7&&k!=8)shade+=sat(1.3f-h.f*.25f);}
 }
 return powf(max(.002f,1-occ/ns),1.52f)*(1-.48f*shade/count);
}
// A blurred environment for rough metal. Reflection directions vary over the
// curved skin. Fine surfaces use traced geometry as well as the broad lobes.
V studioSky(V r,float rough){
 float az=atan2f(r.x,-r.y)-rig.skyYaw;
 float b=rough+.03f;
 float wall=sm((r.z+.23f+b)/(1.5f*b));
 float sky=gaussian(az-.038f,.19f+b*.6f)*gaussian(r.z-.028f,.062f+.25f*b);
 float mull=1-.21f*gaussian(az+.105f,.014f+.187f*b);
 float desk=gaussian(r.z+.223f,.063f+b*.28f);
 float patch=gaussian(az-.25f,.125f+b)*gaussian(r.z+.392f,.126f);
 V v=mix(V{.428,.382,.322},V{.106,.138,.205},wall);
 v=v*(.91f+.146f*sin(az*12)+.094f*sin(az*38)*sat(1-b*2));
 v=v*(1-.66f*desk)+V{.772,1.051,1.432}*(sky*mull*1.558f)+V{.18,.163,.14}*patch;
 v=v+cool*.37f*gaussian(r.z-.136f,.13f);
 v=v*(1-.62f*gaussian(az+.272f,.037f+b*.26f))*(1-.33f*gaussian(az-.34f,.063f));
 return v+one*gaussian(r.z-.66f,.01f+rough*.33f)*1.18f;
}
#include "finishes.hpp"
#include "transport.hpp"
#include "surface.hpp"
V studioShade(Ray h,float ao,int depth=0){
 V d=h.d;
 if(dome.enabled()&&openSky(h))return dome.sample(d);
 if(h.geom==~0u)return studioSky(d,.16f);
 V p=h.o+d*h.f,n=normal(h);
 M m=mats[ids[h.prim]];int k=m.tex;
 V r=d+n*(2*sat(-d.dot(n)));
 float nv=sat(-d.dot(n));
 if(k==8)return m.col*(m.col.z<.56f?1.65f:4.03f);
 if(k==6||k==7){
  if(photoMode==6){
   if(depth>5)return studioSky(r,.19f)*.35f;
   V outDir=k==7?(d-n*(.013f+.042f*sq(1-nv))).unit():d;
   float thick=(k==7?.0038f:.0064f)/max(.42f,nv);
   V through=studioShade(cast(p+outDir*thick,outDir),.84f,depth+1);
   V specular=studioSky(r,.043f);
   if(depth<2){
    auto ray=cast(p+n*.0004f,r);
    if(ray.geom!=~0u)specular=studioShade(ray,.83f,depth+1);
   }
   V transmission=mix(one,m.col,.56f);
   if(k==6)transmission=transmission*mix(one,rig.stripColor*V{1,1.18f,.81f},sat(rig.stripPower*.152f));
   return mix(through*transmission,domeReflection(p,n,r,specular,.87f),fresnel(.042f,nv));
  }
  if(depth>3)return m.col*.42f;
  V transmit=studioShade(cast(p+d*.0061f,d),.69f,depth+1);
  V mirror=studioShade(cast(p+n*.00053f,r),.81f,depth+1);
  return mix(transmit*m.col*V{1.137f,1.05f,.662f},mirror,fresnel(.119f,nv));
 }
 Finish finish=photoMode>=5?finishes[ids[h.prim]]:Finish::Base;
 V c=m.col;
 float fibre=0;
 if(k==1)c=c*(1+.029f*noise((p.x+p.y)*274,(p.z+p.y)*322)+.04f*noise(p.y*4,p.x*5+p.z*4));
 if(k==2||k==3){
  float a=p.z,b=abs(n.y)>abs(n.x)?p.x:p.y;
  if(k==3||abs(n.z)>.51f){a=p.x;b=p.y+p.z;}
  if(photoMode>=5){
   Veneer cut=veneer(a,b,h.f/(sqrtf(F.len2())*max(.22f,nv)),finish);
   fibre=cut.fibre;
   c=c*(1+cut.tint);
  }else{
   float warp=.004f*noise(a*4,b*9);
   c=c*(1+1.08f*grain(a,b+warp)+.087f*noise(a*2,b*98)+.061f*noise(a*3,b*295));
  }
 }
 if(k==12)c=c*(1+.024f*noise(p.x*5,p.y*5)+.013f*noise(p.x*39,p.y*42)+.021f*noise(p.x*280,p.y*274));
 if(k==4)c=c*(1+.7f*noise((p.x+p.z)*250,p.y*262));
 V key=rig.key-p,ceiling=rig.ceiling-p;
 float a=sat(n.dot(key.unit())),b=sat(n.dot(ceiling.unit()));
 float pool=rig.power/(.92f+.41f*key.len2());
 float down=sat(-n.z);
 V light=rig.fill*(.46f+.144f*n.z+.057f*n.x)+V{.922f,.958f,1.05f}*((.51f+a*.82f)*pool)
         +V{1,.956,.935}*((.092f+b*.61f)/(.94f+.62f*ceiling.len2()));
 light=light+one*(down*.272f);
 float proximity=stripDistance(p);
 float inside=gaussian((p.x-rig.stripStart.x),.228f)*sm((p.y-rig.stripStart.y+.252f)*15);
 float strip=rig.stripPower*inside/(1+sq(proximity/.184f));
  strip*=1+.26f*sin(p.z*6.4f)+.11f*sin(p.z*14.2f);
 if(photoMode>=5&&strip>.013f&&inside>.01f&&proximity>.015f&&(k==2||k==3||k==1||photoMode==6)){
  V axis=rig.stripEnd-rig.stripStart;
  V to=rig.stripStart+axis*sat(axis.dot(p-rig.stripStart)/max(1.e-7f,axis.len2()))-p;
  if(to.dot(n)<0)strip*=.05f;
  else{
   Ray block=cast(p+n*.0005f,to.unit(),sqrtf(to.len2()));
   if(block.geom!=~0u){
    int tex=mats[ids[block.prim]].tex;
    if(tex!=6&&tex!=7&&tex!=8)strip*=.09f;
   }
  }
 }
 if(k==0&&m.col.x>.8f)light=light+one*.41f;
 float practical=sm((rig.key.x+.47f-p.x)*3.95f)*sm((luminance(c)-.036f)*5);
 light=light+V{1,.91f,.716f}*practical*(1.55f+.81f*a);
 light=light*mix(one,V{1.04f,.983f,.917f},down);
 if(k==12)light=light+V{.435f,.455f,.476f}*sm((3.05f-p.y)*1.78f);
 if(k==1)light=light*V{.873f,.876f,.839f};
 if(k==12){
   light=light*V{1.116f,1.114f,1.066f};
   ao=powf(ao,1.81f);
  }
 if(k==3||k==2||k==0||k==4){
   float cavity=sm((.79f-ao)*1.86f);
   light=light*(1-.54f*cavity);
 }
 if(k==2&&abs(n.x)>.85f)light=light*(1-.48f*sm((.71f-ao)*2.66f));
 V diffuse=c*(light*(.093f+.907f*ao)+rig.stripColor*(strip*(.56f+.44f*ao)));
 if(k==2||k==3){
  if(k==2)diffuse=diffuse*V{1.018f,1.254f,1.32f};
  else diffuse=diffuse*V{1.114f,1.37f,1.73f};
 }
 if(k==1&&p.z<rig.ceiling.z-.15f&&n.y<-.85f)diffuse=diffuse*V{.778f,.862f,.99f};
 if(k==0&&m.spec>.034f&&m.spec<.075f){
  float patch=gaussian(atan2f(r.x,-r.y)-rig.skyYaw+.048f,.141f)*gaussian(r.z-.251f,.23f);
  float film=sm((p.z-.55f)*2);
  diffuse=diffuse+V{.974f,1.03f,1.091f}*(ao*(.009f+.172f*patch+.009f*(1-film)));
 }
 if(k==0&&m.spec>.14f&&luminance(m.col)<.012f){
   float horizon=gaussian(r.z,.21f)*gaussian(atan2f(r.x,-r.y)-rig.skyYaw+.36f,.068f);
   diffuse=diffuse+cool*horizon*.035f;
  }
 if(k==0&&m.spec>.14f&&luminance(m.col)>.18f)
  diffuse=diffuse*1.35f+studioSky(r,.071f)*.267f;
 if(k==3&&n.y<-.72f)diffuse=diffuse*V{2.29f,1.84f,1.45f};
 if(finish==Finish::Oak||finish==Finish::RiftOak)diffuse=oakCoat(diffuse,p,n,r,nv,ao,fibre);
 if(photoMode==6&&(finish==Finish::Oak||finish==Finish::RiftOak)){
  // Preserve more of the warm substrate under the broad cool sheen.
  float mu=sm(1-nv);
  diffuse=diffuse*mix(V{1.022f,.982f,.947f},V{1.036f,1.004f,.975f},mu);
 }
 if(finish==Finish::Ash){
  float face=sat(-n.y);
  diffuse=diffuse*mix(V{.788f,.718f,.635f},V{1.48f,1.26f,1.085f},face);
 }
 if(finish==Finish::Freijo)diffuse=diffuse*1.026f;
 if(finish==Finish::Edging)diffuse=diffuse*V{1.22f,1.16f,1.11f};
 if(finish==Finish::Obsidian||finish==Finish::Glaze){
  V reflected=studioSky(r,.04f);
  if(!depth){
   Ray mirror=cast(p+n*.0005f,r);
   if(mirror.geom!=~0u)reflected=studioShade(mirror,.73f,1);
  }
  float az=atan2f(r.x,-r.y)-rig.skyYaw;
  float spot=softBox(az+.268f,.038f,.003f)*softBox(r.z,.156f,.016f);
  if(fabsf(n.z)>.6f)spot=0;
  if(finish==Finish::Glaze){
   spot=softBox(az,.12f,.039f);
   diffuse=diffuse*1.52f;
  }
  if(finish==Finish::Obsidian&&fabsf(n.y)<.98f)
   spot+=2.4f*softBox(az-.398f,.05f,.023f);
  spot+=softBox(az-.14f,.027f,.013f)*softBox(r.z,.16f,.014f);
  float f=fresnel(finish==Finish::Obsidian?.016f:.071f,nv);
  return diffuse+reflected*f+V{1,.97f,.92f}*(spot*.053f);
 }
 if(finish==Finish::Satin||finish==Finish::Brushed){
  V local=studioSky(r,.12f);
  if(!depth){
   Ray hit=cast(p+n*.0005f,r,4);
   if(hit.geom!=~0u)local=studioShade(hit,.72f,1);
  }
  return domeReflection(p,n,r,brushed(p,n,d,diffuse,local,ao,finish),.32f);
 }
 if(k==9){
  float rough=m.spec>.8f?.031f:m.spec>.6f?.103f:.143f;
  V sky=studioSky(r,rough);
  if(depth==0){
   Ray h2=cast(p+n*.00047f,r,4);
   if(h2.geom!=~0u)sky=mix(sky,studioShade(h2,.72f,1),m.spec>.8f?.51f:.013f);
  }
  float grain=.048f*noise(p.z*1005,p.x*9)+.019f*noise(p.x*518,p.z*74);
  float rim=sq(1-nv);
  if(m.spec<.6f)sky=sky*(.44f+.82f*sm((p.z*.42f)+.17f));
  sky=sky+V{.101,.09,.084}*sm((-r.z-.263f)*17);
  return (diffuse*.078f+sky*(1.02f*m.spec+.075f+rim*.36f))*(.28f+.72f*ao)*(1+grain);
 }
 if(m.spec>.034f){
  V sky=studioSky(r,.17f);
  if(depth==0&&m.spec>.105f){
   Ray mirror=cast(p+n*.00043f,r);
   if(mirror.geom!=~0u)sky=mix(sky,studioShade(mirror,.66f,1),.78f);
  }
  sky=domeReflection(p,n,r,sky,.74f);
  float reflection=k==12?.045f:m.spec>.1f?.246f:.017f;
  // Polished stone and appliance enamel pick up grazing highlights.
  if(k==4)sky=sky+one*(.41f*sq(n.z));
  diffuse=diffuse+sky*(fresnel(m.spec,nv)*reflection*ao);
 }
 if(m.spec<.02f&&k==1)diffuse=diffuse+one*.005f;
 return diffuse;
}
