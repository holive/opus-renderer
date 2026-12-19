// Static room lighting and projection for the V2 renderer. No kitchen-coordinate masks.
// The Python adapter supplies a validated flat scene and orthonormal Z-up camera axes.
struct BobView {
    V eye, right, up, forward;
    float span, shiftX, shiftY, nearClip;
    int width, height, ortho;
};
static BobView view;

static Ray primary(float x, float y) {
    V delta = view.right * (x/view.width - .5f + view.shiftX)
            + view.up * ((view.height*.5f - y)/view.width + view.shiftY);
    delta = delta * view.span;
    V o = view.ortho ? view.eye + delta : view.eye;
    V d = view.ortho ? view.forward : (view.forward + delta).unit();
    // Ray distance differs from the distance to the camera's near/far planes.
    float scale = 1.f/d.dot(view.forward);
    Ray r = {o,view.nearClip*scale,d,0,500*scale,~0u,0,0,{},0,0,0,~0u};
    rtcIntersect1(scene,&r,nullptr);
    return r;
}

// A broad, cool key and a softer warm fill. All directions are world-space.
static V studio(V d) {
    float panel = powf(sat(d.dot(V{.73f,-.57f,.38f}.unit())),16.f);
    float rim = powf(sat(d.dot(V{-.8f,-.45f,.4f}.unit())),36.f);
    return mix(V{.29,.23,.19},V{1.28,1.39,1.54},sm(.55f+.6f*d.z))
         + cool*(2.6f*panel) + warm*(1.55f*rim);
}

static V shade(Ray r, float ao, int depth=0) {
    if (r.geom==~0u) return studio(r.d);
    const M m=mats[ids[r.prim]];
    const int k=int(m.tex);
    if (k==10) return cool*2.25f;
    if (k==8) return m.col*4.5f;
    V p=r.o+r.d*r.f, n=normal(r);
    if (k==6) n=(n+V{.012f*sinf(p.x*490),0,0}).unit();
    float facing=sat(-r.d.dot(n));
    V bounce=r.d+n*(2*facing);
    V reflection=studio(bounce);
    if (depth==0 && (m.spec>.08f || k==6 || k==7)) {
        Ray mirror=cast(p+n*.0003f,bounce,500);
        if (mirror.geom!=~0u) reflection=mix(reflection,shade(mirror,.86f,1),.82f);
    }
    float grazing=powf(1-facing,5.f);
    if (k==6 || k==7) {
        V thru=studio(r.d);
        if (depth<8) {
            V d=k==6 ? (r.d+n*.002f).unit() : r.d;
            thru=shade(cast(p+d*.00025f,d,500),.92f,depth+1);
        }
        return mix(thru*m.col,reflection,.035f+.86f*grazing);
    }
    V color=basecolor(m,p,n);
    float key=sat(n.dot(V{.72f,-.49f,.49f}.unit()));
    float fill=sat(n.dot(V{-.67f,-.72f,.18f}.unit()));
    V light=V{1,.97f,.92f}*(.37f+.23f*n.z)+cool*(.64f*key)
          + V{1,.87f,.74f}*(.38f*fill);
    float spec=sat(m.spec+(1-m.spec)*.29f*grazing);
    if (k==9) reflection=reflection*color;
    return mix(color*light*(.12f+.88f*ao),reflection*(.46f+.54f*ao),spec);
}
