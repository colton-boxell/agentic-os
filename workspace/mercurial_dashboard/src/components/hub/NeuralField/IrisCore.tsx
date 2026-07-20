import { useMemo, useRef } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';

// Hoisted outside the component so no allocation occurs per frame.
const tmp = new THREE.Vector3();

/**
 * The mind's eye — deliberately NOT a literal eyeball. A layered, diffuse glow
 * that drifts toward the current focus (the convolutional activity centroid) and
 * breathes with intensity. Reads as a nebulous concentration of attention rather
 * than an eye; additive blending + the bloom pass do the rest.
 */
function softGlowMaterial(color: string): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    uniforms: { uColor: { value: new THREE.Color(color) }, uOpacity: { value: 0.2 } },
    vertexShader: `
      varying vec2 vUv;
      void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
    fragmentShader: `
      varying vec2 vUv; uniform vec3 uColor; uniform float uOpacity;
      void main(){
        float r = length(vUv - 0.5) * 2.0;        // 0 at centre → 1 at edge
        float a = smoothstep(1.0, 0.0, r);          // soft radial falloff
        a = pow(a, 2.4);                            // tighten the core, feather the halo
        gl_FragColor = vec4(uColor, a * uOpacity);
      }`,
  });
}

export function IrisCore({ focusRef, intensityRef }: {
  focusRef: React.MutableRefObject<THREE.Vector3>;
  intensityRef: React.MutableRefObject<number>;
}) {
  const group = useRef<THREE.Group>(null);
  const core = useRef<THREE.Mesh>(null);
  const haloMat = useMemo(() => softGlowMaterial('#5b8cff'), []); // wide, cool halo
  const coreMat = useMemo(() => softGlowMaterial('#d4e4ff'), []); // bright, near-white core

  useFrame(() => {
    // Gaze = a gentle drift of the whole bloom toward the active region — the
    // "looking" is a lean, not a rotation. Stays near centre (0.18 scale).
    if (group.current) {
      tmp.copy(focusRef.current).multiplyScalar(0.18);
      group.current.position.lerp(tmp, 0.04);
    }
    const i = intensityRef.current;
    // Brightness swells with activity; eased so it glows up rather than snaps.
    coreMat.uniforms.uOpacity.value += (0.28 + i * 0.72 - coreMat.uniforms.uOpacity.value) * 0.08;
    haloMat.uniforms.uOpacity.value += (0.14 + i * 0.30 - haloMat.uniforms.uOpacity.value) * 0.08;
    // Core dilates with intensity — the breath.
    if (core.current) {
      const s = 1.5 + i * 0.9;
      core.current.scale.setScalar(s + (core.current.scale.x - s) * 0.85);
    }
  });

  return (
    <group ref={group}>
      <mesh material={haloMat}>
        <planeGeometry args={[7, 7]} />
      </mesh>
      <mesh ref={core} material={coreMat}>
        <planeGeometry args={[2.6, 2.6]} />
      </mesh>
    </group>
  );
}
