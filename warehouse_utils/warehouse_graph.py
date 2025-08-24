import json
import networkx as nx
import matplotlib.pyplot as plt

# Graph Definitions:
# [SN] - Shelf Number
# [PR] - Positon in a Row (slot)
# [FL] - Floor Level

# Node:
# - an entrance to/exit from aisle between shelves SN[X] and SN[X+1] 
# (only node connecting set of slots for shelves SN1 SN2 with other possible aisles in warehouse
# - an aisle between shelves SN1 and SN2 at slot position PR

# Special Nodes:
# - "PALLET:DROP" - place to drop the pallets
# - "PALLET:TAKE" - place with empty pallets

class WarehouseGraph:
    """
    Builds an undirected (bidirectional) weighted graph of possible employee walking paths in a warehouse.

    Only places with nodes are in aisles (corridors between shelf pairs) and places to drop/take pallets.
    - Each aisle node is between two shelves, at slot (position in a row) X.
    - Movement edges:
        When employee is in an aisle:
            * Along an aisle (slot: s => s+1 // slot: s+1 => s) [bidirectional move]
        At the aisle exit/entrance:
            * To closest aisles entrances (aisle: a => a+1 // aisle: a+1 => a) [bidirectional move]
                // we assume that warehouse structure is build in this way that the shortest path 
                // to any other aisle is only achieved by travelling through one of the closest aisles
            * To place with pallet drop (PALLET:DROP) [directional move]
        At the PALLET:DROP node:
            * To PALLET:TAKE only if employee still did not manage to complete the order [directional move]
            * Here employee ends the collection process [IN PROPER SETTING]
        At the PALLET:TAKE node:
            * To one of the aisles entrances [directional move]
            * Here employee is expected to start collection process [IN PROPER SETTING]

    - Each node in aisle is placed in specific slot/position in a row [PR] in related shelves/shelf. 
    This node has metadata about which packages are accessible:
        List of objects with given structure:
        * [SN] shelf number,
        * [FL] floor level of respecitive package
    """

    # creating directional graph, setting the config for a graph and building the graph
    def __init__(self, config):
        self.G = nx.DiGraph()
        self.config = config
        self.build_graph()

    # setting up the names of the nodes
    def aisle_name(self, shelves):
        return f"SN{'_SN'.join(map(str, shelves))}"

    def slot_node(self, aisle, pr):
        return f"AISLE:{aisle}:PR{pr}"

    def entrance_node(self, aisle):
        return f"ENTRANCE:{aisle}"

    # Building the graph, creating the nodes and edges using values specified in config file
    def build_graph(self):
        slots_per_shelf = self.config["slots_per_shelf"]
        slot_spacing = self.config["slot_spacing"]
        aisle_spacing = self.config["aisle_spacing"]
        entrance_first_slot = self.config["entrance_first_slot"]
        aisle_pallet_drop_offsets = self.config["aisle_pallet_drop_offsets"]
        pallet_take_aisle_offsets = self.config["pallet_take_aisle_offsets"]
        pallet_drop_take_offset = self.config["pallet_drop_take_offset"]
        aisle_entrances = {}

        # Create aisle-shelf connections
        for aisle_id, shelves in self.config["aisle_shelves_connections"].items():
            aisle = self.aisle_name(shelves)

            # Slot nodes in the aisle
            for slot in range(1, slots_per_shelf + 1):
                node = self.slot_node(aisle, slot)
                self.G.add_node(node, type="aisle_slot", aisle=aisle, slot=slot)

                # Connect consecutive slots
                if slot > 1:
                    prev_node = self.slot_node(aisle, slot - 1)
                    # Make bidirectional movement possible
                    self.add_bidirectional_edge(prev_node, node, slot_spacing)

            # Add entrance/exit node for this aisle
            entrance = self.entrance_node(aisle)
            aisle_entrances[aisle_id] = entrance
            self.G.add_node(entrance, type="aisle_entrance", aisle=aisle)

            # Connect entrance to first slot
            first_slot = self.slot_node(aisle, 1)
            # Make bidirectional movement possible
            self.add_bidirectional_edge(entrance, first_slot, entrance_first_slot)

        # Connect entrances between adjacent aisles
        for aisle_id, neighbors in self.config["aisle_adjacency"].items():
            entrance1 = aisle_entrances[aisle_id]
            for neighbor_id in neighbors:
                entrance2 = aisle_entrances[str(neighbor_id)]
                self.add_bidirectional_edge(entrance1, entrance2, aisle_spacing)

        # Add PALLET:DROP/TAKE special nodes
        self.G.add_node("PALLET:DROP", type="pallet_drop")
        self.G.add_node("PALLET:TAKE", type="pallet_take")

        # Connect PALLET:DROP to PALLET:TAKE
        self.G.add_edge("PALLET:DROP", "PALLET:TAKE", weight=pallet_drop_take_offset)

        # Connect PALLET:DROP and PALLET:TAKE to aisle entrances
        self.connect_pallet_nodes(aisle_pallet_drop_offsets, "PALLET:DROP", aisle_entrances, directional=True)
        self.connect_pallet_nodes(pallet_take_aisle_offsets, "PALLET:TAKE", aisle_entrances, directional=False)

    def add_bidirectional_edge(self, n1, n2, weight):
        """
        Add two directed edges between nodes: n1 and n2 if not already present.
        """

        if not self.G.has_edge(n1, n2):
            self.G.add_edge(n1, n2, weight=weight)
        if not self.G.has_edge(n2, n1):
            self.G.add_edge(n2, n1, weight=weight)

    def connect_pallet_nodes(self, offset_dict, pallet_node, aisle_entrances, directional=True):
        """
        Connect pallet node to entrances with given offsets.
        """
        
        for aisle_id, offset in offset_dict.items():
            entrance = aisle_entrances[aisle_id]
            if directional:
                self.G.add_edge(entrance, pallet_node, weight=offset)
            else:
                self.G.add_edge(pallet_node, entrance, weight=offset)


    def draw_graph(self, add_labels=True):
        """
        Draws the warehouse graph with matplotlib + networkx.
        Different node types got different colors.
        
        ** Simple visualization to validate the graph
        """
        
        pos = nx.spring_layout(self.G, seed=42)

        # Split nodes by type
        aisle_slots = [n for n, d in self.G.nodes(data=True) if d.get("type") == "aisle_slot"]
        entrances = [n for n, d in self.G.nodes(data=True) if d.get("type") == "aisle_entrance"]
        pallet_drop = [n for n, d in self.G.nodes(data=True) if d.get("type") == "pallet_drop"]
        pallet_take = [n for n, d in self.G.nodes(data=True) if d.get("type") == "pallet_take"]

        # Draw edges
        nx.draw_networkx_edges(self.G, pos, alpha=0.3)

        # Draw nodes by category, different setting for different node types
        nx.draw_networkx_nodes(self.G, pos, nodelist=aisle_slots, node_color="lightblue", node_size=100, label="Aisle slots")
        nx.draw_networkx_nodes(self.G, pos, nodelist=entrances, node_color="orange", node_size=200, label="Entrances")
        nx.draw_networkx_nodes(self.G, pos, nodelist=pallet_drop, node_color="red", node_size=400, label="Pallet Drop")
        nx.draw_networkx_nodes(self.G, pos, nodelist=pallet_take, node_color="green", node_size=400, label="Pallet Take")

        # Add labels to nodes
        if add_labels:
            nx.draw_networkx_labels(self.G, pos, font_size=6)

        plt.legend(scatterpoints=1)
        plt.axis("off")
        plt.show()

# test graph with main
if __name__ == "__main__":

    # Load config from external JSON file
    with open("warehouse_graph_config.json", "r") as f:
        config = json.load(f)

    wg = WarehouseGraph(config)
    print("Nodes:", wg.G.number_of_nodes())
    print("Edges:", wg.G.number_of_edges())
    
    wg.draw_graph(add_labels=True)