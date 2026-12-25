// Built from frontend/src/fx/fibers.ts: npx esbuild src/fx/fibers.ts --bundle --format=iife --global-name=Fibers --outfile=../desktop/renderer/fibers.js
var Fibers = (() => {
  var __defProp = Object.defineProperty;
  var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
  var __getOwnPropNames = Object.getOwnPropertyNames;
  var __hasOwnProp = Object.prototype.hasOwnProperty;
  var __export = (target, all) => {
    for (var name in all)
      __defProp(target, name, { get: all[name], enumerable: true });
  };
  var __copyProps = (to, from, except, desc) => {
    if (from && typeof from === "object" || typeof from === "function") {
      for (let key of __getOwnPropNames(from))
        if (!__hasOwnProp.call(to, key) && key !== except)
          __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
    }
    return to;
  };
  var __toCommonJS = (mod) => __copyProps(__defProp({}, "__esModule", { value: true }), mod);

  // src/fx/fibers.ts
  var fibers_exports = {};
  __export(fibers_exports, {
    createFibers: () => createFibers
  });
  var FRAGMENT = `
precision highp float;
uniform vec2 R, F, L; uniform float T, P, D, B, H, I, V, G;
float h(float n){ return fract(sin(n*127.1+3.7)*43758.5453); }
vec3 tint(float n){
  vec3 cyan=vec3(.05,.85,1.), pink=vec3(1.,.12,.72), violet=vec3(.42,.2,1.);
  vec3 c=n<.42?cyan:(n<.72?pink:violet);
  return n>.965?vec3(1.,.95,.25):c;
}
vec3 layer(vec2 p,float N,float s){
  float r=length(p), a=atan(p.y,p.x);
  a+=.34*r*sin(r*1.9+s*3.1+T*.05)+.05*sin(r*5.-T*.16+s*2.);
  float x=a/6.2831853*N, c=floor(x); vec3 o=vec3(0.);
  for(int k=-1;k<=1;k++){
    float id=mod(c+float(k),N), n=h(id+s*57.), m=h(id*1.7+s*91.);
    float d=abs(x-(c+float(k)+.5+(n-.5)*.85))/N*6.2831853*r;
    float end=(.42+m*1.35)*V;
    float on=smoothstep(.015,-.015,r-end)*smoothstep(.12,.34,r);
    float w=.0011+.0007*r;
    float line=w/(d+w); line*=line;
    float q=fract(r*(.45+n*.5)-P*(.45+m*.8)+n*7.);
    float trail=D>0.?1.-q:q;
    float pulse=exp(-trail*10.)*step(.25,h(id*3.3+s));
    o+=tint(m)*on*line*(.13+.12*n+pulse*(1.1+2.6*B));
    float e=length(vec2(d,r-end));
    o+=tint(m)*step(.14,r)*.0000075/(e*e+.0000045)*(.35+.65*sin(T*(1.+n*3.)+m*40.)*sin(T*.7+n*9.)+H*1.4)*.55;
  }
  return max(o,0.);
}
void main(){
  vec2 u=(gl_FragCoord.xy-F*R)/R.y;
  float r=length(u);
  vec3 c=vec3(.012,.008,.035)+vec3(.05,.02,.13)*exp(-r*1.7)+vec3(.0,.03,.05)*exp(-length(u-vec2(.5,-.35))*2.2);
  c+=layer(u-L*.010,34.,1.)*.95;
  c+=layer(u-L*.022,58.,2.)*.7;
  c+=layer(u-L*.040,96.,3.)*.42;
  vec3 core=mix(vec3(.1,.7,1.),vec3(1.,.15,.75),.5+.5*sin(T*.23));
  c+=core*(.012+.030*B+.02*G)/(r*r*3.+.05);
  float ring=abs(r-G*1.9); c+=core*step(.001,G)*(1.-G)*.012/(ring*ring*14.+.012);
  c*=I;
  c=1.-exp(-c*1.55);
  c+=(h(dot(gl_FragCoord.xy,vec2(.129,.781))+fract(T))-.5)/170.;
  gl_FragColor=vec4(c,1.);
}`;
  function createFibers(canvas) {
    const gl = canvas.getContext("webgl", { alpha: false, antialias: false, depth: false, powerPreference: "high-performance" });
    if (!gl) return null;
    const compile = (type, source) => {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, source);
      gl.compileShader(shader);
      if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(shader) || "shader");
      return shader;
    };
    const program = gl.createProgram();
    try {
      gl.attachShader(program, compile(gl.VERTEX_SHADER, "attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}"));
      gl.attachShader(program, compile(gl.FRAGMENT_SHADER, FRAGMENT));
    } catch (e) {
      console.warn("[fx]", e);
      return null;
    }
    gl.linkProgram(program);
    gl.useProgram(program);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const at = gl.getAttribLocation(program, "p");
    gl.enableVertexAttribArray(at);
    gl.vertexAttribPointer(at, 2, gl.FLOAT, false, 0, 0);
    const u = (name) => gl.getUniformLocation(program, name);
    const [R, F, L, T, P, D, B, H, I, V, G] = ["R", "F", "L", "T", "P", "D", "B", "H", "I", "V", "G"].map(u);
    return {
      resize(scale) {
        const width = Math.max(1, Math.round(canvas.clientWidth * scale));
        const height = Math.max(1, Math.round(canvas.clientHeight * scale));
        if (canvas.width !== width || canvas.height !== height) {
          canvas.width = width;
          canvas.height = height;
        }
      },
      draw(seconds, s) {
        gl.viewport(0, 0, canvas.width, canvas.height);
        gl.uniform2f(R, canvas.width, canvas.height);
        gl.uniform2f(F, s.x, 1 - s.y);
        gl.uniform2f(L, s.px, -s.py);
        gl.uniform1f(T, seconds % 3600);
        gl.uniform1f(P, s.phase);
        gl.uniform1f(D, s.outwards ? 1 : -1);
        gl.uniform1f(B, s.bass);
        gl.uniform1f(H, s.high);
        gl.uniform1f(I, s.brightness);
        gl.uniform1f(V, s.reveal);
        gl.uniform1f(G, s.burst);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
      },
      destroy() {
        gl.getExtension("WEBGL_lose_context")?.loseContext();
      }
    };
  }
  return __toCommonJS(fibers_exports);
})();
