import * as THREE from 'three';
import { GLTFLoader } from './lib/GLTFLoader.js';

const VERT_SHADER = `
varying vec3 vNormal;
varying vec3 vColor;
varying vec3 vWorld;
varying vec2 vUv;
void main() {
  vNormal = normalize(normalMatrix * normal);
  vColor = color.rgb;
  vUv = uv;
  vWorld = (modelMatrix * vec4(position, 1.0)).xyz;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`;

const FRAG_SHADER = `
varying vec3 vNormal;
varying vec3 vColor;
varying vec3 vWorld;
varying vec2 vUv;
uniform float kind;
uniform float mode;

float sat(float a) { return clamp(a, 0.0, 1.0); }
float ramp(float x, float a, float b) { return smoothstep(a, b, x); }

void main() {
  vec3 n = normalize(vNormal);
  if (n.z < 0.0) n = -n;
  vec3 base = mix(12.92 * vColor, 1.055 * pow(max(vColor, vec3(0.0)), vec3(1.0 / 2.4)) - 0.055, step(0.00313, vColor));
  vec3 k = normalize(vec3(-0.48, 0.72, 0.55));
  float lum = dot(n, k);
  float lam = ramp(lum, -0.62, 0.91);
  float shade = 0.36 * (1.0 - ramp(lum, 0.04, 0.25)) + 0.64 * (1.0 - lam);
  float clay = 0.87 * (1.0 - lam) + 0.13 * (1.0 - ramp(lum, -0.36, 0.67));
  float ss = pow(sat(dot(n, normalize(k + vec3(0.0, 0.0, 1.0)))), 24.0);
  float rim = pow(1.0 - sat(n.z), 3.0) * ramp(dot(n, normalize(vec3(0.85, 0.46, 0.0))), 0.18, 0.90);

  vec3 sh = vec3(0.152, 0.158, 0.091);
  vec3 light = vec3(0.017, 0.014, 0.009);
  float spec = 0.034;

  if (kind == 1.0 || kind == 2.0) {
    // Face & skin: softer ramp, warm shadows
    sh = vec3(0.057, 0.167, 0.175);
    light = vec3(0.019, 0.017, 0.012);
    spec = 0.025;
    shade = mix(shade, clay, 0.70) * (kind == 1.0 ? 0.49 : 0.94);
  } else if (kind == 3.0) {
    // Hair: anisotropic strand highlight + fine strand lines from UV
    sh = vec3(0.171, 0.177, 0.115);
    vec2 fd = vec2(dFdx(vUv.x), dFdy(vUv.x));
    vec3 t = dFdy(vWorld) * fd.x - dFdx(vWorld) * fd.y;
    float valid = step(1e-18, dot(t, t));
    vec3 axis = mat3(viewMatrix) * (t * inversesqrt(max(dot(t, t), 1e-18)));
    vec3 halfway = normalize(k + vec3(0.0, 0.0, 1.0));
    float tilt = dot(halfway, axis);
    float lobe = exp(-24.0 * tilt * tilt) * ramp(lum, -0.22, 0.82);
    float u = vUv.x * 6.2831853;
    float phase = u * 36.0 + 0.35 * sin(5.0 * vUv.y + 3.0 * u);
    float comb = cos(phase) * 0.5 + sin(u * 22.0) * 0.5;
    float vis = valid * (1.0 - ramp(fwidth(phase), 0.8, 3.15));
    float gloss = mix(0.015 * ss, 0.065 * lobe * (0.85 + 0.22 * comb * vis), valid);
    light += vec3(0.92, 0.96, 1.0) * gloss;
    base += vec3(1.0, 1.0, 0.72) * (vis * comb * 0.016) - vec3(0.02, 0.02, 0.01);
    spec = 0.024;
  } else if (kind == 4.0) {
    // Metal (silver/gold)
    sh = vec3(0.255, 0.255, 0.196);
    float refl = sin(5.0 * n.y + 1.9 * n.x + 2.0 * n.z);
    float h = ramp(refl, 0.04, 0.39);
    shade = shade * 0.57 + (1.0 - h) * 0.68;
    light += vec3(0.13) * pow(h, 5.0);
    spec = 0.45;
  } else if (kind == 5.0) {
    // Gem / crystal
    sh = vec3(0.20, 0.20, 0.10);
    spec = 0.32;
  } else if (kind == 6.0) {
    // Unlit ink / eyes / gleam
    shade = 0.0; spec = 0.0; light = vec3(0.0); rim = 0.0;
  } else if (kind == 7.0) {
    // Scales / armor
    sh = vec3(0.24, 0.24, 0.134);
    spec = 0.09;
  } else if (kind == 8.0 || kind == 9.0) {
    // Silk / cloth
    spec = 0.08;
    if (kind == 9.0 && !gl_FrontFacing) { base *= vec3(0.79, 0.76, 0.89); spec = 0.015; }
    light += 0.018 * pow(1.0 - abs(n.y), 4.0);
  }

  vec3 col = base - light * 0.08 - sh * shade + light * lam + ss * spec + rim * vec3(0.16, 0.184, 0.21);
  if (mode == 1.0) {
    col = vec3(0.924, 0.911, 0.941) - clay * vec3(0.39, 0.40, 0.345) + 0.056 * ss + 0.076 * rim;
  } else if (mode == 2.0) {
    col = mix(vec3(0.55, 0.45, 0.72), vec3(0.14, 0.11, 0.22), shade);
  }
  gl_FragColor = vec4(sat(col.r), sat(col.g), sat(col.b), 1.0);
}
`;

const POST_VERT = `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = vec4(position.xy, 0.0, 1.0);
}
`;

const POST_FRAG = `
varying vec2 vUv;
uniform sampler2D art;
uniform sampler2D depths;
uniform float scale;
uniform float contour;
uniform vec2 stepUV;

float d(vec2 u) { return texture2D(depths, u).x * 10.0; }

void main() {
  vec4 c = texture2D(art, vUv);
  float z = d(vUv);
  float delta = 0.0;
  float silhouette = 0.0;
  for (int i = 0; i < 4; i++) {
    float a = float(i) * 0.78539816;
    vec2 s = vec2(cos(a), sin(a)) * stepUV;
    float l = d(vUv - s), r = d(vUv + s);
    delta = max(delta, abs(2.0 * z - l - r));
    silhouette = max(silhouette, max(l, r) - z);
  }
  float a = smoothstep(0.004 + scale * 0.002, 0.020 + scale * 0.006, delta);
  float b = smoothstep(0.025 + scale * 0.004, 0.090 + scale * 0.008, delta);
  float h = smoothstep(1.2, 2.2, silhouette);
  vec3 lineCol = vec3(0.159, 0.128, 0.205);
  c.rgb = mix(c.rgb, min(lineCol, c.rgb * 0.80), (0.24 * a + 0.26 * b + 0.42 * h) * contour);
  gl_FragColor = c;
}
`;

export function createStudio(canvas, config) {
  const renderer = new THREE.WebGLRenderer({
    canvas,
    alpha: false,
    antialias: false,
    powerPreference: 'high-performance',
    preserveDrawingBuffer: true,
  });
  renderer.setClearColor(0xece8f3, 1);

  const scene = new THREE.Scene();
  const cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 10.1);
  const ortho = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const quadScene = new THREE.Scene();

  const rt = new THREE.WebGLRenderTarget(2, 2, {
    minFilter: THREE.LinearFilter,
    magFilter: THREE.LinearFilter,
    depthBuffer: true,
  });
  rt.depthTexture = new THREE.DepthTexture(2, 2, THREE.UnsignedIntType);

  const postUniforms = {
    art: { value: rt.texture },
    depths: { value: rt.depthTexture },
    stepUV: { value: new THREE.Vector2(1 / 1024, 1 / 1024) },
    scale: { value: 1.0 },
    contour: { value: 1.0 },
  };
  quadScene.add(
    new THREE.Mesh(
      new THREE.PlaneGeometry(2, 2),
      new THREE.ShaderMaterial({
        vertexShader: POST_VERT,
        fragmentShader: POST_FRAG,
        uniforms: postUniforms,
        depthTest: false,
        depthWrite: false,
      })
    )
  );

  const materials = [];
  let mode = 0;
  let width = 1024;
  let height = 1024;
  let ratio = 1;

  const matSpecs = config.materials || {};

  async function loadModel() {
    const loader = new GLTFLoader();
    const gltf = await loader.loadAsync('./' + (config.output_glb || 'model/character.glb') + '?t=' + Date.now());
    const root = gltf.scene;
    root.traverse((obj) => {
      if (!obj.isMesh) return;
      const old = obj.material;
      const spec = matSpecs[old.name] || {};
      const mat = new THREE.ShaderMaterial({
        vertexShader: VERT_SHADER,
        fragmentShader: FRAG_SHADER,
        side: THREE.DoubleSide,
        vertexColors: true,
        uniforms: {
          kind: { value: Number(spec.kind || 0) },
          mode: { value: mode },
        },
      });
      materials.push(mat);
      obj.material = mat;
      if (old && old.dispose) old.dispose();
    });
    scene.add(root);
    return root;
  }

  function resize(w, h, dpr = Math.min(2.0, window.devicePixelRatio || 1)) {
    ratio = dpr;
    width = Math.max(2, Math.round(w * ratio));
    height = Math.max(2, Math.round(h * ratio));
    renderer.setSize(width, height, false);
    rt.setSize(width, height);
  }

  function renderView(view, viewport = null) {
    const { yaw, pitch, target, span } = view;
    const vx = viewport ? viewport.x : 0;
    const vy = viewport ? viewport.y : 0;
    const vw = viewport ? viewport.w : width;
    const vh = viewport ? viewport.h : height;
    const aspect = vw / vh;

    cam.left = (-span * aspect) / 2;
    cam.right = (span * aspect) / 2;
    cam.top = span / 2;
    cam.bottom = -span / 2;
    const dist = 4.2;
    cam.position.set(
      target[0] + dist * Math.sin(yaw) * Math.cos(pitch),
      target[1] + dist * Math.sin(pitch),
      target[2] + dist * Math.cos(yaw) * Math.cos(pitch)
    );
    cam.lookAt(target[0], target[1], target[2]);
    cam.updateProjectionMatrix();
    cam.updateMatrixWorld();

    renderer.setRenderTarget(rt);
    renderer.setViewport(vx, vy, vw, vh);
    renderer.setScissor(vx, vy, vw, vh);
    renderer.setScissorTest(true);
    renderer.render(scene, cam);
  }

  function drawSingle(view) {
    renderer.setRenderTarget(rt);
    renderer.setScissorTest(false);
    renderer.setClearColor(0xece8f3, 1);
    renderer.clear(true, true, false);
    renderView(view);
    _present(view.span);
  }

  function drawTurnaround(views) {
    renderer.setRenderTarget(rt);
    renderer.setScissorTest(false);
    renderer.setClearColor(0xece8f3, 1);
    renderer.clear(true, true, false);
    const w3 = Math.floor(width / 3);
    renderView(views.front, { x: 0, y: 0, w: w3, h: height });
    renderView(views.side, { x: w3, y: 0, w: w3, h: height });
    renderView(views.back, { x: w3 * 2, y: 0, w: width - w3 * 2, h: height });
    _present(views.front.span);
  }

  function _present(span) {
    const px = Math.max(1.0, Math.min(2.2, ratio * 1.15));
    postUniforms.stepUV.value.set(px / width, px / height);
    postUniforms.scale.value = (span / height) * px * 500.0;
    postUniforms.contour.value = mode === 2 ? 0.0 : mode === 1 ? 0.45 : 1.0;
    renderer.setRenderTarget(null);
    renderer.setScissorTest(false);
    renderer.setViewport(0, 0, width, height);
    renderer.render(quadScene, ortho);
  }

  function setMode(v) {
    mode = v;
    for (const mat of materials) {
      mat.uniforms.mode.value = v;
      mat.wireframe = v === 2;
    }
  }

  return { loadModel, resize, drawSingle, drawTurnaround, setMode };
}
