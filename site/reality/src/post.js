import * as THREE from 'three';

// One nine-tap screen pass. No composer, depth texture, shadow maps or extra dependencies.
export function createFocusPass() {
  const target = new THREE.WebGLRenderTarget(1, 1, { samples: 2 });
  const scene = new THREE.Scene();
  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const material = new THREE.ShaderMaterial({
    uniforms: { image: { value: target.texture }, pixel: { value: new THREE.Vector2(1, 1) } },
    vertexShader: 'varying vec2 screenUV; void main() { screenUV = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }',
    fragmentShader: `
      uniform sampler2D image;
      uniform vec2 pixel;
      varying vec2 screenUV;
      void main() {
        // Keep the car (about 62% down the screen) and road ahead in focus.
        float band = smoothstep(0.22, 0.58, abs(screenUV.y - 0.40));
        vec2 stepUV = pixel * 2.0 * band;
        vec3 color = texture2D(image, screenUV).rgb * 0.28;
        color += texture2D(image, screenUV + vec2(stepUV.x, 0.0)).rgb * 0.12;
        color += texture2D(image, screenUV - vec2(stepUV.x, 0.0)).rgb * 0.12;
        color += texture2D(image, screenUV + vec2(0.0, stepUV.y)).rgb * 0.12;
        color += texture2D(image, screenUV - vec2(0.0, stepUV.y)).rgb * 0.12;
        color += texture2D(image, screenUV + stepUV).rgb * 0.06;
        color += texture2D(image, screenUV - stepUV).rgb * 0.06;
        color += texture2D(image, screenUV + vec2(stepUV.x, -stepUV.y)).rgb * 0.06;
        color += texture2D(image, screenUV + vec2(-stepUV.x, stepUV.y)).rgb * 0.06;
        gl_FragColor = vec4(color, 1.0);
        #include <colorspace_fragment>
      }`,
    depthTest: false, depthWrite: false,
  });
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), material);
  scene.add(quad);
  return {
    resize(width, height) { target.setSize(width, height); material.uniforms.pixel.value.set(1 / width, 1 / height); },
    render(renderer, world, viewCamera) {
      renderer.setRenderTarget(target); renderer.render(world, viewCamera);
      renderer.setRenderTarget(null); renderer.render(scene, camera);
    },
    dispose() { target.dispose(); material.dispose(); quad.geometry.dispose(); },
  };
}
