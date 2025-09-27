import numpy as np
import csv
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from matplotlib.widgets import Button
from typing import List, Tuple, Dict


class Box:
    def __init__(self, length: float, width: float, height: float, index: int = None):
        self.l, self.w, self.h = length, width, height
        self.index = index

    def orientations(self) -> List[Tuple[float, float, float]]:
        """
        Generate all 6 orthogonal orientations of the box
        Returns: Permutations of (length, width, height)
        """
        x, y, z = self.l, self.w, self.h
        return [
            (x, y, z), (x, z, y),
            (y, x, z), (y, z, x),
            (z, x, y), (z, y, x),
        ]

    def voxelize(self, orientation: Tuple[float, float, float], voxel_size: float) -> np.ndarray:
        """
        Convert a box orientation into a voxel grid
        Returns: 3D binary occupancy grid for the box
        """
        voxel_counts = tuple(int(np.round(length / voxel_size)) for length in orientation)
        voxel_counts = tuple(max(1, count) for count in voxel_counts)
        return np.ones(voxel_counts, dtype=np.uint8)


class Placement:
    def __init__(self, box: Box, position: Tuple[float, float, float], orientation: Tuple[float, float, float]):
        self.box = box
        self.position = position # (x,y,z) in [m]
        self.orientation = orientation  # in [m]



def support_ratio(occupancy_grid: np.ndarray, position: Tuple[int, int, int], box_voxels: np.ndarray) -> float:
    """
    Compute fraction of box base that is supported by filled voxels underneath
    Args:
        occupancy_grid: Current pallet occupancy grid
        position: Candidate (x, y, z)
        box_voxels: Box occupancy shape
    Returns: Ratio [0, 1] of supported area
    """
    x, y, z = position
    box_x, box_y, box_z = box_voxels.shape
    if z == 0: # box laying on the ground
        return 1.0
    support_area  = occupancy_grid[x: x+box_x, y: y+box_y, z-1]
    if support_area.size == 0:
        return 0.0
    return np.count_nonzero(support_area ) / float(support_area .size)


def generate_candidate_corners(pallet_vox: Tuple[int, int, int], placed_boxes: List[Placement], voxel_size: float,
    box_vox: np.ndarray, max_positions: int = 6) -> List[Tuple[int, int, int]]:
    """
    Generate candidate positions for placing a new box
    Candidates: corners of existing placed boxes or pallet walls
    Args:
        pallet_vox: Pallet voxel dimensions
        placed_boxes: Already placed boxes
        voxel_size: Size of voxel cube (m)
        box_vox: Voxelized representation of the new box
        max_positions: Limit of returned candidates
    Returns: list of candidate positions
    """
    candidates = set()
    candidates.add((0, 0, 0))

    for placed in placed_boxes:
        pos_x_m, pos_y_m, pos_z_m = placed.position
        dim_x_m, dim_y_m, dim_z_m = placed.orientation
        x_v = int(np.round(pos_x_m / voxel_size))
        y_v = int(np.round(pos_y_m / voxel_size))
        z_v = int(np.round(pos_z_m / voxel_size))
        dx_v = int(np.round(dim_x_m / voxel_size))
        dy_v = int(np.round(dim_y_m / voxel_size))
        dz_v = int(np.round(dim_z_m / voxel_size))

        candidates.add((x_v + dx_v, y_v, z_v))
        candidates.add((x_v, y_v + dy_v, z_v))
        candidates.add((x_v, y_v, z_v + dz_v))

    max_x, max_y, max_z = pallet_vox
    box_x, box_y, box_z = box_vox.shape

    if max_x - box_x >= 0:
        for y in range(0, max_y, max(1, int(np.ceil(max_y/4)))):
            candidates.add((max_x - box_x, y, 0))
    if max_y - box_y >= 0:
        for x in range(0, max_x, max(1, int(np.ceil(max_x/4)))):
            candidates.add((x, max_y - box_y, 0))

    valid_candidates  = []
    for (cx, cy, cz) in candidates:
        if cx < 0 or cy < 0 or cz < 0:
            continue
        if cx + box_x > max_x or cy + box_y > max_y or cz + box_z > max_z:
            continue
        valid_candidates .append((cx, cy, cz))

    valid_candidates.sort(key=lambda c: (c[2], c[0] + c[1]))

    return valid_candidates [:max_positions]


def find_feasible_positions_corners(pallet_vox: Tuple[int, int, int], occupancy_grid: np.ndarray, placed_boxes: List[Placement],
    box_voxels: np.ndarray, voxel_size: float, max_positions: int = 12, min_support: float = 1.0) -> List[Tuple[Tuple[int, int, int], Tuple[float, float, float]]]:
    """
    Filter candidate positions by collision and support constraints
    Args:
        pallet_vox: Pallet voxel dimensions
        occupancy_grid: Current pallet occupancy
        placed_boxes: Already placed boxes
        box_voxels: Box voxel shape
        voxel_size: Size of voxel cube (m)
        max_positions: Max feasible positions to return
        min_support: Minimum base support ratio
    Returns: positions with score
    """
    candidates = generate_candidate_corners(pallet_vox, placed_boxes, voxel_size, box_voxels, max_positions=max_positions*2)

    feasible_positions  = []
    box_x, box_y, box_z = box_voxels.shape

    for (cand_x, cand_y, cand_z) in candidates:
        region  = occupancy_grid[
            cand_x:cand_x + box_x,
            cand_y:cand_y + box_y,
            cand_z:cand_z + box_z
        ]
        if region.shape != box_voxels.shape:
            continue
        if np.any(region):
            continue

        support  = support_ratio(occupancy_grid, (cand_x, cand_y, cand_z), box_voxels)
        if support  < min_support:
            continue

        void_penalty = (1.0 - support )
        score = (cand_z, cand_x + cand_y, void_penalty)
        feasible_positions .append(((cand_x, cand_y, cand_z), score))

    feasible_positions .sort(key=lambda t: t[1])
    return feasible_positions [:max_positions]


def place_box_on_occupancy(occupancy: np.ndarray, pos: Tuple[int, int, int], box_vox: np.ndarray) -> np.ndarray:
    """
    Mark a box as placed in the occupancy grid
    Args:
        occupancy: Current occupancy grid
        pos: Placement position in voxels
        box_vox: Box voxel shape
    Returns: Updated occupancy grid
    """
    new_occ = occupancy.copy()
    x, y, z = pos
    new_occ[ x:x+box_vox.shape[0], y:y+box_vox.shape[1], z:z+box_vox.shape[2] ] = 1
    return new_occ


def score_state(pallets: List[Tuple[np.ndarray, List[Placement]]]) -> Tuple[int, float]:
    """
    Score a pallet state by number of pallets and maximum height used
    Args:
        pallets: Pallet states
    Returns: (num_pallets, max_height)
    """
    num_p = len(pallets)
    maxh = 0.0
    for occ, _ in pallets:
        filled = np.argwhere(occ == 1)
        h = filled[:, 2].max() + 1 if filled.size else 0
        if h > maxh:
            maxh = h
    return (num_p, maxh)


def pack_with_beam_max_fill(pallet_dims: Tuple[float, float, float], boxes: List[Box], voxel_size: float, beam_width: int = 8,
    max_pos_per_orient: int = 12, min_support: float = 1.0) -> List[List[Placement]]:
    """
    Perform 3D bin packing using beam search heuristic
    Args:
        pallet_dims : Dimensions of pallet (m)
        boxes: Boxes to pack
        voxel_size: Size of voxel cube (m)
        beam_width: Beam width (breadth of search)
        max_pos_per_orient: Max candidate positions per orientation
        min_support: Minimum support ratio required
    Returns: Each pallet → list of Placement objects
    """
    pallet_vox = tuple(int(np.round(s / voxel_size)) for s in pallet_dims)
    initial_pallet = (np.zeros(pallet_vox, dtype=np.uint8), [])
    beam = [[initial_pallet]]

    for box in boxes:
        new_beam_candidates = []

        for state in beam:
            for p_index, (occ, placements) in enumerate(state):
                for orient in box.orientations():
                    box_vox = box.voxelize(orient, voxel_size)
                    pos_list = find_feasible_positions_corners(
                        pallet_vox, occ, placements, box_vox,
                        voxel_size, max_positions=max_pos_per_orient, min_support=min_support
                    )
                    for (pos, _) in pos_list:
                        new_state = []
                        for j, (occ_j, placements_j) in enumerate(state):
                            if j == p_index:
                                occ_new = place_box_on_occupancy(occ_j, pos, box_vox)
                                pos_m = tuple(np.array(pos) * voxel_size)
                                size_m = tuple(np.array(box_vox.shape) * voxel_size)
                                placement = Placement(box, pos_m, size_m)
                                new_state.append((occ_new, placements_j + [placement]))
                            else:
                                new_state.append((occ_j.copy(), placements_j.copy()))
                        new_beam_candidates.append(new_state)


            empty_occ = np.zeros(pallet_vox, dtype=np.uint8)
            empty_placements = []
            for orient in box.orientations():
                box_vox = box.voxelize(orient, voxel_size)
                pos_list = find_feasible_positions_corners(
                    pallet_vox, empty_occ, empty_placements, box_vox,
                    voxel_size, max_positions=1, min_support=min_support
                )
                if pos_list:
                    pos, _ = pos_list[0]
                    new_state = [(occ_j.copy(), placements_j.copy()) for occ_j, placements_j in state]
                    occ_new = place_box_on_occupancy(empty_occ, pos, box_vox)
                    pos_m = tuple(np.array(pos) * voxel_size)
                    size_m = tuple(np.array(box_vox.shape) * voxel_size)
                    placement = Placement(box, pos_m, size_m)
                    new_state.append((occ_new, [placement]))
                    new_beam_candidates.append(new_state)

        if not new_beam_candidates:
            print(f"Box {box.index} could not be placed")
            continue

        scored = [(score_state(cand), cand) for cand in new_beam_candidates]
        scored.sort(key=lambda t: t[0])
        beam = [cand for (_, cand) in scored[:beam_width]]

    final_scored = [(score_state(b), b) for b in beam]
    final_scored.sort(key=lambda t: t[0])
    best_state = final_scored[0][1]
    return [placements for _, placements in best_state]
