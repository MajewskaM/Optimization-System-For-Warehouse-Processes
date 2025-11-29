import { addLine, addNode } from "./warehouse_draw_utils.js";

const warehouse = document.getElementById("warehouse");
const warehouseImg = document.getElementById("warehouse-img");
const toggleBtn = document.getElementById("toggle-annotations");

// svgs related to graph
const edgesSvg = document.getElementById("edges");
const nodesSvg = document.getElementById("nodes");
const infoSvg = document.getElementById("node-info");

// get graph related data
const mappingData = JSON.parse(document.getElementById("mapping-data").textContent);
const segmentData = JSON.parse(document.getElementById("segment-data").textContent);
const savedScale = parseFloat(document.getElementById("scale-data").textContent);

let startNode, endNode;

// draw all warehouse paths in grey
function drawBase() {
    Object.entries(mappingData).forEach(([id, n]) => {
        (n.connections || []).forEach(c => {
            if (mappingData[c]) addLine(edgesSvg, n, mappingData[c], warehouseImg, "rgba(0,0,0,0.3)", 2);
        });
    });
}

function extractSlot(segmentName) {
    const match = segmentName.match(/SLOT\d+/);
    return match ? match[0] : null;
}

// highlight segment to current package
function drawSegment() {
    startNode = null;
    endNode = null;

    const firstSlot = extractSlot(segmentData[0]);
    const lastSlot  = extractSlot(segmentData[segmentData.length - 1]);

    // check if first and the last nodes refer to the same slots
    // if so draw only one label
    if (firstSlot && lastSlot && firstSlot === lastSlot) {
        // show aisle node, but with package label
        const lastKey = segmentData[segmentData.length - 1];
        const node = mappingData[segmentData[segmentData.length - 2]];

        if (node) {
            addNode(nodesSvg, node, "red", 6, warehouseImg);
            console.log(lastKey)
            addAnnotation(node, lastKey);
        }

        return;
    }

    for (let i = 0; i < segmentData.length - 1; i++) {
        const n1 = mappingData[segmentData[i]];
        const n2 = mappingData[segmentData[i + 1]];
        if (n1 && n2) {
            addLine(edgesSvg, n1, n2, warehouseImg, "orange", 4);
            if (!startNode) startNode = n1
            endNode = n2
        }
    }
    // add start node and its annotation
    if (startNode) {
        addNode(nodesSvg, startNode, "green", 6, warehouseImg);
        // addAnnotation(startNode, "START");
    }

    // add end node and its annotation
    if (endNode) {
        addNode(nodesSvg, endNode, "red", 6, warehouseImg);
        addAnnotation(endNode, (segmentData[segmentData.length - 1]));
    }
}

// function to add text annotation under a node
function addAnnotation(node, text) {
    // split text into multiple lines
    const lines = text.split("\n");

    const fontSize = 14;
    const padding = 2;

    // create a group to hold rect and text elements
    const group = document.createElementNS("http://www.w3.org/2000/svg", "g");

    // calculate width and height of rect based on text length
    const width = Math.max(...lines.map(line => line.length * (fontSize * 0.58))) + padding * 2 + 2;
    const height = lines.length * fontSize + padding * 2;

    const imgW = warehouseImg.clientWidth;
    const imgH = warehouseImg.clientHeight;

    // initial center position
    let cx = node.x * imgW;
    let cy = node.y * imgH;

    // initial label placement
    let boxX = cx - width / 2;
    let boxY = cy + 8;

    // hard boundaries for labels (for labels that could be drawn outside cause of the nodes being close to the image end)
    if (boxX < 0) boxX = 0;
    if (boxY < 0) boxY = 0;
    if (boxX + width > imgW) boxX = imgW - width;
    if (boxY + height > imgH) boxY = imgH - height;

    // create white background rectangle
    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    rect.setAttribute("x", boxX);
    rect.setAttribute("y", boxY);
    rect.setAttribute("width", width);
    rect.setAttribute("height", height);
    rect.setAttribute("fill", "white");
    rect.setAttribute("stroke", "black");
    rect.setAttribute("stroke-width", 1);
    group.appendChild(rect);

    // create text element
    const annotation = document.createElementNS("http://www.w3.org/2000/svg", "text");
    annotation.setAttribute("x", boxX);
    annotation.setAttribute("y", boxY + fontSize);
    annotation.setAttribute("fill", "black");
    annotation.setAttribute("font-size", fontSize);
    annotation.setAttribute("font-family", "Arial, sans-serif");

    // add tspans for each line
    lines.forEach((line, i) => {
        const tspan = document.createElementNS("http://www.w3.org/2000/svg", "tspan");
        tspan.setAttribute("x", boxX + padding);
        tspan.setAttribute("dy", i === 0 ? 0 : fontSize);
        tspan.textContent = line;
        annotation.appendChild(tspan);
    });

    group.appendChild(annotation);
    infoSvg.appendChild(group);
}

function redraw() {
    // clearing existing lines, info, nodes
    edgesSvg.innerHTML = "";
    infoSvg.innerHTML = "";

    drawBase();
    drawSegment();
}

// transform base img to scale from mapping settings
warehouse.style.transform = `scale(${savedScale})`;

toggleBtn.addEventListener("click", () => {
    const hidden = infoSvg.style.display === "none";
    infoSvg.style.display = hidden ? "block" : "none";
    toggleBtn.textContent = hidden ? "Hide Annotations" : "Show Annotations";
});

// draw segments after img is ready
if (warehouseImg.complete) {
    redraw();
} else {
    warehouseImg.addEventListener("load", redraw);
}
