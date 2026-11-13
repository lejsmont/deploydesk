/**
 * The WebGL prototype: the shared loop as paper blocks in a three.js scene, under one light
 * that casts soft shadows. The camera eases towards the running step. Each name is an HTML link
 * placed over its block, so it stays readable and reachable by keyboard.
 */
import * as THREE from "three";
import {attachDrawing, refresh} from "../player.js";
import {geometry, length, route, arrowhead, fitFace, placeArrowTag} from "../drawing.js";

attachDrawing(async board => {
  await document.fonts.ready;
  const container = document.querySelector("#loop");
  const renderer = new THREE.WebGLRenderer({antialias: true, alpha: true, preserveDrawingBuffer: true});
  renderer.setPixelRatio(devicePixelRatio);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.domElement.className = "webgl-scene";
  renderer.domElement.setAttribute("role", "img");
  renderer.domElement.setAttribute("aria-label", "The billing loop as paper blocks under one light. A perspective camera follows the running step and its incoming arrow. All step names are real keyboard links.");
  container.append(renderer.domElement);
  const scene = new THREE.Scene();
  // why: A narrow 6° lens shows little perspective: far blocks stay almost as large as near
  // ones, so every name still fits its face.
  const camera = new THREE.PerspectiveCamera(6, 1, 1, 100000);
  const light = new THREE.DirectionalLight();
  light.castShadow = true;
  light.shadow.mapSize.set(2048, 2048);
  light.shadow.blurSamples = 12;
  light.shadow.bias = -.0004;
  scene.add(light, light.target);
  let layout, objects = new THREE.Group(), palette, ink, slow, flow, depth, distance, bobDistance;
  let state = {steps: {}, arrows: {}, currentArrow: null};
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const nodes = new Map(), arrows = new Map(), surfaces = new Map(), inkShadows = new Map();
  const focus = new THREE.Vector3(), desired = new THREE.Vector3();
  const links = new Map(), tags = new Map();
  for (const step of board.step) {
    const link = document.createElement("a");
    link.className = "gl-node"; link.setAttribute("aria-label", step.name); link.href = `../../wireframes/deep-dive.html?step=${step.id}`;
    link.dataset.step = step.id; link.dataset.kind = step.kind; link.dataset.state = "waiting";
    const name = document.createElement("span"), badge = document.createElement("span"), off = document.createElement("span");
    name.className = "step-name"; name.textContent = step.name;
    badge.className = "badge"; badge.textContent = "✓"; badge.setAttribute("aria-hidden", "true");
    off.className = "off"; off.textContent = "off";
    link.append(name, badge, off); links.set(step.id, link); container.append(link);
  }
  for (const arrow of board.arrow) {
    const element = document.createElement("div");
    element.className = "gl-arrow"; element.dataset.arrow = arrow.id; element.dataset.state = "waiting";
    const tag = document.createElement("span"); tag.className = "arrow-tag"; element.append(tag);
    tags.set(arrow.id, element); container.append(element);
  }
  function world(x, y, height = 0) {return new THREE.Vector3(x - layout.width / 2, height, y - layout.height / 2);}
  function project(point) {
    const result = point.clone().project(camera);
    return [(result.x + 1) * layout.width / 2, (1 - result.y) * layout.height / 2];
  }
  function colourTokens() {
    const style = getComputedStyle(document.documentElement);
    palette = Object.fromEntries(["bg", "surface", "line", "line-soft", "node-fill", "track", "muted", "edge-taken", ...new Set(board.step.map(step => step.kind))].map(name => [name, style.getPropertyValue(`--${name}`).trim()]));
  }
  function faceTexture(box, status) {
    const canvas = document.createElement("canvas");
    canvas.width = Math.ceil(box.width * 2); canvas.height = Math.ceil(box.height * 2);
    const ctx = canvas.getContext("2d"); ctx.scale(2, 2);
    const fill = status === "running" ? palette[box.kind] : palette["node-fill"];
    ctx.fillStyle = fill; ctx.fillRect(0, 0, box.width, box.height);
    const edge = ink * 1.7;
    const corners = [[edge, edge + .7], [box.width - edge, edge - .4], [box.width - edge - .6, box.height - edge], [edge + .4, box.height - edge - .8]];
    function line(color, width) {
      ctx.strokeStyle = color; ctx.lineWidth = width; ctx.beginPath();
      corners.forEach(([x, y], index) => index ? ctx.lineTo(x, y) : ctx.moveTo(x, y)); ctx.closePath(); ctx.stroke();
    }
    line(palette.line, ink * 2.5);
    if (status === "done") line(palette[box.kind], ink * 1.5);
    if (status === "skipped") {ctx.setLineDash([ink * 2, ink * 2]); line(palette.muted, ink); ctx.setLineDash([]);}
    ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(layout.label / 2, layout.label / 2); ctx.lineTo(box.width - layout.label / 2, layout.label / 2);
    ctx.strokeStyle = palette.line; ctx.lineWidth = ink * 2.5; ctx.stroke();
    ctx.strokeStyle = palette[box.kind]; ctx.lineWidth = ink * 1.3; ctx.stroke();
    const texture = new THREE.CanvasTexture(canvas); texture.colorSpace = THREE.SRGBColorSpace;
    return texture;
  }
  function paperTexture() {
    const tile = length("--s0"), canvas = document.createElement("canvas");
    canvas.width = canvas.height = Math.ceil(tile * 2);
    const context = canvas.getContext("2d"); context.scale(2, 2);
    context.fillStyle = palette.bg; context.fillRect(0, 0, tile, tile);
    context.fillStyle = palette["line-soft"]; context.beginPath(); context.arc(tile / 2, tile / 2, ink / 4, 0, Math.PI * 2); context.fill();
    const texture = new THREE.CanvasTexture(canvas); texture.colorSpace = THREE.SRGBColorSpace;
    texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
    texture.repeat.set((layout.width + layout.label * 4) / tile, (layout.height + layout.label * 4) / tile);
    return texture;
  }
  function dispose(group) {
    group.traverse(object => {object.geometry?.dispose(); for (const material of Array.isArray(object.material) ? object.material : object.material ? [object.material] : []) {material.map?.dispose(); material.dispose();}});
  }
  function rebuild() {
    scene.remove(objects); dispose(objects); objects = new THREE.Group(); scene.add(objects);
    nodes.clear(); surfaces.clear(); arrows.clear(); inkShadows.clear();
    layout = geometry(board, container.getBoundingClientRect().width);
    // why: The camera moves towards the running step, so the scene needs a margin above the
    // first row and below the last. Without it, an edge row would leave the canvas.
    const travel = layout.narrow ? length("--s-4") : layout.contentHeight * .06;
    for (const box of layout.boxes) box.y += travel;
    layout.height += travel * 2;
    container.style.height = `${layout.height}px`;
    renderer.setSize(layout.width, layout.height, false);
    camera.aspect = layout.width / layout.height; camera.updateProjectionMatrix();
    ink = length("--node-stroke"); depth = length("--s-2");
    bobDistance = length("--bob-distance");
    slow = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--dur-slow"));
    flow = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--dur-flow"));
    distance = Math.max(layout.height, layout.width / camera.aspect) / (2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2))) * 1;
    camera.near = distance / 4; camera.far = distance * 3; camera.updateProjectionMatrix();
    const extent = Math.max(layout.width, layout.height);
    light.position.set(-extent * .4, extent, extent * .3);
    Object.assign(light.shadow.camera, {left: -extent, right: extent, top: extent, bottom: -extent, near: 1, far: extent * 5});
    light.shadow.camera.updateProjectionMatrix();
    const dark = new THREE.Color(palette.bg).getHSL({}).l < .5;
    light.color.set(dark ? palette.line : palette.surface); light.intensity = 2;
    const plane = new THREE.PlaneGeometry(layout.width + layout.label * 4, layout.height + layout.label * 4);
    const ground = new THREE.Mesh(plane, new THREE.MeshBasicMaterial({map: paperTexture()})); ground.rotation.x = -Math.PI / 2; ground.position.y = -ink; objects.add(ground);
    const shadow = new THREE.Mesh(plane.clone(), new THREE.ShadowMaterial({color: palette.line, opacity: .23})); shadow.rotation.x = -Math.PI / 2; shadow.position.y = -ink + .1; shadow.receiveShadow = true; objects.add(shadow);
    for (const box of layout.boxes) {
      const side = new THREE.MeshLambertMaterial({color: palette.surface, emissive: palette.surface, emissiveIntensity: .45});
      const top = new THREE.MeshBasicMaterial({map: faceTexture(box, state.steps[box.id] ?? "waiting")});
      const mesh = new THREE.Mesh(new THREE.BoxGeometry(box.width, depth, box.height), [side, side, top, side, side, side]);
      mesh.position.copy(world(box.x + box.width / 2, box.y + box.height / 2, depth / 2)); mesh.castShadow = true; mesh.receiveShadow = true;
      objects.add(mesh); nodes.set(box.id, mesh); surfaces.set(box.id, top);
      const patch = new THREE.Mesh(new THREE.PlaneGeometry(box.width, box.height), new THREE.MeshBasicMaterial({color: palette.line})); patch.rotation.x = -Math.PI / 2;
      patch.position.copy(world(box.x + box.width / 2 + ink * 1.5, box.y + box.height / 2 + ink * 2, -ink / 2)); objects.add(patch); inkShadows.set(box.id, patch);
    }
    for (const arrow of board.arrow) {
      const points = route(arrow, layout).points;
      const curve = points.map(([x, y]) => world(x, y, .2));
      const base = new THREE.Line(new THREE.BufferGeometry().setFromPoints(curve), new THREE.LineBasicMaterial({color: palette.line}));
      const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(curve), new THREE.LineDashedMaterial({depthTest: true, color: palette["line-soft"], dashSize: ink, gapSize: ink * 2})); line.position.y = ink * .8; line.renderOrder = 1; line.computeLineDistances();
      // why: WebGL draws lines 1 px wide, whatever width is asked for. A thin ink tube under the
      // current arrow gives it a dark edge, which a gold line needs in light mode.
      const edgeParts = new THREE.Group();
      for (let index = 1; index < curve.length; index++) {
        const from = curve[index - 1], to = curve[index], direction = new THREE.Vector3().subVectors(to, from);
        const part = new THREE.Mesh(new THREE.CylinderGeometry(ink * .65, ink * .65, direction.length(), 6), new THREE.MeshBasicMaterial({color: palette.line}));
        part.position.copy(from).add(to).multiplyScalar(.5); part.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), direction.normalize()); edgeParts.add(part);
      }
      const headPoints = arrowhead(points, layout.label / 3).map(([x, y]) => world(x, y, .2 + ink * .8));
      const head = new THREE.Mesh(new THREE.BufferGeometry().setFromPoints(headPoints), new THREE.MeshBasicMaterial({color: palette.line, side: THREE.DoubleSide}));
      const centre = headPoints.reduce((sum, p) => sum.addScaledVector(p, 1 / headPoints.length), new THREE.Vector3());
      const accentPoints = headPoints.map(p => p.clone().sub(centre).multiplyScalar(.6).add(centre).add(new THREE.Vector3(0, .05, 0)));
      const headAccent = new THREE.Mesh(new THREE.BufferGeometry().setFromPoints(accentPoints), new THREE.MeshBasicMaterial({color: palette["line-soft"], side: THREE.DoubleSide}));
      head.renderOrder = 1; headAccent.renderOrder = 2;
      objects.add(head, headAccent, edgeParts, base, line);
      arrows.set(arrow.id, {points, line, base, head, headAccent, edgeParts, headPoints});
    }
    focus.set(0, 0, 0); setFocus(); setCamera(true); if (document.documentElement.dataset.playback !== "loading") refresh();
    paint(performance.now(), false);
  }
  function setFocus() {
    const currentTarget = board.arrow.find(arrow => arrow.id === state.currentArrow)?.to;
    const active = layout.boxes.find(box => state.steps[box.id] === "running") ?? layout.boxes.find(box => box.id === currentTarget);
    if (!active) {desired.set(0, 0, 0); return;}
    let x = active.x + active.width / 2, y = active.y + active.height / 2;
    const incoming = arrows.get(state.currentArrow);
    if (incoming) {const middle = incoming.points[Math.floor(incoming.points.length / 2)]; x = (x + middle[0]) / 2; y = (y + middle[1]) / 2;}
    // why: The camera aims between the running box and the middle of the arrow into it, and
    // moves only 16% of the way there from the loop's centre. On a phone, its sideways travel is
    // capped too. 16% was chosen, not measured.
    desired.copy(world(x, y)).multiplyScalar(.16);
    if (layout.narrow) desired.x = Math.max(-layout.label / 10, Math.min(layout.label / 10, desired.x));
  }
  function setCamera(jump = false) {
    if (jump || reduced.matches) focus.copy(desired);
    else focus.lerp(desired, .12);
    if (focus.distanceTo(desired) < .01) {focus.copy(desired);}
    const direction = new THREE.Vector3(layout.narrow ? 0 : -.005, .94, .32), normal = direction.clone().normalize();
    const right = new THREE.Vector3().crossVectors(new THREE.Vector3(0, 1, 0), normal).normalize(), up = new THREE.Vector3().crossVectors(normal, right);
    const tangent = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
    let fittedDistance = distance * direction.length();
    // why: Wherever the camera points, it backs away until every block's corners are inside the
    // canvas, with the running block at the top of its rise.
    for (const box of layout.boxes) for (const x of [box.x, box.x + box.width]) for (const y of [box.y, box.y + box.height]) {
      const relative = world(x, y, depth + bobDistance).sub(focus), z = relative.dot(normal);
      fittedDistance = Math.max(fittedDistance, z + Math.abs(relative.dot(right)) / (tangent * camera.aspect * (1 - ink * 4 / layout.width)), z + Math.abs(relative.dot(up)) / (tangent * (1 - ink * 4 / layout.height)));
    }
    camera.position.copy(focus).addScaledVector(normal, fittedDistance);
    camera.lookAt(focus); camera.updateMatrixWorld();
  }
  function stateChanged(event) {
    state = event.detail; setFocus();
    for (const box of layout.boxes) {
      const top = surfaces.get(box.id); top.map.dispose(); top.map = faceTexture(box, state.steps[box.id]); top.needsUpdate = true;
    }
    for (const arrow of board.arrow) {
      const object = arrows.get(arrow.id), status = state.arrows[arrow.id], kind = board.step.find(step => step.id === arrow.to).kind;
      object.line.material.color.set(status === "current" ? palette[kind] : palette[status === "taken" ? "edge-taken" : "line-soft"]);
      object.headAccent.material.color.copy(object.line.material.color);
      object.base.visible = status === "taken"; object.edgeParts.visible = status === "current";
      object.line.material.dashSize = status === "waiting" ? ink : status === "current" && !reduced.matches ? layout.label / 2 : 100000;
      object.line.material.gapSize = status === "waiting" ? ink * 2 : layout.label / 2;
    }
    if (reduced.matches) setCamera(true);
    paint(performance.now(), false);
  }
  function paint(time, schedule = true) {
    setCamera();
    for (const box of layout.boxes) {
      const active = state.steps[box.id] === "running";
      const bob = active && !reduced.matches ? (1 - Math.cos(time / slow * Math.PI * 2)) * bobDistance / 2 : 0;
      nodes.get(box.id).position.y = depth / 2 + bob;
      const top = [world(box.x, box.y, depth + bob), world(box.x + box.width, box.y, depth + bob), world(box.x + box.width, box.y + box.height, depth + bob), world(box.x, box.y + box.height, depth + bob)].map(project);
      const link = links.get(box.id); link.paperPolygon = top;
      link.stepFacePoints = top.concat([world(box.x, box.y, bob), world(box.x + box.width, box.y, bob), world(box.x + box.width, box.y + box.height, bob), world(box.x, box.y + box.height, bob)].map(project));
      link.stepFaceEnvelope = [0, bobDistance, depth, depth + bobDistance].flatMap(height => [world(box.x, box.y, height), world(box.x + box.width, box.y, height), world(box.x + box.width, box.y + box.height, height), world(box.x, box.y + box.height, height)].map(project));
      const stripeY = box.y + layout.label / 2, stripeHalf = ink * 1.25;
      const stripe = [[box.x + layout.label / 2, stripeY - stripeHalf], [box.x + box.width - layout.label / 2, stripeY - stripeHalf], [box.x + box.width - layout.label / 2, stripeY + stripeHalf], [box.x + layout.label / 2, stripeY + stripeHalf]].map(([x, y]) => project(world(x, y, depth + bob)));
      link.stripePolygon = stripe;
      const fitted = fitFace(top, stripe, box.name, layout.label, box.id === "review");
      if (!fitted) throw new Error(`Name does not fit projected face: ${box.id}; width: ${layout.width}px.`);
      Object.assign(link.style, {left: `${fitted.x}px`, top: `${fitted.y}px`, width: `${fitted.width}px`, height: `${fitted.height}px`});
      const badge = link.querySelector(".badge"); Object.assign(badge.style, {left: `${top[1][0] - fitted.x}px`, top: `${top[1][1] - fitted.y}px`});
      const name = link.querySelector(".step-name"); if (name.textContent !== fitted.wrapped.join("\n")) name.textContent = fitted.wrapped.join("\n"); name.style.lineHeight = `${fitted.lineHeight}px`;
      const off = link.querySelector(".off"); off.style.lineHeight = `${fitted.lineHeight}px`; off.style.marginTop = `${layout.label / 7}px`;

    }
    for (const arrow of board.arrow) {
      const object = arrows.get(arrow.id);
      tags.get(arrow.id).routePoints = object.points.map(([x, y]) => project(world(x, y, .2 + ink * .8)));
      tags.get(arrow.id).arrowHeadPoints = object.headPoints.map(project);
      if (state.arrows[arrow.id] === "current" && !reduced.matches) {
        const attribute = object.line.geometry.attributes.lineDistance;
        const speed = layout.label * time / flow;
        object.line.userData.distances ??= Array.from(attribute.array);
        object.line.userData.distances.forEach((value, index) => attribute.setX(index, value - speed)); attribute.needsUpdate = true;
      }
    }
    placeArrowTag(container.querySelector("[data-arrow][data-state=current]"), container);
    renderer.render(scene, camera); if (schedule) requestAnimationFrame(paint);
  }
  colourTokens(); rebuild();
  document.addEventListener("playbackchange", stateChanged);
  document.addEventListener("themechange", () => {colourTokens(); rebuild(); stateChanged({detail: state});});
  reduced.addEventListener("change", () => {setCamera(true); stateChanged({detail: state});});
  let width = container.getBoundingClientRect().width;
  new ResizeObserver(() => {const next = container.getBoundingClientRect().width; if (next > 0 && next !== width) {width = next; rebuild(); stateChanged({detail: state});}}).observe(container);
  requestAnimationFrame(paint);
});
