import json
import networkx as nx
import matplotlib.pyplot as plt

# Graph Definitions:
# [SN] - Shelf Number
# [PR] - Positon in a Row (slot)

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
        * [SN] shelf number (one on the left or right),
        * List of tuples: [PN] available package number, [FL] floor level of respecitive package (assuming that each position has the same number of floors)
    """

    REQUIRED_KEYS = [
        "num_shelves",
        "slots_per_shelf",
        "slot_spacing",
        "aisle_spacing",
        "entrance_first_slot",
        "aisle_shelves_connections",
        "aisle_adjacency",
        "aisle_pallet_drop_offsets",
        "pallet_take_aisle_offsets",
        "pallet_drop_take_offset"
    ]

    def __init__(self, config):
        """
        Creation of directional graph: 
        - setting the config for a graph
        - building the graph
        """
        self.graph = nx.DiGraph()
        self.config = config
        self.build_graph()

    # Setting up the names of the nodes
    def aisle_name(self, shelves):
        return f"SN{'_SN'.join(map(str, shelves))}"

    def slot_node(self, aisle, pr):
        return f"AISLE:{aisle}:PR{pr}"

    def entrance_node(self, aisle):
        return f"ENTRANCE:{aisle}"

    def build_graph(self):
        """
        Builds the graph based on the nodes, edges values specified in a validated config .json file.
        """

        if (self.valid_config()):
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
                    self.graph.add_node(node, type="aisle_slot", aisle=aisle, slot=slot)

                    # Connect consecutive slots
                    if slot > 1:
                        prev_node = self.slot_node(aisle, slot - 1)
                        # Make bidirectional movement possible
                        self.add_bidirectional_edge(prev_node, node, slot_spacing)

                # Add entrance/exit node for this aisle
                entrance = self.entrance_node(aisle)
                aisle_entrances[aisle_id] = entrance
                self.graph.add_node(entrance, type="aisle_entrance", aisle=aisle)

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
            self.graph.add_node("PALLET:DROP", type="pallet_drop")
            self.graph.add_node("PALLET:TAKE", type="pallet_take")

            # Connect PALLET:DROP to PALLET:TAKE
            self.graph.add_edge("PALLET:DROP", "PALLET:TAKE", weight=pallet_drop_take_offset)

            # Connect PALLET:DROP and PALLET:TAKE to aisle entrances
            self.connect_pallet_nodes(aisle_pallet_drop_offsets, "PALLET:DROP", aisle_entrances, directional=True)
            self.connect_pallet_nodes(pallet_take_aisle_offsets, "PALLET:TAKE", aisle_entrances, directional=False)

    def add_bidirectional_edge(self, n1, n2, weight):
        """
        Add two directed edges between nodes: n1 and n2 if not already present.
        """

        if not self.graph.has_edge(n1, n2):
            self.graph.add_edge(n1, n2, weight=weight)
        if not self.graph.has_edge(n2, n1):
            self.graph.add_edge(n2, n1, weight=weight)

    def connect_pallet_nodes(self, offset_dict, pallet_node, aisle_entrances, directional=True):
        """
        Connect pallet node to entrances with given offsets.
        """
        
        for aisle_id, offset in offset_dict.items():
            entrance = aisle_entrances[aisle_id]
            if directional:
                self.graph.add_edge(entrance, pallet_node, weight=offset)
            else:
                self.graph.add_edge(pallet_node, entrance, weight=offset)


    def draw_graph(self):
        """
        Draws the warehouse graph with matplotlib + networkx.
        Different node types got different colors.

        ** Simple visualization to validate the graph
        """
        
        # Create random nodes mappings
        mapping = nx.spring_layout(self.graph, seed=123)

        # Split nodes by their types
        aisle_slots = [node for node, data in self.graph.nodes(data=True) if data.get("type") == "aisle_slot"]
        aisle_entrances = [node for node, data in self.graph.nodes(data=True) if data.get("type") == "aisle_entrance"]
        pallet_drop = [node for node, data in self.graph.nodes(data=True) if data.get("type") == "pallet_drop"]
        pallet_take = [node for node, data in self.graph.nodes(data=True) if data.get("type") == "pallet_take"]

        # Draw edges
        nx.draw_networkx_edges(self.graph, mapping)

        # Draw nodes by category, different setting for different node types
        nx.draw_networkx_nodes(self.graph, mapping, nodelist=aisle_slots, node_color="blue", node_size=100, label="Aisle Slots")
        nx.draw_networkx_nodes(self.graph, mapping, nodelist=aisle_entrances, node_color="orange", node_size=200, label="Aisle Entrance")
        nx.draw_networkx_nodes(self.graph, mapping, nodelist=pallet_drop, node_color="red", node_size=400, label="Pallet Drop")
        nx.draw_networkx_nodes(self.graph, mapping, nodelist=pallet_take, node_color="green", node_size=400, label="Pallet Take")

        # Draw nodes labels
        nx.draw_networkx_labels(self.graph, mapping, font_size=6)

        plt.legend(scatterpoints=1)
        plt.axis("off")
        plt.show()

    def valid_config(self):
        """
        Validate the .json config file in terms of:
        - required keys existence
        - aisle IDs consistency, references
        - numeric constraints (non-negative numbers)
        - shelves and aisles are consecutive integers
        - every aisle having defined pallet drop/take offsets

        Do not raise exceptions, instead print out all of the errors to the output
        Raise ValueError and returns False if some of the values are identified as invalid
        Otherwise returns True
        """
        
        invalid_keys_errors = []

        # Check for required keys
        missing_keys = [k for k in self.REQUIRED_KEYS if k not in self.config]
        if missing_keys:
            invalid_keys_errors.append(f"Invalid fields in config file: missing required config keys {missing_keys}")

        if not missing_keys:
            
            # Collect aisle IDs and shelf numbers
            aisle_ids = set(self.config["aisle_shelves_connections"].keys())
            shelf_ids = {shelf for shelves in self.config["aisle_shelves_connections"].values() for shelf in shelves}

             # Shelves must be consecutive
            num_shelves = self.config["num_shelves"]
            if isinstance(num_shelves, int) and num_shelves > 0:
                expected_shelves = set(range(1, num_shelves + 1))
                if shelf_ids != expected_shelves:
                    missing = expected_shelves - shelf_ids
                    extra = shelf_ids - expected_shelves
                    if missing:
                        invalid_keys_errors.append(f"Missing shelf IDs: {sorted(missing)} (expected 1..{num_shelves})")
                    if extra:
                        invalid_keys_errors.append(f"Unexpected shelf IDs: {sorted(extra)} (num_shelves={num_shelves})")

            # Aisle IDs must be consecutive
            expected_aisles = set(map(str, range(1, len(aisle_ids) + 1)))
            if aisle_ids != expected_aisles:
                missing = expected_aisles - aisle_ids
                extra = aisle_ids - expected_aisles
                if missing:
                    invalid_keys_errors.append(f"Missing aisle IDs: {sorted(missing)} (expected 1..{len(aisle_ids)})")
                if extra:
                    invalid_keys_errors.append(f"Unexpected aisle IDs: {sorted(extra)})")
                    
            # Check isle IDs consistency in each key based on values in "aisle_shelves_connections"
            for key in ["aisle_adjacency", "aisle_pallet_drop_offsets", "pallet_take_aisle_offsets"]:
                invalid_aisle_ids = [aisle_id for aisle_id in self.config[key].keys() if str(aisle_id) not in aisle_ids]
                if invalid_aisle_ids:
                    invalid_keys_errors.append(f"Invalid aisle IDs in {key}: {invalid_aisle_ids}, expected: {aisle_ids}")

            # Check that adjacency references valid aisle IDs, different setting as aisle_adjacency should be represented as lists
            for aisle_id, neighbors in self.config["aisle_adjacency"].items():
                for neighbor in neighbors:
                    if str(neighbor) not in aisle_ids:
                        invalid_keys_errors.append(f"Invalid aisle adjacency reference from aisle ID: {aisle_id} to {neighbor}, not in aisle_shelves_connections")

            # Numeric keys must be positive
            numeric_keys = [
                "num_shelves",
                "slots_per_shelf",
                "slot_spacing",
                "aisle_spacing",
                "entrance_first_slot",
                "pallet_drop_take_offset"
            ]
            for key in numeric_keys:
                if not isinstance(self.config[key], (int, float)) or self.config[key] < 0:
                    invalid_keys_errors.append(f"Invalid key: {key} must be a non-negative number, got {self.config[key]}")

            # In the same way check the offsets
            for key in ["aisle_pallet_drop_offsets", "pallet_take_aisle_offsets"]:
                missing_offsets = aisle_ids - set(map(str, self.config[key].keys()))
                if missing_offsets:
                    invalid_keys_errors.append(f"Invalid offset: missing offsets in {key} for aisles {sorted(missing_offsets)}")

                for aisle_id, offset in self.config[key].items():
                    if not isinstance(offset, (int, float)) or offset < 0:
                        invalid_keys_errors.append(f"Invalid offset: {offset} for aisle ID {aisle_id} in {key}")
                        
            # TODO: add available packages per slot to config/generate and validate it

        if invalid_keys_errors:
            for e in invalid_keys_errors:
                print(e)
            return False
        
        print("Config file validated successfully.")
        return True
    
# test graph with main
if __name__ == "__main__":

    # Load config from external JSON file
    with open("warehouse_graph_config.json", "r") as f:
        config = json.load(f)

    wg = WarehouseGraph(config)

    # check on graph configuration
    print("number_of_nodes:", wg.graph.number_of_nodes())
    print("number_of_edges:", wg.graph.number_of_edges())
    
    wg.draw_graph()