// helper function to add a line between two nodes
export function addLine(svg, n1, n2, img, color = "black", width = "2.5"){
    const line = document.createElementNS("http://www.w3.org/2000/svg","line");
    line.setAttribute("x1", n1.x * img.clientWidth);
    line.setAttribute("y1", n1.y * img.clientHeight);
    line.setAttribute("x2", n2.x * img.clientWidth);
    line.setAttribute("y2", n2.y * img.clientHeight);
    line.setAttribute("stroke", color);
    line.setAttribute("stroke-width", width);
    svg.appendChild(line);
}

// helper function to add a node
export function addNode(svg, node, color, radius = 6, img) {
    const circle = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    circle.setAttribute("cx", node.x * img.clientWidth);
    circle.setAttribute("cy", node.y * img.clientHeight);
    circle.setAttribute("r", radius);
    circle.setAttribute("fill", color);
    svg.appendChild(circle);
}