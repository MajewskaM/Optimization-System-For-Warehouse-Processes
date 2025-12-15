"""
Warehouse Analysis Script (warehouse_analyzer_worker_process.py)

Script defining worker functions for parallel warehouse analysis.
Each worker initializes global objects to store:
- warehouse graph, 
- pallet_packing module functions, 
- orders and packages
Those are variables later used by each initiated process 
(during concurrent execution in main script - warehouse_analyzer_main_process.py file).

Workflow: each 'worker' receives a parameter set and perform calcuations to evaluate every order. Store results in local list.

"""
import os
import numpy as np
from collections import defaultdict
from typing import List
from warehouse_utils.warehouse_analysis.data_loading_utils import OrderPackage, Package, PALLET_DIMS

# Globals inside worker processes (used by processes assigned to worker)
WAREHOUSE_GRAPH = None
PALLETE_UTILS = None
ORDERS = None
PACKAGES = None

def init_worker(cfg, mapping_path, orders, packages):
    """
    Function called by ProcessPoolExecutor in main script (warehouse_analyzer_main_process.py)
    Initialize global variables once per worker, avoiding reloading it when processing tasks.

    Args:
        cfg (dict): Configuration dictionary for warehouse graph
        mapping_path (str): Path to the node mapping data (used to load already saved weights)
        orders (dict): Dictionary of all Orders to be processed (linking packages ids with its quantity)
        packages (dict): Dictionary of all Packages used in orders (also providing packages metadata)
    
    """
    global WAREHOUSE_GRAPH, PALLETE_UTILS, ORDERS, PACKAGES
    from warehouse_utils.warehouse_graph import WarehouseGraph
    import warehouse_utils.pallete_packing as pu

    WAREHOUSE_GRAPH = WarehouseGraph(cfg, mapping_path)
    PALLETE_UTILS = pu
    ORDERS = orders
    PACKAGES = packages

def node_to_aisle(node_id: str) -> str:
    """Helper function to extract aisle ID from node string."""
    if node_id.startswith("PACKAGE"):
        parts = node_id.split(":")
        return f"{parts[1]}"
    return "PALLET"

def process_combination(df, wf, vf):
    """
    Worker task used to simulate order collection process (path establishment + pallet packing) for each given order.
    Then it perform warehouse analysis and save calculated performance metrics.

    Args:
        df (float): Distance factor
        wf (float): Weight factor
        vf (float): Volume factor

    Returns:
        local_results (List[dict]):
            A list of computed results, one per order (refer to metrics shown in comment section in main process script)
    """

    wg = WAREHOUSE_GRAPH
    pu = PALLETE_UTILS
    orders = ORDERS
    packages = PACKAGES

    # List to store local results per order
    local_results = []

    # Running each order from order set with given set of parameters
    for order_id, order_items in orders.items():
        print(f"PID={os.getpid()} | Processing order {order_id}... distance_factor={df},weight_factor={wf},volume_factor={vf} ")

        # Build OrderPackage objecs based on the data
        order_packages = []
        for pid, qty in order_items:
            package_data = packages[pid]
            package_obj = Package(pid, package_data)
            order_packages.append(OrderPackage(order_id, package_obj, qty))

        # Map order packages to corresponding graph nodes (simulate Django's graph_nodes_to_orderpackages)
        node_order_package_list = wg.graph_nodes_to_orderpackages(order_packages)

        # Compute distance-only path (baseline shortest path)
        tsp_node_order_distance_only, tsp_package_order_distance_only =  wg.find_shortest_collection_path(
            node_to_packages=node_order_package_list,
            heuristic_cutoff=8,
            weight_factor=0,
            volume_factor=0,
            distance_factor=1
        )

        # Compute optimal (weighted) collection path (including weight/volume/distance factors)
        tsp_node_order_weighted, tsp_package_order_weighted = wg.find_shortest_collection_path(
            node_to_packages=node_order_package_list,
            heuristic_cutoff=8,
            weight_factor=wf,
            volume_factor=vf,
            distance_factor=df
        )

        # Measure difference between distance-only vs weighted paths
        # to check whether prioritizing weight/volume increased or decreased total walking distance
        distance_only_total = sum(
            wg._distance_matrix_cache[tsp_node_order_distance_only[i]][tsp_node_order_distance_only[i + 1]]
            for i in range(len(tsp_node_order_distance_only) - 1)
        )

        weighted_total = sum(
            wg._distance_matrix_cache[tsp_node_order_weighted[i]][tsp_node_order_weighted[i + 1]]
            for i in range(len(tsp_node_order_weighted) - 1)
        )

        distance_change_due_to_factors = weighted_total - distance_only_total

        # Group collected packages per aisle
        aisle_packages = defaultdict(list)
        for package_id in tsp_package_order_weighted:
            op = next(op for op in order_packages if str(op.id) == package_id)
            aisle = node_to_aisle(next(node for node, order_package in node_order_package_list if order_package == op))
            aisle_packages[aisle].append(op.package)

        # Measure weight/volume preference within each aisle 
        # by checking if packages weight/volume is collected in descending order
        weight_volume_preference_score = {}
        for aisle, packages_in_aisle in aisle_packages.items():
            weights = [p.weight for p in packages_in_aisle]
            volumes = [p.volume for p in packages_in_aisle]
            
            # Number of packages collected in descending order
            descending_weight_count = sum(1 for i in range(len(weights)-1) if weights[i] >= weights[i+1])
            descending_volume_count = sum(1 for i in range(len(volumes)-1) if volumes[i] >= volumes[i+1])
            
            weight_volume_preference_score[aisle] = {
                "weight_desc_ratio": descending_weight_count / max(len(weights)-1, 1),
                "volume_desc_ratio": descending_volume_count / max(len(weights)-1, 1),
            }

        # Exclude aisles without packages comparisons (aisle with only one package to collect) from the mean calculation
        weight_ratios = [v["weight_desc_ratio"] for v in weight_volume_preference_score.values() if v["weight_desc_ratio"] != 0]
        volume_ratios = [v["volume_desc_ratio"] for v in weight_volume_preference_score.values() if v["volume_desc_ratio"] != 0]

        overall_weight_ratio = np.mean(weight_ratios) if weight_ratios else 0
        overall_volume_ratio = np.mean(volume_ratios) if volume_ratios else 0

        ordered_packages = []
        for op_id in tsp_package_order_weighted:
            op = next((op for op in order_packages if str(op.id) == op_id), None)
            ordered_packages.append(op)

        # Build Box objects
        boxes = []
        for order_package in ordered_packages:
            for _ in range(order_package.quantity):
                boxes.append(
                    pu.Box(
                        # Dimensions are already in meters
                        order_package.package.length,
                        order_package.package.width,
                        order_package.package.height,
                        order_package.package.weight,
                        index=str(order_package.id),
                    )
                )

        # Run pallet packing algorithm
        _, pack_metrics = pu.pack_with_beam_max_fill(
            pallet_dims=PALLET_DIMS, boxes=boxes , performance_tracking=True
        )

        local_results.append({
            "weight_factor": wf,    
            "volume_factor": vf,
            "distance_factor": df,

            # Preference priorities
            "weight_preference_in_aisle_ratio": overall_weight_ratio,
            "volume_preference_in_aisle_ratio": overall_volume_ratio,

            # Pallet stacking violations
            "heavier>10kg_above_light_count": pack_metrics["heavier>10kg_above_light_count"],
            "heavier>2.0x_light_violation_count": pack_metrics["heavier>2.0x_light_violation_count"],
            
            # Route change when factors are applied
            "distance_change_due_to_factors": distance_change_due_to_factors,

            # Packing efficiency
            "avg_pallet_fill_ratio": pack_metrics["avg_pallet_fill_ratio"],
            "pallet_efficiency": pack_metrics["pallet_usage_efficiency"],
            "num_pallets": pack_metrics["num_pallets"],

            # Additional metrics - balance metrics application on last two pallets
            "fill_diff_last_two": pack_metrics["fill_diff_last_two"],
            "fill_avg_last_two": pack_metrics["fill_avg_last_two"],

        })
        
    return local_results