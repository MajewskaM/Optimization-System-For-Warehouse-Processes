import { getCookie } from "./get_cookie.js";

const warehouse = document.getElementById("warehouse");
const edgesSvg = document.getElementById("edges");
const warehouseImg = document.getElementById("warehouse-img");

let mapping = {};
// parse raw node data in .json format
let nodes = JSON.parse(document.getElementById("nodes-data").textContent);
let saveUrlPath = "";

// if banner exists use given data attributes
if (warehouse) {
    saveUrlPath = String(warehouse.dataset.saveUrlPath) || saveUrlPath;
}

// Create nodes (only aisle slot PR1, aisle entrances, pallet nodes)
Object.keys(nodes).forEach(nodeId => {
    const nodeData = nodes[nodeId];

	// Skip rendering for slots > 1, and all package_position nodes
    if ((nodeData.type === "aisle_slot" && nodeData.slot > 1) || nodeData.type === "package_position") {
        return;
    }

	// Process of drawing, visualizing and "placing" the graph
    const div = document.createElement("div");
    div.classList.add("node");

	// Place node on a given position
    div.style.left = nodeData.x + "px";
    div.style.top = nodeData.y + "px";

	// Add colors for different nodes
    const colorMap = {
        "aisle_slot": "blue",
        "aisle_entrance": "orange",
        "pallet_drop": "red",
        "pallet_take": "green"
    };
    div.style.background = colorMap[nodeData.type];

	// Add label to the node
    div.title = nodeId;

    warehouse.appendChild(div);
    nodeData.element = div;

    mapping[nodeId] = {
        x: nodeData.x,
        y: nodeData.y,
        type: nodeData.type,
        connections: nodeData.connections,
        aisle: nodeData.aisle,
        slot: nodeData.slot
    };

    // Allow movement of nodes by dragging
    div.onmousedown = function(clickEvent) {
		// change cursor
		div.classList.add("dragging");
        // set start position on x, y axis
		const startX = clickEvent.pageX;
        const startY = clickEvent.pageY;
        const startPosition = { x: parseInt(div.style.left), y: parseInt(div.style.top) };

        function onMouseMove(mouseMove) {
            // track changes on x, y axis
			const deltaX = mouseMove.pageX - startX;
            const deltaY = mouseMove.pageY - startY;
			const changeX = startPosition.x + deltaX
			const changeY = startPosition.y + deltaY

			// change node position
            div.style.left = changeX + "px";
            div.style.top = changeY + "px";

			// also update the mapping
            mapping[nodeId].x = changeX;
            mapping[nodeId].y = changeY;
			
			// update edge visualizations
            drawEdges();
        }

		// After movement and node "drop" auto-save mapping
        function onMouseUp() {
			document.removeEventListener("mousemove", onMouseMove);
			document.removeEventListener("mouseup", onMouseUp);
			// change cursor
			div.classList.remove("dragging");
			saveMapping();
		}

        document.addEventListener("mousemove", onMouseMove);
		document.addEventListener("mouseup", onMouseUp);

    };
});

// Draw edges between displayed nodes, use updated values from mapping variable
function drawEdges() {
    // Reset current edges
	edgesSvg.innerHTML = "";

    Object.keys(mapping).forEach(nodeId => {
        const node = mapping[nodeId];
        const nodeX1 = node.x;
        const nodeY1 = node.y;
        
		node.connections.forEach(conn => {
			// skip connections to nodes not defined explicitly in mapping
            if (!(conn in mapping)) return;
            const nodeX2 = mapping[conn].x;
            const nodeY2 = mapping[conn].y;
			// TODO: line attributes to be set
            const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
            line.setAttribute("x1", nodeX1);
            line.setAttribute("y1", nodeY1);
            line.setAttribute("x2", nodeX2);
            line.setAttribute("y2", nodeY2);
            line.setAttribute("stroke", "black");
            line.setAttribute("stroke-width", "2.5");
			// add line to svg displayed on a page
            edgesSvg.appendChild(line);
        });
    });
}

drawEdges();

// Save mapping by POST request 
// TODO: generate hidden slots automatically
function saveMapping() {
	// TODO: img size to be scaled, width height values could be taken from config, now they are hard set in css
    const imgWidth = warehouseImg.clientWidth;
    const imgHeight = warehouseImg.clientHeight;

    const relativeMapping = {};

    Object.keys(nodes).forEach(nodeId => {
        const nodeData = nodes[nodeId];

        if (nodeData.type === "aisle_slot") {
            if (nodeData.slot === 1) {
                // Use actual mapped slot and create relative mapping on a photo
                const node = mapping[nodeId];
                relativeMapping[nodeId] = {
                    x: node.x / imgWidth,
                    y: node.y / imgHeight,
                    type: node.type,
                    connections: node.connections,
                    aisle: node.aisle,
                    slot: 1
                };

                // TODO: Place PR2...PRn automatically in line with entrance and PR1
            }
        } else {
            // Non-slot nodes (entrance, pallet)
            if (mapping[nodeId]) {
                const node = mapping[nodeId];
                relativeMapping[nodeId] = {
                    x: node.x / imgWidth,
                    y: node.y / imgHeight,
                    type: node.type,
                    connections: node.connections
                };
            }
        }
    });

    fetch(saveUrlPath, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": getCookie("csrftoken")
        },
        body: JSON.stringify({ 
            mapping: relativeMapping
		})
    });
}