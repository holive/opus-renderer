// V5. Explicit finishes supplement the legacy texture categories in k.bin.
enum class Finish { Base, Oak, RiftOak, Ash, Freijo, Edging, Satin, Brushed, Obsidian, Glaze };
vector<Finish> finishes;
void loadFinishes(){
 static const map<string,Finish> names={
  {"default",Finish::Base},{"oak",Finish::Oak},{"rift-oak",Finish::RiftOak},{"ash",Finish::Ash},
  {"freijo",Finish::Freijo},{"edging",Finish::Edging},{"satin",Finish::Satin},
  {"brushed",Finish::Brushed},{"obsidian",Finish::Obsidian},{"glaze",Finish::Glaze}};
 ifstream input("finishes.txt");
 finishes.clear();
 string token;
 while(input>>token){
  if(!names.count(token))throw runtime_error("Unknown finish: "+token);
  finishes.push_back(names.at(token));
 }
 if(finishes.size()!=mats.size())throw runtime_error("Expected one finish per material");
}

// A lengthwise cut through offset, tapered growth rings. The changing distance
// to the pith produces arches on flat cuts and straighter quarter-sawn grain.
// Coordinates are metres. Attenuate the narrow pores at long viewing distances.
struct Veneer { float tint, fibre; };
Veneer veneer(float u,float v,float pixel,Finish finish){
 float log=floorf(v/.203f);
 float seed=randf((U)(int)log);
 u+=seed*4;
 float x=v-.203f*(log+.5f);
 float w=x+.025f*noise(u*1.37f,x*6)+.0036f*noise(u*5,x*19)+.052f*(seed-.5f)
         +.068f*(seed-.36f)*(u-seed*4-1.3f);
 float z=.065f+.028f*noise(u*1.66f,log)+.0085f*sinf(3.51f*u+seed*11)+.005f*noise(u*3.84f,log*17);
 // Cut further from the pith for a more linear rift pattern.
 if(finish==Finish::RiftOak)w+=.145f;
 float radius=sqrtf(w*w+z*z);
 float rings=radius*193+noise(radius*87,log)*1.26f+.21f*noise(u*7,x*51);
 rings+=.68f*noise(u*3.4f,w*37)+.32f*noise(u*8,w*16);
 float slope=fabsf(w)/radius;
 float filtered=1-sm((pixel*193*slope-.263f)*2.58f);
 float late=sm((cosf(rings*6.283185f)-.52f)*2.1f);
 float thread=noise(u*9,w*326);
 float pore=sm((noise(u*47,w*587)-.151f)*3.7f);
 float stripe=.085f*noise(u*.8f,w*31)+.12f*noise(u*2,w*89);
 float fibre=(thread*.16f-.19f*(pore-.067f))/(1+sq(pixel*349));
 float early=sm((sinf(rings*6.283185f)-.63f)*2.71f);
 float fleck=sm((noise(u*255,w*123)-.26f)*6)/(1+sq(pixel*193));
 float density=(finish==Finish::Oak?.813f:1.106f)+.713f*noise(u*2,w*19);
 float relief=.175f*(early-.21f)-.16f*(late-.24f);
 return {stripe+fibre+.061f*(seed-.5f)+density*relief*filtered+.144f*(fleck-.084f),thread};
}
V oakCoat(V base,V p,V n,V r,float nv,float ao,float fibre){
 // Satin clearcoat picks up the cool window at grazing angles. The warm
 // substrate is progressively less visible towards the light source.
 V key=(rig.key-p).unit();
 float match=sat(r.dot(key)+fibre*.016f);
 float sheen=sm((match-.20f)*1.35f);
 float grazing=sq(1-nv);
 V tangent=up.cross(n);
 if(tangent.dot(key)<0)tangent=tangent*(-1.f);
 float side=sat(r.dot(tangent)/sqrtf(max(1.e-6f,tangent.len2())));
 float window=sm((side-.18f)*1.30f);
 float fill=sat((p.z-rig.key.z)*.91f);
 V substrate=base*V{1.208f,.803f,.687f};
 substrate=substrate*(1-.489f*fill*fill-.194f*window);
 float lobe=window*(.362f+.139f*sheen)+grazing*.31f;
 V daylight=V{.488f,.691f,.776f}*(.966f+.034f*sheen);
 float floorBounce=sm((rig.key.z-p.z)*1.14f);
 substrate=substrate*mix(one,V{.92f,1.034f,1.16f},floorBounce);
 substrate=substrate*(1+.142f*sheen*sm((p.z-rig.key.z+.28f)*2));
 return mix(substrate,daylight,sat(lobe)*sat(1-fabsf(n.z)))*(.84f+.16f*ao);
}

// Angular convolution of rectangular light sources. Independent horizontal
// and vertical widths approximate an anisotropic finish on a curved sheet.
float softBox(float x,float extent,float blur){
 return sm((extent+blur-fabsf(x))/(2*blur));
}
V satinRoom(V r,float rough){
 float az=atan2f(r.x,-r.y)-rig.skyYaw;
 float el=r.z;
 float sx=.084f+rough*.32f,sy=.042f+rough*.52f;
 float pane=softBox(az-.024f,.294f,sx+.132f)*softBox(el-.024f,.086f,sy);
 pane+=.477f*gaussian(az+.143f,.143f)*gaussian(el,.05f);
 pane+=.21f*gaussian(az-.291f,.102f)*gaussian(el+.013f,.046f);
 float mull=1-.094f*gaussian(az+.125f,sx*.54f);
 float ceiling=sm((el-.04f)*7);
 float floor=sm((-el-.215f)*14);
 float shade=gaussian(az+.301f,.064f);
 float reveal=gaussian(az-.361f,.09f);
 V wall=V{.092f,.117f,.158f}+V{.328f,.367f,.43f}*ceiling;
 wall=wall+V{.104f,.12f,.161f}*reveal;
 V ground=V{.222f,.20f,.178f}+V{.311f,.292f,.237f}*
          softBox(az-.012f,.139f,sx*.63f)*gaussian(el+.301f,.063f);
 ground=ground+V{.081f,.067f,.046f}*gaussian(el+.326f,.045f);
 V sky=mix(wall,ground,floor);
 sky=sky*(1-.31f*shade)+V{1.044f,1.382f,1.953f}*(pane*mull);
 sky=sky+V{.207f,.177f,.147f}*gaussian(el+.194f,.024f)*gaussian(az-.234f,.125f);
 sky=sky+V{.215f,.281f,.361f}*gaussian(el-.095f,.076f);
 sky=sky*(1-.26f*gaussian(el+.392f,.029f)*gaussian(az+.143f,.18f));
 // Dark horizontal return below the window.
 sky=sky*(1-.231f*gaussian(el+.129f,.039f)*gaussian(az,.285f));
 float baseboard=gaussian(el+.437f+.133f*az,.016f)*gaussian(az+.16f,.243f);
 return sky*(1-.314f*baseboard);
}
V brushed(V p,V n,V d,V diffuse,V local,float ao,Finish finish){
 bool satin=finish==Finish::Satin;
 float across=p.x-p.y;
 float line=noise(p.z*1180,across*7);
 float scuff=noise(p.z*47,across*4);
 float cloud=noise(p.x*9+p.y*7,p.z*9);
 float rough=(satin?.108f:.078f)+.026f*cloud+.012f*scuff;
 V normal=(n+up*(.0021f*line+.0015f*scuff)+V{n.y,-n.x,0}*(.016f*cloud)).unit();
 float nv=sat(-normal.dot(d));
 V r=d+normal*(2*nv);
 V radiance=satinRoom(r,rough);
 if(!satin){
  radiance=mix(radiance,studioSky(r,rough),.52f);
  // Vertical metal extrusions pick up the light along the long edge.
  float edge=softBox(atan2f(r.x,-r.y)-rig.skyYaw+.36f,.055f,.029f);
  radiance=radiance+cool*(edge*.225f);
 }
 float fres=fresnel(satin?.726f:.634f,nv);
 float modulation=1+.042f*line+.023f*scuff+.092f*cloud;
 return (diffuse*.052f+mix(radiance,local,satin?.016f:.13f)*fres)
        *((.32f+.68f*ao)*modulation);
}
