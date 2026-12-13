import * as T from 'three'
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js'

export const vec = a=>new T.Vector3(...a)
export const up = vec([0,0,1])
export const eye = s=>vec(s.position)
export const aim = s=>vec(s.target)
export const dir = s=>aim(s).sub(eye(s)).normalize()
export const right = s=>dir(s).cross(up).normalize()

// Blender AUTO, square pixels, 36 mm along the longer dimension.
export function pose(c,s) {
  c.position.copy(eye(s)); c.up.copy(up); c.lookAt(aim(s))
  c.aspect=s.aspect
  c.near=s.near
  c.fov=2*Math.atan(18/(s.focal*Math.max(1,s.aspect)))*180/Math.PI
  c.updateMatrixWorld()
  c.updateProjectionMatrix()
  c.projectionMatrix.elements[8]=2*s.shiftX*Math.max(1,1/s.aspect)
  c.projectionMatrix.elements[9]=2*s.shift*Math.max(1,s.aspect)
  c.projectionMatrixInverse.copy(c.projectionMatrix).invert()
}

export async function init(canvas) {
 const renderer = new T.WebGLRenderer({canvas,alpha:false,preserveDrawingBuffer:true})
 const scene=new T.Scene(), camera=new T.PerspectiveCamera(50,1,.02,500)
 const raw=Uint8Array.from(atob(document.getElementById('model').textContent.trim()), c=>c.charCodeAt(0))
 const stream=new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'))
 const root=(await new GLTFLoader().parseAsync(await new Response(stream).arrayBuffer(), '')).scene
 root.rotation.x=Math.PI/2
 scene.add(root)
 const glass=root.getObjectByName('Glazing')
 const surface=new T.ShaderMaterial({
  side:T.DoubleSide,
  vertexShader:`varying vec3 n;void main(){n=normalMatrix*normal;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
  fragmentShader:`varying vec3 n;void main(){gl_FragColor=vec4(normalize(n)*(gl_FrontFacing?.5:-.5)+.5,1.);}`
 })
 root.traverse(m=>{if(m.isMesh)m.material=surface})
 const bounds=new T.Box3().setFromObject(root)
 const target=new T.WebGLRenderTarget(2,2,{minFilter:T.NearestFilter,magFilter:T.NearestFilter,
  depthTexture:new T.DepthTexture(2,2,T.UnsignedIntType)})
 const pass=new T.Scene(),ortho=new T.OrthographicCamera(-1,1,1,-1,0,1)
 const U={norm:{value:target.texture},dep:{value:target.depthTexture},inv:{value:camera.projectionMatrixInverse},
  world:{value:camera.matrixWorld},size:{value:new T.Vector2()},f:{value:1},steps:{value:24}}
 // Reconstruct view-space points to keep occlusion radii independent of zoom.
 const mat=new T.ShaderMaterial({uniforms:U,depthWrite:false,depthTest:false,
  vertexShader:`varying vec2 v;void main(){v=uv;gl_Position=vec4(position.xy,0.,1.);}`,
  fragmentShader:`uniform sampler2D norm,dep;uniform mat4 inv,world;uniform vec2 size;
  uniform float f;uniform int steps;varying vec2 v;
  vec3 pos(vec2 uv,float z){vec4 p=inv*vec4(uv*2.-1.,z*2.-1.,1.);return p.xyz/p.w;}
  void main(){
    float z=texture2D(dep,v).x;
    if(z>=1.){gl_FragColor=vec4(.934,.937,.924,1.);return;}
    vec3 p=pos(v,z), n=normalize(texture2D(norm,v).xyz*2.-1.);
    vec3 wn=mat3(world)*n, wp=(world*vec4(p,1.)).xyz;
    float seed=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
    vec2 d=vec2(cos(seed*6.283),sin(seed*6.283));
    float px=clamp(f*.50/(-p.z),12.,size.y*.34);
    float ao=0.,edge=0.;
    for(int i=0;i<40;i++){
      if(i>=steps)break;
      float r=(float(i)+.6)/float(steps);
      float radius=1.25+px*r*r;
      vec2 sampleUV=(floor(v*size+d*radius)+.5)/size;
      d=mat2(-.737369,.675490,-.675490,-.737369)*d;
      if(any(lessThan(sampleUV,vec2(0.)))||any(greaterThan(sampleUV,vec2(1.))))continue;
      vec3 b=pos(sampleUV,texture2D(dep,sampleUV).x)-p;
      float l=length(b);
      float angle=dot(n,b)/max(l,.000001);
      ao+=max(angle-.045,0.)*(1.-smoothstep(.045,.67,l));
      if(radius<4.)edge+=max(-angle-.16,0.)*(1.-smoothstep(.005,.06,l));
    }
    ao/=float(steps);
    float lit=.703+.176*wn.z+.071*wn.x-.047*wn.y;
    lit+=.065*max(dot(wn,normalize(vec3(.85,-.55,1.))),0.);
    lit+=.053*clamp(dot(wn,normalize((world[3].xyz-wp))),0.,1.);
    float rim=pow(1.-abs(dot(n,normalize(-p))),4.);
    lit+=.049*rim+.022*min(edge,2.5);
    lit*=1.-.73*(1.-exp(-4.85*ao));
    lit*=1.-.093*dot(v-.5,v-.5);
    vec3 col=vec3(lit)*vec3(1.038,1.006,.954)+vec3(-.014,-.009,.012);
    gl_FragColor=vec4(col,1.);
  }`})
 pass.add(new T.Mesh(new T.PlaneGeometry(2,2),mat))
 // An edge-aware resolve reduces the stippling of sampled contact shadows.
 const shaded=new T.WebGLRenderTarget(2,2,{depthBuffer:false})
 const finish=new T.Scene()
 const resolve=new T.ShaderMaterial({depthWrite:false,depthTest:false,
   uniforms:{src:{value:shaded.texture},size:U.size},
   vertexShader:mat.vertexShader,
   fragmentShader:`uniform sampler2D src;uniform vec2 size;varying vec2 v;
   void main(){
     vec3 c=texture2D(src,v).rgb, sum=c*2.;
     float tot=2.;
     for(int j=-2;j<=2;j++)for(int i=-2;i<=2;i++){
       vec2 offset=vec2(float(i),float(j));
       vec3 b=texture2D(src,v+offset/size).rgb;
       float w=1./(1.+.28*dot(offset,offset)+135.*(c.g-b.g)*(c.g-b.g));
       sum+=w*b; tot+=w;
     }
     gl_FragColor=vec4(sum/tot,1.);
   }`})
 finish.add(new T.Mesh(new T.PlaneGeometry(2,2),resolve))
 const ray=new T.Raycaster()
 function draw(s,w,h,quick=false){
  pose(camera,s)
  if(glass)glass.visible=s.glass
  if(canvas.width!==w||canvas.height!==h){renderer.setSize(w,h,false);target.setSize(w,h)}
  U.size.value.set(w,h);U.f.value=camera.projectionMatrix.elements[5]*h/2
  U.steps.value=quick?10:36
  renderer.setRenderTarget(target);renderer.render(scene,camera)
  if(quick){
    renderer.setRenderTarget(null);renderer.render(pass,ortho)
  }else{
    shaded.setSize(w,h)
    renderer.setRenderTarget(shaded);renderer.render(pass,ortho)
    renderer.setRenderTarget(null);renderer.render(finish,ortho)
  }
 }
 function pick(s,x,y){
  pose(camera,s);ray.setFromCamera({x,y},camera)
  return ray.intersectObject(root,true).find(h=>(s.glass||h.object!==glass)&&
    -h.point.clone().applyMatrix4(camera.matrixWorldInverse).z>=s.near)?.point
 }
 return {draw,pick,bounds}
}
