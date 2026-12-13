// CPU material and camera functions, in linear RGB. See docs/techniques.md.
inline float fresnel(float f0,float mu){
 float a=1-sat(mu);
 return f0+(1-f0)*sq(a*a)*a;
}
// A normalized GGX highlight with separable Smith masking. The key is
// deliberately broad to approximate the finite size of the window.
inline float windowBRDF(V p,V n,V view,float rough,float f0){
 V key=(V{2.93f,-2.48f,1.91f}-p).unit();
 float nl=sat(n.dot(key)),nv=sat(n.dot(view));
 if(nl<=0||nv<=0)return 0;
 V half=(view+key).unit();
 float nh=sat(n.dot(half)),vh=sat(view.dot(half));
 float a2=sq(sq(rough))+.027f;
 float D=a2/(3.141593f*sq(1+(a2-1)*nh*nh));
 auto g=[a2](float c){return 2*c/(c+sqrtf(a2+(1-a2)*c*c));};
 return D*fresnel(f0,vh)*g(nl)*g(nv)/max(.0001f,4*nv);
}
// Use the ray cone in the local tangent frame. A fixed quadrature
// pattern keeps the brushed finish stable when the camera moves.
V polishedReflection(V p,V r,V center,float rough){
 V u=r.cross(fabsf(r.z)<.93f?up:V{0,1,0}).unit(),v=r.cross(u);
 V sum=center*2;
 for(V offset:{u,v,u*(-1),v*(-1)}){
  V d=(r+offset*rough).unit();
  sum=sum+env(p,d)+windowReflection(p,d,rough*.55f)*1.53f;
 }
 return sum/6;
}
inline float luminance(V c){return .2126f*c.x+.7152f*c.y+.0722f*c.z;}
inline float jitter(int frame,int base){
 if(frame<1||frame>=191)return 0;
 int i=(frame%8)+1;float s=0,k=1;
 for(;i;i/=base){k/=base;s+=(i%base)*k;}
 return (s-.5f)*.76f;
}
