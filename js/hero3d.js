import * as THREE from "../vendor/three.module.min.js";

function supportsWebGL() {
  try {
    const canvas = document.createElement("canvas");
    return Boolean(
      window.WebGLRenderingContext &&
        (canvas.getContext("webgl2") || canvas.getContext("webgl")),
    );
  } catch (error) {
    return false;
  }
}

function makeStarTexture() {
  const canvas = document.createElement("canvas");
  canvas.width = 64;
  canvas.height = 64;
  const ctx = canvas.getContext("2d");
  const gradient = ctx.createRadialGradient(32, 32, 0, 32, 32, 32);
  gradient.addColorStop(0, "rgba(255,255,255,1)");
  gradient.addColorStop(0.25, "rgba(255,244,214,0.95)");
  gradient.addColorStop(0.6, "rgba(255,220,150,0.35)");
  gradient.addColorStop(1, "rgba(255,220,150,0)");
  ctx.fillStyle = gradient;
  ctx.fillRect(0, 0, 64, 64);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

function makeGlowTexture(inner, outer) {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 256;
  const ctx = canvas.getContext("2d");
  const gradient = ctx.createRadialGradient(128, 128, 0, 128, 128, 128);
  gradient.addColorStop(0, inner);
  gradient.addColorStop(0.2, outer);
  gradient.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = gradient;
  ctx.fillRect(0, 0, 256, 256);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

function atmosphereMaterial(color, power = 3.2, strength = 0.8) {
  return new THREE.ShaderMaterial({
    transparent: true,
    blending: THREE.AdditiveBlending,
    side: THREE.FrontSide,
    depthWrite: false,
    uniforms: {
      uColor: { value: new THREE.Color(color) },
      uPower: { value: power },
      uStrength: { value: strength },
    },
    vertexShader: `
      varying vec3 vNormal;
      varying vec3 vView;
      void main() {
        vec4 world = modelMatrix * vec4(position, 1.0);
        vNormal = normalize(mat3(modelMatrix) * normal);
        vView = normalize(cameraPosition - world.xyz);
        gl_Position = projectionMatrix * viewMatrix * world;
      }
    `,
    fragmentShader: `
      uniform vec3 uColor;
      uniform float uPower;
      uniform float uStrength;
      varying vec3 vNormal;
      varying vec3 vView;
      void main() {
        float d = clamp(dot(normalize(vNormal), normalize(vView)), 0.0, 1.0);
        float rim = pow(1.0 - d, uPower) * smoothstep(0.0, 0.3, d);
        gl_FragColor = vec4(uColor, rim * uStrength);
      }
    `,
  });
}

function ringGeometry(inner, outer, segments, radialSegments) {
  const geometry = new THREE.RingGeometry(inner, outer, segments, radialSegments);
  const pos = geometry.attributes.position;
  const uv = geometry.attributes.uv;
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i);
    const y = pos.getY(i);
    const radius = Math.sqrt(x * x + y * y);
    const angle = Math.atan2(y, x) / (Math.PI * 2) + 0.5;
    uv.setXY(i, (radius - inner) / (outer - inner), angle);
  }
  uv.needsUpdate = true;
  return geometry;
}

function createNebula(low) {
  const geometry = new THREE.PlaneGeometry(120, 76, 1, 1);
  const material = new THREE.ShaderMaterial({
    depthWrite: false,
    uniforms: { uTime: { value: 0 } },
    vertexShader: `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      precision highp float;
      varying vec2 vUv;
      uniform float uTime;
      float hash(vec2 p) {
        return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
      }
      float noise(vec2 p) {
        vec2 i = floor(p);
        vec2 f = fract(p);
        f = f * f * (3.0 - 2.0 * f);
        return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x),
                   mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
      }
      float fbm(vec2 p) {
        float v = 0.0;
        float a = 0.5;
        for (int i = 0; i < ${low ? 3 : 5}; i++) {
          v += a * noise(p);
          p = p * 2.03 + vec2(17.1, 9.2);
          a *= 0.5;
        }
        return v;
      }
      void main() {
        vec2 uv = vUv * 2.0 - 1.0;
        float aspect = 1.6;
        vec2 p = vUv * vec2(aspect * 1.7, 1.7);
        float drift = uTime * 0.006;
        float n1 = fbm(p * 2.1 + vec2(drift, -drift * 0.4));
        float n2 = fbm(p * 4.2 - vec2(drift * 0.6, 0.4));
        float cloud = smoothstep(0.38, 0.92, n1 * 0.85 + n2 * 0.42);
        float core = smoothstep(0.78, 1.15, n1 + n2 * 0.28);
        vec3 base = vec3(0.006, 0.008, 0.016);
        vec3 amber = vec3(0.42, 0.25, 0.075);
        vec3 gold = vec3(0.95, 0.64, 0.22);
        vec3 col = mix(base, amber, cloud);
        col += gold * core * 0.5;
        col += vec3(0.04, 0.08, 0.15) * smoothstep(0.1, 0.7, fbm(p * 1.1 + 4.0)) * 0.55;
        float vignette = smoothstep(1.45, 0.28, length(uv * vec2(0.82, 1.0)));
        col *= mix(0.28, 1.0, vignette);
        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });
  const mesh = new THREE.Mesh(geometry, material);
  mesh.position.set(0, 0, -42);
  mesh.renderOrder = -10;
  return mesh;
}

function createStars(count) {
  const geometry = new THREE.BufferGeometry();
  const positions = new Float32Array(count * 3);
  const colors = new Float32Array(count * 3);
  const palette = [
    new THREE.Color(0xffffff),
    new THREE.Color(0xffe8be),
    new THREE.Color(0xffcf7a),
    new THREE.Color(0xbcd4ff),
  ];
  for (let i = 0; i < count; i++) {
    const radius = 18 + Math.random() * 34;
    const theta = Math.random() * Math.PI * 2;
    const phi = Math.acos(2 * Math.random() - 1);
    positions[i * 3] = radius * Math.sin(phi) * Math.cos(theta);
    positions[i * 3 + 1] = radius * Math.cos(phi) * 0.65;
    positions[i * 3 + 2] = -Math.abs(radius * Math.sin(phi) * Math.sin(theta)) - 6;
    const color = palette[Math.floor(Math.random() * palette.length)];
    colors[i * 3] = color.r;
    colors[i * 3 + 1] = color.g;
    colors[i * 3 + 2] = color.b;
  }
  geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  geometry.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  const material = new THREE.PointsMaterial({
    size: 0.16,
    map: makeStarTexture(),
    vertexColors: true,
    transparent: true,
    opacity: 0.95,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    sizeAttenuation: true,
  });
  const points = new THREE.Points(geometry, material);
  points.renderOrder = -8;
  return points;
}

function createDust(count) {
  const geometry = new THREE.BufferGeometry();
  const positions = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    positions[i * 3] = (Math.random() - 0.5) * 24;
    positions[i * 3 + 1] = (Math.random() - 0.5) * 13;
    positions[i * 3 + 2] = (Math.random() - 0.5) * 8 - 1.5;
  }
  geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  const material = new THREE.PointsMaterial({
    size: 0.045,
    color: 0xffd592,
    transparent: true,
    opacity: 0.55,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  return new THREE.Points(geometry, material);
}

function planet(radius, color, segments) {
  const material = new THREE.MeshStandardMaterial({
    color,
    roughness: 0.86,
    metalness: 0.04,
  });
  return new THREE.Mesh(new THREE.SphereGeometry(radius, segments, segments), material);
}

// Podswietla nocna strone mapą planety, zeby planety nie byly czarne.
function liftShadow(mesh, map, intensity = 0.22) {
  mesh.material.map = map;
  mesh.material.emissiveMap = map;
  mesh.material.emissive = new THREE.Color(0xffffff);
  mesh.material.emissiveIntensity = intensity;
  mesh.material.color.set(0xffffff);
  mesh.material.needsUpdate = true;
}

export function initHeroScene(canvas, onReady) {
  if (!canvas || !supportsWebGL()) return false;
  const motionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  // Reduced motion sluzy tylko do wyboru lżejszej jakosci grafiki.
  // Planety, gwiazdy, asteroidy i ruch za kursorem dzialaja zawsze.
  const low =
    motionQuery.matches ||
    window.innerWidth < 780 ||
    (navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 4) ||
    (navigator.deviceMemory && navigator.deviceMemory <= 4) ||
    (navigator.connection && navigator.connection.saveData === true);

  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: !low,
      alpha: false,
      powerPreference: low ? "low-power" : "high-performance",
    });
  } catch (error) {
    return false;
  }
  renderer.setClearColor(0x030408, 1);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.12;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, low ? 1.15 : 1.7));

  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x030408, 0.012);
  const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 180);
  const baseCamera = new THREE.Vector3(0, 0, 14.2);
  camera.position.copy(baseCamera);

  const nebula = createNebula(low);
  scene.add(nebula);
  const stars = createStars(low ? 1500 : 3400);
  scene.add(stars);
  const dust = createDust(low ? 220 : 520);
  scene.add(dust);

  const ambient = new THREE.AmbientLight(0x25304a, 0.9);
  scene.add(ambient);
  const sunLight = new THREE.DirectionalLight(0xffd28a, 2.6);
  sunLight.position.set(-9, 7, 5);
  scene.add(sunLight);
  const fillLight = new THREE.DirectionalLight(0x5f7da8, 0.55);
  fillLight.position.set(8, -5, 4);
  scene.add(fillLight);

  const sun = new THREE.Sprite(
    new THREE.SpriteMaterial({
      map: makeGlowTexture("rgba(255,248,225,1)", "rgba(255,187,79,0.45)"),
      transparent: true,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    }),
  );
  sun.position.set(-8.5, 6.2, -17);
  sun.scale.setScalar(19);
  scene.add(sun);

  let pending = 0;
  let revealed = false;
  const reveal = () => {
    if (revealed) return;
    revealed = true;
    canvas.classList.add("hero-canvas-ready");
    document.body.classList.add("webgl-ready");
    document.body.classList.remove("no-webgl");
    if (typeof onReady === "function") onReady();
  };
  const loader = new THREE.TextureLoader();
  const texture = (url, repeat = true) => {
    pending += 1;
    let settled = false;
    const done = () => {
      if (settled) return;
      settled = true;
      pending -= 1;
      if (pending === 0) reveal();
    };
    const map = loader.load(url, done, undefined, done);
    map.colorSpace = THREE.SRGBColorSpace;
    map.anisotropy = Math.min(4, renderer.capabilities.getMaxAnisotropy());
    if (repeat) map.wrapS = THREE.RepeatWrapping;
    return map;
  };

  const segments = low ? 32 : 64;
  const earth = planet(2.35, 0x2c5c8f, segments);
  earth.position.set(-4.9, 1.15, -7.2);
  earth.rotation.z = 0.38;
  earth.rotation.y = 1.2;
  const earthMap = texture("assets/space/earth.jpg");
  liftShadow(earth, earthMap, 0.3);
  scene.add(earth);
  const earthGlow = new THREE.Mesh(new THREE.SphereGeometry(2.66, segments, segments), atmosphereMaterial(0x4ca4ff, 3.4, 0.9));
  earthGlow.position.copy(earth.position);
  scene.add(earthGlow);

  const saturnGroup = new THREE.Group();
  saturnGroup.position.set(4.75, -1.35, -6.8);
  saturnGroup.rotation.z = -0.28;
  const saturn = planet(2.75, 0xe8c58e, segments);
  const saturnMap = texture("assets/space/saturn.jpg");
  liftShadow(saturn, saturnMap, 0.2);
  saturn.rotation.x = 0.32;
  saturnGroup.add(saturn);
  const ringMap = texture("assets/space/saturn_ring.png", false);
  const ring = new THREE.Mesh(
    ringGeometry(3.35, 5.45, low ? 96 : 160, 2),
    new THREE.MeshBasicMaterial({
      map: ringMap,
      transparent: true,
      opacity: 0.94,
      side: THREE.DoubleSide,
      depthWrite: false,
      color: 0xffe2ae,
    }),
  );
  ring.rotation.x = 1.12;
  ring.rotation.z = 0.16;
  saturnGroup.add(ring);
  scene.add(saturnGroup);
  const saturnGlow = new THREE.Mesh(
    new THREE.SphereGeometry(3.08, segments, segments),
    atmosphereMaterial(0xffb85c, 3.6, 0.5),
  );
  saturnGlow.position.copy(saturnGroup.position);
  scene.add(saturnGlow);

  const mars = planet(1.62, 0x9a4a2c, segments);
  mars.position.set(1.45, 3.35, -13.5);
  mars.rotation.z = 0.22;
  const marsMap = texture("assets/space/mars.jpg");
  liftShadow(mars, marsMap, 0.24);
  scene.add(mars);
  const marsGlow = new THREE.Mesh(
    new THREE.SphereGeometry(1.84, segments, segments),
    atmosphereMaterial(0xff8d57, 3.2, 0.45),
  );
  marsGlow.position.copy(mars.position);
  scene.add(marsGlow);

  const moon = planet(0.64, 0xbfc4cf, low ? 24 : 36);
  moon.position.set(-1.85, -2.75, -4.2);
  const moonMap = texture("assets/space/moon.jpg");
  liftShadow(moon, moonMap, 0.18);
  scene.add(moon);

  // Pas asteroid: niski wielokat, setki instancji, ale tylko kilka tysiecy trojkatow.
  const asteroidCount = low ? 42 : 96;
  const asteroidGeometry = new THREE.IcosahedronGeometry(0.12, 0);
  const asteroidMaterial = new THREE.MeshStandardMaterial({
    color: 0x6f6258,
    roughness: 0.96,
    metalness: 0.08,
    flatShading: true,
  });
  const asteroids = new THREE.InstancedMesh(asteroidGeometry, asteroidMaterial, asteroidCount);
  asteroids.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  const rocks = [];
  const dummy = new THREE.Object3D();
  for (let i = 0; i < asteroidCount; i++) {
    const data = {
      angle: Math.random() * Math.PI * 2,
      radius: 5.6 + Math.random() * 4.6,
      y: (Math.random() - 0.5) * 7.8,
      z: -3.2 - Math.random() * 7.5,
      speed: (0.012 + Math.random() * 0.028) * (Math.random() > 0.5 ? 1 : -1),
      scale: 0.35 + Math.random() * 1.35,
      rx: Math.random() * Math.PI,
      ry: Math.random() * Math.PI,
      rz: Math.random() * Math.PI,
    };
    rocks.push(data);
  }
  scene.add(asteroids);

  let pointerX = 0;
  let pointerY = 0;
  let scrollShift = Math.min(1, window.scrollY / Math.max(1, window.innerHeight));
  let visible = !document.hidden;
  let inView = true;
  let rafId = 0;
  let startTime = performance.now();
  let elapsed = 0;
  let contextLost = false;

  function resize() {
    const parent = canvas.parentElement || canvas;
    const width = Math.max(1, parent.clientWidth);
    const height = Math.max(1, parent.clientHeight);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    renderer.setSize(width, height, false);
  }

  function updateRocks(time) {
    for (let i = 0; i < rocks.length; i++) {
      const rock = rocks[i];
      const angle = rock.angle + time * rock.speed;
      dummy.position.set(
        Math.cos(angle) * rock.radius,
        rock.y + Math.sin(angle * 1.7 + i) * 0.25,
        rock.z + Math.sin(angle) * 1.8,
      );
      dummy.rotation.set(rock.rx + time * 0.12, rock.ry + time * 0.09, rock.rz);
      dummy.scale.setScalar(rock.scale);
      dummy.updateMatrix();
      asteroids.setMatrixAt(i, dummy.matrix);
    }
    asteroids.instanceMatrix.needsUpdate = true;
  }

  function renderFrame(time) {
    elapsed = time;
    nebula.material.uniforms.uTime.value = time;
    stars.rotation.z = time * 0.004;
    stars.rotation.y = time * 0.002;
    dust.rotation.y = time * 0.01;
    dust.position.y = Math.sin(time * 0.12) * 0.15;
    earth.rotation.y = 1.2 + time * 0.022;
    earthGlow.rotation.y = earth.rotation.y;
    saturn.rotation.y = time * 0.035;
    mars.rotation.y = time * 0.018;
    mars.rotation.x = 0.1 + Math.sin(time * 0.05) * 0.04;
    moon.rotation.y = -time * 0.03;
    saturnGroup.position.y = -1.35 + Math.sin(time * 0.22) * 0.12;
    saturnGlow.position.y = saturnGroup.position.y;
    updateRocks(time);

    const targetX = baseCamera.x + pointerX * 0.85;
    const targetY = baseCamera.y + pointerY * 0.55 - scrollShift * 1.4;
    camera.position.x += (targetX - camera.position.x) * 0.045;
    camera.position.y += (targetY - camera.position.y) * 0.045;
    camera.position.z = baseCamera.z + scrollShift * 1.6;
    camera.lookAt(pointerX * 0.28, pointerY * 0.18 - scrollShift * 0.45, 0);
    renderer.render(scene, camera);
  }

  function stopLoop() {
    if (rafId) cancelAnimationFrame(rafId);
    rafId = 0;
  }

  function loop(now) {
    rafId = 0;
    if (!visible || !inView || contextLost) return;
    const time = Math.max(0, (now - startTime) / 1000);
    renderFrame(time);
    if (visible && inView && !contextLost) rafId = requestAnimationFrame(loop);
  }

  function start() {
    stopLoop();
    if (contextLost || !visible || !inView) return;
    startTime = performance.now() - elapsed * 1000;
    rafId = requestAnimationFrame(loop);
  }

  function resetCamera() {
    pointerX = 0;
    pointerY = 0;
    scrollShift = 0;
    camera.position.copy(baseCamera);
    camera.lookAt(0, 0, 0);
  }

  window.addEventListener("resize", () => {
    resize();
  });
  // Ruch planet za kursorem i scroll dziala dla kazdego, niezaleznie od
  // systemowego ustawienia "ogranicz animacje".
  const trackPointer = (event) => {
    if (!Number.isFinite(event.clientX) || !Number.isFinite(event.clientY)) return;
    const width = window.innerWidth || 1;
    const height = window.innerHeight || 1;
    pointerX = Math.max(-1, Math.min(1, (event.clientX / width - 0.5) * 2));
    pointerY = Math.max(-1, Math.min(1, -(event.clientY / height - 0.5) * 2));
  };
  window.addEventListener("pointermove", trackPointer, { passive: true });
  window.addEventListener("mousemove", trackPointer, { passive: true });
  window.addEventListener("touchmove", (event) => {
    const touch = event.touches && event.touches[0];
    if (touch) trackPointer(touch);
  }, { passive: true });
  window.addEventListener("scroll", () => {
    scrollShift = Math.min(1, window.scrollY / Math.max(1, window.innerHeight));
  }, { passive: true });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      visible = false;
      stopLoop();
      return;
    }
    visible = inView;
    start();
  });
  if ("IntersectionObserver" in window) {
    const observer = new IntersectionObserver((entries) => {
      const entry = entries[entries.length - 1];
      inView = Boolean(entry && entry.isIntersecting);
      visible = inView && !document.hidden;
      if (visible) start();
      else stopLoop();
    }, { threshold: 0.02 });
    observer.observe(canvas);
  }

  // Utrata kontekstu WebGL: pokazujemy statyczne tlo i wracamy po odzyskaniu.
  canvas.addEventListener("webglcontextlost", (event) => {
    event.preventDefault();
    contextLost = true;
    stopLoop();
    canvas.classList.remove("hero-canvas-ready");
    document.body.classList.remove("webgl-ready");
  });
  canvas.addEventListener("webglcontextrestored", () => {
    contextLost = false;
    resize();
    renderFrame(elapsed);
    canvas.classList.add("hero-canvas-ready");
    document.body.classList.add("webgl-ready");
    document.body.classList.remove("no-webgl");
    start();
  });

  resize();
  updateRocks(0);
  renderFrame(0);
  start();
  if (pending === 0) reveal();
  window.setTimeout(reveal, 6000);
  return true;
}
