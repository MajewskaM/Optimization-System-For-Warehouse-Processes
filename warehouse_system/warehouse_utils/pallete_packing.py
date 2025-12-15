## Mathematical & Array utility libraries
import numpy as np
from math import ceil

# Functions variables transparency
from typing import List, Tuple

class Box:
    def __init__(self, length: float, width: float, height: float, weight: float, index: int = None):
        self.l, self.w, self.h = length, width, height
        self.index = index
        self.weight = weight

    def orientations(self, min_base_ratio: float = 0.5, max_height: float = None) -> List[Tuple[float, float, float]]:
        """
        Generate all possible orientations of the box.
        Optionally restrict based on min_base_ratio or max_height.
        """
        x, y, z = self.l, self.w, self.h
        all_orients = [
            (x, y, z), (x, z, y),
            (y, x, z), (y, z, x),
            (z, x, y), (z, y, x),
        ]
        return all_orients

    def voxelize(self, orientation: Tuple[float, float, float], voxel_size: float) -> np.ndarray:
        """
        Convert a box orientation into a voxel grid (3D binary occupancy grid for the box).
        """
        voxel_counts = tuple(int(np.round(length / voxel_size)) for length in orientation)
        voxel_counts = tuple(max(1, count) for count in voxel_counts)
        return np.ones(voxel_counts, dtype=np.uint8)


class Placement:
    def __init__(self, box: Box, position: Tuple[float, float, float], orientation: Tuple[float, float, float]):
        self.box = box
        self.position = position # (x,y,z) in [m]
        self.orientation = orientation  # in [m]

    def to_dict(self):
        return {
            "box_index": self.box.index,
            "x": self.position[0],
            "y": self.position[1],
            "z": self.position[2],
            "length": self.orientation[0],
            "width": self.orientation[1],
            "height": self.orientation[2],
        }


def can_fit_on_pallet(pallet_dims: Tuple[float, float, float], box: Box) -> bool:
    """
    Check whether a box (in any orientation) can physically fit on the pallet.
    Args:
        pallet_dims: (L, W, H) pallet dimensions in meters
        box: Box object
    Returns:
        bool: True if box fits in at least one orientation, else False
    """
    for orient in box.orientations():
        # Convert cm to m
        l, w, h = tuple(dim / 100 for dim in orient)
        if (l <= pallet_dims[0] and w <= pallet_dims[1] and h <= pallet_dims[2]):
            return True
    return False


def support_ratio(occupancy_grid: np.ndarray, position: Tuple[int, int, int], box_voxels: np.ndarray) -> float:
    """
    Compute fraction of box base that is supported by filled voxels under it.
    Args:
        occupancy_grid: Current pallet occupancy grid
        position: Candidate (x, y, z)
        box_voxels: Box occupancy shape
    Returns: 
        Ratio [0, 1] of supported area
    """
    x, y, z = position
    box_x, box_y, _ = box_voxels.shape
    if z == 0: # Box laying on the ground
        return 1.0
    support_area = occupancy_grid[x: x+box_x, y: y+box_y, z-1]
    if support_area.size == 0:
        return 0.0
    return np.count_nonzero(support_area) / float(support_area.size)


def generate_candidate_corners(pallet_vox: Tuple[int, int, int],placed_boxes: List[Placement],voxel_size: float,
    box_vox: np.ndarray,max_positions: int = 6) -> List[Tuple[int, int, int]]:
    """
    Generate candidate positions for placing a new box.
    Candidates: corners of existing placed boxes or pallet walls.
    Args:
        pallet_vox: Pallet voxel dimensions
        placed_boxes: Already placed boxes
        voxel_size: Size of voxel cube (m)
        box_vox: Voxelized representation of the new box
        max_positions: Limit of returned candidates
    Returns: 
        list of candidate positions
    """
    candidates = {(0, 0, 0)}

    for placed in placed_boxes:
        pos_x_m, pos_y_m, pos_z_m = placed.position
        dim_x_m, dim_y_m, dim_z_m = placed.orientation
        x_v = int(np.round(pos_x_m / voxel_size))
        y_v = int(np.round(pos_y_m / voxel_size))
        z_v = int(np.round(pos_z_m / voxel_size))
        dx_v = int(np.round(dim_x_m / voxel_size))
        dy_v = int(np.round(dim_y_m / voxel_size))
        dz_v = int(np.round(dim_z_m / voxel_size))

        candidates |= {
            (x_v + dx_v, y_v, z_v),
            (x_v, y_v + dy_v, z_v),
            (x_v, y_v, z_v + dz_v),
        }

    max_x, max_y, max_z = pallet_vox
    box_x, box_y, box_z = box_vox.shape

    if max_x - box_x >= 0:
        for y in range(0, max_y, max(1, int(np.ceil(max_y/4)))):
            candidates.add((max_x - box_x, y, 0))
    if max_y - box_y >= 0:
        for x in range(0, max_x, max(1, int(np.ceil(max_x/4)))):
            candidates.add((x, max_y - box_y, 0))

    valid_candidates = [
        (cx, cy, cz) for (cx, cy, cz) in candidates
        if 0 <= cx <= max_x - box_x
        and 0 <= cy <= max_y - box_y
        and 0 <= cz <= max_z - box_z
    ]
    valid_candidates.sort(key=lambda c: (c[2], c[0] + c[1]))
    return valid_candidates[:max_positions]


def find_feasible_positions_corners(pallet_vox: Tuple[int, int, int],occupancy_grid: np.ndarray,placed_boxes: List[Placement],
    box_voxels: np.ndarray,voxel_size: float,max_positions: int = 12,min_support: float = 1.0) -> List[Tuple[Tuple[int, int, int], Tuple[float, float, float]]]:
    """
    Filter candidate positions by collision and support constraints.
    Args:
        pallet_vox: Pallet voxel dimensions
        occupancy_grid: Current pallet occupancy
        placed_boxes: Already placed boxes
        box_voxels: Box voxel shape
        voxel_size: Size of voxel cube (m)
        max_positions: Max feasible positions to return
        min_support: Minimum base support ratio
    Returns: 
        positions with score
    """
    candidates = generate_candidate_corners(
        pallet_vox, placed_boxes, voxel_size, box_voxels, max_positions=max_positions*2
    )

    feasible = []
    box_x, box_y, box_z = box_voxels.shape

    for (cand_x, cand_y, cand_z) in candidates:
        region = occupancy_grid[
            cand_x:cand_x+box_x, 
            cand_y:cand_y+box_y, 
            cand_z:cand_z+box_z
        ]
        if region.shape != box_voxels.shape or np.any(region):
            continue

        support = support_ratio(occupancy_grid, (cand_x, cand_y, cand_z), box_voxels)
        if support < min_support:
            continue

        void_penalty = 1.0 - support
        score = (cand_z, cand_x + cand_y, void_penalty)
        feasible.append(((cand_x, cand_y, cand_z), score))

    feasible.sort(key=lambda t: t[1])
    return feasible[:max_positions]


def place_box_on_occupancy(occupancy: np.ndarray, pos: Tuple[int, int, int], box_vox: np.ndarray) -> np.ndarray:
    """
    Mark a box as placed in the occupancy grid.
    Args:
        occupancy: Current occupancy grid
        pos: Placement position in voxels
        box_vox: Box voxel shape
    Returns: 
        Updated occupancy grid
    """
    new_occ = occupancy.copy()
    x, y, z = pos
    new_occ[x:x+box_vox.shape[0], y:y+box_vox.shape[1], z:z+box_vox.shape[2]] = 1
    return new_occ


def score_state(pallets: List[Tuple[np.ndarray, List[Placement]]]) -> Tuple[int, float, float]:
    """
    Extended scoring for pallets state and overall packing process:
    - Prefer fewer pallets
    - Prefer lower max height
    """
    num_p = len(pallets)
    maxh = 0.0
    for occ, _ in pallets:
        filled = np.argwhere(occ == 1)
        if filled.size > 0:
            h = filled[:, 2].max() + 1
            maxh = max(maxh, h)
    return (num_p, maxh)


def weight_violation(placements: List[Placement], new_box: Box, pos: Tuple[int, int, int], 
                     box_vox: np.ndarray, voxel_size: float, weight_tolerance_ratio: float = 2.0, 
                     min_stack_weight: float = 10) -> float:
    """
    Function computes the cumulative weight above each existing box that horizontally overlaps 
    the new box and checks whether it exceeds the allowed tolerance ratio. 
    Based on min_stack_weight arg putting lighter boxes is ignored - can be placed anywhere.

    Args:
        placements (List[Placement]): List of already placed boxes on the pallet
        new_box (Box): The box to be placed
        pos (Tuple[int, int, int]): Candidate placement position of the new box in voxel coordinates
        box_vox (np.ndarray): Voxelized representation of the new box (occupancy grid)
        voxel_size (float): Size of a single voxel (in meters)
        weight_tolerance_ratio (float, optional): Maximum allowed ratio of cumulative weight above a box to the box's own weight
        min_stack_weight (float, optional): Minimum weight threshold to enforce stacking rules

    Returns:
        float: Amount of weight overload in kilograms if the placement violates stacking rules
        If no violation occurs, return 0.0
    """

    if new_box.weight < min_stack_weight:
        return 0.0  # light boxes can go anywhere
    
    new_voxel_x, new_voxel_y, new_voxel_z = pos
    new_orient_x, new_orient_y, _ = box_vox.shape

    # Convert placements positions to voxel coordinates
    voxel_positions = []
    for pl in placements:
        box_voxel_x, box_voxel_y, box_voxel_z = (np.array(pl.position) / voxel_size).astype(int)
        box_orient_x, box_orient_y, box_orient_z = (np.array(pl.orientation) / voxel_size).astype(int)
        voxel_positions.append({
            "pl": pl,
            "x0": box_voxel_x, "x1": box_voxel_x + box_orient_x,
            "y0": box_voxel_y, "y1": box_voxel_y + box_orient_y,
            "z0": box_voxel_z, "z1": box_voxel_z + box_orient_z,
        })

    # Looks for boxes that horizontally overlaps new_box and sum weights and 
    # sum weights of packages that are already below
    for vp in voxel_positions:
        placement = vp["pl"]
        current_box_x0, current_box_x1 = vp["x0"], vp["x1"]
        current_box_y0, current_box_y1 = vp["y0"], vp["y1"]
        current_box_z1 = vp["z1"]

        # horizontal overlap
        overlap_x = not (new_voxel_x + new_orient_x <= current_box_x0 or current_box_x1 <= new_voxel_x)
        overlap_y = not (new_voxel_y + new_orient_y <= current_box_y0 or current_box_y1 <= new_voxel_y)
        if not (overlap_x and overlap_y):
            continue

        # ensure new box sits at or above support's top, check if this box is below
        if new_voxel_z < current_box_z1:
            # new box probably below this box
            continue

        # sum weights of boxes already above this box top - not including new box
        # (other boxes from voxel positions/placements, with z0 >= support.z1 and overlapping horizontally)
        weight_on_top = 0.0
        for other_vp in voxel_positions:
            other_placement = other_vp["pl"]
            other_box_x0, other_box_x1 = other_vp["x0"], other_vp["x1"]
            other_box_y0, other_box_y1 = other_vp["y0"], other_vp["y1"]
            other_box_z0 = other_vp["z0"]

            # horizontal_overlap (checking in the same way as above)
            overlap_x = not (other_box_x1 <= current_box_x0 or current_box_x1 <= other_box_x0)
            overlap_y = not (other_box_y1 <= current_box_y0 or current_box_y1 <= other_box_y0)
            if not (overlap_x and overlap_y):
                continue

            # ensure new box sits at or above support's top, check if this box is below
            if other_box_z0 < current_box_z1:
                # new box would is not be above (probably below this box)
                continue

            # add weight of all other boxes on that 'vp' (voxel_position of a box)
            weight_on_top += other_placement.box.weight

        # finally - add a weight of a new box
        weight_on_top += new_box.weight

        # allowed weight tolerance ratio (as for warehouse settings)
        if weight_on_top > placement.box.weight * weight_tolerance_ratio:
            # return amount by which rule was violated (in kg)
            return weight_on_top - placement.box.weight * weight_tolerance_ratio
    # no violation detected return 0
    return 0.0


def calculate_total_score(state: List[Tuple[np.ndarray, List[Placement]]]) -> Tuple[int, float, float]:
    """
    Combine the state metrics and penalties into a sortable tuple.
    This sets the priorities when sorting - penalty>num_p>maxh.
    """
    num_p, maxh = score_state(state)
    penalty = state_penalty(state)
    return (penalty, num_p, maxh)
    

def state_penalty(state: List[Tuple[np.ndarray, List[Placement]]]) -> float:
    """Function to sum penalties stored on placements/pallets in given state (weight violations)."""
    
    penalty = 0.0
    for _, palletes in state:
        for placement in palletes:
            penalty += getattr(placement, "penalty", 0.0)
    return penalty


def pack_with_beam_max_fill(pallet_dims: Tuple[float, float, float],boxes: List[Box], voxel_size: float = 0.05, fill_threshold: float = 0.85, 
                            weight_tolerance_ratio: float = 2.0, beam_width: int = 12,
                            max_pos_per_orient: int = 20,min_support: float = 1.0,min_base_ratio: float = 0.5,
                            balance_tolerance: float = 0.10, min_stack_weight: float = 10,
                            max_pallet_weight: float = 1200.0,
                            performance_tracking: bool = False) -> List[List[Placement]]:
    """
    3D bin packing of boxes onto pallets using beam search with deferred-box-first strategy.

    The function try to maximize pallet fill while respecting:
    - possible weight violations of placed boxes on each other, represented by overload penalties
    - and optional balancing between the last two pallets.
    
    A beam search with adjusted beam_width is used to explore multiple possible placement sequences,
    Boxes that cannot fit immediately (based on initial sequence given to the function) are deferred and retried later.

    Args:
        pallet_dims (Tuple[float, float, float]): Dimensions of a pallet in meters (length, width, height)
        boxes (List[Box]): Ordered list of Box objects to pack (order established by TSP scoring algorithm)
        voxel_size (float): Size of each voxel in meters
        fill_threshold (float): Minimum fill ratio before a pallet is considered "sufficiently full", and we should probably start a new pallet
        weight_tolerance_ratio (float): Maximum allowed weight ratio for stacked boxes (top heavier than bottom)
        beam_width (int): Maximum number of beam search paths to keep at each step
        max_pos_per_orient (int): Maximum candidate positions to evaluate per box orientation
        min_support (float): Minimum fraction of a box's base that must be supported by boxes below
        min_base_ratio (float): Minimum ratio of shorter side to longer side of a box for valid orientations
        balance_tolerance (float): Maximum allowed difference in fill ratios between the last two pallets to enable balancing
        min_stack_weight (float): Minimum weight for a box to enforce stacking weight rules
        performance_tracking (bool): If True, collects additional metrics for pallet usage and violations

    Returns:
        Tuple[List[List[Placement]], Optional[dict]]: 
            - List of pallets, each containing a list of Placement objects representing boxes placed on that pallet.
            - Optional performance metrics dictionary if performance_tracking is True, containing:
                - "num_pallets": total number of pallets used
                - "avg_pallet_fill_ratio": average fill ratio across pallets
                - "theoretical_pallets": minimal number of pallets needed to fulfill order based on total volume of all boxes
                - "pallet_usage_efficiency": ratio of theoretical to actual pallets
                - "heavier>{min_stack_weight}kg_above_light_count": count of heavy boxes stacked above lighter ones
                - "{weight_tolerance_ratio}x_heavier_above_light_count": count of weight violations beyond tolerance ratio
                - "total_heavier_above_light_count": total count of any heavy-over-light placements
                - "fill_diff_last_two": difference in fill ratio of the last two pallets
                - "fill_avg_last_two": average fill ratio of the last two pallets
                - "balancing_applied": whether fill balancing was applied to last two pallets
                - "having_{fill_threshold}%_fill_threshold": number of pallets reaching the threshold fill
    """

    if performance_tracking:
        performance_metrics = {
            "num_pallets": 0,
            "avg_pallet_fill_ratio": 0.0,
            f"having_{fill_threshold}%_fill_threshold": 0,
            "balancing_applied": False,
            "theoretical_pallets": 0.0,
            "pallet_usage_efficiency": 0.0,
            f"heavier>{min_stack_weight}kg_above_light_count": 0,
            "total_heavier_above_light_count": 0,
            f"heavier>{weight_tolerance_ratio}x_light_violation_count": 0,
            "fill_diff_last_two" : 0.0,
            "fill_avg_last_two" : 0.0
        }
    else:
        performance_metrics = None

    max_stack_height = pallet_dims[2]

    pallet_vox = tuple(int(np.round(s / voxel_size)) for s in pallet_dims)

    # list for finalized pallets
    all_pallets = []

    # start with one empty pallet state
    beam = [[(np.zeros(pallet_vox, dtype=np.uint8), [])]]

    # boxes that didn't fit and must be retried later
    deferred_boxes = []  
    processing_queue = boxes.copy()

    pallet_fills = []

    def _pallet_fill(occ):
        """Helper function to calculate current pallete fill."""
        return np.count_nonzero(occ) / np.prod(pallet_vox)
    
    def _start_new_pallet(best_placements, fill_ratio):
        """Helper function to finalize pallet - reset beam and current processing queue."""
        all_pallets.append(best_placements)
        _append_fill_ratio_metric(fill_ratio)
        remaining = processing_queue[idx + 1:]
        # put deffered boxes always first (before remaining)
        new_queue = deferred_boxes + remaining
        deferred_boxes.clear()
        return [[(np.zeros(pallet_vox, dtype=np.uint8), [])]], new_queue
    
    def _append_fill_ratio_metric(fill_ratio):
        if performance_tracking:
            pallet_fills.append(fill_ratio)
            if fill_ratio >= fill_threshold and performance_tracking:
                performance_metrics[f"having_{fill_threshold}%_fill_threshold"] += 1
            
    def _can_fit_remaining_packages(remaining_boxes, empty_pallet_check: bool, current_occ = None, placed_boxes = None):
        """
        Helper function to simulate greedy placement of all remaining boxes on the current pallet or an empty pallet.
        Also used to check if next pallete will be the last one in collection process (if so we can devide the fill between last two pallets).
        
        Returns:
            Tuple: (True/False, greedy_pallet_fill) - whether all boxes were placed and the resulting fill of the simulated pallet
        """

        if empty_pallet_check:
            occ = np.zeros(pallet_vox, dtype=np.uint8)
            placed_temp = []
        else:
            occ = current_occ.copy()
            placed_temp = placed_boxes.copy()

        for box in remaining_boxes:
            placed = False

            # Try box orientations
            for orient in box.orientations(min_base_ratio=min_base_ratio, max_height=max_stack_height):
                box_vox = box.voxelize(orient, voxel_size)
                pos_list = find_feasible_positions_corners(
                    pallet_vox, occ, placed_temp, box_vox,
                    voxel_size, max_positions=20, min_support=min_support
                )
                if not pos_list:
                    continue

                # pick best (lowest z, least wasted corner)
                pos, _ = pos_list[0]
                occ = place_box_on_occupancy(occ, pos, box_vox)

                # record temporary placement (greedy as we get first possible placement)
                pos_m = tuple(np.array(pos) * voxel_size)
                size_m = tuple(np.array(box_vox.shape) * voxel_size)
                placed_temp.append(Placement(box, pos_m, size_m))
                placed = True
                break

            # All boxes needs to be placed to mark the pallete fit (and then ommit exceeded pallete fill threshold)
            if not placed:
                # cannot fit this box
                return False, 0.0

        greedy_pallet_fill = _pallet_fill(occ)
        # All boxes were placed
        return True, greedy_pallet_fill

    idx = 0
    
    # Process bxes one by one from the current queue
    while processing_queue and idx < len(processing_queue):
        box = processing_queue[idx]
        new_beam_candidates = []

        # Try to place box in current pallet
        any_nonviolating = False
        for state in beam:
            # only the last pallet is "open"
            occ, placements = state[-1]
            has_nonviolating = False

            for orient in box.orientations(min_base_ratio=min_base_ratio, max_height=max_stack_height):
                box_vox = box.voxelize(orient, voxel_size)
                pos_list = find_feasible_positions_corners(
                    pallet_vox, occ, placements, box_vox,
                    voxel_size, max_positions=max_pos_per_orient, min_support=min_support
                )
                for (pos, _) in pos_list:
                    overload = weight_violation(placements, box, pos, box_vox, voxel_size, weight_tolerance_ratio, min_stack_weight)
                    if overload > 0:
                        continue
                    
                    has_nonviolating = True

                    occ_new = place_box_on_occupancy(occ, pos, box_vox)
                    pos_m = tuple(np.array(pos) * voxel_size)
                    size_m = tuple(np.array(box_vox.shape) * voxel_size)
                    placement = Placement(box, pos_m, size_m)
                    # keep all previous pallets as it is, replace last with updated
                    new_state = state[:-1] + [(occ_new, placements + [placement])]

                    # attach penalty by adding new attribute to the state
                    setattr(new_state[-1][1][-1], "penalty", overload)
                    new_beam_candidates.append(new_state)
            if has_nonviolating:
                any_nonviolating = True

        # if we cannot fit current box or all placements violate weight rule - defer this box
        if not new_beam_candidates or not any_nonviolating:
            deferred_boxes.append(box)
            
        else:
            
            scored = [(calculate_total_score(cand), cand) for cand in new_beam_candidates]
            scored.sort(key=lambda t: t[0])
            beam = [cand for (_, cand) in scored[:beam_width]]
        
        # pick best current beam state (last pallet in state)
        best_occ, best_placements = min(beam, key=lambda s: calculate_total_score(s))[-1]

        fill_ratio = _pallet_fill(best_occ)
        # update states of remaining boxes
        # add deffered boxes to the begining or end
        remaining_boxes = processing_queue[idx + 1:] + deferred_boxes
        # on new pallete we should start with all deffered boxes
        remaining_boxes_empty = deferred_boxes + processing_queue[idx + 1:]

        # compute whether remaining boxes fit on an empty pallet and the resulting greedy fill
        can_fit_empty, fill_empty = (False, 0.0)
        if remaining_boxes:
            can_fit_empty, fill_empty = _can_fit_remaining_packages(remaining_boxes_empty, empty_pallet_check=True)
            can_fit_current, _ = _can_fit_remaining_packages(remaining_boxes, empty_pallet_check=False, current_occ=best_occ, placed_boxes=best_placements)

        # Compute total pallet weight
        current_pallet_weight = sum(package.box.weight for package in best_placements)

        # Check if current pallete weight reached the maximum allowed weight
        if current_pallet_weight >= max_pallet_weight:
            beam, processing_queue = _start_new_pallet(best_placements, fill_ratio)
            idx = 0
            continue

        # 1. check if we already filled the threshold for optimal pallete
        # and if we are able to (greedly) put all remaining boxes on this pallete (minimizing the number of total pallets)
        omit_threshold = False
        if fill_ratio >= fill_threshold:
            if can_fit_current:
                omit_threshold = True

        # 2. only consider if current pallet is NOT yet at threshold 
        # - and we haven't already checked empty pallet for this open pallet
        # - and remaining boxes do NOT fit on current pallet but DO fit on an empty pallet
        # check if all remaining boxes fit perfectly on next empty pallet
        elif can_fit_empty:
            if (not can_fit_current):
                # ensure resulting fills of current and next pallet should be similar
                if (abs(fill_ratio - fill_empty) <= balance_tolerance):
                    # finalize current pallet early and start new one
                    beam, processing_queue = _start_new_pallet(best_placements, fill_ratio)
                    idx = 0
                    if performance_tracking:
                        performance_metrics["balancing_applied"] = True
                    continue

        # 3. we are not able to put remaining boxes - just start new packing on new pallete
        if fill_ratio >= fill_threshold and not omit_threshold:
            beam, processing_queue = _start_new_pallet(best_placements, fill_ratio)
            idx = 0
            continue
        
        # if there are any boxes left try to pack them preserving original in order onto this pallete
        if idx + 1 < len(processing_queue):
            idx += 1
        # there are no boxes left in current processing queue
        else:
            
            # check if we still have any deffered boxes not placed, if so put them on new pallete
            if deferred_boxes:
                beam, processing_queue = _start_new_pallet(best_placements, fill_ratio)
                idx = 0
            else:
                # finish packing
                all_pallets.append(best_placements)
                beam = [[(np.zeros(pallet_vox, dtype=np.uint8), [])]]
                
                fill_ratio = _pallet_fill(best_occ)
                _append_fill_ratio_metric(fill_ratio)
                break
        

    # finalize last open pallet (if still not processed)
    if beam:
        best_occ, best_placements = min(beam, key=lambda s: calculate_total_score(s))[-1]

        # only append if at least one box was placed
        if best_placements:
            all_pallets.append(best_placements)

            fill_ratio = _pallet_fill(best_occ)
            _append_fill_ratio_metric(fill_ratio)

    # check if performance tracking is specified - if so calculate the performance metrics
    if pallet_fills and performance_tracking:
        performance_metrics["num_pallets"] = len(pallet_fills)
        performance_metrics["avg_pallet_fill_ratio"] = float(np.mean(pallet_fills))
        
        total_package_volume = sum(
            getattr(p.box, "volume", p.box.l * p.box.w * p.box.h)
            for pallet in all_pallets for p in pallet
        )
        theoretical_pallets = total_package_volume / (pallet_dims[0] * pallet_dims[1] * pallet_dims[2])
        performance_metrics["theoretical_pallets"] = ceil(theoretical_pallets)

        performance_metrics["pallet_usage_efficiency"] = theoretical_pallets / len(all_pallets)

        # similar approach as in weight_violation function used to check stacking weight only for NEW box
        # summing the total stacking weight on the box 
        # here - we check all packages (upper-lower connections) that are stacked on top of each other
        # for direct weight violations
        for pallet in all_pallets:
            for upper in pallet:
                for lower in pallet:
                    if upper is lower:
                        continue
                    
                    # check if upper box is vertically above lower box
                    upper_box_x0, upper_box_y0 = upper.position[0], upper.position[1]
                    upper_box_x1, upper_box_y1 = upper.position[0] + upper.orientation[0], upper.position[1] + upper.orientation[1]
                    lower_box_x0, lower_box_y0 = lower.position[0], lower.position[1]
                    lower_box_x1, lower_box_y1 = lower.position[0] + lower.orientation[0],  lower.position[1] + lower.orientation[1]

                    overlap_x = not (upper_box_x1 <= lower_box_x0 or lower_box_x1 <= upper_box_x0)
                    overlap_y = not (upper_box_y1 <= lower_box_y0 or lower_box_y1 <= upper_box_y0)
                    
                    # horizontal overlap
                    if not (overlap_x and overlap_y):
                        continue
                    
                    upper_box_z0 = upper.position[2]
                    lower_box_z1 = lower.position[2] + lower.orientation[2]
                    if upper_box_z0 < lower_box_z1:
                        # below this box
                        continue

                    # check the weight condition
                    if upper.box.weight > 10:
                        
                        if upper.box.weight > lower.box.weight * weight_tolerance_ratio:
                            # This is weight violation
                            performance_metrics[f"heavier>{weight_tolerance_ratio}x_light_violation_count"] += 1
                        elif upper.box.weight > lower.box.weight:
                            # This packages weights are in tolerance borders (upper is heavier but can be placed on lower)
                            performance_metrics[f"heavier>{min_stack_weight}kg_above_light_count"] += 1
                    
                    performance_metrics["total_heavier_above_light_count"] += 1
        
        if len(pallet_fills) >= 2:
            last, prev = pallet_fills[-1], pallet_fills[-2]
            performance_metrics["fill_diff_last_two"] = abs(last - prev)
            performance_metrics["fill_avg_last_two"] = (last+prev)/2
            

    return all_pallets, performance_metrics
