import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { useCallback, useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { ENGINE_PARTS, type EnginePartId } from './faultParts';

function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState(
    () => typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches,
  );
  useEffect(() => {
    const query = window.matchMedia('(prefers-reduced-motion: reduce)');
    const onChange = () => setReduced(query.matches);
    query.addEventListener('change', onChange);
    return () => query.removeEventListener('change', onChange);
  }, []);
  return reduced;
}

function supportsWebGL(): boolean {
  try {
    const canvas = document.createElement('canvas');
    return Boolean(canvas.getContext('webgl2') ?? canvas.getContext('webgl'));
  } catch {
    return false;
  }
}

function ShipModel({ reduced, onError }: { reduced: boolean; onError: () => void }) {
  const group = useRef<THREE.Group>(null);
  const { invalidate } = useThree();

  useEffect(() => {
    let active = true;
    const loader = new GLTFLoader();
    loader.load(
      '/models/cargo-freighter-ship-v1.glb',
      (gltf) => {
        if (!active) return;
        const model = gltf.scene;
        const bounds = new THREE.Box3().setFromObject(model);
        const size = bounds.getSize(new THREE.Vector3());
        const center = bounds.getCenter(new THREE.Vector3());
        const scale = 5.1 / Math.max(size.x, size.y, size.z);
        model.position.sub(center).multiplyScalar(scale);
        model.scale.setScalar(scale);
        model.traverse((object) => {
          if (object instanceof THREE.Mesh) {
            object.castShadow = true;
            object.receiveShadow = true;
          }
        });
        group.current?.add(model);
        invalidate();
      },
      undefined,
      () => { if (active) onError(); },
    );
    return () => { active = false; };
  }, [invalidate, onError]);

  useFrame((_, delta) => {
    if (!group.current || reduced) return;
    group.current.rotation.y += delta * 0.1;
  });

  return <group ref={group} rotation={[0.08, -0.52, 0]} />;
}

function Controls() {
  const { camera, gl } = useThree();
  const controls = useRef<OrbitControls | null>(null);
  useEffect(() => {
    const instance = new OrbitControls(camera, gl.domElement);
    instance.enablePan = false;
    instance.enableDamping = true;
    instance.dampingFactor = 0.06;
    instance.minDistance = 5;
    instance.maxDistance = 13;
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

export interface EngineViewerProps {
  /** Fault area reported by the classifier. */
  highlight: EnginePartId | null;
  className?: string;
  /** `dark` for the navy home hero; `light` on content pages. */
  variant?: 'light' | 'dark';
}

export default function EngineViewer({ highlight, className = '', variant = 'light' }: EngineViewerProps) {
  const reduced = usePrefersReducedMotion();
  const dark = variant === 'dark';
  const [webgl] = useState(supportsWebGL);
  const [modelError, setModelError] = useState(false);
  const handleModelError = useCallback(() => setModelError(true), []);
  const label = highlight
    ? `Cargo ship model. The diagnosis points to ${ENGINE_PARTS[highlight].label}.`
    : 'Three-dimensional cargo ship model. Drag to rotate.';

  return (
    <div className={`flex flex-col gap-3 ${className}`}>
      <div className={`relative h-72 overflow-hidden rounded-xl border sm:h-96 ${dark ? 'border-deep-line bg-deep/40' : 'border-line bg-gradient-to-b from-panel to-canvas'}`} role="img" aria-label={label}>
        {webgl && !modelError ? (
          <Canvas camera={{ position: [0, 1.2, 8.4], fov: 36 }} dpr={[1, 1.75]} aria-hidden="true">
            <color attach="background" args={[dark ? '#06131b' : '#eaf0ec']} />
            <ambientLight intensity={1.1} />
            <hemisphereLight args={['#e6f4f1', '#355463', 1.15]} />
            <directionalLight position={[4, 7, 5]} intensity={2.1} />
            <directionalLight position={[-5, 3, -4]} intensity={0.7} color="#58cbb5" />
            <ShipModel reduced={reduced} onError={handleModelError} />
            <Controls />
          </Canvas>
        ) : (
          <FallbackMessage dark={dark}>
            {webgl ? 'The supplied cargo ship model could not be loaded.' : '3D view needs WebGL, which this browser does not provide.'}
          </FallbackMessage>
        )}
      </div>
      <p className={`text-xs ${dark ? 'text-on-deep-muted' : 'text-muted'}`}>
        Cargo freighter model. Drag to rotate. {highlight && `Diagnosis area: ${ENGINE_PARTS[highlight].label}.`}
      </p>
    </div>
  );
}

function FallbackMessage({ children, dark }: { children: ReactNode; dark: boolean }) {
  return (
    <div className={`flex h-full items-center justify-center p-6 text-center text-sm ${dark ? 'text-on-deep-muted' : 'text-muted'}`}>
      {children}
    </div>
  );
}
