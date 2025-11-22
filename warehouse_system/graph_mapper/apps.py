from django.apps import AppConfig
from django.conf import settings
from warehouse_utils.warehouse_config import get_warehouse_config
from warehouse_utils.warehouse_graph import WarehouseGraph

class GraphMapperConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'graph_mapper'

    def ready(self):
        settings.WAREHOUSE_CONFIG = get_warehouse_config(settings.CONFIG_PATH)
        warehouse_config = settings.WAREHOUSE_CONFIG
        mapping_path = settings.MAPPING_PATH
        settings.warehouse_graph = WarehouseGraph(warehouse_config, mapping_path)
        
        # dimensions used to scale, convert the coords from warehouse graph schema to real-world distances
        settings.WAREHOUSE_PLAN_WIDTH_M  = 112.0 # metres
        settings.WAREHOUSE_PLAN_HEIGHT_M = 100.0 # metres

        settings.WAREHOUSE_MAX_SHELVES = settings.WAREHOUSE_CONFIG["NUM_SHELVES"]
        settings.WAREHOUSE_MAX_POSITIONS = settings.WAREHOUSE_CONFIG["SLOTS_PER_SHELF"]
        settings.WAREHOUSE_PACKAGES_PER_POSITION = settings.WAREHOUSE_CONFIG["PACKAGES_PER_AISLE_SLOT"]
        settings.WAREHOUSE_FLOOR_LEVELS = settings.WAREHOUSE_CONFIG["FLOOR_LEVELS"]
        settings.WAREHOUSE_MAX_LEVELS = max(settings.WAREHOUSE_FLOOR_LEVELS) if settings.WAREHOUSE_FLOOR_LEVELS else 0
        settings.WAREHOUSE_LEVEL_HEIGHT = settings.WAREHOUSE_FLOOR_LEVELS[0] if settings.WAREHOUSE_FLOOR_LEVELS else 0
        
