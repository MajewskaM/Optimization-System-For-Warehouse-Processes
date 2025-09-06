import json
import networkx as nx
import matplotlib.pyplot as plt
import math
from typing import Dict, List, Tuple, Any
import os
from django.conf import settings

# Graph Definitions:
# [SN] - Shelf Number
# [SLOT] - Positon in a Row (slot)

# Node:
# - an entrance to/exit from aisle between shelves SN[X] and SN[X+1] 
# (only node connecting set of slots for shelves SN1 SN2 with other possible aisles in warehouse
# - an aisle between shelves SN1 and SN2 at slot position
# - a package position, representing a node close to specific shelf SN[X] in an aisle, having information about all available packages on different floors
#   * this position can be represented in format SN:SLOT:FLOOR, for convinience there are no nodes created per each floor (distance to each is the same)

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
        "NUM_SHELVES",
        "SLOTS_PER_SHELF",
        "PACKAGES_PER_SHELF_SLOT",
        "FLOOR_LEVELS",
        "SLOT_PACKAGE_SPACING",
        "SLOT_SPACING",
        "AISLE_SPACING",
        "ENTRANCE_FIRST_SLOT_OFFSET",
        "PALLET_DROP_TAKE_OFFSET",
        "AISLE_PALLET_DROP_OFFSETS",
        "AISLE_PALLET_TAKE_OFFSETS",
        "GENERATE_WAREHOUSE_STANDARD_AISLES",
    ]

    def __init__(self, config: Dict[str, Any]) -> None:
        """
        Initialize a directional warehouse graph from config.
        
        Args:
            config (dict): Configuration dictionary loaded from JSON

        """
        self.graph = nx.DiGraph()
        self.config = config
        self.build_graph()

    ### Helpers to set up the names of the nodes
    def aisle_name(self, shelves: List[int]) -> str:
        """Return aisle name for given shelf pair(s)."""
        return f"SN{'_SN'.join(map(str, shelves))}"

    def slot_node(self, aisle: str, slot: int) -> str:
        """Return slot node identifier for given aisle and position (slot)."""
        return f"AISLE:{aisle}:SLOT{slot}"

    def entrance_node(self, aisle: str) -> str:
        """Return entrance node identifier for given aisle."""
        return f"ENTRANCE:{aisle}"

    def package_node(self, shelf: int, slot: int, package_id: int) -> str:
        """Return package node identifier for given shelf-slot."""
        return f"PACKAGE:SN{shelf}:PR{slot}:ID{package_id}"
    

    ### Graph Utils
    def build_graph(self) -> None:
        """
        Builds the graph based on the nodes and edges values specified in a validated config .json file.
        """

        def _validate_created_nodes_edges() -> bool:
            """
            Helper function to validate number of nodes and edges of created graph with prior warehouse assumptions:
            1. Check if total nodes number consists of:
                - Entrance nodes: NUM_SHELVES/2 (rounded up)
                - Aisle Slot nodes: Entrance nodes (aisles) * SLOTS_PER_SHELF
                - Pallet DROP node: 1
                - Pallet TAKE node: 1
                - Package nodes: NUM_SHELVES * SLOTS_PER_SHELF * PACKAGES_PER_SHELF_SLOT

            2. Check if total edges number consists of:
                - Edges between entrance nodes: (NUM_SHELVES/2 (rounded up) - 1) * 2 (bidirectional edges)
                - Edges between aisle slots nodes: (EntrancWe nodes (aisles) * (SLOTS_PER_SHELF - 1)) * 2 (bidirectional edges)
                - Edges between entrance and first slot in aisle: Entrance nodes (aisles) * 2 (bidirectional edges)
                - Edges to Pallet DROP node: Entrance nodes (aisles)
                - Edges from Pallet TAKE node: Entrance nodes (aisles)
                - Edge between Pallet DROP-TAKE: 1
                - Edges between Packages and aisle slots: (NUM_SHELVES * SLOTS_PER_SHELF * PACKAGES_PER_SHELF_SLOT) * 2 (bidirectional edges)

            Returns:
                bool: True if above calculations are valid.
            Raises:
                ValueError: If validation fails.
            """

            num_shelves = self.config["NUM_SHELVES"]
            slots_per_shelf = self.config["SLOTS_PER_SHELF"]
            packages_per_shelf_slot = self.config["PACKAGES_PER_SHELF_SLOT"]

            # Number of aisle entrances
            num_entrances = math.ceil(num_shelves / 2)

            # Number of packages position
            num_package_pos = num_shelves * slots_per_shelf * packages_per_shelf_slot

            expected_nodes = (
                num_entrances +                         # entrance nodes
                (num_entrances * slots_per_shelf) +     # aisle slot nodes
                2 +                                     # pallet DROP and TAKE
                num_package_pos                         # package nodes
            )
            expected_edges = (
                (num_entrances - 1) * 2 +                       # entrance to entrance
                (num_entrances * (slots_per_shelf - 1) * 2) +   # slot to slot
                (num_entrances * 2) +                           # entrance to first slot
                num_entrances +                                 # entrance to pallet DROP
                num_entrances +                                 # pallet TAKE to entrance
                1 +                                             # DROP to TAKE
                num_package_pos * 2                             # package pos to slot
            )

            num_graph_nodes = self.graph.number_of_nodes()
            num_graph_edges = self.graph.number_of_edges()

            if num_graph_nodes != expected_nodes or num_graph_edges != expected_edges:
                print(
                        f"Graph number of nodes/edges validation failed:\n"
                        f"- Expected nodes = {expected_nodes}, actual = {num_graph_nodes}\n"
                        f"- Expected edges = {expected_edges}, actual = {num_graph_edges}")
                raise ValueError("Invalid warehouse graph. See errors above.")

            print("Graph nodes and edges number validated successfully.")
            return True
        
        if (self.valid_config()):
            slots_per_shelf = self.config["SLOTS_PER_SHELF"]
            slot_package_spacing = self.config["SLOT_PACKAGE_SPACING"]
            slot_spacing = self.config["SLOT_SPACING"]
            aisle_spacing = self.config["AISLE_SPACING"]
            entrance_first_slot = self.config["ENTRANCE_FIRST_SLOT_OFFSET"]
            aisle_pallet_drop_offsets = self.config["AISLE_PALLET_DROP_OFFSETS"]
            pallet_take_aisle_offsets = self.config["AISLE_PALLET_TAKE_OFFSETS"]
            pallet_drop_take_offset = self.config["PALLET_DROP_TAKE_OFFSET"]
            packages_per_slot = self.config["PACKAGES_PER_SHELF_SLOT"]
            floor_levels = self.config["FLOOR_LEVELS"]

            aisle_entrances = {}

            # Create aisle-shelf connections
            for aisle_id, shelves in self.config["AISLE_SHELVES_CONNECTIONS"].items():
                aisle = self.aisle_name(shelves)

                package_aisle_position = 1

                # Slot nodes in the aisle
                for slot in range(1, slots_per_shelf + 1):
                    slot_node = self.slot_node(aisle, slot)
                    self.graph.add_node(slot_node, type="aisle_slot", aisle=aisle, slot=slot)

                    # Connect consecutive slots
                    if slot > 1:
                        prev_node = self.slot_node(aisle, slot - 1)
                        # Make bidirectional movement possible
                        self.add_bidirectional_edge(prev_node, slot_node, slot_spacing)
                    
                    # Add package nodes per shelf-slot (each aisle can have 1 or 2 shelves)
                    for shelf in shelves:
                        for package_pos in range(package_aisle_position, packages_per_slot + package_aisle_position):
                            package_node = self.package_node(shelf, slot, package_pos)
                            self.graph.add_node(
                                package_node,
                                type="package_position",
                                aisle=aisle,
                                shelf=shelf,
                                slot=slot,
                                package_pos=package_pos,
                                floors=floor_levels,
                            )

                            self.add_bidirectional_edge(slot_node, package_node, slot_package_spacing)
                    
                    package_aisle_position = package_aisle_position + packages_per_slot

                # Add entrance/exit node for this aisle
                entrance_node = self.entrance_node(aisle)
                aisle_entrances[aisle_id] = entrance_node
                self.graph.add_node(entrance_node, type="aisle_entrance", aisle=aisle)

                # Connect entrance to first slot
                first_slot_node = self.slot_node(aisle, 1)
                # Make bidirectional movement possible
                self.add_bidirectional_edge(entrance_node, first_slot_node, entrance_first_slot)

            # Connect entrances between adjacent aisles
            for aisle_id, neighbors in self.config["AISLE_ADJACENCY"].items():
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

            # Additionally validate the number of created nodes/edges
            _validate_created_nodes_edges()


    def add_bidirectional_edge(self, n1: str, n2: str, weight: float) -> None:
        """
        Add two directed edges between nodes: n1 and n2 if not already present.
        """

        if not self.graph.has_edge(n1, n2):
            self.graph.add_edge(n1, n2, weight=weight)
        if not self.graph.has_edge(n2, n1):
            self.graph.add_edge(n2, n1, weight=weight)

    def connect_pallet_nodes(
        self, offset_dict: Dict[str, float], pallet_node: str, aisle_entrances: Dict[str, str], directional: bool = True
    ) -> None:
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
        package_positions = [node for node, data in self.graph.nodes(data=True) if data.get("type") == "package_position"]
        aisle_slots = [node for node, data in self.graph.nodes(data=True) if data.get("type") == "aisle_slot"]
        aisle_entrances = [node for node, data in self.graph.nodes(data=True) if data.get("type") == "aisle_entrance"]
        pallet_drop = [node for node, data in self.graph.nodes(data=True) if data.get("type") == "pallet_drop"]
        pallet_take = [node for node, data in self.graph.nodes(data=True) if data.get("type") == "pallet_take"]

        # Draw edges
        nx.draw_networkx_edges(self.graph, mapping, alpha=0.5)

        # Draw nodes by category, different setting for different node types
        nx.draw_networkx_nodes(self.graph, mapping, nodelist=package_positions, node_color="purple", node_size=40, label="Package Positions")
        nx.draw_networkx_nodes(self.graph, mapping, nodelist=aisle_slots, node_color="blue", node_size=100, label="Aisle Slots")
        nx.draw_networkx_nodes(self.graph, mapping, nodelist=aisle_entrances, node_color="orange", node_size=200, label="Aisle Entrance")
        nx.draw_networkx_nodes(self.graph, mapping, nodelist=pallet_drop, node_color="red", node_size=400, label="Pallet Drop")
        nx.draw_networkx_nodes(self.graph, mapping, nodelist=pallet_take, node_color="green", node_size=400, label="Pallet Take")

        # Draw nodes labels
        nx.draw_networkx_labels(self.graph, mapping, font_size=5)

        plt.legend(scatterpoints=1, loc="upper right")
        plt.axis("off")
        plt.show()


    @staticmethod
    def generate_standard_aisles(num_shelves: int) -> Tuple[Dict[str, List[int]], Dict[str, List[int]]]:
        """
        Generate default AISLE_SHELVES_CONNECTIONS and AISLE_ADJACENCY mappings
        based on the number of shelves (NUM_SHELVES) in the warehouse.

        Rules:
        - Each aisle connects two consecutive shelves: [1,2], [3,4], ...
        - If NUM_SHELVES is odd, the last aisle connects only the last shelf: [N].
        - Adjacency: aisles are arranged in a line, so each aisle i is connected
        to aisle i-1 (if it exists) and aisle i+1 (if it exists).

        Example:
            num_shelves = 9

            AISLE_SHELVES_CONNECTIONS = {
                "1": [1, 2],
                "2": [3, 4],
                "3": [5, 6],
                "4": [7, 8],
                "5": [9]
            }

            AISLE_ADJACENCY = {
                "1": [2],
                "2": [1, 3],
                "3": [2, 4],
                "4": [3, 5],
                "5": [4]
            }

        Args:
            num_shelves (int): Total number of shelves in the warehouse, this should be taken from NUM_SHELVES key placed in config file.

        Returns:
            aisle_shelves (dict): aisle_id to its list of shelves
            adjacency (dict): aisle_id to a list of neighbor aisles
        """
        
        aisle_shelves = {}
        adjacency = {}

        aisle_id = 1
        shelf = 1

        while shelf <= num_shelves:
            if shelf + 1 <= num_shelves:
                aisle_shelves[str(aisle_id)] = [shelf, shelf + 1]
                shelf += 2
            else:
                # Odd shelf
                aisle_shelves[str(aisle_id)] = [shelf]
                shelf += 1
            aisle_id += 1

        # adjacency aisles are consecutive
        max_aisle = aisle_id - 1
        for i in range(1, max_aisle + 1):
            neighbors = []
            if i > 1:
                neighbors.append(i - 1)
            if i < max_aisle:
                neighbors.append(i + 1)
            adjacency[str(i)] = neighbors

        return aisle_shelves, adjacency


    def valid_config(self) -> bool:
        """
        Basic validation for the .json config file. 
        It provides checks for:
            - required keys existence
            - aisle IDs consistency, references
            - numeric constraints (non-negative numbers)
            - shelves and aisles are consecutive integers
            - every aisle having defined pallet drop/take offsets

        Returns:
            bool: True if config is valid.
            
        Raises:
            ValueError: If some of the values are identified as invalid.

        """
        
        invalid_keys_errors = []
        aisle_consistency_check_fields = ["AISLE_PALLET_DROP_OFFSETS", "AISLE_PALLET_TAKE_OFFSETS"]
        # Check for required keys
        missing_keys = [k for k in self.REQUIRED_KEYS if k not in self.config]
        if missing_keys:
            invalid_keys_errors.append(f"Invalid fields in config file: missing required config keys {missing_keys}")

        if not missing_keys:
            generate_aisles = self.config.get("GENERATE_WAREHOUSE_STANDARD_AISLES", False)
            num_shelves = self.config["NUM_SHELVES"]

            # validate AISLE_SHELVES_CONNECTIONS, AISLE_ADJACENCY keys only in not generated aisles configuration
            if not generate_aisles:
                for key in ["AISLE_SHELVES_CONNECTIONS", "AISLE_ADJACENCY"]:
                    if key not in self.config:
                        invalid_keys_errors.append(
                            f"Missing {key} in config file (required when GENERATE_WAREHOUSE_STANDARD_AISLES=False)"
                        )
                    else:
                        aisle_shelves_connections = self.config["AISLE_SHELVES_CONNECTIONS"]
                        # Collect aisle IDs and shelf numbers
                        aisle_ids = set(aisle_shelves_connections.keys())
                        shelf_ids = {shelf for shelves in aisle_shelves_connections.values() for shelf in shelves}
                        
                        # Shelves must be consecutive
                        if isinstance(num_shelves, int) and num_shelves > 0:
                            expected_shelves = set(range(1, num_shelves + 1))
                            if shelf_ids != expected_shelves:
                                missing = expected_shelves - shelf_ids
                                extra = shelf_ids - expected_shelves
                                if missing:
                                    invalid_keys_errors.append(f"Missing shelf IDs in AISLE_SHELVES_CONNECTIONS: {sorted(missing)} (expected 1..{num_shelves})")
                                if extra:
                                    invalid_keys_errors.append(f"Unexpected shelf IDs in AISLE_SHELVES_CONNECTIONS: {sorted(extra)} (num_shelves={num_shelves})")

                        # Aisle IDs must be consecutive
                        expected_aisles = set(map(str, range(1, len(aisle_ids) + 1)))
                        if aisle_ids != expected_aisles:
                            missing = expected_aisles - aisle_ids
                            extra = aisle_ids - expected_aisles
                            if missing:
                                invalid_keys_errors.append(f"Missing aisle IDs in AISLE_SHELVES_CONNECTIONS: {sorted(missing)} (expected 1..{len(aisle_ids)})")
                            if extra:
                                invalid_keys_errors.append(f"Unexpected aisle IDs in AISLE_SHELVES_CONNECTIONS: {sorted(extra)})")
                        aisle_consistency_check_fields.append("AISLE_ADJACENCY")

                        # Check that adjacency references valid aisle IDs, aisle_adjacency should be represented as lists
                        for aisle_id, neighbors in self.config["AISLE_ADJACENCY"].items():
                            for neighbor in neighbors:
                                if str(neighbor) not in aisle_ids:
                                    invalid_keys_errors.append(f"Invalid AISLE_ADJACENCY reference from aisle ID: {aisle_id} to {neighbor}, not in AISLE_SHELVES_CONNECTIONS")

            else:
                aisle_shelves, adjacency = self.generate_standard_aisles(num_shelves)
                # assign generated values to config keys (later used in build_graph function)
                self.config["AISLE_SHELVES_CONNECTIONS"] = aisle_shelves
                self.config["AISLE_ADJACENCY"] = adjacency
                aisle_ids = set(aisle_shelves.keys())

            # Check aisle IDs consistency in each key based on values in "aisle_shelves_connections" or generated ones
            for key in aisle_consistency_check_fields:
                invalid_aisle_ids = [aisle_id for aisle_id in self.config[key].keys() if str(aisle_id) not in aisle_ids]
                if invalid_aisle_ids:
                    invalid_keys_errors.append(f"Invalid aisle IDs in {key}: {invalid_aisle_ids}, expected: {aisle_ids}")

            # Numeric keys must be positive
            # Additional constraint on integers: for shelves and slots number
            numeric_keys_int = [
                "NUM_SHELVES",
                "SLOTS_PER_SHELF",
                "PACKAGES_PER_SHELF_SLOT",
            ]

            numeric_keys_float = [
                "SLOT_PACKAGE_SPACING",
                "SLOT_SPACING",
                "AISLE_SPACING",
                "ENTRANCE_FIRST_SLOT_OFFSET",
                "PALLET_DROP_TAKE_OFFSET",
            ]

            for key in numeric_keys_int:
                if not isinstance(self.config[key], (int)) or self.config[key] < 0:
                    invalid_keys_errors.append(f"Invalid key: {key} must be a non-negative integer number, got {self.config[key]}")

            for key in numeric_keys_float:
                if not isinstance(self.config[key], (int, float)) or self.config[key] < 0:
                    invalid_keys_errors.append(f"Invalid key: {key} must be a non-negative integer or float number, got {self.config[key]}")


            # In the same way check the offsets
            for key in ["AISLE_PALLET_DROP_OFFSETS", "AISLE_PALLET_TAKE_OFFSETS"]:
                missing_offsets = aisle_ids - set(self.config[key].keys())
                if missing_offsets:
                    invalid_keys_errors.append(f"Invalid offset: missing offsets in {key} for aisles {sorted(missing_offsets)}")

                for aisle_id, offset in self.config[key].items():
                    if not isinstance(offset, (int, float)) or offset < 0:
                        invalid_keys_errors.append(f"Invalid offset: {offset} for aisle ID {aisle_id} in {key}")
                        
        if invalid_keys_errors:
            for error in invalid_keys_errors:
                # print all errors for debugging
                print(error)
            raise ValueError("Invalid warehouse config. See errors above.")
        
        print("Config file validated successfully.")
        return True

# Set path for config file
CONFIG_PATH = os.path.join(settings.BASE_DIR, "warehouse_utils", "warehouse_graph_config.json")

# Load config from external JSON file
with open(CONFIG_PATH, "r") as f:
    config = json.load(f)
warehouse_graph = WarehouseGraph(config)

# Test graph main
# if __name__ == "__main__":

#     # Load config from external JSON file
#     with open("warehouse_graph_config.json", "r") as f:
#         config = json.load(f)

#     wg = WarehouseGraph(config)

#     wg.draw_graph()