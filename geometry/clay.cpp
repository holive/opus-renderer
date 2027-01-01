// Static clay pass. Same Embree 4 C ABI as render.cpp. No film cache.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>

using Handle = void*;
using U = unsigned;
struct V {
    float x,y,z;
    V operator+(V b) const {return {x+b.x,y+b.y,z+b.z};}
    V operator-(V b) const {return {x-b.x,y-b.y,z-b.z};}
    V operator*(float t) const {return {x*t,y*t,z*t};}
    float dot(V b) const {return x*b.x+y*b.y+z*b.z;}
    V cross(V b) const {return {y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x};}
    V unit() const {return *this*(1/std::sqrt(std::max(1e-28f,dot(*this))));}
};
struct alignas(16) Ray {
    V origin; float near; V dir; float time,far; U mask,id,flags;
    V normal; float u,v; U prim,geom,instance[8];
};
extern "C" {
    Handle rtcNewDevice(const char*);
    Handle rtcNewScene(Handle);
    Handle rtcNewGeometry(Handle,U);
    void* rtcSetNewGeometryBuffer(Handle,U,U,U,size_t,size_t);
    void rtcCommitGeometry(Handle);
    U rtcAttachGeometry(Handle,Handle);
    void rtcReleaseGeometry(Handle);
    void rtcCommitScene(Handle);
    void rtcReleaseScene(Handle);
    void rtcReleaseDevice(Handle);
    void rtcIntersect1(Handle,Ray*,void*);
    void rtcOccluded1(Handle,Ray*,void*);
}
void read_exact(void* data, size_t bytes) {
    if(!data || fread(data,1,bytes,stdin)!=bytes) std::exit(2);
}
struct Camera {
    V eye, right, up, forward;
    float span, shiftX, shiftY, near;
    U width, height, projection; // 0 perspective, 1 orthographic, 2 equirectangular
};
float shade(Handle scene, const Camera& c, float x, float y, U seed, V& surface) {
    V eye=c.eye, dir, right=c.right, up=c.up;
    if(c.projection==2) {
        constexpr float pi=3.14159265358979323846f;
        float lon=2*pi*(x/c.width-.5f), lat=pi*(.5f-y/c.height);
        V horizontal=c.forward*std::cos(lon)+c.right*std::sin(lon);
        dir=horizontal*std::cos(lat)+c.up*std::sin(lat);
        // Curvature uses the local screen axes. Keep lighting fixed across the sphere.
        right=c.right*std::cos(lon)-c.forward*std::sin(lon);
        up=c.up*std::cos(lat)-horizontal*std::sin(lat);
    } else {
        V offset=c.right*(x/c.width-.5f+c.shiftX)
                 + c.up*((.5f*c.height-y)/c.width+c.shiftY);
        if(c.projection==1) eye=c.eye+offset*c.span;
        // Keep the original planar clipping convention.
        dir=c.projection==1 ? c.forward : c.forward+offset*c.span;
    }
    Ray hit{eye,c.near,dir,0,500,~0u,0,0,{},0,0,0,~0u,{}};
    rtcIntersect1(scene,&hit,nullptr);
    if(hit.geom==~0u) return 246;
    V n=hit.normal.unit();
    if(n.dot(dir)>0) n=n*(-1);
    surface=surface+V{n.dot(right), n.dot(up), hit.far}*.25f;
    V p=eye+dir*hit.far;
    V t=n.cross(std::abs(n.z)<.9f ? V{0,0,1} : V{1,0,0}).unit();
    V b=n.cross(t);
    // Deterministic cosine-weighted short rays. Rotate the sequence per sample.
    float ao=0;
    float phi=seed*1.46291808e-9f;
    float u=std::cos(phi),v=std::sin(phi);
    constexpr int samples=8;
    for(int i=0;i<samples;i++) {
        float r2=(i+.5f)/samples;
        V d=(t*u+b*v)*std::sqrt(r2)+n*std::sqrt(1-r2);
        Ray shadow{p+n*.00006f,.00003f,d,0,.16f,~0u,0,0,{},0,0,0,~0u,{}};
        rtcOccluded1(scene,&shadow,nullptr);
        if(shadow.far<0) ao+=1.f/samples;
        float tmp=u;
        u=-.737369f*u-.67549f*v;
        v=.67549f*tmp-.737369f*v;
    }
    return 157+43*n.z-48*n.dot(c.forward)-17*n.dot(c.right)-80*ao-25*std::abs(n.z);
}
int main() {
    Handle device=rtcNewDevice(nullptr);
    if(!device) return 1;
    Handle scene=rtcNewScene(device), mesh=rtcNewGeometry(device,0);
    U count;
    read_exact(&count,sizeof count);
    if(!count || count>100000000) return 2;
    auto verts=rtcSetNewGeometryBuffer(mesh,1,0,0x9003,sizeof(V),3*count);
    read_exact(verts,3*count*sizeof(V));
    auto ids=(U*)rtcSetNewGeometryBuffer(mesh,0,0,0x5003,3*sizeof(U),count);
    if(!ids) return 2;
    for(U i=0;i<3*count;i++) ids[i]=i;
    rtcCommitGeometry(mesh);
    rtcAttachGeometry(scene,mesh);
    rtcReleaseGeometry(mesh);
    rtcCommitScene(scene);
    Camera c;
    static_assert(sizeof(Camera)==76);
    while(fread(&c,sizeof c,1,stdin)==1) {
        bool sphere=c.projection==2;
        if(c.projection>2 || !c.width || !c.height || c.height>4096 ||
           (sphere ? c.width!=2*c.height : c.width>4096)) return 2;
        int width=int(c.width), border=sphere ? 0 : 1;
        std::vector<unsigned char> pixels(c.width*c.height);
        std::vector<V> normals(pixels.size());
        #pragma omp parallel for schedule(dynamic,4)
        for(int y=0;y<int(c.height);y++) for(U x=0;x<c.width;x++) {
            U i=y*c.width+x;
            float value=0;
            for(U k=0;k<4;k++) {
                U seed=(i*4+k)*2654435769u;
                seed^=seed>>16;
                seed*=2246822519u;
                value+=shade(scene,c,x+.125f+.25f*((k*3+1)%4),y+.125f+.25f*k,seed,normals[i]);
            }
            pixels[i]=std::clamp(value*.25f+.5f,0.f,255.f);
        }
        // Average nearby values on the same surface without blurring the joints.
        auto raw=pixels;
        #pragma omp parallel for
        for(int y=1;y<int(c.height)-1;y++) for(int x=border;x<width-border;x++) {
            int i=y*c.width+x;
            // The first and last columns are neighbours only on a panorama.
            int left=x==0 ? width-1 : -1, right=x==width-1 ? 1-width : 1;
            int sum=0, weight=0;
            for(int dy=-1;dy<=1;dy++) for(int dx:{left,0,right}) {
                int v=raw[i+dy*width+dx];
                int w=std::max(0,20-std::abs(v-raw[i]));
                sum+=w*v; weight+=w;
            }
            // Screen-space curvature highlights bevels. Separate front edges from recesses.
            V dx=normals[i+right]-normals[i+left], dy=normals[i-c.width]-normals[i+c.width];
            float ridge=std::clamp(34*(dx.x+dy.y),-32.f,42.f);
            float gap=0;
            for(int j:{right,left,width,-width})
                gap+=std::clamp((normals[i+j].z-normals[i].z)*1200,-22.f,22.f);
            float tone=float(sum)/weight + ridge + std::clamp(gap,-26.f,26.f);
            pixels[i]=std::clamp(tone+.5f,0.f,255.f);
        }
        if(fwrite(pixels.data(),1,pixels.size(),stdout)!=pixels.size()) return 3;
    }
    rtcReleaseScene(scene);
    rtcReleaseDevice(device);
}
