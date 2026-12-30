/**
 * A.E.G.I.S. // AI Rover Bot Command Center & 3D Digital Twin Simulator
 */

let robotState = {
  x: 0,
  z: 0,
  heading: 0,
  speed_left: 0,
  speed_right: 0,
  linear_velocity: 0,
  angular_velocity: 0,
  head_pan: 0,
  head_tilt: 5,
  emotion: "CYBER",
  oled_text: "SYSTEM ONLINE // READY",
  oled_subtext: "AEGIS OS v4.2",
  speech_text: "",
  eye_color: "#00f2fe",
  headlight: true,
  underglow_color: "#00f2fe",
  laser_turret: false,
  battery: 96.4,
  voltage: 12.4,
  cpu_temp: 43.5,
  wifi_rssi: -42,
  ultrasonic_cm: 185.0,
  tof_left_cm: 210.0,
  tof_right_cm: 195.0,
  odometry_total_m: 0.0,
  mode: "MANUAL",
  connection_type: "VIRTUAL_SIMULATOR",
  lidar_points: [],
  obstacles: [],
};

let voiceEnabled = true;
let cameraMode = "CHASE";
let orbitAngle = 0.6;

async function sendCommand(payload) {
  try {
    const res = await fetch("/api/command", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (data.ok && data.state) {
      robotState = data.state;
      updateUIFromState();
    }
  } catch (err) {
    console.warn("Command error:", err);
  }
}

async function pollTelemetry() {
  try {
    const res = await fetch("/api/state");
    const data = await res.json();
    if (data.ok && data.state) {
      robotState = data.state;
      updateUIFromState();
    }
  } catch (e) {}
}

async function pollLogs() {
  try {
    const res = await fetch("/api/logs");
    const data = await res.json();
    if (data.ok && data.logs) {
      const box = document.getElementById("telemetry-log-list");
      box.innerHTML = data.logs
        .slice(0, 18)
        .map(
          (l) =>
            `<div class="log-item">[${l.created_at.slice(11, 19)}] <b>${l.source}</b>: ${l.message}</div>`
        )
        .join("");
    }
  } catch (e) {}
}

function updateUIFromState() {
  document.getElementById("top-battery").textContent = `${robotState.battery.toFixed(1)}%`;
  document.getElementById("top-voltage").textContent = `(${robotState.voltage.toFixed(1)}V)`;
  document.getElementById("top-rssi").textContent = `${robotState.wifi_rssi} dBm`;
  document.getElementById("conn-type-label").textContent =
    robotState.connection_type === "ESP32_HARDWARE" ? "ESP32 HARDWARE LINKED" : "VIRTUAL SIMULATOR";

  document.getElementById("emotion-badge").textContent = robotState.emotion;
  document.getElementById("front-dist-tag").textContent = `${robotState.ultrasonic_cm.toFixed(1)} CM`;
  document.getElementById("val-ultrasonic").textContent = `${robotState.ultrasonic_cm.toFixed(1)} cm`;
  document.getElementById("val-tof-l").textContent = `${robotState.tof_left_cm.toFixed(1)} cm`;
  document.getElementById("val-tof-r").textContent = `${robotState.tof_right_cm.toFixed(1)} cm`;
  document.getElementById("val-pose").textContent = `${robotState.x.toFixed(2)}, ${robotState.z.toFixed(2)} m`;
  document.getElementById("val-kinematics").textContent = `${Math.round(robotState.heading)}° | ${robotState.linear_velocity.toFixed(2)} m/s`;

  document.getElementById("hud-mode-badge").textContent = `MODE: ${robotState.mode}`;
  document.getElementById("hud-odom-badge").textContent = `ODOMETRY: ${robotState.odometry_total_m.toFixed(1)}m`;
  document.getElementById("cpu-temp-tag").textContent = `CPU ${robotState.cpu_temp.toFixed(1)}°C`;

  document.getElementById("val-pwm-l").textContent = `${Math.round(robotState.speed_left)}%`;
  document.getElementById("val-pwm-r").textContent = `${Math.round(robotState.speed_right)}%`;
  document.getElementById("val-head-pan").textContent = `${Math.round(robotState.head_pan)}°`;
  document.getElementById("val-head-tilt").textContent = `${Math.round(robotState.head_tilt)}°`;

  document.querySelectorAll(".emo-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.emo === robotState.emotion);
  });

  document.querySelectorAll(".mode-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.mode === robotState.mode);
  });

  const hlBtn = document.getElementById("toggle-headlight");
  hlBtn.classList.toggle("active", !!robotState.headlight);
  hlBtn.textContent = `💡 ไฟหน้า LED: ${robotState.headlight ? "ON" : "OFF"}`;

  const lsBtn = document.getElementById("toggle-laser");
  lsBtn.classList.toggle("active", !!robotState.laser_turret);
  lsBtn.textContent = `🔴 เลเซอร์ชี้เป้า: ${robotState.laser_turret ? "ON" : "OFF"}`;
}

// =====================================================================
// 1. EXPRESSIVE OLED ROBOT FACE RENDERER
// =====================================================================

const oledCanvas = document.getElementById("oled-face-canvas");
const oledCtx = oledCanvas.getContext("2d");
let lastBlink = performance.now();
let isBlinking = false;

function drawRoundedRect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

function renderOledFace(now) {
  const w = oledCanvas.width;
  const h = oledCanvas.height;
  oledCtx.fillStyle = "#02050d";
  oledCtx.fillRect(0, 0, w, h);

  oledCtx.strokeStyle = "rgba(0, 242, 254, 0.04)";
  oledCtx.lineWidth = 1;
  for (let x = 0; x < w; x += 16) {
    oledCtx.beginPath();
    oledCtx.moveTo(x, 0);
    oledCtx.lineTo(x, h);
    oledCtx.stroke();
  }

  if (now - lastBlink > 3400) {
    isBlinking = true;
    if (now - lastBlink > 3560) {
      isBlinking = false;
      lastBlink = now;
    }
  }

  const eyeColor = robotState.eye_color || "#00f2fe";
  const gazeX = (robotState.head_pan / 75) * 22 + Math.sin(now * 0.002) * 3;
  const gazeY = (-robotState.head_tilt / 40) * 12 + Math.cos(now * 0.0018) * 2;

  const leftX = w * 0.31 + gazeX;
  const rightX = w * 0.69 + gazeX;
  const centerY = h * 0.44 + gazeY;

  oledCtx.save();
  oledCtx.shadowColor = eyeColor;
  oledCtx.shadowBlur = 18;
  oledCtx.fillStyle = eyeColor;
  oledCtx.strokeStyle = eyeColor;

  const emo = robotState.emotion || "CYBER";

  if (isBlinking || emo === "SLEEPY") {
    drawRoundedRect(oledCtx, leftX - 42, centerY - 4, 84, 9, 4);
    oledCtx.fill();
    drawRoundedRect(oledCtx, rightX - 42, centerY - 4, 84, 9, 4);
    oledCtx.fill();
    if (emo === "SLEEPY") {
      oledCtx.font = "bold 16px 'JetBrains Mono'";
      oledCtx.fillText("Zzz...", rightX + 26, centerY - 24 - Math.sin(now * 0.004) * 5);
    }
  } else if (emo === "HAPPY") {
    oledCtx.lineWidth = 11;
    oledCtx.lineCap = "round";
    oledCtx.beginPath();
    oledCtx.arc(leftX, centerY + 12, 34, Math.PI * 1.15, Math.PI * 1.85);
    oledCtx.stroke();
    oledCtx.beginPath();
    oledCtx.arc(rightX, centerY + 12, 34, Math.PI * 1.15, Math.PI * 1.85);
    oledCtx.stroke();
  } else if (emo === "LOVE") {
    oledCtx.fillStyle = "#ff0055";
    oledCtx.shadowColor = "#ff0055";
    const drawHeart = (cx, cy, size) => {
      oledCtx.beginPath();
      oledCtx.moveTo(cx, cy + size * 0.35);
      oledCtx.bezierCurveTo(cx - size, cy - size * 0.4, cx - size * 0.5, cy - size, cx, cy - size * 0.35);
      oledCtx.bezierCurveTo(cx + size * 0.5, cy - size, cx + size, cy - size * 0.4, cx, cy + size * 0.35);
      oledCtx.fill();
    };
    const pulse = 36 + Math.sin(now * 0.008) * 4;
    drawHeart(leftX, centerY + 6, pulse);
    drawHeart(rightX, centerY + 6, pulse);
  } else if (emo === "ANGRY") {
    oledCtx.fillStyle = "#ff0055";
    oledCtx.shadowColor = "#ff0055";
    oledCtx.beginPath();
    oledCtx.moveTo(leftX - 40, centerY - 26);
    oledCtx.lineTo(leftX + 40, centerY - 8);
    oledCtx.lineTo(leftX + 36, centerY + 24);
    oledCtx.lineTo(leftX - 36, centerY + 24);
    oledCtx.closePath();
    oledCtx.fill();

    oledCtx.beginPath();
    oledCtx.moveTo(rightX + 40, centerY - 26);
    oledCtx.lineTo(rightX - 40, centerY - 8);
    oledCtx.lineTo(rightX - 36, centerY + 24);
    oledCtx.lineTo(rightX + 36, centerY + 24);
    oledCtx.closePath();
    oledCtx.fill();
  } else if (emo === "WINK") {
    drawRoundedRect(oledCtx, leftX - 38, centerY - 32, 76, 64, 18);
    oledCtx.fill();
    oledCtx.lineWidth = 10;
    oledCtx.beginPath();
    oledCtx.arc(rightX, centerY + 8, 32, Math.PI * 1.15, Math.PI * 1.85);
    oledCtx.stroke();
  } else if (emo === "SURPRISED") {
    oledCtx.lineWidth = 9;
    oledCtx.beginPath();
    oledCtx.arc(leftX, centerY, 34, 0, Math.PI * 2);
    oledCtx.stroke();
    oledCtx.beginPath();
    oledCtx.arc(rightX, centerY, 34, 0, Math.PI * 2);
    oledCtx.stroke();
    oledCtx.beginPath();
    oledCtx.arc(leftX, centerY, 10, 0, Math.PI * 2);
    oledCtx.fill();
    oledCtx.beginPath();
    oledCtx.arc(rightX, centerY, 10, 0, Math.PI * 2);
    oledCtx.fill();
  } else if (emo === "SCANNING") {
    drawRoundedRect(oledCtx, leftX - 40, centerY - 28, 80, 56, 14);
    oledCtx.stroke();
    drawRoundedRect(oledCtx, rightX - 40, centerY - 28, 80, 56, 14);
    oledCtx.stroke();
    const scanLineX = ((now * 0.12) % 70) - 35;
    oledCtx.fillRect(leftX + scanLineX, centerY - 24, 6, 48);
    oledCtx.fillRect(rightX - scanLineX, centerY - 24, 6, 48);
  } else if (emo === "CURIOUS") {
    drawRoundedRect(oledCtx, leftX - 40, centerY - 34, 80, 68, 20);
    oledCtx.fill();
    drawRoundedRect(oledCtx, rightX - 34, centerY - 20, 68, 42, 14);
    oledCtx.fill();
  } else {
    drawRoundedRect(oledCtx, leftX - 40, centerY - 32, 80, 64, 18);
    oledCtx.fill();
    drawRoundedRect(oledCtx, rightX - 40, centerY - 32, 80, 64, 18);
    oledCtx.fill();

    oledCtx.fillStyle = "#02050d";
    oledCtx.beginPath();
    oledCtx.arc(leftX + gazeX * 0.25, centerY + gazeY * 0.25, 12, 0, Math.PI * 2);
    oledCtx.arc(rightX + gazeX * 0.25, centerY + gazeY * 0.25, 12, 0, Math.PI * 2);
    oledCtx.fill();

    oledCtx.fillStyle = "#ffffff";
    oledCtx.beginPath();
    oledCtx.arc(leftX - 14, centerY - 14, 6, 0, Math.PI * 2);
    oledCtx.arc(rightX - 14, centerY - 14, 6, 0, Math.PI * 2);
    oledCtx.fill();
  }
  oledCtx.restore();

  oledCtx.fillStyle = "rgba(0, 242, 254, 0.12)";
  oledCtx.fillRect(0, h - 34, w, 34);
  oledCtx.strokeStyle = "rgba(0, 242, 254, 0.45)";
  oledCtx.beginPath();
  oledCtx.moveTo(0, h - 34);
  oledCtx.lineTo(w, h - 34);
  oledCtx.stroke();

  oledCtx.fillStyle = "#00f2fe";
  oledCtx.font = "bold 12px 'JetBrains Mono', monospace";
  oledCtx.fillText(robotState.oled_text || "READY", 12, h - 13);

  oledCtx.fillStyle = "#94a3b8";
  oledCtx.font = "11px 'JetBrains Mono', monospace";
  oledCtx.fillText(`${robotState.battery.toFixed(0)}%`, w - 42, h - 13);
}

// =====================================================================
// 2. 360° LIDAR RADAR CANVAS RENDERER
// =====================================================================

const radarCanvas = document.getElementById("lidar-radar-canvas");
const radarCtx = radarCanvas.getContext("2d");
let radarSweepAngle = 0;

function renderLidarRadar() {
  const w = radarCanvas.width;
  const h = radarCanvas.height;
  const cx = w / 2;
  const cy = h / 2;
  const maxR = cx - 10;

  radarCtx.clearRect(0, 0, w, h);

  radarCtx.strokeStyle = "rgba(0, 242, 254, 0.18)";
  radarCtx.lineWidth = 1;
  [0.33, 0.66, 1.0].forEach((ratio) => {
    radarCtx.beginPath();
    radarCtx.arc(cx, cy, maxR * ratio, 0, Math.PI * 2);
    radarCtx.stroke();
  });

  radarCtx.beginPath();
  radarCtx.moveTo(cx, 6);
  radarCtx.lineTo(cx, h - 6);
  radarCtx.moveTo(6, cy);
  radarCtx.lineTo(w - 6, cy);
  radarCtx.stroke();

  radarSweepAngle = (radarSweepAngle + 0.06) % (Math.PI * 2);
  const grad = radarCtx.createRadialGradient(cx, cy, 2, cx, cy, maxR);
  grad.addColorStop(0, "rgba(0, 242, 254, 0.35)");
  grad.addColorStop(1, "rgba(0, 242, 254, 0.0)");
  radarCtx.fillStyle = grad;
  radarCtx.beginPath();
  radarCtx.moveTo(cx, cy);
  radarCtx.arc(cx, cy, maxR, radarSweepAngle - 0.5, radarSweepAngle);
  radarCtx.closePath();
  radarCtx.fill();

  const pts = robotState.lidar_points || [];
  radarCtx.fillStyle = "#ff0055";
  pts.forEach((p) => {
    if (p.dist < 7.3) {
      const rad = ((p.angle - 90) * Math.PI) / 180;
      const r = (p.dist / 7.5) * maxR;
      const px = cx + Math.cos(rad) * r;
      const py = cy + Math.sin(rad) * r;
      radarCtx.beginPath();
      radarCtx.arc(px, py, 2.6, 0, Math.PI * 2);
      radarCtx.fill();
    }
  });

  radarCtx.fillStyle = "#00f2fe";
  radarCtx.beginPath();
  radarCtx.moveTo(cx, cy - 6);
  radarCtx.lineTo(cx - 5, cy + 5);
  radarCtx.lineTo(cx + 5, cy + 5);
  radarCtx.closePath();
  radarCtx.fill();
}

// =====================================================================
// 3. THREE.JS 3D DIGITAL TWIN ROVER SIMULATOR
// =====================================================================

let scene, camera, renderer;
let roverGroup, headGroup, leftWheels = [], rightWheels = [];
let underglowLight, headlightSpot, laserBeamMesh, oledFaceMesh, oledTexture;
let obstacleMeshes = {};

function initThreeTwin() {
  const container = document.getElementById("three-viewport");
  if (!window.THREE || !container) return;

  scene = new THREE.Scene();
  scene.background = new THREE.Color(0x030712);
  scene.fog = new THREE.FogExp2(0x030712, 0.038);

  camera = new THREE.PerspectiveCamera(
    55,
    container.clientWidth / container.clientHeight,
    0.1,
    100
  );

  renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setSize(container.clientWidth, container.clientHeight);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  container.appendChild(renderer.domElement);

  const ambient = new THREE.AmbientLight(0x334155, 1.3);
  scene.add(ambient);

  const dirLight = new THREE.DirectionalLight(0x00f2fe, 1.1);
  dirLight.position.set(10, 18, 12);
  scene.add(dirLight);

  const grid = new THREE.GridHelper(18, 36, 0x00f2fe, 0x1e293b);
  scene.add(grid);

  const wallGeo = new THREE.BoxGeometry(18.2, 0.35, 0.15);
  const wallMat = new THREE.MeshBasicMaterial({ color: 0x00f2fe, wireframe: true });
  const northWall = new THREE.Mesh(wallGeo, wallMat);
  northWall.position.set(0, 0.18, 9.0);
  const southWall = northWall.clone();
  southWall.position.set(0, 0.18, -9.0);
  scene.add(northWall, southWall);

  const sideWallGeo = new THREE.BoxGeometry(0.15, 0.35, 18.2);
  const eastWall = new THREE.Mesh(sideWallGeo, wallMat);
  eastWall.position.set(9.0, 0.18, 0);
  const westWall = eastWall.clone();
  westWall.position.set(-9.0, 0.18, 0);
  scene.add(eastWall, westWall);

  const padGeo = new THREE.RingGeometry(0.5, 0.75, 32);
  const padMat = new THREE.MeshBasicMaterial({ color: 0x10b981, side: THREE.DoubleSide });
  const padMesh = new THREE.Mesh(padGeo, padMat);
  padMesh.rotation.x = Math.PI / 2;
  padMesh.position.y = 0.02;
  scene.add(padMesh);

  roverGroup = new THREE.Group();

  const chassisGeo = new THREE.BoxGeometry(0.68, 0.24, 0.86);
  const chassisMat = new THREE.MeshStandardMaterial({
    color: 0x0f172a,
    metalness: 0.7,
    roughness: 0.3,
  });
  const chassisMesh = new THREE.Mesh(chassisGeo, chassisMat);
  chassisMesh.position.y = 0.22;
  roverGroup.add(chassisMesh);

  const trimGeo = new THREE.EdgesGeometry(chassisGeo);
  const trimMat = new THREE.LineBasicMaterial({ color: 0x00f2fe });
  chassisMesh.add(new THREE.LineSegments(trimGeo, trimMat));

  const wheelGeo = new THREE.CylinderGeometry(0.16, 0.16, 0.12, 20);
  const wheelMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.6 });
  const wheelPositions = [
    [-0.4, 0.16, 0.28, true],
    [-0.4, 0.16, -0.28, true],
    [0.4, 0.16, 0.28, false],
    [0.4, 0.16, -0.28, false],
  ];
  wheelPositions.forEach(([wx, wy, wz, isLeft]) => {
    const wMesh = new THREE.Mesh(wheelGeo, wheelMat);
    wMesh.rotation.z = Math.PI / 2;
    wMesh.position.set(wx, wy, wz);
    roverGroup.add(wMesh);
    if (isLeft) leftWheels.push(wMesh);
    else rightWheels.push(wMesh);
  });

  const lidarGeo = new THREE.CylinderGeometry(0.12, 0.14, 0.08, 16);
  const lidarMat = new THREE.MeshStandardMaterial({ color: 0x00f2fe, emissive: 0x004466 });
  const lidarMesh = new THREE.Mesh(lidarGeo, lidarMat);
  lidarMesh.position.set(0, 0.38, -0.18);
  roverGroup.add(lidarMesh);

  headGroup = new THREE.Group();
  headGroup.position.set(0, 0.44, 0.15);

  const headBoxGeo = new THREE.BoxGeometry(0.46, 0.3, 0.26);
  const headBoxMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.6 });
  const headBox = new THREE.Mesh(headBoxGeo, headBoxMat);
  headGroup.add(headBox);

  oledTexture = new THREE.CanvasTexture(oledCanvas);
  const screenGeo = new THREE.PlaneGeometry(0.42, 0.25);
  const screenMat = new THREE.MeshBasicMaterial({ map: oledTexture });
  oledFaceMesh = new THREE.Mesh(screenGeo, screenMat);
  oledFaceMesh.position.set(0, 0, 0.135);
  headGroup.add(oledFaceMesh);

  const laserGeo = new THREE.CylinderGeometry(0.01, 0.01, 5.0, 8);
  laserGeo.translate(0, 2.5, 0);
  laserGeo.rotateX(Math.PI / 2);
  const laserMat = new THREE.MeshBasicMaterial({ color: 0xff0055, transparent: true, opacity: 0.75 });
  laserBeamMesh = new THREE.Mesh(laserGeo, laserMat);
  laserBeamMesh.position.set(0, 0.12, 0.14);
  laserBeamMesh.visible = false;
  headGroup.add(laserBeamMesh);

  headlightSpot = new THREE.PointLight(0xffffff, 1.4, 6.5);
  headlightSpot.position.set(0, 0.05, 0.35);
  headGroup.add(headlightSpot);

  roverGroup.add(headGroup);

  underglowLight = new THREE.PointLight(0x00f2fe, 2.2, 2.5);
  underglowLight.position.set(0, 0.08, 0);
  roverGroup.add(underglowLight);

  scene.add(roverGroup);

  window.addEventListener("resize", () => {
    if (!container || !renderer) return;
    camera.aspect = container.clientWidth / container.clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(container.clientWidth, container.clientHeight);
  });
}

function syncThreeScene() {
  if (!scene || !roverGroup) return;

  roverGroup.position.x += (robotState.x - roverGroup.position.x) * 0.25;
  roverGroup.position.z += (robotState.z - roverGroup.position.z) * 0.25;
  roverGroup.rotation.y = (robotState.heading * Math.PI) / 180;

  headGroup.rotation.y = (-robotState.head_pan * Math.PI) / 180;
  headGroup.rotation.x = (-robotState.head_tilt * Math.PI) / 180;

  if (oledTexture) oledTexture.needsUpdate = true;

  leftWheels.forEach((w) => (w.rotation.x += (robotState.speed_left / 100) * 0.25));
  rightWheels.forEach((w) => (w.rotation.x += (robotState.speed_right / 100) * 0.25));

  underglowLight.color.set(robotState.underglow_color || "#00f2fe");
  headlightSpot.intensity = robotState.headlight ? 1.5 : 0.0;
  laserBeamMesh.visible = !!robotState.laser_turret;

  const obsList = robotState.obstacles || [];
  obsList.forEach((obs) => {
    if (!obstacleMeshes[obs.id]) {
      const geo = new THREE.CylinderGeometry(obs.r, obs.r, 1.1, 20);
      const mat = new THREE.MeshStandardMaterial({
        color: obs.color || "#00f2fe",
        metalness: 0.4,
        roughness: 0.3,
      });
      const mesh = new THREE.Mesh(geo, mat);
      mesh.position.set(obs.x, 0.55, obs.z);
      const wire = new THREE.LineSegments(
        new THREE.EdgesGeometry(geo),
        new THREE.LineBasicMaterial({ color: 0xffffff })
      );
      mesh.add(wire);
      scene.add(mesh);
      obstacleMeshes[obs.id] = mesh;
    } else {
      obstacleMeshes[obs.id].position.set(obs.x, 0.55, obs.z);
    }
  });

  const rx = roverGroup.position.x;
  const rz = roverGroup.position.z;
  const rad = roverGroup.rotation.y;

  if (cameraMode === "CHASE") {
    const camX = rx - Math.sin(rad) * 2.5;
    const camZ = rz - Math.cos(rad) * 2.5;
    camera.position.lerp(new THREE.Vector3(camX, 1.45, camZ), 0.15);
    camera.lookAt(rx + Math.sin(rad) * 1.2, 0.45, rz + Math.cos(rad) * 1.2);
  } else if (cameraMode === "FPV") {
    const totalYaw = rad + headGroup.rotation.y;
    const pitch = headGroup.rotation.x;
    camera.position.set(rx + Math.sin(rad) * 0.28, 0.52, rz + Math.cos(rad) * 0.28);
    camera.lookAt(
      rx + Math.sin(totalYaw) * 4.0,
      0.52 - Math.sin(pitch) * 2.5,
      rz + Math.cos(totalYaw) * 4.0
    );
  } else if (cameraMode === "ORBIT") {
    orbitAngle += 0.003;
    camera.position.set(Math.sin(orbitAngle) * 10.5, 8.5, Math.cos(orbitAngle) * 10.5);
    camera.lookAt(0, 0, 0);
  }

  renderer.render(scene, camera);
}

function animationLoop(now) {
  renderOledFace(now);
  renderLidarRadar();
  syncThreeScene(now);
  requestAnimationFrame(animationLoop);
}

function setupControls() {
  document.querySelectorAll(".nav-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".nav-tab").forEach((t) => t.classList.remove("active"));
      document.querySelectorAll(".tab-view").forEach((v) => v.classList.remove("active"));
      tab.classList.add("active");
      document.getElementById(`tab-${tab.dataset.tab}`).classList.add("active");
    });
  });

  document.querySelectorAll(".emo-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      sendCommand({ action: "emotion", emotion: btn.dataset.emo });
    });
  });

  document.getElementById("btn-send-oled").addEventListener("click", () => {
    const txt = document.getElementById("custom-oled-input").value.trim();
    if (txt) {
      sendCommand({ action: "oled", text: txt });
      document.getElementById("custom-oled-input").value = "";
    }
  });

  document.querySelectorAll(".hud-cam-btn[data-cam]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".hud-cam-btn[data-cam]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      cameraMode = btn.dataset.cam;
      document
        .getElementById("fpv-reticle")
        .classList.toggle("hidden", cameraMode !== "FPV");
    });
  });

  document.getElementById("btn-spawn-obs").addEventListener("click", () => {
    sendCommand({ action: "add_obstacle" });
  });

  document.getElementById("btn-reset-pose").addEventListener("click", () => {
    sendCommand({ action: "reset_pose" });
  });

  document.querySelectorAll(".mode-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      sendCommand({ action: "mode", mode: btn.dataset.mode });
    });
  });

  const joyBase = document.getElementById("joystick-base");
  const joyStick = document.getElementById("joystick-stick");
  let draggingJoy = false;
  let lastDriveSent = 0;

  const updateJoystick = (clientX, clientY) => {
    const rect = joyBase.getBoundingClientRect();
    const cx = rect.left + rect.width / 2;
    const cy = rect.top + rect.height / 2;
    const maxR = rect.width / 2 - 24;

    let dx = clientX - cx;
    let dy = clientY - cy;
    const dist = Math.hypot(dx, dy);
    if (dist > maxR) {
      dx = (dx / dist) * maxR;
      dy = (dy / dist) * maxR;
    }
    joyStick.style.transform = `translate(${dx}px, ${dy}px)`;

    const normX = dx / maxR;
    const normY = -dy / maxR;

    const left = Math.max(-100, Math.min(100, (normY + normX * 0.75) * 100));
    const right = Math.max(-100, Math.min(100, (normY - normX * 0.75) * 100));

    const now = performance.now();
    if (now - lastDriveSent > 70) {
      lastDriveSent = now;
      sendCommand({ action: "drive", left: Math.round(left), right: Math.round(right) });
    }
  };

  const resetJoystick = () => {
    if (!draggingJoy) return;
    draggingJoy = false;
    joyStick.style.transform = `translate(0px, 0px)`;
    sendCommand({ action: "stop" });
  };

  joyBase.addEventListener("pointerdown", (e) => {
    draggingJoy = true;
    joyBase.setPointerCapture(e.pointerId);
    updateJoystick(e.clientX, e.clientY);
  });
  joyBase.addEventListener("pointermove", (e) => {
    if (draggingJoy) updateJoystick(e.clientX, e.clientY);
  });
  joyBase.addEventListener("pointerup", resetJoystick);
  joyBase.addEventListener("pointercancel", resetJoystick);

  const driveMap = {
    forward: [75, 75],
    backward: [-65, -65],
    left: [-60, 60],
    right: [60, -60],
  };

  document.querySelectorAll(".dpad-btn[data-drive]").forEach((btn) => {
    const dir = btn.dataset.drive;
    const [l, r] = driveMap[dir];
    btn.addEventListener("pointerdown", () => sendCommand({ action: "drive", left: l, right: r }));
    btn.addEventListener("pointerup", () => sendCommand({ action: "stop" }));
    btn.addEventListener("pointerleave", () => sendCommand({ action: "stop" }));
  });

  document.getElementById("btn-emergency-stop").addEventListener("click", () => {
    sendCommand({ action: "stop" });
  });

  const activeKeys = new Set();
  window.addEventListener("keydown", (e) => {
    if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) return;
    const k = e.key.toLowerCase();
    if (["w", "a", "s", "d", " "].includes(k)) {
      if (k === " ") {
        e.preventDefault();
        sendCommand({ action: "stop" });
        return;
      }
      if (!activeKeys.has(k)) {
        activeKeys.add(k);
        if (k === "w") sendCommand({ action: "drive", left: 75, right: 75 });
        if (k === "s") sendCommand({ action: "drive", left: -65, right: -65 });
        if (k === "a") sendCommand({ action: "drive", left: -60, right: 60 });
        if (k === "d") sendCommand({ action: "drive", left: 60, right: -60 });
      }
    }
  });

  window.addEventListener("keyup", (e) => {
    const k = e.key.toLowerCase();
    if (activeKeys.has(k)) {
      activeKeys.delete(k);
      if (activeKeys.size === 0) sendCommand({ action: "stop" });
    }
  });

  const panSlider = document.getElementById("slider-pan");
  const tiltSlider = document.getElementById("slider-tilt");
  panSlider.addEventListener("input", () => {
    sendCommand({ action: "head", pan: Number(panSlider.value), tilt: Number(tiltSlider.value) });
  });
  tiltSlider.addEventListener("input", () => {
    sendCommand({ action: "head", pan: Number(panSlider.value), tilt: Number(tiltSlider.value) });
  });
  document.getElementById("btn-center-head").addEventListener("click", () => {
    panSlider.value = 0;
    tiltSlider.value = 5;
    sendCommand({ action: "head", pan: 0, tilt: 5 });
  });

  document.getElementById("toggle-headlight").addEventListener("click", () => {
    sendCommand({ action: "peripherals", headlight: !robotState.headlight });
  });
  document.getElementById("toggle-laser").addEventListener("click", () => {
    sendCommand({ action: "peripherals", laser_turret: !robotState.laser_turret });
  });
  document.querySelectorAll(".swatch").forEach((sw) => {
    sw.addEventListener("click", () => {
      document.querySelectorAll(".swatch").forEach((s) => s.classList.remove("active"));
      sw.classList.add("active");
      sendCommand({ action: "peripherals", underglow_color: sw.dataset.color });
      sendCommand({ action: "emotion", emotion: robotState.emotion, eye_color: sw.dataset.color });
    });
  });

  const aiForm = document.getElementById("ai-command-form");
  const aiInput = document.getElementById("ai-command-input");
  const chatFeed = document.getElementById("ai-chat-feed");

  const submitAICommand = async (text) => {
    if (!text.trim()) return;
    appendChatBubble("YOU", text, "user");
    aiInput.value = "";
    try {
      const res = await fetch("/api/ai/command", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      const data = await res.json();
      if (data.ok) {
        robotState = data.state;
        updateUIFromState();
        appendChatBubble("A.E.G.I.S. ROVER", data.reply, "assistant");
        speakRobotReply(data.reply);
      }
    } catch (err) {
      appendChatBubble("SYSTEM", "เกิดข้อผิดพลาดในการส่งคำสั่ง AI", "assistant");
    }
  };

  aiForm.addEventListener("submit", (e) => {
    e.preventDefault();
    submitAICommand(aiInput.value);
  });

  document.querySelectorAll(".chip-btn").forEach((chip) => {
    chip.addEventListener("click", () => submitAICommand(chip.dataset.prompt));
  });

  function appendChatBubble(sender, text, role) {
    const div = document.createElement("div");
    div.className = `chat-bubble ${role}`;
    div.innerHTML = `<span class="bubble-sender">${sender}</span><p>${text}</p>`;
    chatFeed.appendChild(div);
    chatFeed.scrollTop = chatFeed.scrollHeight;
  }

  function speakRobotReply(text) {
    if (!voiceEnabled || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = "th-TH";
    utter.rate = 1.08;
    utter.pitch = 1.1;
    window.speechSynthesis.speak(utter);
  }

  const micBtn = document.getElementById("btn-voice-mic");
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SpeechRec) {
    const recognition = new SpeechRec();
    recognition.lang = "th-TH";
    recognition.interimResults = false;
    recognition.onstart = () => micBtn.classList.add("listening");
    recognition.onend = () => micBtn.classList.remove("listening");
    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      aiInput.value = transcript;
      submitAICommand(transcript);
    };
    micBtn.addEventListener("click", () => recognition.start());
  } else {
    micBtn.addEventListener("click", () => {
      alert("เบราว์เซอร์นี้ไม่รองรับการสั่งงานด้วยเสียง กรุณาพิมพ์ในช่องแชทแทนครับ");
    });
  }
}

async function loadHardwareAndSettings() {
  try {
    const res = await fetch("/api/hardware");
    const data = await res.json();
    if (!data.ok) return;

    const bomContainer = document.getElementById("bom-container");
    bomContainer.innerHTML = data.bom
      .map(
        (cat) => `
      <div class="bom-cat-block">
        <div class="bom-cat-title">${cat.category}</div>
        ${cat.items
          .map(
            (item) => `
          <div class="bom-item">
            <div>
              <div class="bom-item-name">${item.name}</div>
              <div class="bom-item-role">${item.role}</div>
            </div>
            <div class="bom-price">${item.price_thb}</div>
          </div>
        `
          )
          .join("")}
      </div>
    `
      )
      .join("");

    document.getElementById("firmware-code-block").textContent = data.firmware;

    const s = data.settings || {};
    document.getElementById("set-openai-key").value = s.openai_api_key || "";
    document.getElementById("set-wifi-ssid").value = s.wifi_ssid || "YOUR_WIFI_SSID";
    document.getElementById("set-wifi-pass").value = s.wifi_password || "YOUR_WIFI_PASSWORD";
    document.getElementById("set-server-ip").value = s.server_ip || "192.168.1.100";
    document.getElementById("set-voice-enabled").value = s.voice_enabled || "true";
    voiceEnabled = s.voice_enabled !== "false";
  } catch (e) {
    console.warn("Failed to load hardware info:", e);
  }

  document.getElementById("btn-copy-firmware").addEventListener("click", () => {
    const code = document.getElementById("firmware-code-block").textContent;
    navigator.clipboard.writeText(code);
    const btn = document.getElementById("btn-copy-firmware");
    btn.textContent = "✅ คัดลอกโค้ดเรียบร้อย!";
    setTimeout(() => (btn.textContent = "📋 คัดลอกโค้ด ESP32"), 2000);
  });

  const btnSim = document.getElementById("btn-mode-sim");
  const btnHw = document.getElementById("btn-mode-hw");
  btnSim.addEventListener("click", () => {
    btnSim.classList.add("active");
    btnHw.classList.remove("active");
    sendCommand({ action: "set_connection_type", connection_type: "VIRTUAL_SIMULATOR" });
  });
  btnHw.addEventListener("click", () => {
    btnHw.classList.add("active");
    btnSim.classList.remove("active");
    sendCommand({ action: "set_connection_type", connection_type: "ESP32_HARDWARE" });
  });

  document.getElementById("settings-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      openai_api_key: document.getElementById("set-openai-key").value.trim(),
      wifi_ssid: document.getElementById("set-wifi-ssid").value.trim(),
      wifi_password: document.getElementById("set-wifi-pass").value.trim(),
      server_ip: document.getElementById("set-server-ip").value.trim(),
      voice_enabled: document.getElementById("set-voice-enabled").value,
    };
    voiceEnabled = payload.voice_enabled !== "false";
    const res = await fetch("/api/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (data.ok) {
      document.getElementById("firmware-code-block").textContent = data.firmware;
      const msg = document.getElementById("settings-save-msg");
      msg.textContent = "✅ บันทึกการตั้งค่าและอัปเดตโค้ด ESP32 เรียบร้อย!";
      setTimeout(() => (msg.textContent = ""), 3000);
    }
  });
}

window.addEventListener("DOMContentLoaded", () => {
  initThreeTwin();
  setupControls();
  loadHardwareAndSettings();
  pollTelemetry();
  pollLogs();
  setInterval(pollTelemetry, 120);
  setInterval(pollLogs, 2500);
  requestAnimationFrame(animationLoop);
});
