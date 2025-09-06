import json
import networkx as nx
import matplotlib.pyplot as plt
import math
from typing import Dict, List, Tuple, Any
import os
from django.conf import settings

from itertools import permutations, product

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
        Additionaly create a dict to cache distances between nodes during shortest path computations.
        
        Args:
            config (dict): Configuration dictionary loaded from JSON

        """
        self.graph = nx.DiGraph()
        self.config = config
        self.build_graph()

        self._distance_matrix_cache: Dict[str, Dict[str, float]] = {}

    ### Helpers to set up the names of the nodes
    def _aisle_name(self, shelves: List[int]) -> str:
        """Return aisle name for given shelf pair(s)."""
        return f"SN{'_SN'.join(map(str, shelves))}"

    def _slot_node(self, aisle: str, slot: int) -> str:
        """Return slot node identifier for given aisle and position (slot)."""
        return f"AISLE:{aisle}:SLOT{slot}"

    def _entrance_node(self, aisle: str) -> str:
        """Return entrance node identifier for given aisle."""
        return f"ENTRANCE:{aisle}"

    def _package_node(self, shelf: int, slot: int, package_id: int) -> str:
        """Return package node identifier for given shelf-slot."""
        return f"PACKAGE:SN{shelf}:SLOT{slot}:ID{package_id}"
    

    ### Graph Utils
    def build_graph(self) -> None:
        """
        Builds the graph based on the nodes and edges values specified in a validated config .json file.
        """

        def _add_bidirectional_edge(n1: str, n2: str, weight: float) -> None:
            """
            Helper function in graph creation: Add two directed edges between nodes: n1 and n2 if not already present.
            """

            if not self.graph.has_edge(n1, n2):
                self.graph.add_edge(n1, n2, weight=weight)
            if not self.graph.has_edge(n2, n1):
                self.graph.add_edge(n2, n1, weight=weight)

        def _connect_pallet_nodes(
            offset_dict: Dict[str, float], pallet_node: str, aisle_entrances: Dict[str, str], directional: bool = True
        ) -> None:
            """
            Helper function in graph creation: Connect pallet node to entrances with given offsets.
            """
            
            for aisle_id, offset in offset_dict.items():
                entrance = aisle_entrances[aisle_id]
                if directional:
                    self.graph.add_edge(entrance, pallet_node, weight=offset)
                else:
                    self.graph.add_edge(pallet_node, entrance, weight=offset)
                    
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
                aisle = self._aisle_name(shelves)

                package_aisle_position = 1

                # Slot nodes in the aisle
                for slot in range(1, slots_per_shelf + 1):
                    slot_node = self._slot_node(aisle, slot)
                    self.graph.add_node(slot_node, type="aisle_slot", aisle=aisle, slot=slot)

                    # Connect consecutive slots
                    if slot > 1:
                        prev_node = self._slot_node(aisle, slot - 1)
                        # Make bidirectional movement possible
                        _add_bidirectional_edge(prev_node, slot_node, slot_spacing)
                    
                    # Add package nodes per shelf-slot (each aisle can have 1 or 2 shelves)
                    for shelf in shelves:
                        for package_pos in range(package_aisle_position, packages_per_slot + package_aisle_position):
                            package_node = self._package_node(shelf, slot, package_pos)
                            self.graph.add_node(
                                package_node,
                                type="package_position",
                                aisle=aisle,
                                shelf=shelf,
                                slot=slot,
                                package_pos=package_pos,
                                floors=floor_levels,
                            )

                            _add_bidirectional_edge(slot_node, package_node, slot_package_spacing)
                    
                    package_aisle_position = package_aisle_position + packages_per_slot

                # Add entrance/exit node for this aisle
                entrance_node = self._entrance_node(aisle)
                aisle_entrances[aisle_id] = entrance_node
                self.graph.add_node(entrance_node, type="aisle_entrance", aisle=aisle)

                # Connect entrance to first slot
                first_slot_node = self._slot_node(aisle, 1)
                # Make bidirectional movement possible
                _add_bidirectional_edge(entrance_node, first_slot_node, entrance_first_slot)

            # Connect entrances between adjacent aisles
            for aisle_id, neighbors in self.config["AISLE_ADJACENCY"].items():
                entrance1 = aisle_entrances[aisle_id]
                for neighbor_id in neighbors:
                    entrance2 = aisle_entrances[str(neighbor_id)]
                    _add_bidirectional_edge(entrance1, entrance2, aisle_spacing)

            # Add PALLET:DROP/TAKE special nodes
            self.graph.add_node("PALLET:DROP", type="pallet_drop")
            self.graph.add_node("PALLET:TAKE", type="pallet_take")

            # Connect PALLET:DROP to PALLET:TAKE
            self.graph.add_edge("PALLET:DROP", "PALLET:TAKE", weight=pallet_drop_take_offset)

            # Connect PALLET:DROP and PALLET:TAKE to aisle entrances
            _connect_pallet_nodes(aisle_pallet_drop_offsets, "PALLET:DROP", aisle_entrances, directional=True)
            _connect_pallet_nodes(pallet_take_aisle_offsets, "PALLET:TAKE", aisle_entrances, directional=False)

            # Additionally validate the number of created nodes/edges
            _validate_created_nodes_edges()

    def map_packages_to_graph_nodes(self, packages: List[Any]) -> List[str]:
        """
        Map Django Package objects to their corresponding nodes in the warehouse graph.

        Args:
            packages (List[Package]): List of Package model instances.

        Returns:
            List[str]: List of graph node names corresponding to the package package position in the graph.

        Raises:
            ValueError: If a package model location does not correspond to any node in the graph.
        """

        package_nodes = []
        packages_per_slot = self.config["PACKAGES_PER_SHELF_SLOT"]

        for package in packages:
            package_node = self._package_node(
                package.location_shelf_number,
                int(package.location_position_number / packages_per_slot) + 1,  # calculate related slot position in an aisle
                package.location_position_number
            )
            if package_node not in self.graph:
                raise ValueError(f"Package node {package_node} not found in warehouse graph.")
            package_nodes.append(package_node)

        return package_nodes

    def find_shortest_collection_path(self, packages: List[Any], start_node="PALLET:TAKE", end_node="PALLET:DROP"
                                      ) -> Tuple[List[str], List[str]]:
        """
        Compute the optimal path (using approximate TSP from NetworkX library) to collect all given packages in the graph.
        Assumptions for this calculations:
        - path should start at PALLET:TAKE and ends at PALLET:DROP nodes.
        - path is calculated assuming we are able to collect all packages at once (put them on a one pallete).

        Main steps involve:
        1. Compute a distance matrix of shortest paths between all nodes.
        2. Solve the Traveling Salesman Problem (TSP) to minimize total travel.
            Use nx.approximation.traveling_salesman_problem (fast heuristic).
        This will require to explore local permutations of nodes in that path to check if multiple paths yield the same length.

        Args:
            packages (list[Package]): List of Package model instances.

        Returns:
            Tuple[List[str], List[str]]: 
                - List of node IDs that approximate the shortest route visiting all packages,
                - Ordered list of nodes/packages representing the shortest route (including all nodes between listed packages).

        Raises:
            ValueError: If some of the packages are not "reachable", meaning the node is a leaf.

        [References]
        - https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.shortest_paths.generic.shortest_path_length.html#networkx.algorithms.shortest_paths.generic.shortest_path_length
        - https://networkx.org/documentation/stable/reference/algorithms/approximation.html#module-networkx.algorithms.approximation.traveling_salesman
        - https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.approximation.traveling_salesman.traveling_salesman_problem.html#networkx.algorithms.approximation.traveling_salesman.traveling_salesman_problem
        - http://en.wikipedia.org/wiki/Travelling_salesman_problem

        """

        def _get_distance(node_a: str, node_b: str) -> float:
            """
            Get the shortest path length between two nodes, caching results into the distance matrix to avoid recomputation.
            """
            if node_a not in self._distance_matrix_cache:
                self._distance_matrix_cache[node_a] = {}

            if node_b in self._distance_matrix_cache[node_a]:
                return self._distance_matrix_cache[node_a][node_b]

            if node_a == node_b:
                distance = 0
            else:
                try:
                    distance = nx.shortest_path_length(self.graph, node_a, node_b, weight="weight")
                # Raise an exception if a node is unreachable (a leaf)
                except nx.NetworkXNoPath:
                    raise ValueError(f"No path exists between nodes {node_a} and {node_b}. Warehouse graph is incomplete.")

            # Save both directions
            self._distance_matrix_cache[node_a][node_b] = distance
            if node_b not in self._distance_matrix_cache:
                self._distance_matrix_cache[node_b] = {}
            self._distance_matrix_cache[node_b][node_a] = distance

            return distance

        # Map package model object to graph nodes
        packages_nodes = self.map_packages_to_graph_nodes(packages)

        # Nodes to consider in TSP: packages only (start/end fixed)
        nodes_to_visit = [start_node] + packages_nodes + [end_node]

        # Compute shortest paths between all pairs (distance matrix)
        distance_matrix = {}
        for x in nodes_to_visit:
            distance_matrix[x] = {}
            for y in nodes_to_visit:
                distance_matrix[x][y] = _get_distance(x, y)


        ### SOLUTION #1 (return only one path calculated by heuristics)
        # Use NetworkX’s approximation TSP solver
        tsp_order = nx.approximation.traveling_salesman_problem(nx.Graph(distance_matrix), cycle=False, weight="weight", nodes=packages_nodes)

        # Full TSP path including start and end nodes
        if tsp_order[0] != start_node:
            tsp_order.insert(0, start_node)
        if tsp_order[-1] != end_node:
            tsp_order.append(end_node)

        # Build complete node path by connecting consecutive nodes via shortest paths
        full_path = []

        for i in range(len(tsp_order) - 1):
            shortest_path = nx.shortest_path(self.graph, tsp_order[i], tsp_order[i + 1], weight="weight")
            if i > 0:
                # Exclude first node in path to avoid duplication
                shortest_path = shortest_path[1:]
            full_path.extend(shortest_path)
        
        return tsp_order, full_path

        ### SOLUTION #2 (return all shortest paths having the same distance) - not efficient for a lot a packages
        # Try all permutations of packages order
        # best_length = float("inf")
        # best_orders = []

        # for permutation in itertools.permutations(packages):
        #     order = [start_node] + list(permutation) + [end_node]

        #     # Compute path length for this permutation
        #     length = sum(distance_matrix[order[i]][order[i+1]] for i in range(len(order)-1))

        #     if length < best_length:
        #         best_length = length
        #         best_orders = [order]
        #     elif length == best_length:
        #         best_orders.append(order)

        # # Convert best orders into actual full graph paths
        # all_full_paths = []
        # for order in best_orders:
        #     full_path = []
        #     for i in range(len(order) - 1):
        #         shortest_path = nx.shortest_path(self.graph, order[i], order[i+1], weight="weight")
        #         if i > 0:
        #             # Exclude first node in path to avoid duplication
        #             shortest_path = shortest_path[1:]
        #         full_path.extend(shortest_path)
        #     all_full_paths.append(full_path)

        # return all_full_paths

    # TODO: implement to support packing algorithm 
    def generate_aisles_permutations(self, tsp_order: List[str]) -> Tuple[List[List[str]], int]:
        """
        Explore all possible permutations of package nodes in the same aisles in given path to check if multiple paths yield the same length.

        Args:
            tsp_order (List[str]): base path returned by TSP huristics

        Reutrns:
            List[List[str]]: list of all paths that yield the same lenth.
            int: common path length of all returned paths.

        """
        def _path_length(order):
            """Compute total weight of a full path."""
            total = 0
            for i in range(len(order) - 1):
                total += nx.shortest_path_length(self.graph, order[i], order[i + 1], weight="weight")
            return total

        # Group packages by aisle while preserving order of aisles
        aisle_groups = []
        aisle_to_nodes = {}

        # Skip start end nodes
        for node in tsp_order[1:-1]:
            aisle = self.graph.nodes[node]["aisle"]
            if aisle not in aisle_to_nodes:
                aisle_to_nodes[aisle] = []
                aisle_groups.append(aisle)
            aisle_to_nodes[aisle].append(node)

        # Prepare permutations for aisles (only >1 node)
        aisle_perms = []
        for aisle in aisle_groups:
            nodes = aisle_to_nodes[aisle]
            if len(nodes) > 1:
                aisle_perms.append(list(permutations(nodes)))
            else:
                aisle_perms.append([tuple(nodes)])

        start_node = tsp_order[0]
        end_node = tsp_order[-1]
        best_distance = _path_length(tsp_order)

        all_paths = []

        # Generate combinations across aisles using product (lazy)
        for combined in product(*aisle_perms):
            candidate = [start_node] + [node for tuple in combined for node in tuple] + [end_node]
            if _path_length(candidate) == best_distance:
                all_paths.append(candidate)

        return all_paths, best_distance
        

    def draw_graph(self, path: List[str] = None, packages: List[str] = None) -> None:
        """
        Draws the warehouse graph with matplotlib + networkx.
        Different node types got different colors.
        If path argument is given - draw the warehouse graph with this path highlighted.
        If packages argument is given - highlight selected packages.

        ** Simple visualization to validate the graph

        Optional Args:
            path (List[str]): List of node IDs representing the path

        """
        
        # Create random nodes mappings
        mapping = nx.spring_layout(self.graph, seed=123)

        # Split nodes by their types
        node_types = {"package_position": "purple",
                    "aisle_slot": "blue",
                    "aisle_entrance": "orange",
                    "pallet_drop": "red",
                    "pallet_take": "green"}

        for node_type, color in node_types.items():
            nodelist = [node for node, data in self.graph.nodes(data=True) if data.get("type") == node_type]
            nx.draw_networkx_nodes(self.graph, mapping, nodelist=nodelist, node_color=color, node_size=80, label=node_type)

        # Draw edges
        nx.draw_networkx_edges(self.graph, mapping, alpha=0.5)

        # Draw path if given edges on top
        if path and len(path) > 1:
            path_edges = list(zip(path[:-1], path[1:]))
            nx.draw_networkx_edges(self.graph, mapping, edgelist=path_edges, edge_color="red", width=2, label="Shortest Path")

        if packages:
            nx.draw_networkx_nodes(self.graph, mapping,nodelist=packages,node_color="yellow",edgecolors="black",node_size=150,label="target_package")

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

### TESTING GRAPH
# if __name__ == "__main__":

#     # Load config from external JSON file
#     with open("warehouse_graph_config.json", "r") as f:
#         config = json.load(f)

#     wg = WarehouseGraph(config)

#     example_packages = [
#         "PACKAGE:SN1:SLOT1:ID1",
#         "PACKAGE:SN2:SLOT3:ID8",
#         "PACKAGE:SN3:SLOT2:ID4",
#         "PACKAGE:SN4:SLOT2:ID4",
#     ]

#     try:
#         tsp_order, shortest_path = wg.find_shortest_collection_path(example_packages)
#         print("Shortest path:")
#         print(shortest_path)
#         print("Generated aisles permutations: ")
#         same_distance_paths, distance = wg.generate_aisles_permutations(tsp_order)
#         print(same_distance_paths)
#         print("Common distance: ", distance)

#         wg.draw_graph(shortest_path, example_packages)

#     except ValueError as e:
#         print(f"Error computing shortest path: {e}")
