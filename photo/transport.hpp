// V6 secondary diffuse sampling. Use the first intersection of stratified
// hemisphere rays and trace a second segment to a sampled point on an emitter.
inline float transmittance(V q,V n,V target){
 V l=target-q;
 float dist=sqrtf(l.len2());
 if(dist<.001f||n.dot(l)<=0)return 0;
 V d=l/dist;
 Ray r=cast(q+n*.00043f,d,dist);
 if(r.geom==~0u)return 1;
 int k=mats[ids[r.prim]].tex;
 if(k==6||k==7)return .73f;
 return k==8||k==10?1.f:0.f;
}
inline V gather(Ray h,M m,U seed){
 if(m.tex==8)return m.col*2.15f;
 if(m.tex==10)return cool*1.17f;
 V q=h.o+h.d*h.f,n=normal(h);
 bool key=seed&1;
 V source=key?rig.key:rig.ceiling;
 if(storyMode)source=key?V{2.89,-2.25,1.39}:V{-.3,-1.15,2.67};
 V spread=key?V{.55,.72,1.15}:V{1.26,.36,.02};
 V goal=source+spread*V{randf(seed+31)-.5f,randf(seed+71)-.5f,randf(seed+94)-.5f};
 V l=goal-q;
 float c=sat(n.dot(l.unit()));
 float direct=c*transmittance(q,n,goal)/(1+.17f*l.len2());
 V irradiance=rig.fill*.14f+(key?cool*rig.power:V{1,.897,.754})*(1.14f*direct);
 if(!storyMode&&rig.stripPower>0){
  V s=rig.stripStart+(rig.stripEnd-rig.stripStart)*randf(seed+353);
  V to=s-q;
  if(to.len2()<.85f)irradiance=irradiance+rig.stripColor*(rig.stripPower*
   transmittance(q,n,s)*sat(n.dot(to.unit()))/(1+18*to.len2()));
 }
 return irradiance*m.col*(1-.92f*sat(m.spec));
}
// Area sampling for the Story window. Convert area density to solid
// angle, then apply the cosine receiver and Lambertian 1/pi factors.
V windowPortal(V p,V n,U seed){
 if(p.x>=2.89f)return {};
 int count=max(4,ns/4);
 float off=randf(seed+3108);
 V sum={};
 for(int j=0;j<count;j++){
  float y=-4.42f+3.75f*(j+randf(seed+17*j))/count;
  float z=.04f+2.40f*frac(off+j*.618034f);
  V delta=V{2.91f,y,z}-p;
  float r2=delta.len2(); V d=delta.unit();
  float cosine=n.dot(d);if(cosine<=0)continue;
  if(!openSky(cast(p+n*.00042f,d)))continue;
  sum=sum+dome.sample(d)*min(3.f,cosine*d.x*9.f/(3.141593f*r2));
 }
 return sum/count;
}
float indirectVisibility(V p,V n,U seed,V& bounce){
 V a=n.cross(fabsf(n.z)>.92f?V{1,0,0}:up).unit(),b=n.cross(a);
 float rot=randf(seed)*6.2831853f,xx=cosf(rot),yy=sinf(rot),occ=0,contact=0;
 float start=randf(seed+1199);
 V energy={};
 int stride=min(6,ns),phase=hash32(seed+389)%stride;
 for(int i=0;i<ns;i++){
  float u=(i+start)/ns;
  V d=(a*xx+b*yy)*sqrtf(u)+n*sqrtf(1-u);
  float t=xx;xx=-.737369f*xx-.67549f*yy;yy=.67549f*t-.737369f*yy;
  bool sample=i%stride==phase;
  Ray h=cast(p+n*.00042f,d,sample?(dome.enabled()&&!storyMode?70.f:3.4f):1.36f);
  if(sample&&dome.enabled()&&!storyMode&&openSky(h)){
   energy=energy+dome.sample(d)*2.45f;
   continue;
  }
  if(h.geom==~0u)continue;
  M m=mats[ids[h.prim]];
  if(m.tex==6||m.tex==7)continue;
  if(h.f<1.36f){
   occ+=1/(1+3.85f*h.f);
   contact+=1/(1+sq(h.f*30.f));
  }
  if(sample)energy=energy+gather(h,m,hash32(seed+397u*i))/(1+.61f*h.f);
 }
 bounce=energy*(float(stride)/ns);
 if(storyMode&&dome.enabled())bounce=bounce+windowPortal(p,n,seed)*1.91f;
 int count=max(3,ns/3);float shade=0;
 for(int i=0;i<count;i++){
  V target=i%2?rig.key:rig.ceiling;
  if(storyMode)target=i%2?V{2.89,-2.25,1.39}:V{-.3,-1.15,2.67};
  target=target+V{randf(seed+767*i)-.5f,randf(seed+837*i+98)-.5f,randf(seed+83*i+5)-.5f}*(i%2?1.12f:.39f);
  V d=target-p;float far=sqrtf(d.len2());d=d.unit();
  if(d.dot(n)<=0)continue;
  Ray h=cast(p+n*.0004f,d,far);
  if(h.geom!=~0u){int k=mats[ids[h.prim]].tex;if(k!=6&&k!=7&&k!=8)shade+=sat(1.3f-h.f*.25f);}
 }
 return powf(max(.002f,1-occ/ns),storyMode?1.33f:1.504f)*(1-(storyMode?.305f:.49f)*shade/count)*(1-.395f*contact/ns);
}
