import * as THREE from 'three';

/**
 * Shared glow-point shader for Constellation and AgentOrbit. Per-vertex
 * aVisible/aSelected let click-selection dim unrelated nodes and emphasize
 * the selected one without touching size/opacity constants elsewhere —
 * aVisible=1, aSelected=0 (the no-selection default) reproduces the
 * pre-selection look exactly.
 */
export function makeGlowPointsMaterial() {
  return new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    vertexShader: `
      attribute vec3 aColor; attribute float aSize; attribute float aVisible; attribute float aSelected;
      varying vec3 vColor; varying float vSize; varying float vVisible; varying float vSelected;
      void main(){
        vColor = aColor; vSize = aSize; vVisible = aVisible; vSelected = aSelected;
        vec4 mv = modelViewMatrix * vec4(position, 1.0);
        gl_PointSize = (3.0 + aSize * 14.0 + aSelected * 12.0) * (1.0 / -mv.z) * 40.0;
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: `
      varying vec3 vColor; varying float vSize; varying float vVisible; varying float vSelected;
      void main(){
        vec2 d = gl_PointCoord - 0.5; float r = length(d);
        float a = smoothstep(0.5, 0.0, r) * (0.35 + vSize * 0.65) * vVisible;
        vec3 col = vColor + vec3(vSelected * 0.4);
        gl_FragColor = vec4(col, a);
      }`,
  });
}
