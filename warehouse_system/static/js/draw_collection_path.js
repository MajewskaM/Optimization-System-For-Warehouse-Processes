const warehouse = document.getElementById("warehouse");
const edgesSvg = document.getElementById("edges");
const warehouseImg = document.getElementById("warehouse-img");

// get graph related data
const mappingData = JSON.parse(document.getElementById("mapping-data").textContent);
const segmentData = JSON.parse(document.getElementById("segment-data").textContent);
const savedScale = parseFloat(document.getElementById("scale-data").textContent);

// transform base img to scale from mapping settings
warehouseImg.style.transform = `scale(${savedScale})`;

// function used to scale image realative coordinates accoring to savedScale
function px(coord, axis) {
    return coord * (axis === "x" ? warehouseImg.clientWidth : warehouseImg.clientHeight) * savedScale;
}

// function to draw a line between two points with given weight and color
function addLine(a, b, color, width) {
    const l = document.createElementNS("http://www.w3.org/2000/svg","line");
    l.setAttribute("x1", px(a.x, "x"));
    l.setAttribute("y1", px(a.y, "y"));
    l.setAttribute("x2", px(b.x, "x"));
    l.setAttribute("y2", px(b.y, "y"));
    l.setAttribute("stroke", color);
    l.setAttribute("stroke-width", width * savedScale);
    edgesSvg.appendChild(l);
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
        if (n1 && n2) addLine(n1, n2, "orange", 4);
    }
}

function redraw() {
    // clearing existing lines
    edgesSvg.innerHTML = "";
    drawBase();
    drawSegment();
}

// draw segments after img is ready
if (warehouseImg.complete) {
    redraw();
} else {
    warehouseImg.addEventListener("load", redraw);
}
