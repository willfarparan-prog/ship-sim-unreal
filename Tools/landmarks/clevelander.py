"""Clevelander South Beach, 1020 Ocean Drive.

Sources checked 19 December 2026:
  * OSM way 688392280, from the existing local Florida extract, 11 Dec 2026.
    Saved/Landmarks/clevelander/references/local_osm_footprint.json has the raw
    coordinates. OSM is map data, not a survey (ODbL, OSM contributors).
  * https://www.clevelander.com/gallery.htm : official exterior, patio, bar,
    and rooftop photographs. Capture dates are not published. These guide the
    architectural details; they are NOT used as textures.
  * https://www.flickr.com/photos/miamiboy/55076340259/ : Urban Florida
    Photographer, taken 3 February 2026, confirms white finish, red parasols,
    picket fence, and multicoloured palm lighting. All rights reserved: private
    visual study only; not embedded in this model or the delivered comparison.
  * Wikimedia Commons, P. Hughes: Miami Beach - Clevelander Hotel.jpg,
    24 Nov 2021, CC BY-SA 4.0. Geometry/photo-match reference, not proof of
    current furniture. Visitor7's 2014 view and P. Hughes's 2023 street view
    supplement it (CC BY-SA 3.0 and CC BY 4.0 respectively).
  * Kobi Karp redevelopment ground-floor drawing, screenshot published at
    https://floridiandevelopment.com/florida_developments/clevelander-redevelopment-wip/
    (planning_drawing_181857.jpg in the Desktop reference folder). ONLY the
    labelled existing historic lobby, pool and water features are consulted.
    Proposed tower, lobby and stairs are excluded. This is NOT an as-built set.
  * FIU, FI14051138reducedpdf.pdf p.14: historic height 59 ft 6 in (18.1356 m).
    An approximate height anchor, not a current measured height. Its architect
    attribution conflicts with other records and is not adopted.

All vertical dimensions, window locations, projections and patio dimensions
below remain estimates derived from photographs and the historic height.
The approved Blender scene is the source for the evaluated game geometry.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent.parent
REFERENCE_DIR = Path('/Users/exo46532/Desktop/Clevelander References - ShipSim')
OUTPUT_DIR = PROJECT / 'Saved/Landmarks/clevelander'
TEXTURE_DIR = HERE / 'models/clevelander_tex'

# Main east facade: OSM edge, south to north. Width/depth are map measurements.
W = 13.2437
D = 39.7996
SITE = {'front_south': [-1340.447336, -1992.586777],
        'front_north': [-1336.708083, -2005.291652],
        'back_hint': [-1375.628902, -2013.609288]}
LOT = [-32.1, -8.4, W + .4, D + .5]
FOOTPRINT = [0.0, 0.0, W, D]
# Remove only the legacy box centered at (5.28, -27.82) in the adjoining
# park. The local OSM extract has no building there. The nearby Welcome
# Center (way 380875536) is over 30 m south of this small clearance.
CLEARS = [[4.3, -28.8, 6.3, -26.8]]

# ESTIMATES (m); front corners/window bays measured proportionally in photos.
H_ROOF = 16.70
H_PARAPET = 17.15
H_CROWN = 18.1356
GROUND_HEAD = 3.52
WINDOW_ROWS = [(4.30, 6.16), (7.39, 9.25), (10.48, 12.34), (13.57, 15.43)]
FRONT_BAYS = [(1.03, 3.56), (5.39, 7.91), (9.72, 12.24)]
# The south wall alternates room windows and small bathroom windows.
SIDE_BAYS = [(0.90, 2.01), (4.45, 6.61), (7.42, 8.18),
             (10.16, 12.34), (14.11, 14.90), (17.08, 19.24),
             (21.05, 21.84), (24.02, 26.18), (27.95, 28.74),
             (30.92, 33.08), (35.62, 37.80)]
PATIO_SOUTH = -30.0
REAR_FRONT = 29.10
FOOTPRINTS = [FOOTPRINT, [-30.0, REAR_FRONT, 0.0, D]]
REAR_HEIGHT = 10.05
CANOPY_Z = 3.02             # estimate from the wide 2021 view, not the close wide-angle view
SIGN_BASE = 3.13
SIGN_C_HEIGHT = 2.15
POOL_CENTRE = (-8.4, 17.6)
POOL_RADII = (3.95, 7.7)
SAUCER_CENTRE = (-23.1, 7.8)
SAUCER_RADIUS = 4.50
SAUCER_HEIGHT = 4.40
NEON_BRIGHTNESS = 9.0
PHOTO_MATCH = {
    'eye': [-29.68038434, -30.26163218, 1.7],
    'yaw_rad': .579377382,
    'lens_mm': 37.098445998,
    'shift_y': .146847176,
    'source': 'P. Hughes, 2021-11-24, CC BY-SA 4.0',
    'method': 'Approximate level-camera solve, hand-picked photo landmarks; '
              '38 px image-coordinate RMS in 4025 x 2804 source. '
              'Not calibrated photogrammetry.',
}

def dimensions():
    return {
        'frame': 'x south-to-north along east frontage; y west into lot; z up; metres',
        'map_measured_not_surveyed': {'main_frontage_m': W, 'main_depth_m': D,
                                    'osm_way': 688392280},
        'model_plan_note': 'The main block is regularized to an approximately '
                           'rectangular plan, following the photographic reading. '
                           'The OSM rear corners are slightly skewed; raw corners '
                           'are preserved separately. The rectangle is not claimed '
                           'to be the exact surveyed footprint.',
        'estimated': {'roof_m': H_ROOF, 'parapet_m': H_PARAPET,
                      'crown_m': H_CROWN, 'window_rows_sill_head_m': WINDOW_ROWS,
                      'front_window_bays_m': FRONT_BAYS,
                      'south_wall_window_bays_m': SIDE_BAYS,
                      'rear_wing_height_m': REAR_HEIGHT,
                      'patio_south_m': PATIO_SOUTH,
                      'pool_centre_m': POOL_CENTRE, 'pool_radii_m': POOL_RADII,
                      'saucer_radius_m': SAUCER_RADIUS,
                      'canopy_height_m': CANOPY_Z,
                      'large_C_height_m': SIGN_C_HEIGHT,
                      'eyebrow_projection_m': .46, 'window_recess_m': .14,
                      'wall_thickness_m': .30},
        'uncertainty': 'Map footprint roughly +/-0.5-1 m; height roughly +/-0.6 m; '
                       'photo-derived facade details roughly +/-0.1-0.3 m; patio '
                       'and rear details roughly +/-0.5-1.5 m. These are judgement '
                       'ranges, not survey error bounds.',
        'unverified': ['north and rear wall openings', 'concealed roof equipment',
                       'current temporary event banners', 'interior room layouts',
                       'all exact paint specifications', 'changes after 3 February 2026'],
    }


def build():
    """Package the approved mesh, weather UVs and practical lighting."""
    import json

    import numpy as np

    from kit import Mesh

    mesh = Mesh()
    manifest = json.loads((OUTPUT_DIR / 'unreal_materials.json').read_text())
    mesh.extra_uv = {}
    with np.load(OUTPUT_DIR / 'clevelander_geo.npz') as data:
        for key in manifest['slots']:
            mesh.parts[key] = tuple(data[key + suffix] for suffix in ('_P', '_N', '_U', '_C'))
            if key + '_V' in data:
                mesh.extra_uv[key] = data[key + '_V']
    mesh.lights = manifest['lights']
    return mesh
