# File providing utils for config file validation and processing
import os
import json

# Functions variables transparency
from typing import Dict, Tuple, List

REQUIRED_KEYS = [
    "NUM_SHELVES",
    "SLOTS_PER_SHELF",
    "SHELF_DEPTH",
    "PACKAGES_PER_SHELF_SLOT",
    "SLOT_PACKAGE_SPACING",
    "SLOT_WIDTH",
    "FLOOR_LEVELS",
    "GENERATE_WAREHOUSE_STANDARD_AISLES",
]

# Funciton to enrich the config file with common generated values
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


def validate_config(config):
    """
    Logic validation for the .json config file. 
    It provides checks for:
        - required keys existence
        - aisle IDs consistency, references
        - numeric constraints (non-negative numbers)
        - shelves and aisles are consecutive integers
        - every aisle having defined pallet drop/take offsets

    Raises:
        ValueError: If some of the values are identified as invalid.

    """
    
    invalid_keys_errors = []
    off_sets_to_check = []
    aisle_consistency_check_fields = []
    if "AISLE_PALLET_DROP_OFFSETS" in config:
        off_sets_to_check.append("AISLE_PALLET_DROP_OFFSETS")

    if "AISLE_PALLET_TAKE_OFFSETS" in config:
        off_sets_to_check.append("AISLE_PALLET_TAKE_OFFSETS")
    aisle_consistency_check_fields = off_sets_to_check
    
    # Check for required keys
    missing_keys = [k for k in REQUIRED_KEYS if k not in config]
    if missing_keys:
        invalid_keys_errors.append(f"Invalid fields in config file: missing required config keys {missing_keys}")

    if not missing_keys:
        generate_aisles = config.get("GENERATE_WAREHOUSE_STANDARD_AISLES", False)
        num_shelves = config["NUM_SHELVES"]

        # validate AISLE_SHELVES_CONNECTIONS, AISLE_ADJACENCY keys only in not generated aisles configuration
        if not generate_aisles:
            for key in ["AISLE_SHELVES_CONNECTIONS", "AISLE_ADJACENCY"]:
                if key not in config:
                    invalid_keys_errors.append(
                        f"Missing {key} in config file (required when GENERATE_WAREHOUSE_STANDARD_AISLES=False)"
                    )
                else:
                    aisle_shelves_connections = config["AISLE_SHELVES_CONNECTIONS"]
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
                    for aisle_id, neighbors in config["AISLE_ADJACENCY"].items():
                        for neighbor in neighbors:
                            if str(neighbor) not in aisle_ids:
                                invalid_keys_errors.append(f"Invalid AISLE_ADJACENCY reference from aisle ID: {aisle_id} to {neighbor}, not in AISLE_SHELVES_CONNECTIONS")

        else:
            aisle_shelves, adjacency = generate_standard_aisles(num_shelves)
            # assign generated values to config keys (later used in build_graph function)
            config["AISLE_SHELVES_CONNECTIONS"] = aisle_shelves
            config["AISLE_ADJACENCY"] = adjacency
            aisle_ids = set(aisle_shelves.keys())

        # Check aisle IDs consistency in each key based on values in "aisle_shelves_connections" or generated ones
        for key in aisle_consistency_check_fields:
            invalid_aisle_ids = [aisle_id for aisle_id in config[key].keys() if str(aisle_id) not in aisle_ids]
            if invalid_aisle_ids:
                invalid_keys_errors.append(f"Invalid aisle IDs in {key}: {invalid_aisle_ids}, expected: {aisle_ids}")

        # Numeric keys must be positive
        # Additional constraint on integers: for shelves and slots number
        numeric_keys_int = [
            "NUM_SHELVES",
            "SLOTS_PER_SHELF",
            "PACKAGES_PER_SHELF_SLOT",
            "SHELF_DEPTH",
            "SLOT_WIDTH",
        ]

        numeric_keys_float = [
            "SLOT_PACKAGE_SPACING",
            "SLOT_SPACING",
            "AISLE_SPACING",
            "ENTRANCE_FIRST_SLOT_OFFSET",
            "PALLET_DROP_TAKE_OFFSET",
        ]

        for key in numeric_keys_int:
            if key in config and (not isinstance(config[key], (int)) or config[key] < 0):
                invalid_keys_errors.append(f"Invalid key: {key} must be a non-negative integer number, got {config[key]}")

        for key in numeric_keys_float:
            if key in config and (not isinstance(config[key], (int, float)) or config[key] < 0):
                invalid_keys_errors.append(f"Invalid key: {key} must be a non-negative integer or float number, got {config[key]}")

        # In the same way check existing offsets
        for key in off_sets_to_check:
            for aisle_id, offset in config[key].items():
                if not isinstance(offset, (int, float)) or offset < 0:
                    invalid_keys_errors.append(f"Invalid offset: {offset} for aisle ID {aisle_id} in {key}")

        # Fill weights that are missing in config with None
        # AISLE_ADJACENCY values are already VALIDATED (based on them we set missing values in aisle_pallet_drop_offsets, pallet_take_aisle_offsets)
        aisle_pallet_drop_offsets = config["AISLE_PALLET_DROP_OFFSETS"]
        for key in config["AISLE_ADJACENCY"]:
            aisle_pallet_drop_offsets.setdefault(key, None)
        config["AISLE_PALLET_DROP_OFFSETS"] = aisle_pallet_drop_offsets

        pallet_take_aisle_offsets = config["AISLE_PALLET_TAKE_OFFSETS"]
        for key in config["AISLE_ADJACENCY"]:
            pallet_take_aisle_offsets.setdefault(key, None)
        config["AISLE_PALLET_TAKE_OFFSETS"] = pallet_take_aisle_offsets
        
        if "EXTRA_EDGES" in config:
            edges = config["EXTRA_EDGES"]
            if not isinstance(edges, list):
                invalid_keys_errors.append("EXTRA_EDGES must be a list of edge objects")
            else:
                for i, edge in enumerate(edges):
                    if not isinstance(edge, dict):
                        invalid_keys_errors.append(f"EXTRA_EDGES[{i}] must be a dict, got {type(edge).__name__}")
                        continue

                    # check for required keys in edges and its types
                    if "from" not in edge or "to" not in edge:
                        invalid_keys_errors.append(f"EXTRA_EDGES[{i}] is missing 'from' or 'to' key")
                        continue

                    if not isinstance(edge["from"], str) or not isinstance(edge["to"], str):
                        invalid_keys_errors.append(f"EXTRA_EDGES[{i}] 'from' and 'to' must be strings")

                    if "weight" in edge and not isinstance(edge["weight"], (int, float)):
                        invalid_keys_errors.append(f"EXTRA_EDGES[{i}] 'weight' must be int or float if present")


    if invalid_keys_errors:
        for error in invalid_keys_errors:
            # print all errors for debugging
            print(error)
        raise ValueError("Invalid warehouse config. See errors above.")
    
    print("Config file validated successfully.")

def get_warehouse_config(config_path) -> Dict:
    """
    Function used to return, if valid, config file from specified path.

    Args:
        config_path (str): path to file containg warehouse configuration

    Returns:
        dict: Valid config file in a dict form

    Raises:
        ValueError: If config is identified as invalid
    """

    # Load config from external JSON file
    with open(config_path, "r") as f:
        config = json.load(f)
    
    # This will raise exception for any mismatches with expected config format
    validate_config(config)
    
    # No exceptions raised, return valid config
    return config