/* Fixed full-viewport WebGL planet behind the landing page (three r0.143). */
import * as THREE from "three";
import { EffectComposer } from "three/examples/jsm/postprocessing/EffectComposer.js";
import { RenderPass } from "three/examples/jsm/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/examples/jsm/postprocessing/UnrealBloomPass.js";
import { ShaderPass } from "three/examples/jsm/postprocessing/ShaderPass.js";
import { GammaCorrectionShader } from "three/examples/jsm/shaders/GammaCorrectionShader.js";
import { CopyShader } from "three/examples/jsm/shaders/CopyShader.js";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { DRACOLoader } from "three/examples/jsm/loaders/DRACOLoader.js";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";

const ASSETS = "https://api.getlayers.ai/storage/v1/object/public/public/assets/ascend-d9857ad1f2";
const DRACO_PATH = "https://www.gstatic.com/draco/versioned/decoders/1.5.5/";

const CONFIG = {
  rimColor: "#c1faff", rimPower: 2.4, nightLights: 10, terrainDepth: 0.33, terrainShade: 1.3,
  oceanGlint: 0.45, oceanDeep: 0.12, oceanFlow: 3, oceanFlowSpeed: 0.8, oceanFlowScale: 2.1,
  glowColor: "#3a6cff", glowIntensity: 3.35, planetRadius: 1.95, spin: 0.03, initRotation: 2.07,
  tilt: 0.37, autoRotate: 0,
  cloud1Height: 1.005, cloud1Opacity: 0.6, cloud1Spin: 0.06,
  cloud2Height: 1.03, cloud2Opacity: 0.5, cloud2Spin: 0.14,
  cloud3Height: 1.075, cloud3Opacity: 0.5, cloud3Spin: 0.1,
  bgColor: "#040a1e", flameColor: "#3a6cff", flameColor2: "#c1faff", flameAmt: 0.15,
  atmoColor: "#9fc4ff", atmoCount: 320, atmoSize: 22, atmoSpeed: 0.8,
  starColor: "#cfe0ff", starCount: 1400, starSize: 1.6, starFlicker: 1,
  markerColor: "#ffd27a", markerCount: 60, markerSize: 16, markerSpeed: 0.5,
};
const LAYERS = { NONE: 0, TORUS_SCENE: 1, BLOOM_SCENE: 2, ENTIRE_SCENE: 3 };

const STOPS_X = [{ p: 0, v: 0 }, { p: 0.32, v: -3.1 }, { p: 0.64, v: 3.2 }, { p: 1, v: 0 }];
const STOPS_Y = [{ p: 0, v: -4.5 }, { p: 0.32, v: 0.55 }, { p: 0.64, v: 0.45 }, { p: 1, v: 0.15 }];
const STOPS_S = [{ p: 0, v: 2.15 }, { p: 0.32, v: 1.0 }, { p: 0.64, v: 0.92 }, { p: 1, v: 1.12 }];
const ENTRY_DUR = 1.9;
const ENTRY_START_Y = -6.5;

const Lerp = (a, b, t) => a + (b - a) * t;
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
const hexToVec3 = (hex) => {
  const n = parseInt(hex.slice(1), 16);
  return new THREE.Vector3((n >> 16) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255);
};
function sample(stops, p) {
  if (p <= stops[0].p) return stops[0].v;
  for (let i = 1; i < stops.length; i++) {
    const a = stops[i - 1], b = stops[i];
    if (p <= b.p) {
      const t = (p - a.p) / (b.p - a.p);
      return Lerp(a.v, b.v, t * t * (3 - 2 * t));
    }
  }
  return stops[stops.length - 1].v;
}

const SNOISE = `
vec4 permute(vec4 x){return mod(((x*34.0)+1.0)*x, 289.0);}
vec4 taylorInvSqrt(vec4 r){return 1.79284291400159 - 0.85373472095314 * r;}
float snoise(vec3 v){
  const vec2 C = vec2(1.0/6.0, 1.0/3.0); const vec4 D = vec4(0.0, 0.5, 1.0, 2.0);
  vec3 i = floor(v + dot(v, C.yyy)); vec3 x0 = v - i + dot(i, C.xxx);
  vec3 g = step(x0.yzx, x0.xyz); vec3 l = 1.0 - g;
  vec3 i1 = min(g.xyz, l.zxy); vec3 i2 = max(g.xyz, l.zxy);
  vec3 x1 = x0 - i1 + 1.0 * C.xxx; vec3 x2 = x0 - i2 + 2.0 * C.xxx; vec3 x3 = x0 - 1.0 + 3.0 * C.xxx;
  i = mod(i, 289.0);
  vec4 p = permute(permute(permute(i.z + vec4(0.0, i1.z, i2.z, 1.0)) + i.y + vec4(0.0, i1.y, i2.y, 1.0)) + i.x + vec4(0.0, i1.x, i2.x, 1.0));
  float n_ = 1.0/7.0; vec3 ns = n_ * D.wyz - D.xzx;
  vec4 j = p - 49.0 * floor(p * ns.z *ns.z);
  vec4 x_ = floor(j * ns.z); vec4 y_ = floor(j - 7.0 * x_);
  vec4 x = x_ *ns.x + ns.yyyy; vec4 y = y_ *ns.x + ns.yyyy; vec4 h = 1.0 - abs(x) - abs(y);
  vec4 b0 = vec4(x.xy, y.xy); vec4 b1 = vec4(x.zw, y.zw);
  vec4 s0 = floor(b0)*2.0 + 1.0; vec4 s1 = floor(b1)*2.0 + 1.0; vec4 sh = -step(h, vec4(0.0));
  vec4 a0 = b0.xzyw + s0.xzyw*sh.xxyy; vec4 a1 = b1.xzyw + s1.xzyw*sh.zzww;
  vec3 p0 = vec3(a0.xy,h.x); vec3 p1 = vec3(a0.zw,h.y); vec3 p2 = vec3(a1.xy,h.z); vec3 p3 = vec3(a1.zw,h.w);
  vec4 norm = taylorInvSqrt(vec4(dot(p0,p0), dot(p1,p1), dot(p2, p2), dot(p3,p3)));
  p0 *= norm.x; p1 *= norm.y; p2 *= norm.z; p3 *= norm.w;
  vec4 m = max(0.5 - vec4(dot(x0,x0), dot(x1,x1), dot(x2,x2), dot(x3,x3)), 0.0); m = m * m;
  return 42.0 * dot(m*m, vec4(dot(p0,x0), dot(p1,x1), dot(p2,x2), dot(p3,x3)));
}
`;

const FinalPass = {
  uniforms: {
    iTime: { value: 0 }, tDiffuse: { value: null }, torusTexture: { value: null },
    bloomTexture: { value: null }, haloTexture: { value: null },
    uBg: { value: hexToVec3(CONFIG.bgColor) }, uFlameA: { value: hexToVec3(CONFIG.flameColor) },
    uFlameB: { value: hexToVec3(CONFIG.flameColor2) }, uFlameAmt: { value: CONFIG.flameAmt },
  },
  vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position, 1.0); }`,
  fragmentShader: `
    uniform float iTime; uniform sampler2D tDiffuse; uniform sampler2D bloomTexture; uniform sampler2D torusTexture; uniform sampler2D haloTexture;
    uniform vec3 uBg; uniform vec3 uFlameA; uniform vec3 uFlameB; uniform float uFlameAmt;
    varying vec2 vUv;
    vec3 warp3d(vec3 pos, float t){ float curv=.8,a=1.9,b=0.7; pos*=2.;
      pos.x+=curv*sin(t+a*pos.y)+t*b; pos.y+=curv*cos(t+a*pos.x);
      pos.y+=curv*sin(t+a*pos.z)+t*b; pos.z+=curv*cos(t+a*pos.y);
      pos.z+=curv*sin(t+a*pos.x)+t*b; pos.x+=curv*cos(t+a*pos.z);
      return 0.5+0.5*cos(pos.xyz+vec3(1,2,4)); }
    void main(){
      vec2 uv = 2.*vUv - 1.;
      vec3 w = pow(warp3d(vec3(uv.x, sin(uv.y), uv.y), iTime*1.5), vec3(1.5));
      vec3 flame = 1.5*uFlameA*w.x; flame*=w.y; flame += uFlameB*w.z;
      flame *= smoothstep(0.25, 1., abs(uv.y));
      float md = smoothstep(-0.7, 1., -uv.y*uv.x); flame *= md*md;
      vec3 bg = uBg * (1.0 - 0.4 * length(uv));
      vec3 halo = texture2D(haloTexture, vUv).xyz;
      gl_FragColor = vec4(bg + flame*uFlameAmt + texture2D(bloomTexture, vUv).xyz + texture2D(torusTexture, vUv).xyz + texture2D(tDiffuse, vUv).xyz + halo, 1.);
    }`,
};

function start(canvas) {
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  let width = window.innerWidth, height = window.innerHeight;

  const renderer = new THREE.WebGL1Renderer({ canvas, antialias: true });
  renderer.setPixelRatio(dpr);
  renderer.setSize(width, height, false);
  renderer.outputEncoding = THREE.sRGBEncoding;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.VSMShadowMap;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x000000);
  const camera = new THREE.PerspectiveCamera(40, width / height, 0.1, 200);
  camera.position.set(0, 0, 8);
  [LAYERS.TORUS_SCENE, LAYERS.BLOOM_SCENE, LAYERS.ENTIRE_SCENE].forEach((l) => camera.layers.enable(l));
  scene.add(camera);
  const visible = (object) => { object.layers.enable(LAYERS.ENTIRE_SCENE); return object; };

  const ambient = visible(new THREE.AmbientLight(0xffffff, 1.8));
  const sun = visible(new THREE.DirectionalLight(0xffffff, 0.8));
  sun.position.set(0, 10, 2);
  scene.add(ambient, sun);

  const pass = () => new RenderPass(scene, camera);
  const bloom = (strength, radius) =>
    new UnrealBloomPass(new THREE.Vector2(width, height), strength, radius, 0);

  const torusComposer = new EffectComposer(renderer);
  torusComposer.renderToScreen = false;
  [pass(), new ShaderPass(GammaCorrectionShader), bloom(0.22, 0.2), new ShaderPass(CopyShader)]
    .forEach((p) => torusComposer.addPass(p));

  const bloomComposer = new EffectComposer(renderer);
  bloomComposer.renderToScreen = false;
  [pass(), bloom(0.5, 0.6), new ShaderPass(GammaCorrectionShader)].forEach((p) => bloomComposer.addPass(p));

  const finalComposer = new EffectComposer(renderer);
  const finalPass = new ShaderPass(FinalPass);
  finalComposer.addPass(pass());
  finalComposer.addPass(finalPass);
  const composers = [torusComposer, bloomComposer, finalComposer];

  const controls = new OrbitControls(camera, renderer.domElement);
  Object.assign(controls, {
    enableDamping: true, dampingFactor: 0.06, enablePan: false, enabled: false,
    autoRotate: true, autoRotateSpeed: CONFIG.autoRotate, minDistance: 3.5, maxDistance: 16,
  });
  controls.target.set(0, 0, 0);
  // OrbitControls sets touch-action:none, which would block touch scrolling.
  renderer.domElement.style.touchAction = "auto";

  /* ---------- hierarchy ---------- */
  const worldGroup = new THREE.Group();
  const planetGroup = new THREE.Group();
  const cloudGroup = new THREE.Group();
  planetGroup.rotation.z = CONFIG.tilt;
  cloudGroup.rotation.z = CONFIG.tilt;
  cloudGroup.visible = false;
  worldGroup.add(planetGroup, cloudGroup);
  worldGroup.position.set(STOPS_X[0].v, STOPS_Y[0].v, 0);
  worldGroup.scale.setScalar(STOPS_S[0].v);
  scene.add(worldGroup);

  const uRes = { value: new THREE.Vector2(width * dpr, height * dpr) };

  /* ---------- atmosphere halo ---------- */
  const glowMesh = visible(new THREE.Mesh(
    new THREE.PlaneGeometry(2, 2),
    new THREE.ShaderMaterial({
      transparent: true, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending,
      uniforms: {
        uGlow: { value: hexToVec3(CONFIG.glowColor) },
        uIntensity: { value: CONFIG.glowIntensity },
      },
      vertexShader: `varying vec2 vUv; void main(){ vUv=uv; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.0); }`,
      fragmentShader: `
        uniform vec3 uGlow; uniform float uIntensity; varying vec2 vUv;
        void main(){
          float d = length(vUv - 0.5) * 2.0;
          float a = pow(clamp(1.0 - d, 0.0, 1.0), 2.2);
          gl_FragColor = vec4(uGlow * a * uIntensity, a);
        }`,
    })
  ));
  glowMesh.scale.setScalar(CONFIG.planetRadius * 2.3);
  worldGroup.add(glowMesh);

  /* ---------- ambient motes ---------- */
  function points(attributes, count, material) {
    const geometry = new THREE.BufferGeometry();
    Object.entries(attributes).forEach(([name, [data, size]]) =>
      geometry.setAttribute(name, new THREE.BufferAttribute(data, size)));
    geometry.setDrawRange(0, count);
    return visible(new THREE.Points(geometry, material));
  }
  const floats = (count, fn) => Float32Array.from({ length: count }, fn);

  const moteUniforms = { uTime: { value: 0 }, uRes, uColor: { value: hexToVec3(CONFIG.atmoColor) } };
  const motes = points(
    {
      position: [floats(CONFIG.atmoCount * 3, () => Math.random() * 2 - 1), 3],
      size: [floats(CONFIG.atmoCount, () => CONFIG.atmoSize * (0.4 + Math.random())), 1],
      seed: [floats(CONFIG.atmoCount, () => Math.random()), 1],
    },
    CONFIG.atmoCount,
    new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending,
      uniforms: moteUniforms,
      vertexShader: `
        attribute float size; attribute float seed; uniform float uTime; uniform vec2 uRes;
        varying float vA;
        vec3 warp(vec3 p, float t){ float c=0.9,a=1.9,b=0.02,s=0.05; p*=2.;
          p.x+=c*sin(s*t+a*p.y)+t*b; p.y+=c*cos(s*t+a*p.x); p.y+=c*sin(s*t+a*p.z)+t*b;
          p.z+=c*cos(s*t+a*p.y); p.z+=c*sin(s*t+a*p.x)+t*b; p.x+=c*cos(s*t+a*p.z);
          return cos(p+vec3(1,2,4)); }
        void main(){
          vec3 v = position*4.0 + warp(position, uTime)*1.2;
          vec4 mv = modelViewMatrix * vec4(v, 1.0);
          float r = length(v); float farF = 1.0 - smoothstep(5.0, 6.5, r); float nearF = smoothstep(0.0, 0.5, -mv.z);
          vA = farF * nearF;
          gl_PointSize = size * uRes.y / 900.0 / -mv.z; gl_PointSize = max(gl_PointSize, 1.0);
          gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: `
        uniform vec3 uColor; varying float vA;
        void main(){ vec2 p = gl_PointCoord - 0.5; float l = length(p); if (l > 0.5) discard;
          float tex = smoothstep(0.5, 0.0, l); gl_FragColor = vec4(uColor * tex, tex * vA * 0.55); }`,
    })
  );
  motes.frustumCulled = false;
  motes.onBeforeRender = () => {
    const seconds = performance.now() / 1000;
    moteUniforms.uTime.value = seconds * CONFIG.atmoSpeed * 8;
    motes.position.copy(camera.position);
    finalPass.uniforms.iTime.value = seconds * 0.15;
  };
  scene.add(motes);

  /* ---------- starfield ---------- */
  const starPositions = new Float32Array(CONFIG.starCount * 3);
  for (let i = 0; i < CONFIG.starCount; i++) {
    const z = Math.random() * 2 - 1, a = Math.random() * Math.PI * 2, r = Math.sqrt(1 - z * z);
    starPositions.set([90 * r * Math.cos(a), 90 * r * Math.sin(a), 90 * z], i * 3);
  }
  const starTime = { value: 0 };
  const stars = points(
    {
      position: [starPositions, 3],
      seed: [floats(CONFIG.starCount, () => Math.random() * Math.PI * 2), 1],
      bright: [floats(CONFIG.starCount, () => 0.35 + Math.random() * 0.65), 1],
    },
    CONFIG.starCount,
    new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, depthTest: true, blending: THREE.AdditiveBlending,
      uniforms: {
        uTime: starTime, uSize: { value: CONFIG.starSize }, uFlicker: { value: CONFIG.starFlicker },
        uColor: { value: hexToVec3(CONFIG.starColor) }, uRes,
      },
      vertexShader: `
        attribute float seed; attribute float bright;
        uniform float uTime; uniform float uSize; uniform float uFlicker; uniform vec2 uRes;
        varying float vTw;
        void main(){
          vec4 mv = modelViewMatrix * vec4(position, 1.0);
          float tw = 0.6 + 0.4 * sin(uTime * uFlicker + seed);
          vTw = bright * tw;
          gl_PointSize = max(uSize * uRes.y / 900.0 * (90.0 / max(-mv.z, 1.0)), 1.0);
          gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: `
        uniform vec3 uColor; varying float vTw;
        void main(){
          vec2 p = gl_PointCoord - 0.5; float l = length(p); if (l > 0.5) discard;
          float core = smoothstep(0.5, 0.0, l);
          gl_FragColor = vec4(uColor, core * vTw);
        }`,
    })
  );
  stars.frustumCulled = false;
  scene.add(stars);

  /* ---------- planet ---------- */
  const planetTime = { value: 0 }, cloudTime = { value: 0 }, markerTime = { value: 0 };
  let planet = null, entryElapsed = null;

  const draco = new DRACOLoader().setDecoderPath(DRACO_PATH);
  const gltf = new GLTFLoader().setDRACOLoader(draco);
  const firstMesh = (model) => {
    let found = null;
    model.scene.traverse((node) => { if (!found && node.isMesh) found = node; });
    return found;
  };

  function planetMaterial(base, nightTex) {
    const material = base.clone();
    Object.assign(material, { metalness: 0, roughness: 1, envMapIntensity: 0 });
    material.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, {
        time: planetTime, noiseScale: { value: 30 }, speedX: { value: 1.5 },
        speedY: { value: 2.0 }, speedZ: { value: 2.5 },
        rimColor: { value: hexToVec3(CONFIG.rimColor) }, rimPower: { value: CONFIG.rimPower },
        nightBlendTexture: { value: nightTex }, nightLights: { value: CONFIG.nightLights },
        terrainDepth: { value: CONFIG.terrainDepth }, terrainShade: { value: CONFIG.terrainShade },
        oceanGlint: { value: CONFIG.oceanGlint }, oceanDeep: { value: CONFIG.oceanDeep },
        oceanFlow: { value: CONFIG.oceanFlow }, oceanFlowSpeed: { value: CONFIG.oceanFlowSpeed },
        oceanFlowScale: { value: CONFIG.oceanFlowScale },
      });
      shader.vertexShader = "varying vec2 vCustomUv;\n" + shader.vertexShader
        .replace("void main() {", "void main() {\n vCustomUv = uv;");
      shader.fragmentShader = `
        varying vec2 vCustomUv;
        uniform float time; uniform float noiseScale; uniform float speedX; uniform float speedY; uniform float speedZ;
        uniform vec3 rimColor; uniform float rimPower; uniform sampler2D nightBlendTexture; uniform float nightLights;
        uniform float terrainDepth; uniform float terrainShade; uniform float oceanGlint; uniform float oceanDeep;
        uniform float oceanFlow; uniform float oceanFlowSpeed; uniform float oceanFlowScale;
        ${SNOISE}
      ` + shader.fragmentShader.replace("#include <dithering_fragment>", `
        #include <dithering_fragment>
        vec3 normalizedNormal = normalize(vNormal);
        vec3 viewDir = normalize(vViewPosition);
        float rim = 1.0 - max(dot(viewDir, normalizedNormal), 0.0);
        rim = pow(rim, rimPower); rim = pow(rim, 1.5); rim *= 0.7;
        vec3 currentColor = gl_FragColor.rgb;
        float blueDom = currentColor.b - max(currentColor.r, currentColor.g);
        float waterMask = clamp(smoothstep(-0.005, 0.03, blueDom), 0.0, 1.0);
        float shimmer = snoise(vec3(vCustomUv.x * noiseScale + time * speedX, vCustomUv.y * noiseScale - time * speedY, time * speedZ));
        gl_FragColor.rgb += waterMask * shimmer * 0.025;
        float fT = time * oceanFlowSpeed * 4.0;
        float fS = 4.0 * oceanFlowScale;
        float warp = snoise(vec3(vCustomUv.x * fS - fT * 0.5, vCustomUv.y * fS + fT * 0.4, fT * 0.5));
        float flow = snoise(vec3(vCustomUv.x * fS * 2.0 + fT * 0.6 + warp, vCustomUv.y * fS * 2.0 - fT * 0.5, fT * 0.7));
        flow = warp * 0.6 + flow * 0.4;
        gl_FragColor.rgb += waterMask * flow * 0.12 * oceanFlow;
        gl_FragColor.rgb = mix(gl_FragColor.rgb, vec3(0.01, 0.06, 0.16), waterMask * oceanDeep);
        vec3 finalColor = mix(gl_FragColor.rgb, rimColor, rim);
        gl_FragColor = vec4(finalColor, 1.0);
        vec3 surfPos = -vViewPosition;
        float terrH = dot(texture2D(map, vCustomUv).rgb, vec3(0.299, 0.587, 0.114));
        vec3 sigX = dFdx(surfPos), sigY = dFdy(surfPos);
        vec3 vR1 = cross(sigY, normalizedNormal), vR2 = cross(normalizedNormal, sigX);
        float fDet = dot(sigX, vR1);
        vec3 vGrad = sign(fDet) * (dFdx(terrH) * vR1 + dFdy(terrH) * vR2);
        vec3 bumpedNormal = normalize(abs(fDet) * normalizedNormal - terrainDepth * vGrad);
        vec3 shadeNormal = mix(bumpedNormal, normalizedNormal, waterMask);
        vec3 cityLights = texture2D(nightBlendTexture, vCustomUv).rgb * gl_FragColor.rgb * nightLights;
        vec3 viewSunDir = normalize(vec3(-0.9, 0.18, 0.4));
        float ndl = dot(normalizedNormal, viewSunDir);
        float dayAmt = smoothstep(-0.05, 0.35, ndl);
        float relief = dot(shadeNormal, viewSunDir) - ndl;
        gl_FragColor.rgb *= clamp(1.0 + relief * terrainShade * dayAmt, 0.55, 1.6);
        float nightFactor  = smoothstep(0.18, -0.30, ndl);
        float lightsFactor = smoothstep(0.30, -0.35, ndl);
        gl_FragColor.rgb = mix(gl_FragColor.rgb, gl_FragColor.rgb * 0.08, nightFactor);
        gl_FragColor.rgb += cityLights * lightsFactor;
        vec3 halfDir = normalize(viewSunDir + viewDir);
        float ripple = snoise(vec3(vCustomUv * 240.0, time * 4.0));
        float ndh = max(dot(normalizedNormal, halfDir) + ripple * 0.02, 0.0);
        float glint = pow(ndh, 140.0);
        gl_FragColor.rgb += glint * waterMask * dayAmt * oceanGlint * vec3(1.0, 0.97, 0.88);
      `);
    };
    return material;
  }

  /* Golden radar pings on land only, sampled from the base-colour texture. */
  function addMarkers(mesh) {
    const image = mesh.material.map.image;
    const sheet = document.createElement("canvas");
    sheet.width = image.width;
    sheet.height = image.height;
    const context = sheet.getContext("2d", { willReadFrequently: true });
    context.drawImage(image, 0, 0);
    const pixels = context.getImageData(0, 0, sheet.width, sheet.height).data;

    const { position, uv } = mesh.geometry.attributes;
    const index = mesh.geometry.index;
    const vertex = (i) => (index ? index.getX(i) : i);
    const triangles = (index ? index.count : position.count) / 3;
    const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
    const areas = new Float64Array(triangles);
    const triangle = new THREE.Triangle();
    let total = 0;
    for (let t = 0; t < triangles; t++) {
      a.fromBufferAttribute(position, vertex(t * 3));
      b.fromBufferAttribute(position, vertex(t * 3 + 1));
      c.fromBufferAttribute(position, vertex(t * 3 + 2));
      total += triangle.set(a, b, c).getArea();
      areas[t] = total;
    }

    const center = mesh.geometry.boundingSphere.center;
    const lifted = [], seeds = [];
    const wrap = (v) => v - Math.floor(v);
    for (let tries = 0; tries < 4000 && seeds.length < CONFIG.markerCount; tries++) {
      const target = Math.random() * total;
      let lo = 0, hi = triangles - 1;
      while (lo < hi) {
        const mid = (lo + hi) >> 1;
        if (areas[mid] < target) lo = mid + 1; else hi = mid;
      }
      const ids = [0, 1, 2].map((k) => vertex(lo * 3 + k));
      const root = Math.sqrt(Math.random()), r2 = Math.random();
      const weights = [1 - root, root * (1 - r2), root * r2];
      let u = 0, v = 0;
      const point = new THREE.Vector3();
      ids.forEach((id, k) => {
        u += uv.getX(id) * weights[k];
        v += uv.getY(id) * weights[k];
        point.addScaledVector(a.fromBufferAttribute(position, id), weights[k]);
      });
      const x = Math.min(sheet.width - 1, Math.floor(wrap(u) * sheet.width));
      const y = Math.min(sheet.height - 1, Math.floor(wrap(v) * sheet.height));
      const o = (y * sheet.width + x) * 4;
      const [cr, cg, cb] = [pixels[o], pixels[o + 1], pixels[o + 2]];
      if (cb > cr + 6 && cb > cg + 6) continue; // ocean
      point.sub(center).multiplyScalar(1.012).add(center);
      lifted.push(point.x, point.y, point.z);
      seeds.push(Math.random());
    }

    const markers = points(
      { position: [new Float32Array(lifted), 3], seed: [new Float32Array(seeds), 1] },
      seeds.length,
      new THREE.ShaderMaterial({
        transparent: true, depthTest: true, depthWrite: false, blending: THREE.AdditiveBlending,
        uniforms: {
          uTime: markerTime, uColor: { value: hexToVec3(CONFIG.markerColor) },
          uSize: { value: CONFIG.markerSize }, uSpeed: { value: CONFIG.markerSpeed }, uRes,
        },
        vertexShader: `
          attribute float seed; uniform float uSize; uniform vec2 uRes;
          varying float vSeed; varying float vFade;
          void main(){
            vSeed = seed;
            vec4 mv = modelViewMatrix * vec4(position, 1.0);
            vec3 vn = normalize(normalMatrix * normalize(position));
            vec3 vd = normalize(-mv.xyz);
            vFade = smoothstep(0.15, 0.5, dot(vn, vd));
            gl_PointSize = max(uSize * uRes.y / 900.0 * (7.0 / max(-mv.z, 1.0)), 2.0);
            gl_Position = projectionMatrix * mv;
          }`,
        fragmentShader: `
          uniform vec3 uColor; uniform float uTime; uniform float uSpeed;
          varying float vSeed; varying float vFade;
          void main(){
            if (vFade <= 0.001) discard;
            vec2 p = gl_PointCoord - 0.5;
            float d = length(p) * 2.0;
            if (d > 1.0) discard;
            float core = smoothstep(0.30, 0.0, d) * 1.2;
            float ph = fract(uTime * uSpeed + vSeed);
            float ring = smoothstep(0.07, 0.0, abs(d - ph)) * (1.0 - ph);
            gl_FragColor = vec4(uColor, clamp(core + ring, 0.0, 1.0) * vFade);
          }`,
      })
    );
    mesh.add(markers);
  }

  function addClouds() {
    const texture = new THREE.TextureLoader().load(`${ASSETS}/planet-clouds.png`);
    texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
    texture.repeat.set(5, 5);
    return [
      { h: "cloud1Height", o: "cloud1Opacity", s: "cloud1Spin", ry: 0.0, phase: 0.0 },
      { h: "cloud2Height", o: "cloud2Opacity", s: "cloud2Spin", ry: 2.2, phase: 13.0 },
      { h: "cloud3Height", o: "cloud3Opacity", s: "cloud3Spin", ry: 4.3, phase: 27.0 },
    ].map((layer) => {
      const material = new THREE.MeshStandardMaterial({ map: texture, transparent: true, depthWrite: false });
      material.onBeforeCompile = (shader) => {
        Object.assign(shader.uniforms, {
          uTime: cloudTime, noiseScale: { value: 20 }, uSpeedX: { value: 1 }, uSpeedY: { value: 2 },
          uSpeedZ: { value: 2 }, uOpacity: { value: CONFIG[layer.o] }, uPhase: { value: layer.phase },
        });
        shader.vertexShader = "varying vec2 vCloudUv;\n" + shader.vertexShader
          .replace("void main() {", "void main() {\n vCloudUv = uv;");
        shader.fragmentShader = `
          varying vec2 vCloudUv;
          uniform float uTime; uniform float noiseScale; uniform float uSpeedX; uniform float uSpeedY;
          uniform float uSpeedZ; uniform float uOpacity; uniform float uPhase;
          ${SNOISE}
        ` + shader.fragmentShader.replace("#include <dithering_fragment>", `
          #include <dithering_fragment>
          gl_FragColor.rgb = vec3(1.0);
          float cloudNoise = snoise(vec3(vCloudUv.x * noiseScale + uTime * uSpeedX + uPhase, vCloudUv.y * noiseScale - uTime * uSpeedY + uPhase, uTime * uSpeedZ + uPhase));
          float cloudNdv = max(dot(normalize(vNormal), normalize(vViewPosition)), 0.0);
          float cloudEdge = pow(1.0 - cloudNdv, 3.0);
          float cloudMod = mix(cloudNoise, 1.0, cloudEdge);
          float cloudNdl = dot(normalize(vNormal), normalize(vec3(-0.9, 0.18, 0.4)));
          float cloudDay = 1.0 - smoothstep(0.30, -0.30, cloudNdl) * 0.9;
          gl_FragColor.a *= cloudMod * uOpacity * cloudDay;
        `);
      };
      const mesh = visible(new THREE.Mesh(
        new THREE.SphereGeometry(CONFIG.planetRadius * CONFIG[layer.h], 64, 64), material));
      mesh.rotation.y = layer.ry;
      mesh.renderOrder = 2;
      cloudGroup.add(mesh);
      return { mesh, spin: layer.s };
    });
  }
  const clouds = addClouds();

  async function loadPlanet() {
    const lights = firstMesh(await gltf.loadAsync(`${ASSETS}/planet-lights.glb`));
    const mesh = firstMesh(await gltf.loadAsync(`${ASSETS}/planet.glb`));
    mesh.geometry.computeBoundingSphere();
    const { radius, center } = mesh.geometry.boundingSphere;
    const scale = CONFIG.planetRadius / radius;
    mesh.scale.setScalar(scale);
    mesh.position.copy(center).multiplyScalar(-scale);
    mesh.material = planetMaterial(mesh.material, lights.material.map);
    planetGroup.add(visible(mesh));
    try { addMarkers(mesh); } catch (error) { console.warn("Land markers skipped:", error); }
    planet = mesh;
    cloudGroup.visible = true;
    entryElapsed = reducedMotion ? ENTRY_DUR : 0;
    canvas.dataset.planet = "ready";
  }
  loadPlanet().catch((error) => console.warn("Planet assets could not be loaded:", error));

  /* ---------- loop ---------- */
  const clock = new THREE.Clock();
  const scrollTarget = () => {
    const max = document.documentElement.scrollHeight - window.innerHeight;
    return max > 0 ? clamp(window.scrollY / max, 0, 1) : 0;
  };
  let curP = scrollTarget();
  let curX = STOPS_X[0].v, curY = STOPS_Y[0].v, curS = STOPS_S[0].v;
  let spinPhase = 0;

  function frame() {
    const dt = Math.min(clock.getDelta(), 0.05);
    planetTime.value += dt / 12;
    cloudTime.value += dt / 20;
    starTime.value += dt;
    markerTime.value += dt;

    curP += (scrollTarget() - curP) * Math.min(1, dt * 4.5);
    const sideScale = clamp(window.innerWidth / 1200, 0.5, 1);
    const k = Math.min(1, dt * 3.2);
    curX += (sample(STOPS_X, curP) * sideScale - curX) * k;
    curY += (sample(STOPS_Y, curP) - curY) * k;
    curS += (sample(STOPS_S, curP) - curS) * k;

    let entryY = 0;
    if (!reducedMotion) {
      // Held below the fold until the model is ready, then floats up once.
      if (planet) entryElapsed = Math.min(ENTRY_DUR, entryElapsed + dt);
      const t = planet ? entryElapsed / ENTRY_DUR : 0;
      entryY = ENTRY_START_Y * Math.pow(1 - t, 3);
    }
    worldGroup.position.set(curX, curY + entryY, 0);
    worldGroup.scale.setScalar(curS);

    spinPhase += dt * CONFIG.spin;
    planetGroup.rotation.y = CONFIG.initRotation + spinPhase + curP * Math.PI * 1.6;
    clouds.forEach(({ mesh, spin }) => { mesh.rotation.y += dt * CONFIG[spin]; });
    glowMesh.quaternion.copy(camera.quaternion);
    controls.update();

    camera.layers.set(LAYERS.TORUS_SCENE); torusComposer.render();
    camera.layers.set(LAYERS.BLOOM_SCENE); bloomComposer.render();
    // EffectComposer swaps buffers every frame, so take whichever holds this frame's result.
    finalPass.uniforms.torusTexture.value = torusComposer.renderTarget1.texture;
    finalPass.uniforms.bloomTexture.value = bloomComposer.readBuffer.texture;
    camera.layers.set(LAYERS.ENTIRE_SCENE); finalComposer.render();
    requestAnimationFrame(frame);
  }

  window.addEventListener("resize", () => {
    width = window.innerWidth;
    height = window.innerHeight;
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    renderer.setSize(width, height, false);
    composers.forEach((composer) => { composer.setPixelRatio(dpr); composer.setSize(width, height); });
    uRes.value.set(width * dpr, height * dpr);
  });
  requestAnimationFrame(frame);
}

const canvas = document.querySelector(".planet-canvas");
if (canvas) {
  try { start(canvas); }
  catch (error) { console.warn("WebGL unavailable; showing the static background.", error); }
}
