const DEG = Math.PI / 180;
const JOINT_KEYS = ["j1", "j2", "j3", "j4"];
const JOINT_NAMES = [
  "base_link_to_link1",
  "link1_to_link2",
  "link2_to_link3",
  "link3_to_gripper_link",
];

function material(color, metalness = 0.2, roughness = 0.58) {
  return new THREE.MeshStandardMaterial({ color, metalness, roughness });
}

function box(size, surface, radiusHint = 0) {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(...size), surface);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  mesh.userData.radiusHint = radiusHint;
  return mesh;
}

function applyTransform(object, xyz = [0, 0, 0], rpy = [0, 0, 0]) {
  object.position.fromArray(xyz);
  const [roll,pitch,yaw]=rpy;
  const cr=Math.cos(roll),sr=Math.sin(roll),cp=Math.cos(pitch),sp=Math.sin(pitch),cy=Math.cos(yaw),sy=Math.sin(yaw);
  const urdfRotation=new THREE.Matrix4();
  urdfRotation.set(
    cy*cp,cy*sp*sr-sy*cr,cy*sp*cr+sy*sr,0,
    sy*cp,sy*sp*sr+cy*cr,sy*sp*cr-cy*sr,0,
    -sp,cp*sr,cp*cr,0,
    0,0,0,1,
  );
  object.quaternion.setFromRotationMatrix(urdfRotation);
}

function labelSprite(text, color = "#d5ddd8") {
  const canvas = document.createElement("canvas");
  canvas.width = 320;
  canvas.height = 72;
  const context = canvas.getContext("2d");
  context.fillStyle = "rgba(8,10,13,.82)";
  context.roundRect(2, 2, 316, 68, 10);
  context.fill();
  context.strokeStyle = "rgba(255,255,255,.16)";
  context.stroke();
  context.fillStyle = color;
  context.font = "600 25px system-ui";
  context.textAlign = "center";
  context.textBaseline = "middle";
  context.fillText(text, 160, 37);
  const texture = new THREE.CanvasTexture(canvas);
  texture.encoding = THREE.sRGBEncoding;
  const sprite = new THREE.Sprite(
    new THREE.SpriteMaterial({ map: texture, transparent: true, depthTest: false }),
  );
  sprite.scale.set(0.13, 0.03, 1);
  sprite.visible = false;
  return sprite;
}

class FaceTextureRenderer {
  constructor() {
    this.canvas = document.createElement("canvas");
    this.canvas.width = 1200;
    this.canvas.height = 540;
    this.context = this.canvas.getContext("2d");
    this.texture = new THREE.CanvasTexture(this.canvas);
    this.texture.encoding = THREE.sRGBEncoding;
    this.texture.anisotropy = 8;
    this.last = {};
    this.render({});
  }

  render(values) {
    this.last = { ...this.last, ...values };
    const context = this.context;
    const width = this.canvas.width;
    const height = this.canvas.height;
    const gazeX = Number(this.last.gazeX || 0);
    const gazeY = Number(this.last.gazeY || 0);
    const blink = Number(this.last.blink ?? 1);
    const units = this.last.units || {};
    const privacy = Boolean(this.last.privacy);
    context.clearRect(0, 0, width, height);
    const background = context.createLinearGradient(0, 0, width, height);
    background.addColorStop(0, "#121519");
    background.addColorStop(0.36, "#020304");
    background.addColorStop(1, "#080a0c");
    context.fillStyle = background;
    context.fillRect(0, 0, width, height);
    context.strokeStyle = "rgba(255,255,255,.045)";
    context.lineWidth = 3;
    context.strokeRect(18, 18, width - 36, height - 36);
    if (privacy) {
      context.fillStyle = "rgba(2,3,4,.72)";
      context.fillRect(0, 0, width, height);
      this.texture.needsUpdate = true;
      return;
    }
    const speaking = Number(units.speaking_energy || 0);
    const state = String(this.last.state || "neutral");
    const openBase = state === "thinking" ? 0.82 : state === "rest" ? 0.72 : 1;
    const leftOpen = Math.max(
      0.04,
      blink * openBase * Number(units.eye_open_left ?? 1) * (1 - Number(units.eye_squint_left || 0) * 0.42),
    );
    const rightOpen = Math.max(
      0.04,
      blink * openBase * Number(units.eye_open_right ?? 1) * (1 - Number(units.eye_squint_right || 0) * 0.42),
    );
    const eyeCenters = [360, 840];
    for (let index = 0; index < 2; index += 1) {
      const x = eyeCenters[index];
      const open = index ? rightOpen : leftOpen;
      const eyeWidth = 205;
      const eyeHeight = 92 * open;
      context.save();
      context.beginPath();
      context.ellipse(x, 292, eyeWidth / 2, eyeHeight / 2, 0, 0, Math.PI * 2);
      context.clip();
      context.fillStyle = "rgba(196,229,212,.035)";
      context.fillRect(x - eyeWidth / 2, 215, eyeWidth, 155);
      const pupilX = x + gazeX * 50;
      const pupilY = 292 + gazeY * 28;
      const iris = context.createRadialGradient(pupilX - 8, pupilY - 10, 4, pupilX, pupilY, 42);
      iris.addColorStop(0, "#f4fff8");
      iris.addColorStop(0.13, "#b7ead0");
      iris.addColorStop(0.45, "#4d9472");
      iris.addColorStop(0.72, "#10251c");
      iris.addColorStop(1, "#010202");
      context.fillStyle = iris;
      context.beginPath();
      context.arc(pupilX, pupilY, 42, 0, Math.PI * 2);
      context.fill();
      context.restore();
      context.strokeStyle = "rgba(220,236,227,.9)";
      context.lineWidth = 8;
      context.beginPath();
      context.ellipse(x, 292, eyeWidth / 2, eyeHeight / 2, 0, 0, Math.PI * 2);
      context.stroke();
      const inner = Number(units.brow_inner_up || 0);
      const outer = Number(index ? units.brow_outer_up_right : units.brow_outer_up_left) || 0;
      const down = Number(index ? units.brow_down_right : units.brow_down_left) || 0;
      const direction = index ? -1 : 1;
      context.strokeStyle = "rgba(218,232,224,.9)";
      context.lineWidth = 10;
      context.lineCap = "round";
      context.beginPath();
      context.moveTo(x - 92, 190 - outer * 35 + down * 20);
      context.quadraticCurveTo(
        x,
        158 - inner * 42 + speaking * direction * 4,
        x + 92,
        190 - outer * 35 + down * 20,
      );
      context.stroke();
    }
    this.texture.needsUpdate = true;
  }

  copyTo(targetCanvas) {
    if (!targetCanvas) return;
    targetCanvas.width = this.canvas.width;
    targetCanvas.height = this.canvas.height;
    targetCanvas.getContext("2d").drawImage(this.canvas, 0, 0);
  }
}

class DigitalTwin {
  constructor(host) {
    this.host = host;
    this.host.dataset.twinStatus = "initializing";
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x0a0c0f);
    this.scene.fog = new THREE.Fog(0x0a0c0f, 1.25, 2.6);
    this.camera = new THREE.PerspectiveCamera(32, 1, 0.01, 10);
    this.camera.up.set(0, 0, 1);
    this.camera.position.set(0.84, -0.98, 0.64);
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, powerPreference: "high-performance" });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.6));
    this.renderer.outputEncoding = THREE.sRGBEncoding;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.05;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.domElement.className = "digital-twin-canvas";
    this.renderer.domElement.setAttribute("aria-label", "Trójwymiarowy Digital Twin VALE oparty na RoArm-M2-S");
    host.appendChild(this.renderer.domElement);
    this.controls = new THREE.OrbitControls(this.camera, this.renderer.domElement);
    this.controls.target.set(0.02, 0, 0.29);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.controls.minDistance = 0.55;
    this.controls.maxDistance = 2.1;
    this.controls.maxPolarAngle = Math.PI * 0.94;
    this.controls.enabled = false;
    this.controls.update();
    this.face = new FaceTextureRenderer();
    this.jointNodes = new Map();
    this.linkNodes = new Map();
    this.labels = [];
    this.axes = [];
    this.productParts = [];
    this.engineering = false;
    this.samples = [];
    this.lastVelocity = { j1: 0, j2: 0, j3: 0, j4: 0 };
    this.directionReversals = { j1: 0, j2: 0, j3: 0, j4: 0 };
    this.targetUpdates = [];
    this.lastTarget = null;
    this.fpsSamples = [];
    this.lastRenderAt = performance.now();
    this.ready = this.initialize().then(() => {
      this.host.dataset.twinStatus = "ready";
      return this;
    }).catch((error) => {
      this.host.dataset.twinStatus = `error: ${error.message}`;
      throw error;
    });
    this.resizeObserver = new ResizeObserver(() => this.resize());
    this.resizeObserver.observe(host);
  }

  async initialize() {
    this.buildStudio();
    const response = await fetch("/assets/robot/roarm/robot-description.json", { cache: "no-store" });
    if (!response.ok) throw new Error("RobotDescription unavailable");
    this.description = await response.json();
    this.buildStation();
    await this.buildRobot();
    this.setJointState({ j1: 0, j2: -8, j3: 25, j4: 30 });
    this.scene.updateMatrixWorld(true);
    this.setAttentionTarget([0.215617187, -0.95, 0.568180191]);
    this.setMode("product");
    this.resetView();
    this.resize();
  }

  buildStudio() {
    const hemisphere = new THREE.HemisphereLight(0xdde4e8, 0x15191d, 2.1);
    this.scene.add(hemisphere);
    const key = new THREE.DirectionalLight(0xf5f7f2, 3.2);
    key.position.set(-0.8, -0.9, 1.55);
    key.castShadow = true;
    key.shadow.mapSize.set(1024, 1024);
    key.shadow.camera.left = -0.8;
    key.shadow.camera.right = 0.8;
    key.shadow.camera.top = 0.8;
    key.shadow.camera.bottom = -0.8;
    this.scene.add(key);
    const rim = new THREE.DirectionalLight(0x8ea8b5, 1.4);
    rim.position.set(0.9, 0.45, 0.9);
    this.scene.add(rim);
    const floor = new THREE.Mesh(
      new THREE.CircleGeometry(1.35, 96),
      new THREE.MeshStandardMaterial({ color: 0x111419, roughness: 0.86, metalness: 0.06 }),
    );
    floor.receiveShadow = true;
    floor.position.z = -0.048;
    this.scene.add(floor);
    this.grid = new THREE.GridHelper(1.6, 16, 0x353b42, 0x20252b);
    this.grid.rotation.x = Math.PI / 2;
    this.grid.position.z = -0.046;
    this.grid.material.transparent = true;
    this.grid.material.opacity = 0.38;
    this.grid.visible = false;
    this.scene.add(this.grid);
  }

  buildStation() {
    this.robotRoot = new THREE.Group();
    this.robotRoot.name = "VALE_ROBOT_ROOT";
    this.scene.add(this.robotRoot);
    const darkPolymer = material(0x171b20, 0.16, 0.56);
    const anodized = material(0x292e34, 0.74, 0.31);
    const baseShell = box([0.24, 0.205, 0.092], darkPolymer, 0.016);
    baseShell.position.set(0, 0, 0);
    this.robotRoot.add(baseShell);
    this.productParts.push(baseShell);
    const plinth = new THREE.Mesh(new THREE.CylinderGeometry(0.078, 0.09, 0.024, 48), anodized);
    plinth.rotation.x = Math.PI / 2;
    plinth.position.z = 0.058;
    plinth.castShadow = true;
    this.robotRoot.add(plinth);
    this.productParts.push(plinth);
    const vent = box([0.128, 0.004, 0.024], material(0x080a0c, 0.1, 0.76));
    vent.position.set(0.025, -0.104, -0.004);
    this.robotRoot.add(vent);
    const cameraBody = box([0.058, 0.024, 0.026], darkPolymer, 0.008);
    cameraBody.name = "VALE_WIDE_CAMERA";
    cameraBody.position.set(0, -0.106, 0.028);
    this.robotRoot.add(cameraBody);
    this.productParts.push(cameraBody);
    const lens = new THREE.Mesh(
      new THREE.CylinderGeometry(0.0085, 0.0085, 0.006, 32),
      new THREE.MeshPhysicalMaterial({ color: 0x07141a, metalness: 0.5, roughness: 0.18, clearcoat: 1 }),
    );
    lens.rotation.x = Math.PI / 2;
    lens.position.set(0, -0.121, 0.028);
    this.robotRoot.add(lens);
    this.productParts.push(lens);
    this.cameraFrustum = new THREE.Mesh(
      new THREE.ConeGeometry(0.23, 0.42, 4, 1, true),
      new THREE.MeshBasicMaterial({ color: 0x70b99a, wireframe: true, transparent: true, opacity: 0.22, depthWrite: false }),
    );
    this.cameraFrustum.rotation.x = -Math.PI / 2;
    this.cameraFrustum.rotation.z = Math.PI / 4;
    this.cameraFrustum.position.set(0, -0.33, 0.028);
    this.cameraFrustum.visible = false;
    this.robotRoot.add(this.cameraFrustum);
    this.workspace = new THREE.Mesh(
      new THREE.SphereGeometry(0.5, 32, 16, 0, Math.PI * 2, 0, Math.PI * 0.55),
      new THREE.MeshBasicMaterial({ color: 0x82988e, wireframe: true, transparent: true, opacity: 0.12, depthWrite: false }),
    );
    this.workspace.rotation.x = Math.PI;
    this.workspace.position.z = 0.11;
    this.workspace.visible = false;
    this.robotRoot.add(this.workspace);
    this.dimensionHelper = new THREE.Group();
    const points = [new THREE.Vector3(-0.18, 0.14, -0.045), new THREE.Vector3(-0.18, 0.14, 0.72)];
    this.dimensionHelper.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(points), new THREE.LineBasicMaterial({ color: 0xd9b46a })));
    const footprint = new THREE.LineLoop(
      new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3(-0.12, -0.1025, -0.045),
        new THREE.Vector3(0.12, -0.1025, -0.045),
        new THREE.Vector3(0.12, 0.1025, -0.045),
        new THREE.Vector3(-0.12, 0.1025, -0.045),
      ]),
      new THREE.LineBasicMaterial({ color: 0xd9b46a }),
    );
    this.dimensionHelper.add(footprint);
    this.dimensionHelper.visible = false;
    this.robotRoot.add(this.dimensionHelper);
  }

  async buildRobot() {
    const description = this.description;
    const mechanism = new THREE.Group();
    mechanism.name = "ROARM_M2_S_MECHANISM";
    mechanism.position.z = 0.07;
    this.robotRoot.add(mechanism);
    this.mechanism = mechanism;
    const rootLink = new THREE.Group();
    rootLink.name = description.root_link;
    mechanism.add(rootLink);
    this.linkNodes.set(description.root_link, rootLink);
    for (const joint of description.joints) {
      const parent = this.linkNodes.get(joint.parent);
      if (!parent) throw new Error(`Invalid RobotDescription hierarchy at ${joint.name}`);
      const origin = new THREE.Group();
      origin.name = `${joint.name}_ORIGIN`;
      applyTransform(origin, joint.origin_m, joint.rpy_rad);
      parent.add(origin);
      const motion = new THREE.Group();
      motion.name = joint.name;
      origin.add(motion);
      const child = new THREE.Group();
      child.name = joint.child;
      motion.add(child);
      this.linkNodes.set(joint.child, child);
      const axis = new THREE.Vector3(...joint.axis).normalize();
      this.jointNodes.set(joint.name, { origin, motion, axis, joint });
      const helper = new THREE.AxesHelper(0.055);
      helper.visible = false;
      origin.add(helper);
      this.axes.push(helper);
      const label = labelSprite(description.joint_aliases[joint.name] || joint.name);
      label.position.set(0.045, 0.02, 0.025);
      origin.add(label);
      this.labels.push(label);
    }
    const loader = new THREE.STLLoader();
    const metal = material(0x30363d, 0.82, 0.29);
    const carbon = material(0x111418, 0.48, 0.47);
    const links = description.links.filter((link) => link.visual);
    await Promise.all(links.map(async (link, index) => {
      const node = this.linkNodes.get(link.name);
      if (!node) return;
      const filename = link.visual.filename.split("/").at(-1);
      const geometry = await loader.loadAsync(`/assets/robot/roarm/${filename}`);
      geometry.computeVertexNormals();
      const mesh = new THREE.Mesh(geometry, index >= 2 ? carbon : metal);
      applyTransform(mesh, link.visual.origin_m, link.visual.rpy_rad);
      mesh.name = `${link.name}_OFFICIAL_MESH`;
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      node.add(mesh);
    }));
    this.buildDisplay(this.linkNodes.get("gripper_link"));
  }

  buildDisplay(wrist) {
    if (!wrist) throw new Error("RoArm J4 wrist transform is missing");
    const head = this.description.vale_prototype.head;
    if (!head) throw new Error("VALE_HEAD_V01 frame contract is missing");
    const mount = new THREE.Group();
    mount.name = "VALE_DISPLAY_MOUNT";
    mount.position.fromArray(head.j4_to_mount_offset_m);
    const rotation = head.j4_to_mount_rotation;
    const rotationMatrix = new THREE.Matrix4();
    rotationMatrix.set(
      rotation[0][0], rotation[0][1], rotation[0][2], 0,
      rotation[1][0], rotation[1][1], rotation[1][2], 0,
      rotation[2][0], rotation[2][1], rotation[2][2], 0,
      0, 0, 0, 1,
    );
    mount.quaternion.setFromRotationMatrix(rotationMatrix);
    wrist.add(mount);
    const bracket = box([0.055, 0.04, 0.032], material(0x242a30, 0.76, 0.32));
    bracket.position.z = 0.018;
    mount.add(bracket);
    const housing = box([0.171, 0.083, 0.016], material(0x171a1e, 0.36, 0.42), 0.009);
    housing.name = "VALE_PRODUCT_SHELL_DISPLAY";
    housing.position.z = 0.054;
    mount.add(housing);
    this.productParts.push(housing);
    const back = box([0.13, 0.051, 0.018], material(0x23282e, 0.25, 0.62));
    back.position.z = 0.047;
    mount.add(back);
    this.productParts.push(back);
    const screenGeometry = new THREE.PlaneGeometry(0.16256, 0.07446);
    const screen = new THREE.Mesh(
      screenGeometry,
      new THREE.MeshBasicMaterial({
        map: this.face.texture,
        toneMapped: false,
        side: THREE.DoubleSide,
      }),
    );
    screen.name = "VALE_FACE_SURFACE_DFR1262";
    screen.position.fromArray(head.mount_to_face_offset_m);
    mount.add(screen);
    this.displayMount = mount;
    this.faceSurface = screen;
    this.displayForward = new THREE.ArrowHelper(new THREE.Vector3(0, -1, 0), new THREE.Vector3(), 0.22, 0x70d6b0, 0.035, 0.018);
    this.targetRay = new THREE.ArrowHelper(new THREE.Vector3(0, -1, 0), new THREE.Vector3(), 0.22, 0xe2b96f, 0.035, 0.018);
    this.displayForward.visible = false;
    this.targetRay.visible = false;
    this.scene.add(this.displayForward, this.targetRay);
    this.attentionMarker = new THREE.Mesh(
      new THREE.SphereGeometry(0.025, 20, 12),
      new THREE.MeshBasicMaterial({ color: 0xe2b96f, transparent: true, opacity: 0.9 }),
    );
    this.attentionMarker.name = "ATTENTION_TARGET";
    this.attentionMarker.visible = false;
    this.mechanism.add(this.attentionMarker);
  }

  setJointState(position, velocity = {}, acceleration = {}, target = null, now = performance.now()) {
    JOINT_NAMES.forEach((name, index) => {
      const node = this.jointNodes.get(name);
      if (!node) return;
      node.motion.quaternion.setFromAxisAngle(node.axis, Number(position[JOINT_KEYS[index]] || 0) * DEG);
    });
    if (target && (!this.lastTarget || JOINT_KEYS.some((key) => Math.abs(target[key] - this.lastTarget[key]) > 0.025))) {
      this.targetUpdates.push(now);
      this.lastTarget = { ...target };
    }
    this.targetUpdates = this.targetUpdates.filter((time) => now - time <= 5000);
    for (const key of JOINT_KEYS) {
      const current = Number(velocity[key] || 0);
      if (Math.abs(current) > 0.08 && Math.abs(this.lastVelocity[key]) > 0.08 && Math.sign(current) !== Math.sign(this.lastVelocity[key])) {
        this.directionReversals[key] += 1;
      }
      this.lastVelocity[key] = current;
    }
    this.samples.push({ now, position: { ...position }, velocity: { ...velocity }, acceleration: { ...acceleration }, target: target ? { ...target } : null });
    this.samples = this.samples.filter((sample) => now - sample.now <= 5000);
    this.scene.updateMatrixWorld(true);
    this.updateEngineeringVectors();
  }

  setAttentionTarget(position) {
    this.attentionTarget = new THREE.Vector3(...position);
    if (this.attentionMarker) this.attentionMarker.position.copy(this.attentionTarget);
    this.scene.updateMatrixWorld(true);
    this.updateEngineeringVectors();
  }

  updateEngineeringVectors() {
    if (!this.faceSurface || !this.attentionTarget || !this.mechanism) return;
    const faceWorld = this.faceSurface.getWorldPosition(new THREE.Vector3());
    const forwardWorld = this.faceSurface.getWorldDirection(new THREE.Vector3()).normalize();
    const targetWorld = this.mechanism.localToWorld(this.attentionTarget.clone());
    const targetDirection = targetWorld.clone().sub(faceWorld).normalize();
    const targetDistance = Math.min(0.7, Math.max(0.08, faceWorld.distanceTo(targetWorld)));
    this.displayForward.position.copy(faceWorld);
    this.displayForward.setDirection(forwardWorld);
    this.displayForward.setLength(0.24, 0.035, 0.018);
    this.targetRay.position.copy(faceWorld);
    this.targetRay.setDirection(targetDirection);
    this.targetRay.setLength(targetDistance, 0.035, 0.018);
    this.angularErrorDeg = Math.acos(THREE.MathUtils.clamp(forwardWorld.dot(targetDirection), -1, 1)) / DEG;
    this.host.dataset.facePosition = faceWorld.toArray().map(value => value.toFixed(5)).join(",");
    this.host.dataset.displayForward = forwardWorld.toArray().map(value => value.toFixed(5)).join(",");
    this.host.dataset.targetDirection = targetDirection.toArray().map(value => value.toFixed(5)).join(",");
    this.host.dataset.angularError = this.angularErrorDeg.toFixed(3);
  }

  updateFace(values) {
    this.face.render(values);
  }

  setMode(mode) {
    this.engineering = mode === "engineering";
    this.axes.forEach((helper) => { helper.visible = this.engineering; });
    this.labels.forEach((label) => { label.visible = this.engineering; });
    this.productParts.forEach((part) => { part.material.wireframe = this.engineering; });
    if (this.displayForward) this.displayForward.visible = this.engineering;
    if (this.targetRay) this.targetRay.visible = this.engineering;
    if (this.attentionMarker) this.attentionMarker.visible = this.engineering;
  }

  setOrbit(enabled) {
    this.controls.enabled = Boolean(enabled);
    this.renderer.domElement.classList.toggle("orbit-enabled", Boolean(enabled));
  }

  setCameraFrustum(visible) { this.cameraFrustum.visible = Boolean(visible); }
  setWorkspace(visible) { this.workspace.visible = Boolean(visible); }
  setDimensions(visible) { this.dimensionHelper.visible = Boolean(visible); }
  setGrid(visible) { this.grid.visible = Boolean(visible); }

  resetView() {
    this.setViewPreset("product");
  }

  setViewPreset(name) {
    const positions = {
      product: [0.84, -0.98, 0.64],
      front: [0.02, -1.34, 0.48],
      side: [1.34, 0, 0.48],
      rear: [0.02, 1.34, 0.48],
      top: [0.02, -0.01, 1.46],
    };
    this.camera.position.fromArray(positions[name] || positions.product);
    this.controls.target.set(0.02, 0, 0.29);
    this.controls.update();
  }

  resize() {
    const width = Math.max(1, this.host.clientWidth);
    const height = Math.max(1, this.host.clientHeight);
    this.renderer.setSize(width, height, false);
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
  }

  render(now = performance.now()) {
    this.controls.update();
    if (this.faceSurface) {
      const screenPosition = this.faceSurface.getWorldPosition(new THREE.Vector3());
      const screenNormal = this.faceSurface.getWorldDirection(new THREE.Vector3());
      const towardCamera = this.camera.position.clone().sub(screenPosition).normalize();
      this.host.dataset.displayFacing = screenNormal.dot(towardCamera).toFixed(3);
    }
    this.renderer.render(this.scene, this.camera);
    const elapsed = now - this.lastRenderAt;
    this.lastRenderAt = now;
    if (elapsed > 0 && elapsed < 250) {
      this.fpsSamples.push(1000 / elapsed);
      if (this.fpsSamples.length > 300) this.fpsSamples.shift();
    }
  }

  metrics() {
    const sorted = [...this.fpsSamples].sort((a, b) => a - b);
    const lowIndex = Math.max(0, Math.floor(sorted.length * 0.01));
    const velocities = this.samples.flatMap((sample) => Object.values(sample.velocity).map(Math.abs));
    const accelerations = this.samples.flatMap((sample) => Object.values(sample.acceleration).map(Math.abs));
    return {
      averageFps: this.fpsSamples.length ? this.fpsSamples.reduce((sum, value) => sum + value, 0) / this.fpsSamples.length : 0,
      onePercentLow: sorted[lowIndex] || 0,
      maximumVelocity: velocities.length ? Math.max(...velocities) : 0,
      maximumAcceleration: accelerations.length ? Math.max(...accelerations) : 0,
      targetUpdatesPerSecond: this.targetUpdates.length / 5,
      angularErrorDeg: this.angularErrorDeg || 0,
      reversals: { ...this.directionReversals },
    };
  }

  drawInspector(canvas) {
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const width = Math.max(320, Math.round(rect.width * (window.devicePixelRatio || 1)));
    const height = Math.max(150, Math.round(rect.height * (window.devicePixelRatio || 1)));
    if (canvas.width !== width || canvas.height !== height) { canvas.width = width; canvas.height = height; }
    const context = canvas.getContext("2d");
    context.clearRect(0, 0, width, height);
    context.fillStyle = "#0a0c0f";
    context.fillRect(0, 0, width, height);
    context.strokeStyle = "rgba(255,255,255,.07)";
    context.lineWidth = 1;
    for (let y = 1; y < 4; y += 1) {
      context.beginPath(); context.moveTo(0, (height * y) / 4); context.lineTo(width, (height * y) / 4); context.stroke();
    }
    const colors = ["#e75a57", "#c7a46b", "#74a8a0", "#a58cc7"];
    JOINT_KEYS.forEach((key, index) => {
      context.strokeStyle = colors[index];
      context.lineWidth = 2 * (window.devicePixelRatio || 1);
      context.beginPath();
      this.samples.forEach((sample, sampleIndex) => {
        const x = (sampleIndex / Math.max(1, this.samples.length - 1)) * width;
        const value = Number(sample.position[key] || 0);
        const y = height * (0.86 - (value + 180) / 360 * 0.72);
        if (sampleIndex === 0) context.moveTo(x, y); else context.lineTo(x, y);
      });
      context.stroke();
    });
  }
}

window.DigitalTwin = DigitalTwin;
window.FaceTextureRenderer = FaceTextureRenderer;
