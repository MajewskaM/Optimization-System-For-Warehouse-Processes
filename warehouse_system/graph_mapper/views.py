import os
import json
from django.conf import settings
from django.shortcuts import render
from django.urls import reverse
from django.http import JsonResponse
from warehouse_utils.warehouse_graph import WarehouseGraph
from django.contrib.admin.views.decorators import staff_member_required

# Set initial position of a node in reference to img (warehouse schema)
INITIAL_POS_IMG = 50

# Set paths for config file and mapping file
CONFIG_PATH = os.path.join(settings.BASE_DIR, "warehouse_utils", "warehouse_graph_config.json")
MAPPING_PATH = os.path.join(settings.BASE_DIR, "warehouse_utils", "warehouse_mapping.json")

# Only authorized (admins) can enter this view,
# Used to create nodes on a mapping view
@staff_member_required
def warehouse_mapper(request):
    # Loading config file
    with open(CONFIG_PATH, "r") as file:
        config = json.load(file)

    # Creating graph object
    wg = WarehouseGraph(config)

    # Load saved mapping if exists
    try:
        with open(MAPPING_PATH, "r") as file:
            saved_mapping = json.load(file)
    except FileNotFoundError:
        saved_mapping = {}

    # Map nodes for frontend
    # TODO: img size to be scaled, width height values could be taken from config
    img_width = 800
    img_height = 600

    nodes = {}
    for node_id, data in wg.graph.nodes(data=True):
        node_type = data.get("type")
        
        # Skip nodes not being the PR1 (first slot) nodes, entrances, pallet nodes
        # if node_type == "aisle_slot" and data.get("slot") > 1:
        #     continue

        # Load saved relative positions, TODO: to be scaled with img width, height
        saved = saved_mapping.get(node_id, {})
        x = int(saved.get("x", 0) * img_width) if saved else INITIAL_POS_IMG
        y = int(saved.get("y", 0) * img_height) if saved else INITIAL_POS_IMG

        slot = data.get("slot", 1)
        aisle = data.get("aisle", None)

        # Prepare information about each node (initial or from saved file)
        nodes[node_id] = {
            "type": node_type,
            "x": x,
            "y": y,
            "connections": list(wg.graph.successors(node_id)),
            "aisle": aisle,
            "slot": slot
        }

    # Paste nodes information in json and path to save url to .html context
    mapper_context = {
        "nodes_json": json.dumps(nodes),
        "save_url_path" : "save_mapping/"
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
        # TODO: add information about img size setting
        
        # Save mapping to file, indent=2 to make it easy to read
        with open(MAPPING_PATH, "w") as file:
            json.dump(mapping, file, indent=2)
        return JsonResponse({"status": "ok"})
    return JsonResponse({"status": "error", "message": "Invalid request"}, status=400)
