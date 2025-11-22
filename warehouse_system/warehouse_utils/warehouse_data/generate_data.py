#!/usr/bin/env python
import os
import csv
import uuid
import random
import json
from datetime import datetime, timedelta
from faker import Faker

from warehouse_system.warehouse_utils.warehouse_config import get_warehouse_config

fake = Faker()
CONFIG_FILENAME = "warehouse_graph_config.json"

ORDER_STATUS_CHOICES = [
    "pending",
    "processing",
    "collected",
    "completed",
    "cancelled",
]

def generate_packages_csv(output_folder: str, package_count: int = 100) -> str:
    """
    Create a CSV file with random package data inside 'warehouse_data/'.
    """
    output_file = os.path.join(output_folder, "packages.csv")
    config_path = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", CONFIG_FILENAME))
    warehouse_config = get_warehouse_config(config_path)

    max_shelves = warehouse_config["NUM_SHELVES"]
    max_positions = warehouse_config["SLOTS_PER_SHELF"] * warehouse_config["PACKAGES_PER_AISLE_SLOT"]
    floor_levels = warehouse_config["FLOOR_LEVELS"]
    max_levels = max(floor_levels)
    level_height = floor_levels[0]

    # create and shuffle all positions
    all_positions = [
        (shelf, pos, level)
        for shelf in range(1, max_shelves + 1)
        for pos in range(1, max_positions + 1)
        for level in range(level_height, max_levels + 1, level_height)
    ]
    random.shuffle(all_positions)

    def next_position():
        if not all_positions:
            raise RuntimeError("There are too many packages to fit them all into the current warehouse")
        return all_positions.pop()

    with open(output_file, "w", newline="", encoding="utf-8") as file:
        file.write("package_id,name,quantity,stock_limit,location_shelf_number,location_position_package_number,location_level,weight,length,width,height\n")
        
        for i in range(package_count):
            # adding i - index to make sure that names are unique
            package_id = str(uuid.uuid4())
            name = f"Package-{i+1}-{fake.word().capitalize()}"
            quantity = random.randint(0, 200)
            stock_limit = random.randint(5, 50)
            r = random.random()
            if r < 0.5:
                weight = round(random.uniform(0.5, 20.0), 2)
            elif r < 0.85:
                weight = round(random.uniform(20.0, 100.0), 2)
            else:
                weight = round(random.uniform(100.0, 300.0), 2)
            length = random.randint(5, 120)
            width = random.randint(5, 100)
            height = random.randint(5, 80)

            shelf, pos, level = next_position()

            line = f'{package_id},{name},{quantity},{stock_limit},{shelf},{pos},{level},{weight},{length},{width},{height}\n'
            file.write(line)

    print(f"Packages CSV created at: {output_file}")
    return output_file

def generate_orders_csv(output_folder: str, packages_csv: str, order_count: int = 20, max_packages_per_order: int = 20) -> str:
    """
    Create a CSV file with random order data inside 'warehouse_data/generated_data'.
    Each row is one order-package combination.
    """

    with open(packages_csv, newline="", encoding="utf-8") as package_file:
        reader = csv.DictReader(package_file)
        packages = [row for row in reader]
    # Group packages by shelf (aisle)
    shelf_groups = {}
    for pkg in packages:
        shelf = int(pkg["location_shelf_number"])
        shelf_groups.setdefault(shelf, []).append(pkg)

    package_ids = [pkg["package_id"] for pkg in packages]

    output_file = os.path.join(output_folder, "orders.csv")
    order_package_pairs = set()

    with open(output_file, "w", newline="", encoding="utf-8") as file:
        file.write("order_id,company,due_date,package_id,quantity\n")

        for i in range(order_count):
            order_id = str(uuid.uuid4())
            company = f"{fake.word().capitalize()}-{i+1}"
            due_date = (datetime.now().date() + timedelta(days=random.randint(-10, 20))).isoformat()

            num_packages = random.randint(7, min(max_packages_per_order, len(package_ids)))
            
            base_shelf = random.choice(list(shelf_groups.keys()))
            base_shelf_packages = shelf_groups[base_shelf]
            chosen = []
            # add probability to chose from the same aisle
            for _ in range(num_packages):
                if random.random() < 0.6 and base_shelf_packages:
                    pkg = random.choice(base_shelf_packages)
                else:
                    pkg = random.choice(packages)
                chosen.append(pkg["package_id"])
            chosen = list(set(chosen))

            for pid in chosen:
                pair = (order_id, pid)
                # skip already added order package combination
                if pair in order_package_pairs:
                    continue
                order_package_pairs.add(pair)
                quantity = random.randint(1, 20)
                line = f"{order_id},{company},{due_date},{pid},{quantity}\n"
                file.write(line)

    print(f"Orders CSV created at: {output_file}")
    return output_file

if __name__ == "__main__":
    output_folder = "warehouse_utils/warehouse_data/generated_data"
    os.makedirs(output_folder, exist_ok=True)
    
    packages_csv = generate_packages_csv(output_folder)
    orders_csv = generate_orders_csv(output_folder, packages_csv)
    print("Finished generating CSV files.")


