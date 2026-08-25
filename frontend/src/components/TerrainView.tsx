import { useEffect, useRef } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import type { AnalystResult } from '../types';
import { GRID, SEA_LEVEL, sampleField } from '../terrain/field';
import { sentimentColor } from '../color';

const ELEV_SCALE = 0.28; // world y per stance unit above/below sea level
const STEM_H = 0.34;
const DEFORM_MS = 600;

interface Props {
  analysts: AnalystResult[];
  field: Float32Array;
  selected: string | null;
  onSelect: (slug: string | null) => void;
  onSnapshot?: (fn: () => string | null) => void;
  onWebGLFail: () => void;
}

interface Marker {
  slug: string;
  x: number;
  z: number;
  stance: number | null;
  group: THREE.Group;
  sphere: THREE.Mesh<THREE.SphereGeometry, THREE.MeshBasicMaterial>;
  stem: THREE.Mesh<THREE.CylinderGeometry, THREE.MeshBasicMaterial>;
  ring: THREE.Mesh<THREE.TorusGeometry, THREE.MeshBasicMaterial>;
  hit: THREE.Mesh<THREE.SphereGeometry, THREE.MeshBasicMaterial>;
}

interface Engine {
  renderer: THREE.WebGLRenderer;
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  controls: OrbitControls;
  terrainGeo: THREE.PlaneGeometry;
  markers: Map<string, Marker>;
  markerGroup: THREE.Group;
  raycaster: THREE.Raycaster;
  current: Float32Array;
  deformStart: Float32Array;
  deformTarget: Float32Array;
  deformT0: number;
  deformActive: boolean;
  interacting: boolean;
  hover: string | null;
  reducedMotion: boolean;
  disposed: boolean;
  rafId: number;
  /** camera-distance multiplier so narrow (portrait) viewports still frame the board */
  fitFactor: number;
}

const VERT = /* glsl */ `
  varying float vStance;
  varying vec3 vNormal;
  void main() {
    vStance = position.y / ${ELEV_SCALE.toFixed(4)} + ${SEA_LEVEL.toFixed(1)};
    vNormal = normal;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

// Ramp must match sentimentColor stops exactly:
// cold rgb(61,107,138) -> warm rgb(227,163,76) -> hot rgb(226,76,42) over 0..10.
const FRAG = /* glsl */ `
  varying float vStance;
  varying vec3 vNormal;
  vec3 ramp(float s) {
    float t = clamp(s, 0.0, 10.0) / 10.0;
    vec3 cold = vec3(61.0, 107.0, 138.0) / 255.0;
    vec3 warm = vec3(227.0, 163.0, 76.0) / 255.0;
    vec3 hot  = vec3(226.0, 76.0, 42.0) / 255.0;
    return t < 0.5 ? mix(cold, warm, t * 2.0) : mix(warm, hot, (t - 0.5) * 2.0);
  }
  void main() {
    vec3 n = normalize(vNormal);
    float diff = max(dot(n, normalize(vec3(0.6, 1.0, 0.4))), 0.0);
    float light = 0.55 + 0.5 * diff;
    vec3 col = ramp(vStance) * light;
    // contour isolines: 10 levels across stance 0..10 (unit spacing)
    float d = abs(fract(vStance + 0.5) - 0.5);
    float w = fwidth(vStance);
    float line = 1.0 - smoothstep(0.0, w * 1.6, d);
    col *= 1.0 - 0.22 * line;
    gl_FragColor = vec4(col, 1.0);
  }
`;

function easeOutCubic(t: number): number {
  const u = 1 - t;
  return 1 - u * u * u;
}

function makeLabelMesh(
  text: string,
  width = 8.6,
): THREE.Mesh<THREE.PlaneGeometry, THREE.MeshBasicMaterial> {
  const canvas = document.createElement('canvas');
  canvas.width = 2048;
  canvas.height = 224;
  const tex = new THREE.CanvasTexture(canvas);
  tex.anisotropy = 4;
  drawLabel(canvas, tex, text);
  const geo = new THREE.PlaneGeometry(width, width * (224 / 2048));
  geo.rotateX(-Math.PI / 2);
  const mat = new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false });
  return new THREE.Mesh(geo, mat);
}

function drawLabel(canvas: HTMLCanvasElement, tex: THREE.CanvasTexture, text: string) {
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.fillStyle = '#c8c2b0';
  ctx.font = '500 118px "IBM Plex Mono", ui-monospace, Menlo, monospace';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(text, canvas.width / 2, canvas.height / 2 + 6);
  tex.needsUpdate = true;
}

export default function TerrainView({
  analysts,
  field,
  selected,
  onSelect,
  onSnapshot,
  onWebGLFail,
}: Props) {
  const wrapRef = useRef<HTMLDivElement>(null);
  const engineRef = useRef<Engine | null>(null);
  const onSelectRef = useRef(onSelect);
  const selectedRef = useRef(selected);
  onSelectRef.current = onSelect;
  selectedRef.current = selected;
  const firstFieldRef = useRef(true);

  // ---- scene creation (once) ----
  useEffect(() => {
    const wrap = wrapRef.current;
    if (!wrap) return;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
      if (!renderer.getContext()) throw new Error('no webgl context');
    } catch {
      onWebGLFail();
      return;
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setClearColor(0x000000, 0);
    const canvas = renderer.domElement;
    canvas.dataset.testid = 'terrain-canvas';
    canvas.style.display = 'block';
    canvas.style.touchAction = 'none';
    wrap.appendChild(canvas);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(40, 1, 0.1, 200);
    // initial view: polar ~55deg from vertical, distance ~10.5, azimuth 0
    const r0 = 10.5;
    const polar0 = (55 * Math.PI) / 180;
    camera.position.set(5, r0 * Math.cos(polar0), 5 + r0 * Math.sin(polar0));

    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    const controls = new OrbitControls(camera, canvas);
    controls.target.set(5, 0, 5);
    controls.enablePan = false;
    controls.enableDamping = !reducedMotion;
    controls.dampingFactor = 0.08;
    controls.minPolarAngle = 0.6;
    controls.maxPolarAngle = 1.25;
    controls.minAzimuthAngle = -0.7;
    controls.maxAzimuthAngle = 0.7;
    controls.minDistance = 9;
    controls.maxDistance = 12;
    controls.update();

    // terrain: 10x10 world units, x = focus 0..10, z = edge 0..10
    const terrainGeo = new THREE.PlaneGeometry(10, 10, GRID - 1, GRID - 1);
    terrainGeo.rotateX(-Math.PI / 2);
    terrainGeo.translate(5, 0, 5);
    const terrainMat = new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: FRAG });
    const terrain = new THREE.Mesh(terrainGeo, terrainMat);
    terrain.name = 'terrain';
    scene.add(terrain);

    // ground axis labels, lying flat just outside opposite edges
    // far edge (z just below 0): the near edge sits outside the camera frustum
    // at the allowed polar angles, the far edge is visible in every view.
    const labelX = makeLabelMesh('← numbers · narrative →');
    labelX.position.set(5, 0.01, -0.95);
    scene.add(labelX);
    // shorter than the X label and biased toward the far side: the near end
    // sits closest to the camera and projects wide under perspective
    const labelZ = makeLabelMesh('← grilling · softball →', 6.2);
    // +90° so the text runs near→far and reads bottom-up (book-spine style);
    // -90° runs it toward the camera and renders reversed.
    labelZ.rotation.y = Math.PI / 2;
    labelZ.position.set(-0.72, 0.01, 4.4);
    scene.add(labelZ);
    if ('fonts' in document) {
      void document.fonts.ready.then(() => {
        if (engine.disposed) return;
        drawLabel(
          labelX.material.map!.image as HTMLCanvasElement,
          labelX.material.map as THREE.CanvasTexture,
          '← numbers · narrative →',
        );
        drawLabel(
          labelZ.material.map!.image as HTMLCanvasElement,
          labelZ.material.map as THREE.CanvasTexture,
          '← grilling · softball →',
        );
        requestRender();
      });
    }

    const markerGroup = new THREE.Group();
    scene.add(markerGroup);

    const engine: Engine = {
      renderer,
      scene,
      camera,
      controls,
      terrainGeo,
      markers: new Map(),
      markerGroup,
      raycaster: new THREE.Raycaster(),
      current: new Float32Array(GRID * GRID).fill(SEA_LEVEL),
      deformStart: new Float32Array(GRID * GRID).fill(SEA_LEVEL),
      deformTarget: new Float32Array(GRID * GRID).fill(SEA_LEVEL),
      deformT0: 0,
      deformActive: false,
      interacting: false,
      hover: null,
      reducedMotion,
      disposed: false,
      rafId: 0,
      fitFactor: 1,
    };
    engineRef.current = engine;

    const applyHeights = () => {
      const pos = terrainGeo.attributes.position as THREE.BufferAttribute;
      const arr = pos.array as Float32Array;
      for (let k = 0; k < GRID * GRID; k++) {
        arr[k * 3 + 1] = (engine.current[k] - SEA_LEVEL) * ELEV_SCALE;
      }
      pos.needsUpdate = true;
      terrainGeo.computeVertexNormals();
      for (const m of engine.markers.values()) {
        const y = (sampleField(engine.current, m.x, m.z) - SEA_LEVEL) * ELEV_SCALE;
        m.group.position.y = y;
      }
    };

    const render = () => {
      renderer.render(scene, camera);
    };

    const tick = () => {
      engine.rafId = 0;
      if (engine.disposed) return;
      let more = false;
      if (engine.deformActive) {
        const t = Math.min(1, (performance.now() - engine.deformT0) / DEFORM_MS);
        const u = easeOutCubic(t);
        for (let k = 0; k < engine.current.length; k++) {
          engine.current[k] =
            engine.deformStart[k] + (engine.deformTarget[k] - engine.deformStart[k]) * u;
        }
        applyHeights();
        if (t >= 1) engine.deformActive = false;
        else more = true;
      }
      if (controls.enableDamping) {
        if (controls.update()) more = true;
      }
      if (engine.interacting) more = true;
      render();
      if (more && !document.hidden) engine.rafId = requestAnimationFrame(tick);
    };

    const requestRender = () => {
      if (engine.disposed || document.hidden) return;
      if (!engine.rafId) engine.rafId = requestAnimationFrame(tick);
    };
    // expose for the prop-effects below
    (engine as unknown as Record<string, unknown>).requestRender = requestRender;
    (engine as unknown as Record<string, unknown>).applyHeights = applyHeights;

    const fit = () => {
      const w = Math.max(1, wrap.clientWidth);
      const h = Math.max(1, wrap.clientHeight);
      renderer.setSize(w, h);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      // horizontal half-tangent of the frustum; widen the dolly range on
      // narrow viewports so the whole 10x10 board (plus labels) stays framed
      const tanH = Math.tan((camera.fov * Math.PI) / 360) * camera.aspect;
      const fitDist = 6.7 / Math.max(0.12, tanH);
      const f = Math.max(1, fitDist / 10.5);
      engine.fitFactor = f;
      controls.minDistance = 9 * f;
      controls.maxDistance = 12 * f;
      const dir = camera.position.clone().sub(controls.target);
      const cur = dir.length();
      if (cur < controls.minDistance - 1e-3 || cur > controls.maxDistance + 1e-3) {
        dir.setLength(10.5 * f);
        camera.position.copy(controls.target).add(dir);
        controls.update();
      }
      const ms = 1 + (f - 1) * 0.8;
      for (const m of engine.markers.values()) m.group.scale.setScalar(ms);
      requestRender();
    };
    fit();
    const ro = new ResizeObserver(fit);
    ro.observe(wrap);

    controls.addEventListener('start', () => {
      engine.interacting = true;
      requestRender();
    });
    controls.addEventListener('end', () => {
      engine.interacting = false;
      requestRender();
    });
    controls.addEventListener('change', requestRender);

    const pickMarker = (clientX: number, clientY: number): Marker | null => {
      const rect = canvas.getBoundingClientRect();
      const ndc = new THREE.Vector2(
        ((clientX - rect.left) / rect.width) * 2 - 1,
        -((clientY - rect.top) / rect.height) * 2 + 1,
      );
      engine.raycaster.setFromCamera(ndc, camera);
      const hits = engine.raycaster.intersectObjects(
        [...engine.markers.values()].map((m) => m.hit),
        false,
      );
      if (!hits.length) return null;
      const slug = (hits[0].object.userData.slug as string) || null;
      return slug ? engine.markers.get(slug) ?? null : null;
    };

    let downAt: [number, number] | null = null;
    const onPointerDown = (e: PointerEvent) => {
      downAt = [e.clientX, e.clientY];
    };
    const onPointerUp = (e: PointerEvent) => {
      if (!downAt) return;
      const moved = Math.hypot(e.clientX - downAt[0], e.clientY - downAt[1]);
      downAt = null;
      if (moved > 6) return;
      const m = pickMarker(e.clientX, e.clientY);
      onSelectRef.current(m ? m.slug : null);
    };
    const onPointerMove = (e: PointerEvent) => {
      if (e.pointerType !== 'mouse') return;
      const m = pickMarker(e.clientX, e.clientY);
      const slug = m?.slug ?? null;
      if (slug !== engine.hover) {
        engine.hover = slug;
        canvas.style.cursor = slug ? 'pointer' : '';
        syncMarkerStyles(engine);
        requestRender();
      }
    };
    canvas.addEventListener('pointerdown', onPointerDown);
    canvas.addEventListener('pointerup', onPointerUp);
    canvas.addEventListener('pointermove', onPointerMove);

    const onVisibility = () => {
      if (document.hidden) {
        if (engine.rafId) cancelAnimationFrame(engine.rafId);
        engine.rafId = 0;
      } else {
        requestRender();
      }
    };
    document.addEventListener('visibilitychange', onVisibility);

    let lostTimer = 0;
    const onLost = (e: Event) => {
      e.preventDefault();
      lostTimer = window.setTimeout(() => onWebGLFail(), 1500);
    };
    const onRestored = () => {
      window.clearTimeout(lostTimer);
      requestRender();
    };
    canvas.addEventListener('webglcontextlost', onLost);
    canvas.addEventListener('webglcontextrestored', onRestored);

    // snapshot: one frame from a top-down-ish angle, restore, return dataURL
    if (onSnapshot) {
      onSnapshot(() => {
        if (engine.disposed) return null;
        try {
          // capture the settled field, not a mid-deformation frame — the
          // uploaded OG card must show the final terrain
          if (engine.deformActive) {
            engine.current.set(engine.deformTarget);
            engine.deformActive = false;
            applyHeights();
          }
          const w = Math.max(1, wrap.clientWidth);
          const h = Math.max(1, wrap.clientHeight);
          const snapCam = new THREE.PerspectiveCamera(40, w / h, 0.1, 200);
          const polar = (15 * Math.PI) / 180; // ~75deg elevation
          const dist = 16.5 * engine.fitFactor;
          snapCam.position.set(5, dist * Math.cos(polar), 5 + dist * Math.sin(polar));
          snapCam.lookAt(5, 0, 5);
          renderer.render(scene, snapCam);
          const url = canvas.toDataURL('image/png');
          renderer.render(scene, camera); // restore
          return url;
        } catch {
          return null;
        }
      });
    }

    // test hook: project marker world positions to viewport CSS pixels
    const project = (m: Marker): [number, number] | null => {
      const rect = canvas.getBoundingClientRect();
      const v = new THREE.Vector3();
      m.sphere.getWorldPosition(v);
      v.project(camera);
      if (v.z > 1) return null;
      return [rect.left + (v.x * 0.5 + 0.5) * rect.width, rect.top + (-v.y * 0.5 + 0.5) * rect.height];
    };
    (window as unknown as Record<string, unknown>).__terrain = {
      markerScreen: (slug: string) => {
        const m = engine.markers.get(slug);
        return m ? project(m) : null;
      },
      firstMarkerScreen: () => {
        const m = [...engine.markers.values()][0];
        return m ? project(m) : null;
      },
    };

    return () => {
      engine.disposed = true;
      if (engine.rafId) cancelAnimationFrame(engine.rafId);
      window.clearTimeout(lostTimer);
      ro.disconnect();
      document.removeEventListener('visibilitychange', onVisibility);
      canvas.removeEventListener('pointerdown', onPointerDown);
      canvas.removeEventListener('pointerup', onPointerUp);
      canvas.removeEventListener('pointermove', onPointerMove);
      canvas.removeEventListener('webglcontextlost', onLost);
      canvas.removeEventListener('webglcontextrestored', onRestored);
      controls.dispose();
      scene.traverse((o) => {
        const mesh = o as THREE.Mesh;
        if (mesh.geometry) mesh.geometry.dispose();
        const mat = mesh.material as THREE.Material | THREE.Material[] | undefined;
        for (const mm of Array.isArray(mat) ? mat : mat ? [mat] : []) {
          // material.dispose() does not free textures (the label canvases)
          const map = (mm as THREE.MeshBasicMaterial).map;
          if (map) map.dispose();
          mm.dispose();
        }
      });
      renderer.dispose();
      renderer.forceContextLoss();
      canvas.remove();
      delete (window as unknown as Record<string, unknown>).__terrain;
      // unregister so App's snapshotRef stops pinning the disposed renderer
      onSnapshot?.(() => null);
      engineRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ---- markers follow analysts ----
  useEffect(() => {
    const engine = engineRef.current;
    if (!engine || engine.disposed) return;
    const mapped = analysts.filter((a) => a.persona.terrain);
    const keep = new Set(mapped.map((a) => a.slug));
    for (const [slug, m] of engine.markers) {
      if (!keep.has(slug)) {
        engine.markerGroup.remove(m.group);
        m.sphere.geometry.dispose();
        m.sphere.material.dispose();
        m.stem.geometry.dispose();
        m.stem.material.dispose();
        m.ring.geometry.dispose();
        m.ring.material.dispose();
        m.hit.geometry.dispose();
        m.hit.material.dispose();
        engine.markers.delete(slug);
      }
    }
    for (const a of mapped) {
      const t = a.persona.terrain!;
      let m = engine.markers.get(a.slug);
      if (!m) {
        const group = new THREE.Group();
        const stem = new THREE.Mesh(
          new THREE.CylinderGeometry(0.022, 0.022, STEM_H, 8),
          new THREE.MeshBasicMaterial({ color: 0xc8c2b0, transparent: true, opacity: 0.6 }),
        );
        stem.position.y = STEM_H / 2;
        const sphere = new THREE.Mesh(
          new THREE.SphereGeometry(0.14, 20, 14),
          new THREE.MeshBasicMaterial({ color: 0x2f3228 }),
        );
        sphere.position.y = STEM_H;
        const ring = new THREE.Mesh(
          new THREE.TorusGeometry(0.26, 0.026, 8, 40),
          new THREE.MeshBasicMaterial({ color: 0xefe8d8 }),
        );
        ring.geometry.rotateX(Math.PI / 2);
        ring.position.y = STEM_H;
        ring.visible = false;
        const hit = new THREE.Mesh(
          new THREE.SphereGeometry(0.34, 8, 6),
          new THREE.MeshBasicMaterial({ visible: false }),
        );
        hit.position.y = STEM_H;
        hit.userData.slug = a.slug;
        group.add(stem, sphere, ring, hit);
        group.scale.setScalar(1 + (engine.fitFactor - 1) * 0.8);
        engine.markerGroup.add(group);
        m = { slug: a.slug, x: t.focus, z: t.edge, stance: a.sentiment, group, sphere, stem, ring, hit };
        engine.markers.set(a.slug, m);
      }
      m.x = t.focus;
      m.z = t.edge;
      m.stance = a.sentiment;
      m.group.position.x = t.focus;
      m.group.position.z = t.edge;
      m.group.position.y = (sampleField(engine.current, m.x, m.z) - SEA_LEVEL) * ELEV_SCALE;
      m.sphere.material.color.set(a.sentiment == null ? '#2f3228' : sentimentColor(a.sentiment));
      m.sphere.material.opacity = a.sentiment == null ? 0.75 : 1;
      m.sphere.material.transparent = a.sentiment == null;
    }
    syncMarkerStyles(engine);
    (engine as unknown as { requestRender: () => void }).requestRender();
  }, [analysts]);

  // ---- field deformation ----
  useEffect(() => {
    const engine = engineRef.current;
    if (!engine || engine.disposed) return;
    if (field.length !== engine.current.length) return;
    engine.deformTarget.set(field);
    if (engine.reducedMotion || firstFieldRef.current) {
      firstFieldRef.current = false;
      engine.current.set(field);
      engine.deformActive = false;
      (engine as unknown as { applyHeights: () => void }).applyHeights();
    } else {
      engine.deformStart.set(engine.current);
      engine.deformT0 = performance.now();
      engine.deformActive = true;
    }
    (engine as unknown as { requestRender: () => void }).requestRender();
  }, [field]);

  // ---- selection ring ----
  useEffect(() => {
    const engine = engineRef.current;
    if (!engine || engine.disposed) return;
    syncMarkerStyles(engine);
    (engine as unknown as { requestRender: () => void }).requestRender();
  }, [selected]);

  function syncMarkerStyles(engine: Engine) {
    for (const m of engine.markers.values()) {
      const isSel = m.slug === selectedRef.current;
      const isHover = m.slug === engine.hover;
      m.ring.visible = isSel;
      const s = isHover ? 1.25 : isSel ? 1.15 : 1;
      m.sphere.scale.setScalar(s);
    }
  }

  return <div className="terrain-3d" ref={wrapRef} />;
}
