import json
from pathlib import Path
from warehouse_utils.warehouse_graph import WarehouseGraph

def load_config(config_file_path: Path):
    """
    Returns loaded json config file from given file path
    """

    with open(config_file_path, "r", encoding="utf-8") as f:
        return json.load(f)

def build_graph_nodes(config_path: Path):
    config = load_config(config_path)
    warehouse_graph = WarehouseGraph(config)

    # print("Nodes:", warehouse_graph.G.number_of_nodes())
    # print("Edges:", warehouse_graph.G.number_of_edges())
    
    # wg.draw_graph(add_labels=True)

    # choose which nodes to place; you can filter by type
    nodes = warehouse_graph.G.nodes(data=True)
    # for n, d in warehouse_graph.G.nodes(data=True):
    #     ntype = d.get("type")
    #     if ntype in {"aisle_entrance", "aisle_slot", "pallet_drop", "pallet_take"}:
    #         nodes.append({"id": n, "type": ntype})
    # # Sort to keep it deterministic for the UI
    # nodes.sort(key=lambda x: (x["type"], x["id"]))
    
    return nodes
