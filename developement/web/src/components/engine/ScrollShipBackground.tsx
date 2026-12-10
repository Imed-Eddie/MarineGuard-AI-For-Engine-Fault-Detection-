import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

function ScrollShip({ reducedMotion }: { reducedMotion: boolean }) {
  const group = useRef<THREE.Group>(null);
  const progress = useRef(0);
  const idleRotation = useRef(0);

  useEffect(() => {
    const updateProgress = () => {
      const section = document.getElementById('home-hero');
      if (!section) return;
      const start = section.getBoundingClientRect().top + window.scrollY;
      const scrollable = Math.max(section.offsetHeight, window.innerHeight);
      progress.current = THREE.MathUtils.clamp((window.scrollY - start) / scrollable, 0, 1);
    };

    updateProgress();
    window.addEventListener('scroll', updateProgress, { passive: true });
    window.addEventListener('resize', updateProgress);
    const observer = new ResizeObserver(updateProgress);
    observer.observe(document.documentElement);

    return () => {
      window.removeEventListener('scroll', updateProgress);
      window.removeEventListener('resize', updateProgress);
      observer.disconnect();
    };
  }, []);

  useEffect(() => {
    let active = true;
    const loader = new GLTFLoader();
    loader.load('/models/cargo-freighter-ship-v1.glb', (gltf) => {
      if (!active) return;
      const model = gltf.scene;
      const bounds = new THREE.Box3().setFromObject(model);
      const size = bounds.getSize(new THREE.Vector3());
      const center = bounds.getCenter(new THREE.Vector3());
      const scale = 9.2 / Math.max(size.x, size.y, size.z);
      model.position.sub(center).multiplyScalar(scale);
      model.scale.setScalar(scale);
      group.current?.add(model);
    });
    return () => { active = false; };
  }, []);

  useFrame((_, delta) => {
    if (!group.current || reducedMotion) return;
    idleRotation.current += delta * 0.18;
    const turn = progress.current * Math.PI * 2;
    group.current.rotation.y = THREE.MathUtils.damp(group.current.rotation.y, -0.62 + turn + idleRotation.current, 3.4, delta);
    group.current.rotation.x = THREE.MathUtils.damp(group.current.rotation.x, Math.sin(turn) * 0.035, 3.4, delta);
  });

  return <group ref={group} position={[0, -0.08, -0.5]} rotation={[0, -0.62, 0]} />;
}

function BackgroundControls() {
  const { camera, gl } = useThree();
  const controls = useRef<OrbitControls | null>(null);
  useEffect(() => {
    const instance = new OrbitControls(camera, gl.domElement);
    instance.enablePan = false;
    instance.enableZoom = false;
    instance.enableDamping = true;
    instance.dampingFactor = 0.08;
    instance.rotateSpeed = 0.45;
    instance.target.set(0, 0, 0);
    instance.update();
    controls.current = instance;
    return () => {
      controls.current = null;
      instance.dispose();
    };
  }, [camera, gl]);
  useFrame(() => controls.current?.update());
  return null;
}

export default function ScrollShipBackground() {
  const [reducedMotion, setReducedMotion] = useState(
    () => typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches,
  );

  useEffect(() => {
    const query = window.matchMedia('(prefers-reduced-motion: reduce)');
    const update = () => setReducedMotion(query.matches);
    query.addEventListener('change', update);
    return () => query.removeEventListener('change', update);
  }, []);

  return (
    <div aria-hidden="true" className="mg-scroll-ship pointer-events-none absolute left-[8%] right-[8%] top-[10%] z-0 h-[40svh] overflow-hidden rounded border border-ink/25 bg-[#0b1a2b] opacity-[0.78] shadow-[8px_8px_0_rgb(11_31_51/0.18)] lg:bottom-[8%] lg:left-[10%] lg:right-[10%] lg:top-[8%] lg:h-auto lg:rounded-sm lg:border-ink/40 lg:opacity-90 lg:pointer-events-auto lg:shadow-[12px_12px_0_rgb(11_31_51/0.2)]">
      <Canvas
        frameloop="always"
        dpr={[1, 1.5]}
        camera={{ position: [0, 1.1, 16.5], fov: 36 }}
        gl={{ alpha: true, antialias: false, powerPreference: 'high-performance' }}
      >
        <ambientLight intensity={1.35} />
        <hemisphereLight args={['#fff0d4', '#647b88', 1.25]} />
        <directionalLight position={[4, 7, 6]} intensity={2.2} color="#ffd49b" />
        <directionalLight position={[-5, 3, -4]} intensity={1.1} color="#77cfc3" />
        <ScrollShip reducedMotion={reducedMotion} />
        <BackgroundControls />
      </Canvas>
      <span className="pointer-events-none absolute left-5 top-5 size-5 border-l-2 border-t-2 border-white/80" />
      <span className="pointer-events-none absolute right-5 top-5 size-5 border-r-2 border-t-2 border-white/80" />
      <span className="pointer-events-none absolute bottom-5 left-5 size-5 border-b-2 border-l-2 border-white/80" />
      <span className="pointer-events-none absolute bottom-5 right-5 size-5 border-b-2 border-r-2 border-white/80" />
      <span className="pointer-events-none absolute bottom-7 left-10 font-mono text-[10px] uppercase tracking-[0.16em] text-white/90 [text-shadow:0_1px_8px_rgb(0_0_0/0.8)]">
        <b className="mr-2 text-amber-300">FIG. 01</b> Cargo freighter
      </span>
      <span className="pointer-events-none absolute bottom-7 right-10 hidden font-mono text-[10px] uppercase tracking-[0.14em] text-white/80 [text-shadow:0_1px_8px_rgb(0_0_0/0.8)] sm:inline">
        Scroll to turn · Drag to orbit
      </span>
    </div>
  );
}
