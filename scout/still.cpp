// Leave the film entry point and its original fixed camera track available.
#define main opus_film_main
#include "../v1/render.cpp"
#undef main
int main() {
    load();
    device = rtcNewDevice("threads=8");
    ns = 14;
    int i = 0;
    Shot shot;
    float x, y, nearClip;
    while (cin >> W >> H >> shot.pos.x >> shot.pos.y >> shot.pos.z
               >> shot.aim.x >> shot.aim.y >> shot.aim.z >> shot.lens >> x >> y >> nearClip) {
        if (W < 1 || H < 1 || W > 4096 || H > 4096 || ++i > 100) return 64;
        float gate = max(W,H);
        shot.lens *= gate/H;
        cam[359] = shot;
        frame(359, (to_string(i) + ".ppm").c_str(), x*gate, y*gate, nearClip);
    }
    return i ? 0 : 64;
}
