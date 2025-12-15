"""
Warehouse Analysis Script (warehouse_analyzer_main_process.py)

The main script that performs an analysis of warehouse order collection process (packages TSP order and pallet packing) 
based on the set of loaded packages and orders.
It generates combinations of distance, weight, volume factors and 
uses parallel processing using multiple CPU cores to evaluate their impact on each order.
Each 'worker' receives a parameter set and perform calcuations on every order.

The efficiency of each solution is tracked by these metrics:
- weight_preference_in_aisle_ratio
(mean ratio how often packages are chosen as they were sorted desc by weight in an aisle)

- volume_preference_in_aisle_ratio 
(mean ratio how often packages are chosen as they were sorted desc by volume in an aisle)

- heavier>10kg_above_light_count (count of packages that are heavier > 10kg and are placed above some lighter ones)

- heavier>2.0x_light_violation_count (count of packages that are 2x heavier and are placed above some lighter ones)

- distance_change_due_to_factors 
(path length difference (with_factors - without_factors) to a path when none of factors are applied, 
lower -> better -> meaning that factors decreased path length)

- avg_pallet_fill_ratio (average pallete fill ratio for order)

- pallet_efficiency (ratio used_pallets/theoretical_pallets, where theoretical pallets is the number derieved from
the sum of total packages volume devided by max_pallete_volume)

- num_pallets - total number of pallets used for order

Additional balancing metrics that allowed to distinguish ties (they are probably less imporant)
- fill_diff_last_two (fill difference between last two pallets)

- fill_avg_last_two (fill average of the last two pallets)

Results are saved to a CSV for further analysis.
"""

import time
import os
import csv
import multiprocessing
from itertools import product
from concurrent.futures import ProcessPoolExecutor, as_completed
from warehouse_utils.warehouse_config import get_warehouse_config
from warehouse_utils.warehouse_analysis.warehouse_analyzer_worker_process import init_worker, process_combination
from warehouse_utils.warehouse_analysis.data_loading_utils import load_orders, load_packages

if __name__ == "__main__":
    multiprocessing.set_start_method("spawn", force=True)

    # Setting output/input variables inside main process
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
    WAREHOUSE_UTILS_DIR = os.path.join(SCRIPT_DIR, "..")

    TEST_DATA_DIR = "warehouse_data\\generated_data"

    ORDERS_CSV = os.path.join(WAREHOUSE_UTILS_DIR, TEST_DATA_DIR, "orders.csv")
    ORDERS_CSV = os.path.abspath(ORDERS_CSV)

    PACKAGES_CSV = os.path.join(WAREHOUSE_UTILS_DIR, TEST_DATA_DIR, "packages.csv")
    ORDERS_CSV = os.path.abspath(ORDERS_CSV)

    WAREHOUSE_CONFIG = os.path.join(WAREHOUSE_UTILS_DIR, "warehouse_graph_config.json")
    WAREHOUSE_CONFIG = os.path.abspath(WAREHOUSE_CONFIG)

    MAPPING_PATH = os.path.join(WAREHOUSE_UTILS_DIR, "warehouse_mapping.json")
    MAPPING_PATH = os.path.abspath(MAPPING_PATH)

    ANALYSIS_OUTPUT_CSV = os.path.join(SCRIPT_DIR, "warehouse_analysis_results_20.csv")

    # Load packages/orders data and config file
    cfg = get_warehouse_config(WAREHOUSE_CONFIG)
    orders = load_orders(ORDERS_CSV)
    packages = load_packages(PACKAGES_CSV)

    # Defining test parameters ranges (currently set to test ranges from 0.15 to 0.9, with 0.15 step)
    test_range = [round(i * 0.01, 2) for i in range(15, 100, 15)]
    weight_factors = test_range
    volume_factors = test_range

    # trying higher factors for distance
    distance_factors = [round(i * 0.2, 2) for i in range(1, 10, 1)]

    # Preparing analysis environment
    # and generate all parameter combinations
    tasks = list(product(distance_factors, weight_factors, volume_factors))
    
    # Setting up the maximum number of workers based on cpu count (safely using only half of CPU cores)
    num_cpus = multiprocessing.cpu_count()
    num_workers = max(1, int(num_cpus/2))

    results = []
    start_time = time.time()
    
    # Starting parallel execution
    with ProcessPoolExecutor(
        max_workers=num_workers, initializer=init_worker, initargs=(cfg, MAPPING_PATH, orders, packages)) as executor:
        # Execution of callable
        futures = [executor.submit(process_combination, df, wf, vf) for df, wf, vf in tasks]
        for future in as_completed(futures):
            # Safely load local results from worker to global list
            try:
                results.extend(future.result())
            except Exception as e:
                print(f"Worker failed with error: {e}")

    total_time = time.time() - start_time
    print(f"Total time taken for analysis, using {num_workers} cores: {total_time:.2f} seconds")

    # Saving results to csv for further analysis
    if results:
        results_keys = list(results[0].keys())
        with open(ANALYSIS_OUTPUT_CSV, "w", newline="", encoding="utf-8") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=results_keys)
            writer.writeheader()
            writer.writerows(results)