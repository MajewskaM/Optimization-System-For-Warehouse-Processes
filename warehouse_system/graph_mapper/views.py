import os
import json
from django.conf import settings
from django.shortcuts import render, redirect
from django.urls import reverse
from django.http import JsonResponse
from django.contrib import messages
from warehouse_utils.warehouse_graph import warehouse_graph
from django.contrib.admin.views.decorators import staff_member_required

# Set initial position of a node in reference to img (warehouse schema)
INITIAL_POS_IMG = 0.25

# Only authorized (admins) can enter this view,
# Used to create nodes on a mapping view
@staff_member_required
def warehouse_mapper(request):
    # Load saved mapping if exists
    try:
        with open(settings.MAPPING_PATH, "r") as file:
            saved_mapping = json.load(file)
    except FileNotFoundError:
        saved_mapping = {}

    saved_nodes = saved_mapping.get("nodes", {})

    # determine if in saved file we have additional slots coords
    additional_slots_placed = any(
        data.get("type") == "aisle_slot" and data.get("slot") not in (1,settings.WAREHOUSE_MAX_POSITIONS) 
        for data in saved_nodes.values()
    )

    nodes = {}
    for node_id, data in warehouse_graph.graph.nodes(data=True):
        node_type = data.get("type")
        slot = data.get("slot")
        aisle = data.get("aisle", None)
        
        # skip package nodes
        if node_type == "package_position": continue

        # do not include intermediate slot nodes
        if not additional_slots_placed:
            if node_type == "aisle_slot" and (slot != 1 and slot != settings.WAREHOUSE_MAX_POSITIONS):
                continue

        saved_node = saved_nodes.get(node_id, {})

        # Load saved relative coordinates, scaled to current image size
        x_rel = saved_node.get("x")
        y_rel = saved_node.get("y")

        # If relative positions are not set yet for the node
        # fallback to base, initial position
        if x_rel is None or y_rel is None:
            x_rel = INITIAL_POS_IMG
            y_rel = INITIAL_POS_IMG

        # Prepare information about each node (initial or from saved file)
        nodes[node_id] = {
            "type": node_type,
            "x": x_rel,
            "y": y_rel,
            "connections": list(warehouse_graph.graph.successors(node_id)),
            "aisle": aisle,
            "slot": slot
        }

    # Check if edge_weights are already saved in mapping file
    if "edge_weights" in saved_mapping:
        edge_weights = saved_mapping["edge_weights"]
    else:
        # Collect weights from the current warehouse_graph
        edge_weights = {}
        for n1, n2, data in warehouse_graph.graph.edges(data=True):
            w = data.get("weight")
            # Only include if a weight is defined, those are the weights to be displayed by .js
            if w is not None:
                edge_weights[f"{n1}||{n2}"] = w

    # Paste nodes information in json, path to save url and to .html frontend context
    mapper_context = {
        "nodes_json": json.dumps(nodes),
        "save_url_path": reverse("graph_mapper:save_mapping"),
        "edge_weights_json": json.dumps(edge_weights),
    }
    return render(request, "graph_mapper/graph_mapper.html", mapper_context)

# Only authorized (admins) can enter this view
# Requests are sent from graph_annotate.js file (to auto-save changes)
@staff_member_required
def save_mapping(request):
    if request.method == "POST":
        # Get "mappings" values from request body
        data = json.loads(request.body)
        mapping = data.get("mapping", {})
        scale = data.get("scale", 1.0)
        edge_weights = data.get("edgeWeights", {})

        save_data = {
            "nodes": mapping,
            "scale": scale,
            "edge_weights": edge_weights
        }

        # Save mapping, edge weights and preferred img scale to file, indent=2 to make it easy to read
        try:
            with open(settings.MAPPING_PATH, "w") as file:
                json.dump(save_data, file, indent=2)
        except FileNotFoundError:
            return JsonResponse({"status": "error", "message": "Invalid request"}, status=400)
        
        return JsonResponse({"status": "ok"})
    return JsonResponse({"status": "error", "message": "Invalid request"}, status=400)

@staff_member_required
def place_remaining_slots(request):
    if request.method == "POST":
        try:
            with open(settings.MAPPING_PATH) as f:
                saved_mapping = json.load(f)
        except FileNotFoundError:
            messages.error(request, "Mapping file not found.")
            return redirect("graph_mapper:warehouse_mapper")

        saved_nodes = saved_mapping.get("nodes", {})
        if not saved_nodes:
            messages.error(request, "No nodes to update.")
            return redirect("graph_mapper:warehouse_mapper")

        # maximum number of slots per aisle
        max_slot_num = settings.WAREHOUSE_MAX_POSITIONS
        print(max_slot_num)
        # use saved_mapping to get x/y coordinates of first and last slot node
        # keep these nodes informations for each aisle
        aisles = {}
        for node, data in saved_nodes.items():
            if data.get("type") == "aisle_slot":
                aisle = data.get("aisle")
                aisles.setdefault(aisle, {})
                if data.get("slot") == 1:
                    aisles[aisle]["slot1"] = {"id": node, **data}
                if data.get("slot") == max_slot_num:
                    aisles[aisle]["maxSlot"] = {"id": node, **data}

        # add evenly spaced intermediate aisle_slot nodes
        for aisle, info in aisles.items():
            if "slot1" not in info or "maxSlot" not in info:
                messages.warning(request, f"Aisle {aisle} missing first or last slot; skipping.")
                continue

            num_intermediate = info["maxSlot"].get("slot") - 2
            if num_intermediate < 1:
                continue
            
            # calculate coordinates offsets that need to be added to each intemediate node
            dx = (info["maxSlot"]["x"] - info["slot1"]["x"]) / (num_intermediate + 1)
            dy = (info["maxSlot"]["y"] - info["slot1"]["y"]) / (num_intermediate + 1)

            for i in range(1, num_intermediate + 1):
                slot_num = i + 1
                intermediate_node = f"AISLE:{aisle}:SLOT{slot_num}"

                # Get connections for this node from a graph
                graph_connections = list(warehouse_graph.graph.successors(intermediate_node))

                # add intermediate node information to saved_nodes
                saved_nodes[intermediate_node] = {
                    "x": info["slot1"]["x"] + dx * i,
                    "y": info["slot1"]["y"] + dy * i,
                    "type": "aisle_slot",
                    "connections": graph_connections,
                    "aisle": aisle,
                    "slot": slot_num,
                }

        # save updated nodes to mapping file
        saved_mapping["nodes"] = saved_nodes
        with open(settings.MAPPING_PATH, "w") as f:
            json.dump(saved_mapping, f, indent=2)

        messages.success(request, "Intermediate slot nodes have been auto-placed.")
    return redirect("graph_mapper:warehouse_mapper")

@staff_member_required
def remove_additional_slots(request):
    if request.method == "POST":
        try:
            with open(settings.MAPPING_PATH) as f:
                saved_mapping = json.load(f)
        except FileNotFoundError:
            messages.error(request, "Mapping file not found.")
            return redirect("graph_mapper:warehouse_mapper")

        nodes = saved_mapping.get("nodes", {})
        if not nodes:
            messages.info(request, "No nodes to remove.")
            return redirect("graph_mapper:warehouse_mapper")

        # chose nodes that needs to be removed from the saved mapping
        # this includes auto-placed intermediate aisle_slot nodes (SLOT2 - SLOTn-1)
        nodes_to_remove = [
            node_id
            for node_id, d in nodes.items()
            if d.get("type") == "aisle_slot" and d.get("slot") not in (1,settings.WAREHOUSE_MAX_POSITIONS)
        ]

        nodes = {node : data for node, data in saved_mapping["nodes"].items() if node not in nodes_to_remove}

        # save updated nodes to mapping file
        saved_mapping["nodes"] = nodes
        with open(settings.MAPPING_PATH, "w") as f:
            json.dump(saved_mapping, f, indent=2)

        messages.success(request, "Additional slots have been removed.")
    return redirect("graph_mapper:warehouse_mapper")

# Only authorized (admins) can enter this view
# Used to reset saved mapping of a graph (by removing mapping file)
@staff_member_required
def reset_mapping(request):
    if request.method == "POST":
        try:
            if os.path.exists(settings.MAPPING_PATH):
                os.remove(settings.MAPPING_PATH)
        except OSError:
            messages.error(request, "There was an issue loading mapping file.")
    return redirect("graph_mapper:warehouse_mapper")

@staff_member_required
def regenerate_weights(request):
    try:
        with open(settings.MAPPING_PATH) as f:
            saved_mapping = json.load(f)
    except FileNotFoundError:
        messages.error(request, "There was an issue loading mapping file.")
        return redirect("graph_mapper:warehouse_mapper")
    
    saved_nodes = saved_mapping.get("nodes", {})
    if not saved_nodes:
        messages.error(request, "There was an issue loading mapping file.")
        return redirect("graph_mapper:warehouse_mapper")

    # helper function to recalculate saved node's coords accoridng to scale set in settings
    def _get_scaled_node_coords(node_to_scale):
        node = saved_nodes.get(node_to_scale)
        if not node: 
            return None
        x, y = node.get("x"), node.get("y")

        # safely return None if any of the coords not exist
        if x is None or y is None:
            return None
        return (x * settings.WAREHOUSE_PLAN_WIDTH_M, y * settings.WAREHOUSE_PLAN_HEIGHT_M)
    
    edge_weights = saved_mapping.get("edge_weights", {})

    # before 'new' weights generation, set all previous weights to its defaults (based on values from config file)
    warehouse_graph.apply_default_edges()

    for n1, n2, data in warehouse_graph.graph.edges(data=True):
        # skip edges with existing default weights
        current_weight = data.get("weight")
        # include only edges that are "not definied"
        if current_weight:
            continue

        scaled_n1, scaled_n2 = _get_scaled_node_coords(n1), _get_scaled_node_coords(n2)
        # there shoud be coords for each node
        if not scaled_n1 or not scaled_n2:
            messages.error(request, f"Coords for nodes: {n1}, {n2} could not be loaded, check mapping file.")
            continue
        
        # use Euclidean formula to calculate distance between two points
        dx, dy = scaled_n1[0] - scaled_n2[0], scaled_n1[1] - scaled_n2[1]
        new_weight = (dx**2 + dy**2) ** 0.5

        # update new weight of this edge in a graph
        warehouse_graph.graph[n1][n2]["weight"] = new_weight

        # put new weight info into edge_weights map
        edge_weights[f"{n1}||{n2}"] = new_weight

    # save all edges to mapping file
    saved_mapping["edge_weights"] = edge_weights
    with open(settings.MAPPING_PATH, "w") as f:
        json.dump(saved_mapping, f, indent=2)

    return redirect("graph_mapper:warehouse_mapper")


