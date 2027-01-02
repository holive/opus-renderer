// Static room lighting and projection for the V2 renderer. No kitchen-coordinate masks.
// The Python adapter supplies a validated flat scene and orthonormal Z-up camera axes.
struct BobView {
    V eye, right, up, forward;
    float span, shiftX, shiftY, nearClip;
    int width, height, projection; // 0 perspective, 1 orthographic, 2 equirectangular
    bool spherical() const { return projection==2; }
};
static BobView view;

static Ray project(float x, float y) {
    if (view.spherical()) {
        constexpr float pi=3.14159265358979323846f;
        float lon=2*pi*(x/view.width-.5f), lat=pi*(.5f-y/view.height);
        V horizontal=view.forward*cosf(lon)+view.right*sinf(lon);
        V d=horizontal*cosf(lat)+view.up*sinf(lat);
        // Clip radially, including rays behind the original camera.
        Ray r={view.eye,view.nearClip,d,0,500,~0u,0,0,{},0,0,0,~0u};
        return r;
    }
    V delta = view.right * (x/view.width - .5f + view.shiftX)
            + view.up * ((view.height*.5f - y)/view.width + view.shiftY);
    delta = delta * view.span;
    V o = view.projection==1 ? view.eye + delta : view.eye;
    V d = view.projection==1 ? view.forward : (view.forward + delta).unit();
    // Ray distance differs from the distance to the camera's near/far planes.
    float scale = 1.f/d.dot(view.forward);
    Ray r = {o,view.nearClip*scale,d,0,500*scale,~0u,0,0,{},0,0,0,~0u};
    return r;
}

static Ray primary(float x, float y) {
    Ray r=project(x,y);
    rtcIntersect1(scene,&r,nullptr);
    return r;
}

// A dedicated mirror is opaque. Use the actual triangle plane, including
// on slabs whose exported vertex normals are smoothed across the rim.
constexpr int MIRROR=13;
constexpr int MAX_MIRRORS=2;
static V surfaceColor(const Ray&,V,V);
static V planeNormal(const Ray& r){
    V n=r.ng.unit();
    return n.dot(r.d)>0 ? n*(-1.f) : n;
}
static V reflected(V d,V n){return (d-n*(2.f*d.dot(n))).unit();}
static Ray mirrorRay(const Ray& r,V p,V n,float range){
    return cast(p+n*.0003f,reflected(r.d,n),range);
}

// A broad, cool key and a softer warm fill. All directions are world-space.
static V studio(V d) {
    float panel = powf(sat(d.dot(V{.73f,-.57f,.38f}.unit())),16.f);
    float rim = powf(sat(d.dot(V{-.8f,-.45f,.4f}.unit())),36.f);
    return mix(V{.29,.23,.19},V{1.28,1.39,1.54},sm(.55f+.6f*d.z))
         + cool*(2.6f*panel) + warm*(1.55f*rim);
}

static V shade(Ray r, float ao, int depth=0, int mirrors=0) {
    if (r.geom==~0u) return studio(r.d);
    const M m=mats[ids[r.prim]];
    const int k=int(m.tex);
    if (k==10) return cool*2.25f;
    if (k==8) return m.col*4.5f;
    V p=r.o+r.d*r.f, n=normal(r);
    if(k==MIRROR){
        if(mirrors>=MAX_MIRRORS)return m.col*.18f;
        Ray next=mirrorRay(r,p,planeNormal(r),500);
        return m.col*(shade(next,1.f,depth+1,mirrors+1)*m.spec);
    }
    if (k==6) n=(n+V{.012f*sinf(p.x*490),0,0}).unit();
    float facing=sat(-r.d.dot(n));
    V bounce=r.d+n*(2*facing);
    V reflection=studio(bounce);
    if (depth==0 && (m.spec>.08f || k==6 || k==7)) {
        Ray mirror=cast(p+n*.0003f,bounce,500);
        if (mirror.geom!=~0u) reflection=mix(reflection,shade(mirror,.86f,1,mirrors),.82f);
    }
    float grazing=powf(1-facing,5.f);
    if (k==6 || k==7) {
        V thru=studio(r.d);
        if (depth<8) {
            V d=k==6 ? (r.d+n*.002f).unit() : r.d;
            thru=shade(cast(p+d*.00025f,d,500),.92f,depth+1,mirrors);
        }
        return mix(thru*m.col,reflection,.035f+.86f*grazing);
    }
    V color=surfaceColor(r,p,n);
    float key=sat(n.dot(V{.72f,-.49f,.49f}.unit()));
    float fill=sat(n.dot(V{-.67f,-.72f,.18f}.unit()));
    V light=V{1,.97f,.92f}*(.37f+.23f*n.z)+cool*(.64f*key)
          + V{1,.87f,.74f}*(.38f*fill);
    float spec=sat(m.spec+(1-m.spec)*.29f*grazing);
    if (k==9) reflection=reflection*color;
    return mix(color*light*(.12f+.88f*ao),reflection*(.46f+.54f*ao),spec);
}

// Daylight mode. Directions point from the shaded point towards the source.
static bool realistic=false;
static float daylightX=.72f, daylightY=-.49f, daylightZ=.24f;

static V sunDirection() {
    return V{daylightX,daylightY,daylightZ}.unit();
}
static V sky(V d) {
    return mix(V{.44f,.38f,.32f},V{1.16f,1.38f,1.64f},sm(.6f+.68f*d.z));
}

// A glass pane has two interfaces. Continue tracing up to four panes and
// attenuate each surface, rather than treating windows as opaque occluders.
static V visibility(V p,V d,float limit=500.f) {
    V weight=one;
    for(int i=0;i<8 && limit>.0002f;i++){
        Ray r=cast(p,d,limit);
        if(r.geom==~0u)return weight;
        M m=mats[ids[r.prim]];
        if(m.tex==10||m.tex==8)return weight;
        if(m.tex!=6&&m.tex!=7)return {};
        weight=weight*mix(one,m.col,.42f)*.96f;
        p=p+d*(r.f+.0002f);
        limit-=r.f+.0002f;
    }
    return limit<=.0002f ? weight : V{};
}

// Estimate nearby linear luminaires from the actual emissive parts. A short
// segment at the closest point approximates a long strip's apparent area.
struct Luminaire {V lo,hi,color;float area;};
static V localLights(V p,V n) {
    static const vector<Luminaire> lamps=[](){
        vector<Luminaire> v;
        for(const auto& part:parts) {
            M m=mats[part.mat];
            if(m.tex!=8||part.v.empty())continue;
            V a=part.v[0],b=a;
            for(V q:part.v){
                a={min(a.x,q.x),min(a.y,q.y),min(a.z,q.z)};
                b={max(b.x,q.x),max(b.y,q.y),max(b.z,q.z)};
            }
            V e=b-a;
            float area=max({e.x*e.y,e.x*e.z,e.y*e.z});
            if(area>.0001f)v.push_back({a,b,m.col,area});
        }
        sort(v.begin(),v.end(),[](const auto& a,const auto& b){return a.area>b.area;});
        if(v.size()>32)v.resize(32);
        return v;
    }();
    V sum={};
    for(const auto& l:lamps){
        V a=l.lo,b=l.hi;
        V delta=V{clamp(p.x,a.x,b.x),clamp(p.y,a.y,b.y),clamp(p.z,a.z,b.z)}-p;
        float r2=delta.len2();
        if(r2>4.f||n.dot(delta)<.0001f)continue;
        float r=sqrtf(r2);
        V d=delta/r;
        V e=b-a;
        float area=l.area*min(1.f,(2*r+.025f)/max({e.x,e.y,e.z}));
        float gain=min(2.8f,4.f*area/(r2+.004f))*sat(n.dot(d))*sm(2.f-r);
        if(gain>.004f)sum=sum+l.color*visibility(p,d,r)*gain;
    }
    return sum;
}

static V daylightIrradiance(V p,V n,U seed,int count){
    // Cosine-weighted hemisphere samples estimate occlusion and a single
    // diffuse bounce. Use an independent disk for the extended daylight key.
    V sun=sunDirection();
    V t=n.cross(abs(n.z)>.9f?V{1,0,0}:up).unit(),b=n.cross(t);
    V u=sun.cross(abs(sun.z)>.9f?V{1,0,0}:up).unit(),v=sun.cross(u);
    p=p+n*.00035f;
    V diffuse={},direct={};
    float occ=0;
    float phase=6.2831853f*randf(seed);
    float x=cosf(phase),y=sinf(phase),offset=randf(seed+83);
    int shadows=max(1,count/3);
    for(int j=0;j<count;j++){
        float h=(j+offset)/count;
        V d=(t*x+b*y)*sqrtf(h)+n*sqrtf(1-h);
        Ray r=cast(p,d,20);
        if(r.geom==~0u)diffuse=diffuse+sky(d);
        else {
            M m=mats[ids[r.prim]];
            if(m.tex==10)diffuse=diffuse+cool*1.75f;
            else if(m.tex==6||m.tex==7)diffuse=diffuse+sky(d)*m.col;
            else if(m.tex==8)diffuse=diffuse+m.col*1.8f;
            else {
                V hitN=normal(r);
                float incident=.24f+.54f*sat(hitN.dot(sun))+.12f*hitN.z;
                float proximity=1.f/(1.f+2.55f*r.f);
                occ+=proximity;
                V bounce=m.col*incident;
                diffuse=diffuse+mix(V{.40f,.39f,.375f},bounce,.52f+.48f*proximity)
                                *(1.f-.44f*proximity);
            }
        }
        if(j<shadows){
            V key=(sun+(u*x+v*y)*(.135f*sqrtf((j+offset)/shadows))).unit();
            float cosine=n.dot(key);
            if(cosine>0)direct=direct+visibility(p,key)*cosine;
        }
        float ox=x;x=-.737369f*x-.67549f*y;y=.67549f*ox-.737369f*y;
    }
    V fill=V{1,.976f,.945f}*(.13f+.048f*n.z+.24f*sat(sun.dot(n)));
    float ambient=sq(1-.95f*occ/count);
    return (fill+diffuse*(.89f/count))*ambient
         + direct*V{1,.96f,.91f}*(1.69f/shadows)
         + localLights(p,n)*V{1.21f,1.04f,.91f}*(.65f+.35f*ambient);
}

static V daylightShade(Ray r,V irradiance,int depth=0,int mirrors=0){
    if(r.geom==~0u)return sky(r.d);
    const M m=mats[ids[r.prim]];
    int k=int(m.tex);
    if(k==10)return cool*3.1f;
    if(k==8)return m.col*6.2f;
    V p=r.o+r.d*r.f,n=normal(r);
    if(k==MIRROR){
        if(mirrors>=MAX_MIRRORS)return m.col*.18f;
        Ray next=mirrorRay(r,p,planeNormal(r),500);
        return m.col*(daylightShade(next,{},depth+1,mirrors+1)*m.spec);
    }
    bool glass=k==6||k==7;
    if(k==6){
        V tangent=n.cross(up).unit();
        n=(n+tangent*(.055f*sinf(p.dot(tangent)*490.f))).unit();
    }
    float facing=sat(-r.d.dot(n));
    V bounce=r.d+n*(2*facing);
    float grazing=sq(sq(1-facing))*(1-facing);
    V reflection=sky(bounce);
    if(depth==0&&(glass||m.spec>.075f||k==9)){
        Ray mirror=cast(p+n*.0003f,bounce,500);
        reflection=daylightShade(mirror,{},1,mirrors);
    }
    if(glass){
        // Air/glass refraction using the unflipped mesh normal and IOR 1.5.
        bool entering=r.d.dot(r.ng)<0;
        float eta=entering ? 1.f/1.5f : 1.5f;
        float discriminant=1.f-eta*eta*(1.f-facing*facing);
        float F=.04f+.96f*grazing;
        V d=discriminant<0 ? bounce : (r.d*eta+n*(eta*facing-sqrtf(discriminant))).unit();
        V transmitted=depth<8 ? daylightShade(cast(p+d*.00025f,d,500),{},depth+1,mirrors) : sky(d);
        if(discriminant<0)return transmitted;
        return mix(transmitted*mix(one,m.col,.61f),reflection,F);
    }
    if(depth>0){
        irradiance=V{.48f,.445f,.405f}+sky(n)*(.18f+.42f*sat(n.dot(sunDirection())));
        if(depth>1)irradiance=irradiance+localLights(p+n*.00035f,n);
    }
    V color=surfaceColor(r,p,n);
    float rough=clamp(.67f-1.5f*m.spec,.18f,.78f);
    if(k==4)rough=.23f;
    if(k==9)rough=m.spec>.65f?.13f:.32f;
    V f0=k==9 ? color*(.5f+.5f*m.spec) : one*m.spec;
    V F=mix(f0,one,grazing*(1-rough)*sat(m.spec*12));
    V reflected=mix(reflection,irradiance,rough*rough);
    if(k==4||k==5)reflected=reflected*(k==4?.62f:.75f);
    V diffuse=k==9 ? V{} : color*irradiance*(one-F);
    V result=diffuse+reflected*F*sat(.17f+.96f*irradiance.y);
    // GGX normal distribution, Schlick Fresnel and Smith masking.
    V lightDir=sunDirection();
    float nl=sat(n.dot(lightDir));
    if(depth==0&&nl>0&&facing>0&&m.spec>0){
        V h=(lightDir-r.d).unit();
        float nh=sat(n.dot(h)),vh=sat(-r.d.dot(h));
        float a2=sq(sq(rough));
        float D=a2/sq(nh*nh*(a2-1)+1);
        float g=sq(rough+1)/8;
        float spec=D*nl/(4*(nl*(1-g)+g)*(facing*(1-g)+g));
        if(spec>.035f){
            V fresnel=mix(f0,one,sq(sq(1-vh))*(1-vh));
            result=result+fresnel*visibility(p+n*.00035f,lightDir)*min(5.f,spec);
        }
    }
    return result;
}

static V shade(Ray r,float ao,V irradiance){
    return realistic ? daylightShade(r,irradiance*ao) : shade(r,ao);
}
