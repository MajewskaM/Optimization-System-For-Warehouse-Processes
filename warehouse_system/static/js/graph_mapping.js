import { getCookie } from "./get_cookie.js";

const warehouse = document.getElementById("warehouse");
const edgesSvg = document.getElementById("edges");
const warehouseImg = document.getElementById("warehouse-img");
const autoPlaceBtn = document.getElementById("auto-place-btn");
const scaleRange = document.getElementById("scale-range");
const scaleValue = document.getElementById("scale-value");

let mapping = {};
let nodesData = JSON.parse(document.getElementById("nodes-data").textContent);

let nodes = nodesData
let currentScale = parseFloat(localStorage.getItem("warehouse-scale")) || 1;

let saveUrlPath = String(warehouse.dataset.saveUrlPath);
let additionalSlotsPlaced = localStorage.getItem("additionalSlotsPlaced") === "true";
if (localStorage.getItem("additionalSlotsPlaced") === "true") {
    autoPlaceBtn.disabled = true;
} else {
    autoPlaceBtn.disabled = false;
}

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

// function used to draw edges of displayed nodes
// based on connections save in mapping
function drawEdges() {
    // clearing existing lines
    edgesSvg.innerHTML = "";
    
    Object.keys(mapping).forEach(id => {
        mapping[id].connections.forEach(c => {
            if (!(c in mapping)) return;
            addLine(mapping[id], mapping[c]);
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
        
        if (entrance) addLine(entrance, slots[0]);
        for (let i=0; i<slots.length-1; i++) {
            addLine(slots[i], slots[i+1]);
        }
    });

    // helper function to add a line between two nodes
    function addLine(n1, n2){
        const line = document.createElementNS("http://www.w3.org/2000/svg","line");
        line.setAttribute("x1", n1.x * warehouseImg.clientWidth);
        line.setAttribute("y1", n1.y * warehouseImg.clientHeight);
        line.setAttribute("x2", n2.x * warehouseImg.clientWidth);
        line.setAttribute("y2", n2.y * warehouseImg.clientHeight);
        line.setAttribute("stroke","black");
        line.setAttribute("stroke-width","2.5");
        edgesSvg.appendChild(line);
    }
}

// add intermediate aisle slots automatically 
// put them between first and last slot in an aisle, with equal disatnces
function placeRemainingSlots() {
    additionalSlotsPlaced = true;
    localStorage.setItem("additionalSlotsPlaced", "true");
    autoPlaceBtn.disabled = true;

    const aisles = {};

    Object.entries(nodes).forEach(([id, d]) => {
        aisles[d.aisle] = aisles[d.aisle] || { connections: {} };

        // determine the fist/last slot and entrance for each aisle
        if (d.type === "aisle_slot") {
            const maxSlot = Math.max(
                ...Object.values(nodes).filter(nd => nd.type === "aisle_slot" && nd.aisle === d.aisle)
                    .map(nd => nd.slot)
            );
            if (d.slot === maxSlot)
                aisles[d.aisle].maxSlot = { id, ...mapping[id] };
            if (d.slot === 1)
                aisles[d.aisle].slot1 = { id, ...mapping[id] };
        }
        if (d.type === "aisle_entrance") {
            aisles[d.aisle].entrance = { id, ...mapping[id] };
        }
        // copy connections
        aisles[d.aisle].connections[id] = [...nodes[id].connections];
    });

    // insert evenly spaced intermediate slots for each aisle
    Object.keys(aisles).forEach(a => {
        const info = aisles[a];

        const numIntermediate = info.maxSlot - 2;
        if (numIntermediate < 1) return;

        // calculate incrementing offset between last and first slot
        const dx = (info.maxSlot.x - info.slot1.x) / (numIntermediate + 1);
        const dy = (info.maxSlot.y - info.slot1.y) / (numIntermediate + 1);

        // create each intermediate slot node
        for (let i = 1; i <= numIntermediate; i++) {
            const slotNumber = i + 1;
            // id must compile with graph namings
            const id = `AISLE:${a}:SLOT${slotNumber}`;

            const newNode = {
                x: info.slot1.x + dx*i,
                y: info.slot1.y + dy*i,
                type: "aisle_slot",
                connections: aisles[a].connections?.[id] ? [...aisles[a].connections[id]] : [],
                aisle: a,
                slot: slotNumber
            };

            mapping[id] = newNode;
            nodes[id]   = { ...newNode, connections: [...newNode.connections] };
            createNode(id, newNode);
        }
    });

    // redraw new edges
    drawEdges();
    // save new mapping to file
    saveMapping();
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
            additionalSlotsPlaced: additionalSlotsPlaced,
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
    const n = nodes[id];
    // ignore package nodes
    if (n.type === "package_position") return;

    // for each aisle select its first or max slot
    // this will help with later to establish positions of other slot nodes
    if (n.type === "aisle_slot") {
        const maxSlot = Math.max(
            ...Object.values(nodes)
                .filter(nd => nd.type === "aisle_slot" && nd.aisle === n.aisle)
                .map(nd => nd.slot)
        );
        if (!additionalSlotsPlaced && n.slot !== 1 && n.slot !== maxSlot) return;
    }

    // save it to mapping dict
    mapping[id] = { ...n, connections: [...n.connections] };
    createNode(id, mapping[id]);
});

// initial render of edges
drawEdges();

// buttons setting
// trigger 'placeRemainingSlots' adding remaining slots
autoPlaceBtn.addEventListener("click", placeRemainingSlots);

// reset the 'additional slots placed' flag when user resets mapping
document.getElementById("reset-form").addEventListener("submit", () => {
    localStorage.removeItem("additionalSlotsPlaced");
    autoPlaceBtn.disabled = false;
});
