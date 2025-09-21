const warehouse = document.getElementById("warehouse");
const edgesSvg = document.getElementById("edges");
const infoSvg = document.getElementById("node-info");
const nodesSvg = document.getElementById("nodes");
const warehouseImg = document.getElementById("warehouse-img");
const toggleBtn = document.getElementById("toggle-annotations");

// get graph related data
const mappingData = JSON.parse(document.getElementById("mapping-data").textContent);
const segmentData = JSON.parse(document.getElementById("segment-data").textContent);
const savedScale = parseFloat(document.getElementById("scale-data").textContent);

let startNode, endNode;

// helper function to add a line between two nodes
function addLine(n1, n2, color = "black", width = "2.5"){
    const line = document.createElementNS("http://www.w3.org/2000/svg","line");
    line.setAttribute("x1", n1.x * warehouseImg.clientWidth);
    line.setAttribute("y1", n1.y * warehouseImg.clientHeight);
    line.setAttribute("x2", n2.x * warehouseImg.clientWidth);
    line.setAttribute("y2", n2.y * warehouseImg.clientHeight);
    line.setAttribute("stroke", color);
    line.setAttribute("stroke-width", width);
    edgesSvg.appendChild(line);
}

// mark target node
function addNode(node, color, radius = 6) {
    const circle = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    circle.setAttribute("cx", node.x * warehouseImg.clientWidth);
    circle.setAttribute("cy", node.y * warehouseImg.clientHeight);
    circle.setAttribute("r", radius);
    circle.setAttribute("fill", color);
    nodesSvg.appendChild(circle);
}

// draw all warehouse paths in grey
function drawBase() {
    Object.entries(mappingData).forEach(([id, n]) => {
        (n.connections || []).forEach(c => {
            if (mappingData[c]) addLine(n, mappingData[c], "rgba(0,0,0,0.3)", 2);
        });
    });
}

// highlight segment to current package
function drawSegment() {
    for (let i = 0; i < segmentData.length - 1; i++) {
        const n1 = mappingData[segmentData[i]];
        const n2 = mappingData[segmentData[i + 1]];
        if (n1 && n2) {
            addLine(n1, n2, "orange", 4);
            if (!startNode) startNode = n1
            endNode = n2
        }
    }
    // add start node and its annotation
    if (startNode) {
        addNode(startNode, "green", 6);
        addAnnotation(startNode, "START");
    }

    // add end node and its annotation
    if (endNode) {
        addNode(endNode, "red", 6);
        addAnnotation(endNode, "END\n" + (segmentData[segmentData.length - 1]));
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
    const width = Math.max(...lines.map(line => line.length * (fontSize * 0.6))) + padding * 2 + 2;
    const height = lines.length * fontSize + padding * 2;

    // calculate node center
    const cx = node.x * warehouseImg.clientWidth;
    const cy = node.y * warehouseImg.clientHeight;

    // create white background rectangle
    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    rect.setAttribute("x", cx - width / 2);
    rect.setAttribute("y", cy + 8); 
    rect.setAttribute("width", width);
    rect.setAttribute("height", height);
    rect.setAttribute("fill", "white");
    rect.setAttribute("stroke", "black");
    rect.setAttribute("stroke-width", 1);
    group.appendChild(rect);

    // create text element
    const annotation = document.createElementNS("http://www.w3.org/2000/svg", "text");
    annotation.setAttribute("x", cx - width / 2 + padding);
    annotation.setAttribute("y", cy + 6 + padding + fontSize);
    annotation.setAttribute("fill", "black");
    annotation.setAttribute("font-size", fontSize);
    annotation.setAttribute("font-family", "Arial, sans-serif");

    // add tspans for each line
    lines.forEach((line, i) => {
        const tspan = document.createElementNS("http://www.w3.org/2000/svg", "tspan");
        tspan.setAttribute("x", cx - width / 2 + padding);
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
    if (infoSvg.style.display === "none") {
        // show annotations
        infoSvg.style.display = "block";
        toggleBtn.textContent = "Hide Annotations";
    } else {
        // hide annotations
        infoSvg.style.display = "none";
        toggleBtn.textContent = "Show Annotations";
    }
});

// draw segments after img is ready
if (warehouseImg.complete) {
    redraw();
} else {
    warehouseImg.addEventListener("load", redraw);
}
