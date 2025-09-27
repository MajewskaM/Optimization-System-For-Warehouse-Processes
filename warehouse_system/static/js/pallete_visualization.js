import * as THREE from 'https://unpkg.com/three@0.152.0/build/three.module.js';
import { OrbitControls } from 'https://unpkg.com/three@0.152.0/examples/jsm/controls/OrbitControls.js';

const palletView = document.getElementById('pallet-view');

let boxes = [];
try {
    boxes = JSON.parse(palletView.dataset.boxes);
} catch (e) {
    console.error("Failed to parse boxes JSON:", e);
}

let PALLET_DIMS = [];
try {
    PALLET_DIMS = JSON.parse(palletView.dataset.palletDims);
} catch(e) {
    console.error("Failed to parse PALLET_DIMS:", e);
}

let boxMeshes = [];

const scene = new THREE.Scene();
scene.background = new THREE.Color(0xf0f0f0);
const camera = new THREE.PerspectiveCamera(50, palletView.clientWidth / palletView.clientHeight, 0.1, 1000);
camera.position.set(2, 2, 2);

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setSize(palletView.clientWidth, palletView.clientHeight);
palletView.appendChild(renderer.domElement);

const controls = new OrbitControls(camera, renderer.domElement);
controls.update();

const light = new THREE.DirectionalLight(0xffffff, 1);
light.position.set(5, 5, 5);
scene.add(light);

const [length, width, height] = PALLET_DIMS;
const palletGeometry = new THREE.BoxGeometry(length, width, height);
const palletMaterial = new THREE.MeshBasicMaterial({ color: 0x999999, wireframe: true });
const palletMesh = new THREE.Mesh(palletGeometry, palletMaterial);

palletMesh.position.set(length/2, width/2, height/2);
scene.add(palletMesh);

function renderBox(box) {
    const geometry = new THREE.BoxGeometry(
        parseFloat(box.length),
        parseFloat(box.height),
        parseFloat(box.width)
    );

    const materialOptions = { color: box.color };
    if (box.opacity !== undefined) {
        materialOptions.transparent = true;
        materialOptions.opacity = parseFloat(box.opacity);
    }
    const material = new THREE.MeshLambertMaterial(materialOptions);

    const mesh = new THREE.Mesh(geometry, material);
    mesh.position.set(
        parseFloat(box.x) + parseFloat(box.length) / 2,
        parseFloat(box.z) + parseFloat(box.height) / 2,
        parseFloat(box.y) + parseFloat(box.width) / 2
    );

    scene.add(mesh);
    boxMeshes.push(mesh);

    if (box.border) {
        const borderColorMatch = box.border.match(/#([0-9a-fA-F]{3,6})/);
        const borderColor = borderColorMatch ? parseInt(borderColorMatch[1], 16) : 0x000000;

        const edges = new THREE.EdgesGeometry(geometry);
        const lineMaterial = new THREE.LineBasicMaterial({ color: borderColor });
        const line = new THREE.LineSegments(edges, lineMaterial);
        line.position.copy(mesh.position);
        scene.add(line);
        boxMeshes.push(line);
    }
}

function renderBoxes() {
    boxMeshes.forEach(mesh => scene.remove(mesh));
    boxMeshes = [];
    boxes.forEach(renderBox);
}

function animate() {
    requestAnimationFrame(animate);
    controls.update();
    renderer.render(scene, camera);
}
animate();

renderBoxes();
