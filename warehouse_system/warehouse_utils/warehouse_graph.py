## Graph & Algorithm libraries
import networkx as nx
import matplotlib.pyplot as plt
from itertools import permutations
import math

# Loading saved file
import os
import json

# Functions variables transparency
from typing import Dict, List, Tuple, Any

class WarehouseGraph:
    """
    Represents the warehouse layout as a bidirectional weighted graph of possible employee walking paths.

    Graph definitions:
        - SN: Shelf Number
        - AISLE: corridor between two shelves SN[X] and SN[X+1], or connecting to a single shelf SN[X]
        - SLOT: a specific position in a row in an aisle

    Node types:
        - aisle_entrance:
            * entrance/exit node of an aisle between shelves SN[X] and SN[X+1]
            * only node connecting this aisle to the rest of the warehouse (other aisled entrances and pallet locations)
        - aisle_slot:
            * represents one of X positions in an aisle between shelves SN[X] and SN[X+1]
        - package_position:
            * represents available package on a shelf in a given aisle, in a given slot
            * can be definied in format: "AISLE:SN:SLOT:FLOOR", in this setting floors are not separate nodes; distance from aisle_slot to any floor is equal
        Special Nodes:
        - PALLET:DROP: 
            * place where employees drop collected pallets, collection process ends here
        - PALLET:TAKE: 
            * place where employees take empty pallets; collection process starts here

    High-level movement rules:
        - Inside an aisle: move between adjacent slots, or from slot to accessible packages
        - Aisle exits: move to nearest aisle entrances or PALLET:DROP nodes
        - PALLET nodes: directional movement to/from entrances

    * In current setting; warehouse is structured in a way that shortest paths to other aisles go through nearest entrances

    """

    def __init__(self, config: Dict[str, Any], mapping_path: str) -> None:
        """
        Initialize a directional warehouse graph from config.
        Additionaly create a dict to cache distances between nodes during shortest path computations.
        
        Args:
            config (dict): Configuration dictionary loaded from JSON

        """
        self.graph = nx.DiGraph()
        self.config = config
        self.default_edges = []
        self.mapping_path = mapping_path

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
        Builds nodes and edges in warehouse graph based on values specified in a validated config .json file.

        Connection rules:
            - [Bidirectional] edges between consecutive aisle_slots (slot s <=> s+1)
            - [Bidirectional] edges between aisle_slots and accessible package_position nodes
            - [Bidirectional] edges between adjacent aisle_entrances
            - [Directional] edges from aisle_entrances to PALLET:DROP
            - [Directional] edges from PALLET:DROP to PALLET:TAKE, only if collection not complete
            - [Directional] edges from PALLET:TAKE to one of the aisle_entrances

        Edge weights represent walking distance.

        """

        def _add_edge(n1: str, n2: str, weight: float | None = None) -> None:
            """
            Helper function in graph creation: add given edge to graph, saving it to default_edges
            This allows to later restore default weights.
            """

            # save to default nodes
            edge = {"n1": n1, "n2": n2, "weight": weight}
            self.default_edges.append(edge)

            # add edge to graph
            self.graph.add_edge(n1, n2, weight=weight)

        def _add_bidirectional_edge(n1: str, n2: str, weight: float | None = None) -> None:
            """
            Helper function in graph creation: Add two directed edges between nodes: n1 and n2 if not already present.
            """

            if not self.graph.has_edge(n1, n2):
                _add_edge(n1, n2, weight=weight)
            if not self.graph.has_edge(n2, n1):
                _add_edge(n2, n1, weight=weight)

        def _connect_pallet_nodes(
            offset_dict: Dict[str, float], pallet_node: str, aisle_entrances: Dict[str, str], directional: bool = True
        ) -> None:
            """
            Helper function in graph creation: Connect pallet node to entrances with given offsets.
            """
            
            for aisle_id, offset in offset_dict.items():
                entrance = aisle_entrances[aisle_id]
                if directional:
                    _add_edge(entrance, pallet_node, weight=offset)
                else:
                    _add_edge(pallet_node, entrance, weight=offset)

        def _add_extra_edges() -> None:
            """
            Function used to add extra edges to the graph based on user specifications in config file.
            """

            extra_edges = self.config.get("EXTRA_EDGES", [])
            for edge in extra_edges:
                n1 = edge.get("from")
                n2 = edge.get("to")
                weight = edge.get("weight")
                bidirectional = edge.get("bidirectional")

                # both nodes must already be present in a graph
                if n1 not in self.graph or n2 not in self.graph:
                    raise ValueError(
                        f"EXTRA_EDGES error: Nodes not exist in created graph. Missing: "
                        f"{n1 if n1 not in self.graph else ''} {n2 if n2 not in self.graph else ''}"
                    )

                # add this as a new edge if it not exist
                if not self.graph.has_edge(n1, n2):
                    # check if we want this edge to be added as bidirectional
                    if bidirectional:
                        _add_bidirectional_edge(n1, n2, weight=weight)
                    else:
                        _add_edge(n1, n2, weight=weight)
                    
                else:
                    # update weight in a graph and record in default_edges
                    self.graph[n1][n2]["weight"] = weight

                    no_edges = 1
                    if bidirectional:
                        no_edges = 2
                        self.graph[n2][n1]["weight"] = weight
                    # overwrite this edge/edges in default edges list
                    # following adding edges only by _add_edge function
                    # - if edge exist, it should always be in the default_edges
                    for def_edge in self.default_edges:
                        # aldo check if we should treat this weight as bidirectional
                        if (def_edge["n1"] == n1 and def_edge["n2"] == n2) or (bidirectional and def_edge["n1"] == n2 and def_edge["n2"] == n1):
                            def_edge["weight"] = weight

                            no_edges -= 1
                            # check if we still should wait for second edge
                            if no_edges == 0: 
                                break
        

        def _add_saved_weights() -> None:
            """
            If a mapping file exists and contains "edge_weights" filed, 
            set those saved weights for edges that already exist in the graph
            and currently have weight=None.
            """

            if not os.path.isfile(self.mapping_path):
                print(f"No saved weights added.")
                return 

            try:
                with open(self.mapping_path, "r") as f:
                    saved_mapping = json.load(f)
            except Exception as error:
                print(f"No saved weights added. Error with mapping file: {error}")
                return
            
            edge_weights = saved_mapping.get("edge_weights", {})
            if not edge_weights:
                return

            for edge, saved_weight in edge_weights.items():
                try:
                    n1, n2 = edge.split("||")
                except ValueError:
                    # skip malformed edges
                    print(f"Weight for nodes: {n1}, {n2}, edge: {edge} is malformed and was not loaded from mapping file.")
                    continue

                # Only update if edge exists and weight is currently None
                if self.graph.has_edge(n1, n2):
                    current = self.graph[n1][n2].get("weight")
                    if current is None:
                        self.graph[n1][n2]["weight"] = saved_weight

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
                raise ValueError("Invalid warehouse graph. Error:" \
                        f"Graph number of nodes/edges validation failed:\n"
                        f"- Expected nodes = {expected_nodes}, actual = {num_graph_nodes}\n"
                        f"- Expected edges = {expected_edges}, actual = {num_graph_edges}")

            print("Graph nodes and edges number validated successfully.")
            return True
        
        slots_per_shelf = self.config["SLOTS_PER_SHELF"]
        packages_per_slot = self.config["PACKAGES_PER_SHELF_SLOT"]
        floor_levels = self.config["FLOOR_LEVELS"]
        slot_spacing = self.config.get("SLOT_SPACING", None)
        slot_package_spacing = self.config["SLOT_PACKAGE_SPACING"] # this is required field (cannot be racalculated as these nodes are not represented in graph mapping)
        aisle_spacing = self.config.get("AISLE_SPACING", None)
        entrance_first_slot = self.config.get("ENTRANCE_FIRST_SLOT_OFFSET", None)
        aisle_pallet_drop_offsets = self.config.get("AISLE_PALLET_DROP_OFFSETS", {})
        pallet_take_aisle_offsets = self.config.get("AISLE_PALLET_TAKE_OFFSETS", {})
        pallet_drop_take_offset = self.config.get("PALLET_DROP_TAKE_OFFSET", None)

        # these values are always present (if not specified in config - they are generated during validation)
        aisle_adjacency = self.config["AISLE_ADJACENCY"]
        aisle_shelves_connections = self.config["AISLE_SHELVES_CONNECTIONS"]

        aisle_entrances = {}

        # Create aisle-shelf connections
        for aisle_id, shelves in aisle_shelves_connections.items():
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
        for aisle_id, neighbors in aisle_adjacency.items():
            entrance1 = aisle_entrances[aisle_id]
            for neighbor_id in neighbors:
                entrance2 = aisle_entrances[str(neighbor_id)]
                _add_bidirectional_edge(entrance1, entrance2, aisle_spacing)

        # Add PALLET:DROP/TAKE special nodes
        self.graph.add_node("PALLET:DROP", type="pallet_drop")
        self.graph.add_node("PALLET:TAKE", type="pallet_take")

        # Connect PALLET:DROP to PALLET:TAKE
        _add_edge("PALLET:DROP", "PALLET:TAKE", weight=pallet_drop_take_offset)
        
        # Connect PALLET:DROP and PALLET:TAKE to aisle entrances
        _connect_pallet_nodes(aisle_pallet_drop_offsets, "PALLET:DROP", aisle_entrances, directional=True)
        _connect_pallet_nodes(pallet_take_aisle_offsets, "PALLET:TAKE", aisle_entrances, directional=False)

        # Additionally validate the number of created nodes/edges
        _validate_created_nodes_edges()

        # add extra edges to the graph based on user specifications in config file
        _add_extra_edges()

        # add edges weight based on those saved in mapping file (if it exist)
        # if some edges/nodes not exist (in case of any error) - weights won't be loaded
        _add_saved_weights() 

    def graph_nodes_to_orderpackages(self, order_packages: List["OrderPackage"]) -> List[Tuple[str, "OrderPackage"]]:
        """
        Map warehouse graph nodes to Django OrderPackage.

        Args:
            order_packages (List[OrderPackage]): List of OrderPackage objects

        Returns:
            dict: Mapping {graph node (package package position in the graph): order package object}

        Raises:
            ValueError: If a package model location does not correspond to any node in the graph
        """

        packages_per_slot = self.config["PACKAGES_PER_SHELF_SLOT"]

        nodes_to_orderpackage = []
        for op in order_packages:
            package_node = self._package_node(
                op.package.location_shelf_number,
                # calculate related slot position in an aisle
                int((op.package.location_position_package_number - 1) / packages_per_slot) + 1,
                op.package.location_position_package_number
            )
            if package_node not in self.graph:
                raise ValueError(f"Package node {package_node} not found in warehouse graph.")
            nodes_to_orderpackage.append((package_node, op))
        return nodes_to_orderpackage


    def find_shortest_collection_path(self,
                                      node_to_packages: List[Tuple[str, "OrderPackage"]],
                                      weight_factor: float = 0.3,
                                      volume_factor: float = 0.1,
                                      distance_factor: float = 0.5,
                                      ) -> Tuple[List[Any], List[Any], Dict[str, Any]]:
        """
        Compute shortest (optimal) route that visits every package node exactly once, starting at 'PALLET:TAKE' and ending at 'PALLET:DROP'.
        It assumes that all given packages can be collected in a single trip (one pallet) and that the graph is connected.

        It uses a cost function that balances:
        - walking distance,
        - package weight (preferring heavier packages earlier),
        - and package volume (preferring larger boxes earlier).
        If multiple packages are on the same node, they are scored individually, but travel between them has zero cost (since they share position).

        Main steps involve:
        1. Build a full distance matrix of shortest path lengths between all nodes of interest (start, all package nodes, and end) using 
        Dijkstra's algorithm via 'networkx.shortest_path_length' funciton. In code - distance_matrix[x][y] is storing pairwise distances.
        * These results are cached to avoid recomputation.

        2. Scoring system
        - cost is assigned to the nodes, it combines normalized distance, weight, and volume
        - "reward" to favors heavier/larger packages in each aisle
        - tracks how many packages were already picked from that aisle (collected_in_aisle), so later ones in the same aisle have smaller pickup reward

        3. Two possible calculation strategies: 

            1) If the number of package nodes <= 7: run an exact solution Traveling Salesman / Hamiltonian-path search:  
                enumerate all permutations of the package nodes and compute total score (select path with the lowest one)
            2) If the number of package nodes > 7: run a greedy nearest-neighbor heuristic:  
                repeatedly move from the current node to the unvisited package with the lowest score until all are visited, then append the end node.
            
            Remarks:
            * Factorial cutoff of 7 is practical (7! = 5040 possible orders); 
              computing distances for each (using 'permutations(packages_nodes)') is feasible in real time.
            * For larger sets of nodes, brute-force is infeasible.
            * Using 'greedy nearest-neighbor heuristic' does not guarantee optimality but provides a reasonable approximation efficiently.

        Args:
            pallet_dims (tuple[float, float, float]): Dimensions of a standard pallet [L, W, H] in meters
            node_to_packages (list[tuple[str, OrderPackage]]): Mapped list linking graph node IDs to package objects.
            weight_factor (float): Importance of preferring heavier packages earlier
            volume_factor (float): Importance of preferring larger-volume packages earlier
            distance_factor (float): Weight of total walking distance in the cost function
            max_pallet_weight (float): Maximum allowed weight on pallet, used for normalization

        Returns:
            Tuple(tsp_node_order, tsp_package_id_order) (List[str], List[str]): 
            - Ordered list of node IDs giving the computed route
            - Ordered list of packages IDs related to graph nodes/computed route.

        Raises:
            ValueError: If some of the packages (nodes) are unreachable, meaning the node is a leaf.

        [References]
        - Traveling Salesman Problem (overview) / Exact brute-force / Hamiltonian path / Greedy / Nearest-Neighbor Heuristic:
          Baidoo, Evans & Oppong, Stephen. (2016). Solving the TSP using Traditional Computing Approach. 
          International Journal of Computer Applications. 152. 13-19. 10.5120/ijca2016911906.
          
          https://www.researchgate.net/profile/Evans-Baidoo/publication/309224559
        """
        
        def _get_distance(node_a: str, node_b: str) -> float:
            """
            Get the shortest path length between two nodes (using nx.shortest_path_length function with 'dijkstra' algorithm), 
            caching results into the distance matrix to avoid recomputation.

            [References]
            - https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.shortest_paths.generic.shortest_path_length.html#networkx.algorithms.shortest_paths.generic.shortest_path_length
            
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
            
            # Save both directions to cache
            self._distance_matrix_cache[node_a][node_b] = distance
            if node_b not in self._distance_matrix_cache:
                self._distance_matrix_cache[node_b] = {}
            self._distance_matrix_cache[node_b][node_a] = distance
            
            return distance

        def _package_score(node: str, package_id: str, current: str, collected_in_aisle: int, max_pallet_weight: float = 1200, max_pallet_volume: float = 1.20):
            """
            Scoring heuristics: Weighted score combining distance, weight, and volume (moving from current to node).
            Balancing 3 factors:
            - distance (shorter better), increases cost - penalty
            - weight (heavier packages favored within aisles), reduce cost - reward
            - volume (larger packages favored within aisles), reduce cost - reward

            As more packages are collected in the same aisle, the "pickup reward" decreases. Applying normalization to make values comparable.

            Returns:
                float: Weighted cost for visiting node
    
            """

            distance = distance_matrix[current][node]
            package = next(p for p in packages_data if p[0] == package_id)
            _, _, weight, volume = package

            # normalizing values
            norm_dist = distance / max_dist
            norm_weight = weight / max_pallet_weight
            norm_volume = volume / max_pallet_volume

            travel_cost = distance_factor * norm_dist
            # Track progress of packages already collected in this aisle
            total_in_aisle = len(packages_per_aisle[node_to_aisle[node]])
            progress_fraction = collected_in_aisle / (max(1, total_in_aisle))

            # Pickup reward to favour picking heavier/larger packages withini aisle first
            pickup_reward = (1.0 - progress_fraction) * (weight_factor * norm_weight + volume_factor * norm_volume)

            return travel_cost - pickup_reward

        # Track progress of collected packages in given aisle, creating aisle mapping
        node_to_aisle = {}
        for node, op in node_to_packages:
            aisle = self.graph.nodes[node].get("aisle")
            node_to_aisle[node] = aisle

        # Count of packages per aisle
        packages_per_aisle = {}
        for node, op in node_to_packages:
            aisle = node_to_aisle[node]
            packages_per_aisle.setdefault(aisle, []).append(str(op.id))
        
        # Expand package list with node info
        # Each entry = (package_id, node, weight, volume)
        packages_data = [
            (
                str(op.id),
                node,
                op.package.weight,
                op.package.length/100 * op.package.width/100 * op.package.height/100,
            )
            for node, op in node_to_packages
        ]

        # Build node set and group packages by node
        packages_nodes = list(set(node for node, _ in node_to_packages))

        grouped = {}
        for node, op in node_to_packages:
            grouped.setdefault(node, []).append(str(op.id))
        
        # Include start and end for distance calculations
        start_node="PALLET:TAKE"
        end_node="PALLET:DROP"
        all_nodes = [start_node] + packages_nodes + [end_node]

        # Compute shortest paths between all pairs (distance matrix)
        distance_matrix = {x: {y: _get_distance(x, y) for y in all_nodes} for x in all_nodes}

        # Determine maximum distance between any two nodes, max package volume and weight (for later normalization)
        max_dist = max(distance_matrix[a][b] for a in distance_matrix for b in distance_matrix[a])
        max_pallet_weight = max(p.package.weight for _, p in node_to_packages)
        max_pallet_volume = max(p.package.length/100 * p.package.width/100 * p.package.height/100 for _, p in node_to_packages)

        # Initialize aisle pickup counters
        aisle_collected_counts = {aisle: 0 for aisle in packages_per_aisle}

        # Compute average inter-node distance (excluding start/end self-loops)
        all_distances = []
        for a in distance_matrix:
            for b in distance_matrix[a]:
                if a != b:
                    all_distances.append(distance_matrix[a][b])


        ### Optimization of path search algorithm
        # Small number of packages: heuristic cutoff '7' - based on the factorial growth of permutations
        # Brute-Force Traveling Salesman Path (Hamiltonian Path)
        if len(packages_nodes) <= 7:
            best_score = float("inf")
            best_order = None
            
            # Exact TSP using permutations, try every possible visiting node order
            for order in permutations(packages_nodes):
                total_cost = 0
                current = start_node
                aisle_collected_counts = {aisle: 0 for aisle in packages_per_aisle}

                for node in order:
                    aisle = node_to_aisle[node]
                    for package_id in grouped[node]:
                        # Calculate cost based on distance, weight and volume of package
                        score = _package_score(node, package_id, current, aisle_collected_counts[aisle], 
                                               max_pallet_weight=max_pallet_weight, max_pallet_volume=max_pallet_volume)
                        total_cost += score
                        aisle_collected_counts[aisle] += 1
                        current = node
                
                # Add cost for final move to pallet drop point
                final_travel_cost = distance_factor * (distance_matrix[current][end_node] / max_dist)
                total_cost += final_travel_cost
                
                # Keep the best route, with lowest cost
                if total_cost < best_score:
                    best_score = total_cost
                    best_order = order

            tsp_node_order = [start_node] + [node for node in best_order] + [end_node]
            tsp_package_order = [package_id for node in best_order for package_id in grouped[node]]

        # Larger number of packages
        # Greedy/Nearest Neighbor Heuristic - fast, not always optimal
        else:
            tsp_node_order = [start_node]
            tsp_package_order = []

            remaining = packages_data.copy()
            current_node = start_node
            aisle_collected_counts = {aisle: 0 for aisle in packages_per_aisle}

            # Pick nearest remaining package until all nodes have been visited
            while remaining:
                next_package = min(
                    remaining,
                    key=lambda package: _package_score(package[1], package[0], current_node, aisle_collected_counts[node_to_aisle[package[1]]]),
                )

                id, node, _, _ = next_package
                aisle = node_to_aisle[node]

                tsp_node_order.append(node)
                tsp_package_order.append(id)

                current_node = node
                remaining.remove(next_package)
                aisle_collected_counts[aisle] += 1

            # Add return to pallet drop point
            tsp_node_order.append(end_node)

        return tsp_node_order, tsp_package_order


    def get_full_graph_path(self, tsp_order: List[str]) -> List[str]:
        """
        Build complete node path by connecting consecutive nodes via shortest paths.

        Args:
            tsp_order (List[str]): base path returned by TSP huristics

        Reutrns:
            full_path (List[str]): Ordered list of nodes representing the shortest route.
            Include all nodes between listed packages (tsp_order).

        """
        cleaned_order = [
            step[0] if isinstance(step, tuple) else step
            for step in tsp_order
        ]

        full_path = []

        for i in range(len(tsp_order) - 1):
            shortest_path = nx.shortest_path(self.graph, cleaned_order[i], cleaned_order[i + 1], weight="weight")
            if i > 0:
                # Exclude first node in path to avoid duplication
                shortest_path = shortest_path[1:]
            full_path.extend(shortest_path)
        
        return full_path


    def apply_default_edges(self) -> None:
        """
        Apply 'default_edges' (set based on initial config file) to self.graph.
        """

        # replay edges from default setting
        for edge in self.default_edges:
            n1, n2, default_weight = edge["n1"], edge["n2"], edge.get("weight", None)
            self.graph[n1][n2]["weight"] = default_weight


    def all_edges_have_weights(self) -> bool:
        """
        Return True if every edge in the graph has a non-None weight, otherwise False.
        """
        # fast path: stop on first missing weight
        for u, v, data in self.graph.edges(data=True):
            if data.get("weight") is None:
                return False
        return True
    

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
    

    def build_collection_with_quantities_from_tsp(self,tsp_order, pallet_collection):
        """
        Build step-by-step path from tsp_order and pallet packing result.

        Goal: adding to path PALLET:DROP and PALLET:TAKE nodes to correctly present finish of pallet collection
        """
        result = []
        
        for pallet_idx, pallet in enumerate(pallet_collection):
            result.append("PALLET:TAKE")

            # count quantities per package id in this pallet
            pallet_counts = {}
            for pkg_id in pallet:
                pallet_counts[pkg_id] = pallet_counts.get(pkg_id, 0) + 1

            # follow tsp_order and insert only those that exist in this pallet
            for node in tsp_order:
                if node in pallet_counts:
                    result.append(node)

            result.append("PALLET:DROP")
        
        return result
    