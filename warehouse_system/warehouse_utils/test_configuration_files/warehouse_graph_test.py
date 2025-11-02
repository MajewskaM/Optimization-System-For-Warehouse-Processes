

from warehouse_graph import WarehouseGraph
import json

### TESTING GRAPH
if __name__ == "__main__":

    # Load config from external JSON file
    with open("warehouse_graph_config.json", "r") as f:
        config = json.load(f)

    wg = WarehouseGraph(config)

    example_packages = [
        "PACKAGE:SN1:SLOT1:ID1",
        "PACKAGE:SN2:SLOT3:ID8",
        "PACKAGE:SN3:SLOT2:ID4",
        "PACKAGE:SN4:SLOT2:ID4",
    ]

    try:
        tsp_order, shortest_path = wg.find_shortest_collection_path(example_packages)
        print("Shortest path:")
        print(shortest_path)

        wg.draw_graph(shortest_path, example_packages)

    except ValueError as e:
        print(f"Error computing shortest path: {e}")
