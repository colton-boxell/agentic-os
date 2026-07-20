import { useRef } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';

// Hoisted outside the component so no allocation occurs per render/frame.
const tmp = new THREE.Vector3();

export function IrisCore({ focusRef, intensityRef }: {
  focusRef: React.MutableRefObject<THREE.Vector3>;
  intensityRef: React.MutableRefObject<number>;
}) {
  const eye = useRef<THREE.Group>(null);
  const pupil = useRef<THREE.Mesh>(null);

  useFrame(() => {
    if (eye.current) {
      // Saccade: ease the eyeball's look-at toward the focus point.
      tmp.copy(focusRef.current);
      const q = eye.current.quaternion.clone();
      eye.current.lookAt(tmp);
      eye.current.quaternion.slerp(q, 0.85);      // 0.85 = smooth, visible saccade
    }
    if (pupil.current) {
      const s = 0.4 + intensityRef.current * 0.6; // dilation
      pupil.current.scale.setScalar(s + (pupil.current.scale.x - s) * 0.8);
    }
  });

  return (
    <group ref={eye}>
      {/* sclera / iris disc */}
      <mesh>
        <circleGeometry args={[1.6, 64]} />
        <meshBasicMaterial color="#0b0b12" transparent opacity={0.9} />
      </mesh>
      <mesh position={[0, 0, 0.01]}>
        <ringGeometry args={[0.6, 1.5, 64]} />
        <meshBasicMaterial color="#5b8cff" transparent opacity={0.5} />
      </mesh>
      {/* pupil */}
      <mesh ref={pupil} position={[0, 0, 0.02]}>
        <circleGeometry args={[0.5, 48]} />
        <meshBasicMaterial color="#e8ecff" />
      </mesh>
    </group>
  );
}
