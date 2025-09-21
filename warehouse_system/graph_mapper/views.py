import os
import json
from django.conf import settings
from django.shortcuts import render, redirect
from django.http import JsonResponse
from warehouse_utils.warehouse_graph import warehouse_graph
from django.contrib.admin.views.decorators import staff_member_required

# Set initial position of a node in reference to img (warehouse schema)
INITIAL_POS_IMG = 50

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
    saved_scale = saved_mapping.get("scale", 1.0)

    nodes = {}

    for node_id, data in warehouse_graph.graph.nodes(data=True):
        node_type = data.get("type")
        saved_node = saved_nodes.get(node_id, {})

        # Load saved relative coordinates, scaled to current image size
        x_rel = saved_node.get("x")
        y_rel = saved_node.get("y")

        # If relative positions are not set yet for the node
        # fallback to base, initial position
        if x_rel is None or y_rel is None:
            x_rel = INITIAL_POS_IMG
            y_rel = INITIAL_POS_IMG

        slot = data.get("slot", 1)
        aisle = data.get("aisle", None)

        # Prepare information about each node (initial or from saved file)
        nodes[node_id] = {
            "type": node_type,
            "x": x_rel,
            "y": y_rel,
            "connections": list(warehouse_graph.graph.successors(node_id)),
            "aisle": aisle,
            "slot": slot
        }
    
    # Paste nodes information in json, path to save url and  to .html context
    mapper_context = {
        "nodes_json": json.dumps(nodes),
        "save_url_path": "save_mapping/"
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

        # Save mapping, and preferred img scale to file, indent=2 to make it easy to read
        save_data = {
            "nodes": mapping,
            "scale": scale
        }

        with open(settings.MAPPING_PATH, "w") as file:
            json.dump(save_data, file, indent=2)

        return JsonResponse({"status": "ok"})
    return JsonResponse({"status": "error", "message": "Invalid request"}, status=400)

# Only authorized (admins) can enter this view
# Used to reset saved mapping of a graph (by removing mapping file)
@staff_member_required
def reset_mapping(request):
    if request.method == "POST":
        try:
            if os.path.exists(settings.MAPPING_PATH):
                os.remove(settings.MAPPING_PATH)
        except OSError:
            pass
        return redirect("graph_mapper:warehouse_mapper")
    return JsonResponse({"status": "error", "message": "Invalid request"}, status=400)
