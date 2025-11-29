"""
Data Loading Utilities for Warehouse Analysis

Module provides helper classes and functions
to load and manage packages and orders data (store in classes Package, OrderPackage)

Used by:
- warehouse_analyzer_main_process.py
- warehouse_analyzer_worker_process.py

"""
from typing import List, Dict, Any, Tuple
import csv

PALLET_DIMS = [1.2, 0.8, 1.23]

class Package:
    """
    Single warehouse package
    Imitates original warehouse model
    """
    def __init__(self, package_id: str, data: Dict[str, Any]):
        self.package_id = package_id
        self.length = data["length"]
        self.width = data["width"]
        self.height = data["height"]
        self.weight = data["weight"]
        self.volume = data["volume"]
        self.location_shelf_number = data["shelf"]
        self.location_position_package_number = data["position"]
        self.location_level = data["level"]

class OrderPackage:
    """
    Single warehouse package instance CONNECTED to specific order
    Multiple orders may contain same base package
    To differentiate duplicates across orders internal id counter was introduced (increase id whenever new object is created)
    
    Imitates original warehouse model
    """

    # static counter to assign unique IDs across all instances
    _id_counter = 1

    def __init__(self, order_id: str, package: Package, quantity: int):
        self.id = OrderPackage._id_counter
        OrderPackage._id_counter += 1
        self.order_id = order_id
        self.package = package
        self.quantity = quantity

def load_orders(path: str) -> Dict[str, List[Tuple[str, int]]]:
    """
    Load orders from given path to CSV file
    """
    orders: Dict[str, List[Tuple[str, int]]] = {}
    with open(path, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        for r in reader:
            oid = r["order_id"]
            pid = r["package_id"]
            quantity = int(r["quantity"])
            orders.setdefault(oid, []).append((pid, quantity))
    return orders


def load_packages(path: str) -> Dict[str, Dict[str, Any]]:
    """
    Load package data from given path to CSV file
    """
    packages = {}
    with open(path, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        for r in reader:
            pid = r["package_id"]
            length_m = float(r["length"]) / 100
            width_m = float(r["width"]) / 100
            height_m = float(r["height"]) / 100
            
            packages[pid] = {
                "length": length_m,
                "width": width_m,
                "height": height_m,
                "weight": float(r["weight"]),
                "shelf": int(r["location_shelf_number"]),
                "position": int(r["location_position_package_number"]),
                "level": int(r["location_level"]),
                "volume": length_m * width_m * height_m,
            }
    return packages