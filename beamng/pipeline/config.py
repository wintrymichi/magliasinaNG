"""Shared paths and the single coordinate system used by every pipeline step.

World frame (BeamNG): x = east, y = north, z = up, metres, true ground scale.
  x = (E - E0) / K,  y = (N - N0) / K,  z = orthometric height (LN02, m a.s.l.)
where (E, N) are Swiss LV95 (EPSG:2056) coordinates and K is the LV95 point
scale factor at the map centre, so 1 m in BeamNG is 1 m on the ground.
"""
import json
import os
from pyproj import Transformer

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # beamng/
REPO = os.path.dirname(PROJECT)
ENV_FILE = os.environ.get("MAGLIASO_ENV_FILE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")


class ConfigError(RuntimeError):
    """A path the pipeline needs is not set or does not exist (see beamng/pipeline/.env.example)."""


def _read_env_file(path):
    """KEY=VALUE lines of a .env file (blank lines and # comments skipped, optional quotes, ~ expanded).
    The values only fill variables that are not set yet: the environment (e.g. a workflow's env:) always wins."""
    added = set()
    if not os.path.isfile(path):
        return added
    with open(path, encoding="utf-8-sig") as f:
        for no, line in enumerate(f, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[7:].lstrip()
            key, sep, value = line.partition("=")
            key, value = key.strip(), value.strip()
            if not sep or not key:
                raise ConfigError(f"{path}:{no}: expected KEY=VALUE, found {line!r}")
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
                value = value[1:-1]
            if value and not os.environ.get(key):
                os.environ[key] = os.path.expanduser(value)
                added.add(key)
    return added


FROM_ENV_FILE = _read_env_file(ENV_FILE)   # the variables that came from the .env file
_HELP = f"set it in the environment or in {ENV_FILE} (copy .env.example there)"


def _path(var, default=None):
    """The path in $var (environment or .env); `default` when it is not set; ConfigError when neither."""
    value = os.environ.get(var)
    if not value:
        if default is None:
            raise ConfigError(f"{var} is not set: {_HELP}")
        return default
    if not os.path.isabs(value):
        raise ConfigError(f"{var}={value!r} is not an absolute path on this system: {_HELP}")
    return value


def _must_exist(var, path, what="folder"):
    if not os.path.exists(path):
        raise ConfigError(f"{var}: the {what} {path!r} does not exist: {_HELP}")


# Every path comes from a MAGLIASO_* variable (environment first, then beamng/pipeline/.env). There are no
# personal fallbacks any more: MAGLIASO_ROOT is required, the others default to places under it or the repository,
# the same layout the GitHub workflows use (ROOT=<workspace>/../bm, DATASET=<workspace>, BEAMNG_USER=ROOT/beamng_user;
# on Windows BEAMNG_USER defaults to the game's user folder).
ROOT = _path("MAGLIASO_ROOT")                                         # heavy data / cache (created if missing)
_must_exist("MAGLIASO_ROOT", os.path.dirname(os.path.normpath(ROOT)), "parent folder of")
DATASET = _path("MAGLIASO_DATASET", REPO)                             # local panorama images (panorami/, viste/)
_must_exist("MAGLIASO_DATASET", DATASET)
ROUTE_JSON = os.path.join(PROJECT, "dati", "cantonale_route.json")   # positions and angles of the 366 route panoramas
DATA = os.path.join(ROOT, "data")
WORK = os.path.join(ROOT, "work")
# Ticino a blocchi (beamng/ticino/zones.py): MAGLIASO_ZONE names a zone file that moves the playable area, the terrain
# block and the level name to one zone of the Ticino grid. Without it everything is the Malcantone level as before.
ZONE_FILE = os.environ.get("MAGLIASO_ZONE")
if ZONE_FILE:
    _must_exist("MAGLIASO_ZONE", ZONE_FILE, "zone file")
    with open(ZONE_FILE, encoding="utf-8") as _f:
        ZONE = json.load(_f)
else:
    ZONE = None
LEVEL_NAME = ZONE["level"] if ZONE else "magliaso_pura"
# BeamNG user folder (the level is built into its levels/); created by the build if missing, its parent must exist.
# Default: on Windows the game's own (%LOCALAPPDATA%\BeamNG\BeamNG.drive\current, as mng_env.ps1), elsewhere ROOT/beamng_user
_USER_DEFAULT = (os.path.join(os.environ["LOCALAPPDATA"], "BeamNG", "BeamNG.drive", "current")
                 if os.name == "nt" and os.environ.get("LOCALAPPDATA") else os.path.join(ROOT, "beamng_user"))
BEAMNG_USER = _path("MAGLIASO_BEAMNG_USER", _USER_DEFAULT)
# BeamNG.drive install; it may be missing (the workflows set /nonexistent): then the copies of vanilla files in
# REFERENCE_ZIP stand in for it (textures, forest materials; see vanilla.py). Empty = not installed.
BEAMNG_GAME = os.environ.get("MAGLIASO_BEAMNG_GAME") or ""
# the released level (zip) whose copies of vanilla files stand in for the game install when
# BEAMNG_GAME does not exist (textures, forest materials; see vanilla.py)
REFERENCE_ZIP = _path("MAGLIASO_REFERENCE_ZIP", os.path.join(ROOT, "dist", "magliaso_pura_v1.1.zip"))
# MAGLIASO_LEVEL_DIR builds the level somewhere else (e.g. the public variant next to the
# personal one installed in the game)
LEVEL_DIR = _path("MAGLIASO_LEVEL_DIR", os.path.join(BEAMNG_USER, "levels", LEVEL_NAME))

# map origin (LV95) = centre of the panorama route, rounded to the metre
E0, N0 = 2710830.0, 1094360.0
K = 1.0001374973449562          # LV95 scale factor at the origin (pyproj get_factors)
# playable area (v2.0, Malcantone): the boundary drawn by the user (WGS84 lat, lon), widened by
# AREA_MARGIN m and joined with the panorama route (ROUTE_MARGIN m around it) and with the
# cantonal road Magliaso - Agno - Bioggio - Manno - Gravesano (dati/cantonale_gravesano.json,
# strade_extra.py: EXTRA_ROAD_MARGIN m around it and the strip between it and the side P1-P2 of the
# boundary); v2.2: with a corridor of EXTRA_CORRIDOR m around the roads of dati/strade_extra_v22.json (the
# pass above Gravesano to Arosio, the cantonal road Ponte Tresa - Caslano - Magliaso, Caslano - Torrazza;
# v2.8: Arosio - Mugena - Breno - Miglieglia - Novaggio);
# see area.py
BOUNDARY = [(45.967056, 8.858833), (46.041250, 8.923417), (46.018500, 8.803833), (45.993111, 8.788028)]
AREA_MARGIN = 150.0
ROUTE_MARGIN = 60.0
EXTRA_ROAD_MARGIN = 150.0
EXTRA_CORRIDOR = 100.0
# terrain block: TER_SIZE x TER_SIZE vertices TER_SQUARE m apart, vertex (0, 0) (south-west) at
# (TER_X0, TER_Y0); it covers the area with ~0.6-2 km to spare
TER_SIZE = 8192                 # terrain samples per side
TER_SQUARE = 1.5                # metres per terrain sample
TER_X0, TER_Y0 = -7230.0, -4731.0
if ZONE:
    TER_SIZE, TER_X0, TER_Y0 = int(ZONE["ter_size"]), float(ZONE["ter_x0"]), float(ZONE["ter_y0"])
TER_X1 = TER_X0 + (TER_SIZE - 1) * TER_SQUARE
TER_Y1 = TER_Y0 + (TER_SIZE - 1) * TER_SQUARE

_to_lv95 = Transformer.from_crs("EPSG:4326", "EPSG:2056", always_xy=True)
_to_wgs = Transformer.from_crs("EPSG:2056", "EPSG:4326", always_xy=True)


def wgs_to_lv95(lat, lon):
    e, n = _to_lv95.transform(lon, lat)
    return e, n


def lv95_to_wgs(e, n):
    lon, lat = _to_wgs.transform(e, n)
    return lat, lon


def lv95_to_local(e, n):
    return (e - E0) / K, (n - N0) / K


def local_to_lv95(x, y):
    return E0 + x * K, N0 + y * K


def wgs_to_local(lat, lon):
    return lv95_to_local(*wgs_to_lv95(lat, lon))


for _d in (DATA, WORK):
    os.makedirs(_d, exist_ok=True)
_must_exist("MAGLIASO_BEAMNG_USER", os.path.dirname(os.path.normpath(BEAMNG_USER)), "parent folder of")


# No imagery taken from the street panoramas goes into the level (facade/wall photo textures,
# sign plates): the photos are a reference only, what they show is redrawn (bld_textures.py,
# props_osm.py) and only numbers measured in them (facade tone, shutter colour, wall material,
# guard rails) are used. v2.2: this is the default; MAGLIASO_NO_PHOTO_TEXTURES=0 brings back the
# photo textures of the local v1.x builds, for private study only.
NO_PHOTO = os.environ.get("MAGLIASO_NO_PHOTO_TEXTURES", "1") != "0"


# GEOS's constrained Delaunay gives up on some degenerate survey polygons ("Unable to find a convex corner", a wall of
# the Ticino zone ti_m1_7; never in the Malcantone): every caller gets the triangles of the polygon cleaned up, or none
# (the piece is left without a cap) instead of a crash. The answer is unchanged wherever GEOS succeeds.
def _safe_cdt(cdt):
    def run(geometry, **kw):
        try:
            return cdt(geometry, **kw)
        except Exception as e:
            import shapely
            if not isinstance(geometry, shapely.Geometry):
                raise
            for g in (shapely.make_valid(geometry).buffer(0), geometry.simplify(0.01).buffer(0)):
                try:
                    return cdt(g, **kw)
                except Exception:
                    pass
            print("constrained Delaunay failed, piece left out:", e, round(geometry.area, 2), "m2", flush=True)
            return shapely.GeometryCollection()
    return run


def _safe_overlay(op):
    # GEOS overlay can stop on a "non-noded intersection" or "Ring edge missing" (zones ti_1_3 vegetation clearance,
    # ti_1_6 landmarks): retry snap-rounded to a mm grid, then a cm grid, then on make_valid inputs. Unchanged where
    # the plain operation works.
    def run(*geoms, grid_size=None, **kw):
        try:
            return op(*geoms, grid_size=grid_size, **kw)
        except Exception as e:
            import shapely
            if grid_size is not None or not isinstance(e, shapely.errors.GEOSException):
                raise
            for gs in (0.001, 0.01):
                try:
                    return op(*geoms, grid_size=gs, **kw)
                except Exception:
                    pass
            try:
                return op(*[shapely.make_valid(g) for g in geoms], grid_size=0.01, **kw)
            except Exception:
                pass
            # make_valid can turn a polygon into a polygon + line collection ("mixed-dimension", ti_1_6 landmarks):
            # polygons cleaned by buffer(0) stay polygons
            import numpy as np

            def clean(g):
                a = np.asarray(g, dtype=object)
                t = shapely.get_type_id(a)
                c = np.where((t == 3) | (t == 6), shapely.buffer(a, 0), shapely.make_valid(a))
                return c.item() if c.ndim == 0 else c
            for gs in (None, 0.01):
                try:
                    return op(*[clean(g) for g in geoms], grid_size=gs, **kw)
                except Exception:
                    pass
            raise e
    return run


try:
    import shapely as _shapely
    _shapely.constrained_delaunay_triangles = _safe_cdt(_shapely.constrained_delaunay_triangles)
    _shapely.union_all = _shapely.unary_union = _safe_overlay(_shapely.union_all)
    for _n in ("intersection", "difference", "union", "symmetric_difference"):
        setattr(_shapely, _n, _safe_overlay(getattr(_shapely, _n)))
except ImportError:
    pass


if __name__ == "__main__":
    # python config.py: the paths in use, where each one comes from and whether it exists
    for var, value in (("MAGLIASO_ROOT", ROOT), ("MAGLIASO_DATASET", DATASET), ("MAGLIASO_BEAMNG_USER", BEAMNG_USER),
                       ("MAGLIASO_BEAMNG_GAME", BEAMNG_GAME), ("MAGLIASO_REFERENCE_ZIP", REFERENCE_ZIP),
                       ("MAGLIASO_LEVEL_DIR", LEVEL_DIR)):
        src_ = ".env" if var in FROM_ENV_FILE else "env" if os.environ.get(var) else "default"
        ok = "ok" if value and os.path.exists(value) else "missing"
        print(f"{var:24s} {ok:7s} {src_:7s} {value}")
    print(f"{'.env':24s} {'ok' if os.path.isfile(ENV_FILE) else 'missing':7s} {'':7s} {ENV_FILE}")
