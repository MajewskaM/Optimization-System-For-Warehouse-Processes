import { getCookie } from "./get_cookie.js";
import { addLine } from "./warehouse_draw_utils.js";

const warehouse = document.getElementById("warehouse");
const warehouseImg = document.getElementById("warehouse-img");
const toggleBtn = document.getElementById("toggle-annotations");

// svg related to graph
const edgesSvg = document.getElementById("edges");
const edgeLabelsSvg = document.getElementById("edge-labels");

// data related to graph nodes
const nodes = JSON.parse(document.getElementById("nodes-data").textContent);
const edgeWeights = JSON.parse(document.getElementById("edge-weights-data").textContent);

// path used to send "save" requests to the backend
let saveUrlPath = String(warehouse.dataset.saveUrlPath);

// remember the state of toogle button
let showEdgeLabels = localStorage.getItem("showEdgeLabels") === "true";

// apply the stored preference
edgeLabelsSvg.style.display = showEdgeLabels ? "block" : "none";
toggleBtn.textContent = showEdgeLabels ? "Hide Edges Weights" : "Show Edges Weights";

// data related to set scale
let currentScale = parseFloat(localStorage.getItem("warehouse-scale")) || 1;
const scaleRange = document.getElementById("scale-range");
const scaleValue = document.getElementById("scale-value");

let mapping = {};

// funciton used to apply current scale to the warehouse plan image
function applyScale(scale) {
    currentScale = parseFloat(scale);
    warehouse.style.transform = `scale(${currentScale})`;

    // update current scale annotations
    scaleRange.value = currentScale;
    scaleValue.textContent = currentScale.toFixed(1) + "x";
    localStorage.setItem("warehouse-scale", currentScale);
}

// function used to create nodes
// making it available to "drag and drop" them (each change sending save request)
function createNode(nodeId, nodeData) {
    const div = document.createElement("div");
    div.classList.add("node");

    // convert relative x,y coordinates
    const x_rel = nodeData.x * warehouseImg.clientWidth;
    const y_rel = nodeData.y * warehouseImg.clientHeight;
    div.style.left = x_rel + "px";
    div.style.top  = y_rel + "px";

    // color map for different node types
    const colorMap = {
        "aisle_slot": "blue",
        "aisle_entrance": "orange",
        "pallet_drop": "red",
        "pallet_take": "green"
    };
    div.style.background = colorMap[nodeData.type];
    div.title = nodeId;

    // logic for "drag and drop" of nodes
    div.onmousedown = e => {
        e.preventDefault();
        div.classList.add("dragging");
        const startX = e.pageX;
        const startY = e.pageY;
        const startPos = {
            x: parseInt(div.style.left),
            y: parseInt(div.style.top)
        };

        function onMove(ev) {
            const dx = (ev.pageX - startX) / currentScale;
            const dy = (ev.pageY - startY) / currentScale;
            const nx = startPos.x + dx;
            const ny = startPos.y + dy;
            div.style.left = nx + "px";
            div.style.top  = ny + "px";

            // store mapping as relative coordinates
            mapping[nodeId].x = nx / warehouseImg.clientWidth;
            mapping[nodeId].y = ny / warehouseImg.clientHeight;

            drawEdges();
        }

        function onUp() {
            document.removeEventListener("mousemove", onMove);
            document.removeEventListener("mouseup", onUp);
            div.classList.remove("dragging");
            saveMapping();
        }

        document.addEventListener("mousemove", onMove);
        document.addEventListener("mouseup", onUp);
    };

    warehouse.appendChild(div);
    nodeData.element = div;
}

function addEdgeLabel(svg, nodeA, nodeB, label) {
    const x1 = nodeA.x * warehouseImg.clientWidth;
    const y1 = nodeA.y * warehouseImg.clientHeight;
    const x2 = nodeB.x * warehouseImg.clientWidth;
    const y2 = nodeB.y * warehouseImg.clientHeight;

    const midX = (x1 + x2) / 2;
    const midY = (y1 + y2) / 2;

    const text = document.createElementNS("http://www.w3.org/2000/svg", "text");
    text.setAttribute("x", midX);
    text.setAttribute("y", midY);
    text.setAttribute("text-anchor", "middle");
    text.setAttribute("dominant-baseline", "middle");
    text.setAttribute("fill", "black");
    text.setAttribute("font-size", "12px");
    text.textContent = label;
    svg.appendChild(text);
}


// function used to draw edges of displayed nodes
// based on connections save in mapping
function drawEdges() {
    // clearing existing lines
    edgesSvg.innerHTML = "";
    edgeLabelsSvg.innerHTML = "";
    
    // remember which undirected edges already have a label (for bidirectional edges)
    const labeledPairs = new Set();

    Object.keys(mapping).forEach(id => {
        mapping[id].connections.forEach(c => {
            if (!(c in mapping)) return;
            addLine(edgesSvg, mapping[id], mapping[c], warehouseImg);

            // lookup weight if present
            const key = `${id}||${c}`;
            const key_rev = `${c}||${id}`;
            const weight = edgeWeights[key];

            // draw label only if weight exists AND we haven't labeled the reverse yet
            if (weight !== undefined && !labeledPairs.has(key_rev)) {
                labeledPairs.add(key);
                addEdgeLabel(edgeLabelsSvg, mapping[id], mapping[c], weight.toFixed(1));
            }
        });
    });

    // draw aisle slot edges 
    // used especially when we need to connect first slot node with the last one, at the initial mapping stage
    // before all slot nodes are generated placeRemainingSlots
    const aisles = {};
    Object.values(mapping).forEach(n => {
        if (n.type === "aisle_slot") {
            aisles[n.aisle] = aisles[n.aisle] || [];
            // create an array for each aisle and push its slot nodes
            aisles[n.aisle].push({ slot: n.slot, n });
        }
    });

    // draw edges for each aisle
    Object.keys(aisles).forEach(a => {
        // sort slots so they connect in order
        const slots = aisles[a].sort((a,b)=>a.slot-b.slot).map(s=>s.n);
        if (slots.length < 1) return;

        // find entrance node for this aisle and draw line to connect it with first slot
        const entrance = Object.values(mapping).find(x => x.type === "aisle_entrance" && x.aisle === a);
        
        if (entrance) addLine(edgesSvg, entrance, slots[0], warehouseImg);
        for (let i=0; i<slots.length-1; i++) {
            addLine(edgesSvg, slots[i], slots[i+1], warehouseImg);

            // lookup weight if present
            const key = `${i}||${i+1}`;
            const key_rev = `${i}||${i+1}`;
            const weight = edgeWeights[key];
            
            // draw label only if weight exists AND we haven't labeled the reverse yet
            if (weight !== undefined && !labeledPairs.has(key_rev)) {
                labeledPairs.add(key);
                addEdgeLabel(edgeLabelsSvg, mapping[i], mapping[i+1], weight.toFixed(1));
            }

        }
    });

}

// function used to save current mapping
// sending POST request to django backend view
function saveMapping() {
    const rel = {};
    Object.keys(mapping).forEach(id => {
        const n = mapping[id];
        rel[id] = {
            x: n.x,
            y: n.y,
            type: n.type,
            connections: n.connections,
            aisle: n.aisle,
            slot: n.slot
        };
    });

    fetch(saveUrlPath, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": getCookie("csrftoken")
        },
        body: JSON.stringify({
            mapping: rel,
            edgeWeights: edgeWeights,
            scale: currentScale
        })
    });
}

// when changed - apply scale to the warehouse plan, save it to mapping
scaleRange.addEventListener("input", event => {
    applyScale(event.target.value);
    saveMapping();
});

// apply initial scale
applyScale(currentScale);

// filter selected nodes in a graph and create nodes
Object.keys(nodes).forEach(id => {
    const node = nodes[id];

    // save it to mapping dict
    mapping[id] = { ...node, connections: [...node.connections] };
    createNode(id, mapping[id]);
});

// initial render of edges
drawEdges();

toggleBtn.addEventListener("click", () => {
    const hidden = edgeLabelsSvg.style.display === "none";
    edgeLabelsSvg.style.display = hidden ? "block" : "none";
    toggleBtn.textContent = hidden ? "Hide Edges Weights" : "Show Edges Weights";
    // save the current state (to preserve it after refresh)
    localStorage.setItem("showEdgeLabels", hidden);
});
