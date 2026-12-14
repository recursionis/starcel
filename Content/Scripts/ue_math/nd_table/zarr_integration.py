"""
Zarr integration for nD Table.

Saving and loading: Table.save() / Table.load() (save_table / load_table
below) write a snapshot of any table to a .zarr folder or .zarr.zip file.
ZarrTable is the live alternative, where every write goes to the store.
Both use the layout described under "Persistence layout".

Adds ZarrTable, a Table subclass that uses a `zarr.Array` (inside a
`zarr.Group`) as its persistent storage backend. The full nd_table API
keeps working — indexing, formulas, named cells, dependency graph,
undo/redo, the Unreal renderer, the spread engine — but every write
also lands in a Zarr store on disk (DirectoryStore), in memory
(MemoryStore), in a zip file (ZipStore), or in any other store the
user hands in.

Public surface (in order of likely use):

    ZarrTable(store, path='', shape=..., axes=..., chunks=..., ...)
        Create or open a Zarr-backed table. `store` accepts a filesystem
        path (str / pathlib), a `zarr.Store`, or None for in-memory.

    ZarrTable.open(store, path='', mode='r+')
        Reload an existing Zarr-backed table. Axes, named cells, and
        formulas are restored from group attrs; raw values from the
        data array.

    ZarrTable.from_table(table, store, path='', ...)
        Snapshot an existing Table (or any subclass) into a new
        Zarr-backed table.

    zt.zarr_array               -> underlying zarr.Array
    zt.zarr_group               -> underlying zarr.Group (contains data + meta)
    zt.store                    -> underlying store
    zt.chunks / zt.nchunks      -> chunk shape / chunk count
    zt.write_region(slices, np.ndarray)
        Bulk-write a numpy region in one shot. Bypasses per-cell undo
        for speed; still mirrors into `self.cells`.
    zt.read_region(slices)      -> numpy view of a region (loads only
                                   the needed chunks).
    zt.sync()                   -> flush attrs (for stores that buffer).
    zt.close()                  -> close the underlying store (mandatory
                                   for ZipStore, harmless otherwise).
    zt.consolidate_metadata()   -> consolidate group metadata for fast
                                   remote opens.
    zt.info                     -> zarr-native info string.
    zt.copy_to(other_store, path='') -> deep copy to another zarr root.

Persistence layout::

    <store>/<path>/                 (zarr Group)
        .zattrs                     {"nd_table": {...metadata...}}
        data/                       (zarr Array, shape == table.shape)
            .zarray                 shape, chunks, dtype, compressor
            <chunks>

The `nd_table` attrs key holds: schema version, axes specs (indices,
name, custom_labels, include_zero, ...), named cells, formulas, code and
errors keyed by index, the table mode and how the table was displayed.

Notes on dtype:
    * Default is dtype=object with a numcodecs.JSON codec, which lets cells
      hold text, numbers, None, lists, tuples, dicts and numpy arrays.
      Results of any other type are not stored; their code is. Pickle is
      avoided because unpickling a file can run code hidden in it.
    * Pass a numeric dtype (e.g. 'float64') for tabular numeric data —
      it'll be much smaller on disk and chunks compress well.
    * Object dtype + ZipStore + read mode is fine; writing into a
      ZipStore requires the store to be opened with mode='a' or 'w'.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import warnings
from itertools import product
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np

try:
    import zarr
    from zarr.errors import ContainsArrayError, ContainsGroupError, PathNotFoundError
    _ZARR_OK = True
    _ZARR_IMPORT_ERR: Optional[BaseException] = None
except Exception as _e:
    zarr = None
    _ZARR_OK = False
    _ZARR_IMPORT_ERR = _e

try:
    import numcodecs
    from numcodecs import JSON as _JSONCodec
except Exception:
    numcodecs = None
    _JSONCodec = None

from .ndtable import Table, Axis, Cell, CodeResult


_SCHEMA_VERSION = 1
_DATA_ARRAY_NAME = "data"
_META_KEY = "nd_table"


def _require_zarr() -> None:
    if not _ZARR_OK:
        raise ImportError(
            "zarr is not installed. `pip install zarr numcodecs` "
            f"(import failed with: {_ZARR_IMPORT_ERR!r})"
        )


# ---------------------------------------------------------------------------
# Axis (de)serialization — group attrs are JSON, so we round-trip Axis
# through a plain dict.
# ---------------------------------------------------------------------------

def _axis_to_dict(axis: Axis) -> Dict[str, Any]:
    return {
        "start": int(axis.start),
        "end": int(axis.end),
        "name": axis.name,
        "custom_labels": list(axis.custom_labels) if axis.custom_labels else None,
        "include_zero": bool(axis.include_zero),
        "include_negative_zero": bool(axis.include_negative_zero),
        "include_positive_zero": bool(axis.include_positive_zero),
        "use_spreadsheet_labels": bool(axis.use_spreadsheet_labels),
        "spreadsheet_axis": bool(axis.spreadsheet_axis),
        "layer_axis": bool(axis.layer_axis),
        # Rows, columns and layers can be added past start..end
        "indices": [int(i) for i in axis.indices],
    }


def _axis_from_dict(d: Dict[str, Any]) -> Axis:
    axis = Axis(
        start=int(d["start"]),
        end=int(d["end"]),
        name=d.get("name"),
        labels=d.get("custom_labels"),
        include_zero=d.get("include_zero", True),
        include_negative_zero=d.get("include_negative_zero", False),
        include_positive_zero=d.get("include_positive_zero", False),
        use_spreadsheet_labels=d.get("use_spreadsheet_labels", False),
        spreadsheet_axis=d.get("spreadsheet_axis", False),
        layer_axis=d.get("layer_axis", False),
    )
    if d.get("indices"):
        axis.indices = [int(i) for i in d["indices"]]
    return axis


def _idx_to_key(idx: Tuple[int, ...]) -> str:
    """Stable JSON-safe key for a cell index tuple."""
    return ",".join(str(int(i)) for i in idx)


def _key_to_idx(key: str) -> Tuple[int, ...]:
    return tuple(int(p) for p in key.split(",")) if key else ()


# ---------------------------------------------------------------------------
# Cell values <-> JSON. Containers are tagged, so a stored list is always a
# tagged one and the array itself only ever holds scalars and dicts.
# ---------------------------------------------------------------------------

def _pack(value):
    """JSON form of a cell value; raises TypeError if it has none."""
    if isinstance(value, np.generic):
        value = value.item()
    if value is None or type(value) in (bool, int, float, str):
        return value
    if isinstance(value, str):      # e.g. a CellImage: saved as its path
        return str(value)
    if type(value) is complex:
        return {"complex": [value.real, value.imag]}
    if type(value) is list:
        return {"list": [_pack(v) for v in value]}
    if type(value) is tuple:
        return {"tuple": [_pack(v) for v in value]}
    if type(value) is dict and all(type(k) is str for k in value):
        return {"dict": {k: _pack(v) for k, v in value.items()}}
    if type(value) is np.ndarray and value.dtype.kind in "biufcUO":
        return {"array": {"dtype": value.dtype.str, "shape": list(value.shape),
                          "items": [_pack(v) for v in value.ravel().tolist()]}}
    raise TypeError(f"{type(value).__name__} cannot be saved")


def _unpack(value):
    if not isinstance(value, dict):
        return value
    (kind, data), = value.items()
    if kind == "complex":
        return complex(*data)
    if kind == "list":
        return [_unpack(v) for v in data]
    if kind == "tuple":
        return tuple(_unpack(v) for v in data)
    if kind == "dict":
        return {k: _unpack(v) for k, v in data.items()}
    if kind == "array":
        items = np.empty(len(data["items"]), dtype=object)
        for i, v in enumerate(data["items"]):
            items[i] = _unpack(v)
        return items.astype(data["dtype"]).reshape(data["shape"])
    raise ValueError(f"Unknown stored value type {kind!r}")


def _uses_codec(arr, codec_id: str) -> bool:
    return any(f.codec_id == codec_id for f in (arr.filters or ()))


def _refuse_pickle(arr) -> None:
    if _uses_codec(arr, "pickle"):
        raise ValueError(
            "This file stores pickled Python objects, which can run code when "
            "read. Use ZarrTable.open(..., allow_pickle=True) if you trust it.")


# ---------------------------------------------------------------------------
# Writing and reading a whole table
# ---------------------------------------------------------------------------

def _base_meta(table: Table) -> Dict[str, Any]:
    return {
        "version": _SCHEMA_VERSION,
        "table_mode": table.mode,
        "lazy_eval": table.lazy_eval,
        "always_reevaluate": table.always_reevaluate,
        "numpy_backend": table.use_numpy_backend,
        "axes": [_axis_to_dict(a) for a in table.axes],
        "named_cells": {
            name: [int(i) for i in idx]
            for name, idx in table.named_cells.items()
        },
        "formulas": {},
        "codes": {},
        "errors": {},
    }


def _cell_to_meta(meta: Dict[str, Any], key: str, cell: Optional[Cell]) -> None:
    """Record everything about a cell that its value doesn't tell."""
    for section in ("formulas", "codes", "errors"):
        meta.setdefault(section, {}).pop(key, None)
    if cell is None:
        return
    if cell.formula:
        meta["formulas"][key] = cell.formula
    if cell.code is not None:
        implied = "=" + cell.formula if cell.formula else str(cell.raw_value)
        if cell.code != implied:
            meta["codes"][key] = cell.code
    if cell.error:
        meta["errors"][key] = cell.error


def _write_table(table: Table, group, view: Optional[Dict]) -> List[str]:
    """Write *table* into an empty group. Returns the positions whose result
    could not be stored."""
    meta = _base_meta(table)
    meta["view"] = view
    unsaved = []

    def pack(idx, value):
        try:
            return _pack(value)
        except (TypeError, RecursionError):
            unsaved.append(table.position_label(idx))
            return None

    def create(**kwargs):
        return group.create_dataset(
            _DATA_ARRAY_NAME, shape=table.shape, dtype=object, fill_value=None,
            object_codec=_JSONCodec(), **kwargs)

    if table.use_numpy_backend:
        values = table.data_array
        if values.dtype.kind in "biufc":
            group.create_dataset(_DATA_ARRAY_NAME, data=values)
        else:
            arr = create()
            out = np.empty(table.shape, dtype=object)
            for pos in np.ndindex(*table.shape):
                out[pos] = pack(_pos_to_idx(table, pos), values[pos])
            arr[...] = out
        for pos in np.ndindex(*table.shape):
            if table.formula_array[pos]:
                key = _idx_to_key(_pos_to_idx(table, pos))
                meta["formulas"][key] = str(table.formula_array[pos])
    else:
        arr = create()
        # Only chunks holding cells are written, so big sparse tables are cheap
        blocks: Dict[Tuple[int, ...], Dict[Tuple[int, ...], Any]] = {}
        for idx, cell in table.cells.items():
            pos = table._array_position(idx)
            _cell_to_meta(meta, _idx_to_key(idx), cell)
            if cell.formula:
                try:
                    value = table[idx]
                except Exception:
                    value = None
            else:
                value = cell.raw_value
            value = pack(idx, value)
            if value is not None:
                chunk = tuple(p // c for p, c in zip(pos, arr.chunks))
                blocks.setdefault(chunk, {})[pos] = value
        for chunk, cells in blocks.items():
            region = _chunk_region(arr, chunk)
            block = np.empty([s.stop - s.start for s in region], dtype=object)
            for pos, value in cells.items():
                block[tuple(p - s.start for p, s in zip(pos, region))] = value
            arr[region] = block

    group.attrs[_META_KEY] = meta
    return unsaved


def _pos_to_idx(table: Table, pos) -> Tuple[int, ...]:
    return tuple(table.axes[i].indices[p] for i, p in enumerate(pos))


def _chunk_region(arr, chunk) -> Tuple[slice, ...]:
    return tuple(slice(n * c, min((n + 1) * c, size))
                 for n, c, size in zip(chunk, arr.chunks, arr.shape))


def _stored_chunks(arr):
    """Coordinates of the chunks that exist in the store."""
    names = zarr.storage.listdir(arr.chunk_store, arr.path)
    stored = [tuple(int(n) for n in name.split("."))
              for name in names if re.fullmatch(r"\d+(\.\d+)*", name)]
    if any(len(c) != arr.ndim for c in stored):    # nested chunk folders
        return product(*(range(n) for n in arr.cdata_shape))
    return stored


def _read_cells(table: Table, arr, meta: Dict[str, Any], is_empty) -> None:
    """Fill table.cells and its dependency graph. Runs no code: formulas get
    their stored result."""
    unpack = _unpack if _uses_codec(arr, "json2") else (lambda v: v)
    table.cells = {}
    for chunk in _stored_chunks(arr):
        region = _chunk_region(arr, chunk)
        block = arr[region]
        for offset in np.ndindex(*block.shape):
            value = block[offset]
            if not is_empty(value):
                pos = tuple(s.start + o for s, o in zip(region, offset))
                table.cells[_pos_to_idx(table, pos)] = Cell(
                    raw_value=unpack(value))

    def cell_at(idx) -> Cell:
        return table.cells.setdefault(idx, Cell())

    for key, formula in meta.get("formulas", {}).items():
        cell = cell_at(_key_to_idx(key))
        cell.formula = formula
        cell._cached_value, cell.raw_value = cell.raw_value, None
        cell._evaluated = cell._cached_value is not None
    for key, code in meta.get("codes", {}).items():
        cell_at(_key_to_idx(key)).code = code
    for key, error in meta.get("errors", {}).items():
        cell_at(_key_to_idx(key)).error = error
    for name, idx in table.named_cells.items():
        cell_at(idx).name = name

    for idx, cell in table.cells.items():
        if cell.formula:
            for dep in table._parse_formula_dependencies(cell.formula):
                table.dep_graph.add_dependency(table._cell_id(idx), dep)


def _named_cells_from(meta) -> Dict[str, Tuple[int, ...]]:
    return {name: tuple(int(i) for i in idx)
            for name, idx in meta.get("named_cells", {}).items()}


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------

# <project>/Saved/Tables
TABLES_DIR = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..", "..", "..", "..", "Saved", "Tables"))


def table_path(file) -> str:
    """Full path of a table file. Bare names go to Saved/Tables, and .zarr is
    added when there is no .zarr or .zip extension."""
    path = os.fspath(file)
    if not path.lower().endswith((".zarr", ".zip")):
        path += ".zarr"
    return os.path.abspath(os.path.join(TABLES_DIR, path))


def _open_file(path: str, mode: str):
    if path.lower().endswith(".zip"):
        return zarr.ZipStore(path, mode=mode)
    return zarr.DirectoryStore(path)


def _is_table_file(path: str) -> bool:
    store = None
    try:
        store = _open_file(path, "r")
        return _META_KEY in zarr.open_group(store, mode="r").attrs
    except Exception:
        return False
    finally:
        if isinstance(store, zarr.ZipStore):
            store.close()


def save_table(table: Table, file, view: Optional[Dict] = None) -> str:
    """Save a snapshot of *table* to a .zarr folder or .zip file and return
    its path.

    An existing table file is replaced only once the new one is complete.
    Anything else at that path is left alone (FileExistsError).
    """
    _require_zarr()
    path = table_path(file)
    if os.path.exists(path) and not _is_table_file(path):
        raise FileExistsError(f"Not a table file, refusing to replace: {path}")

    folder, name = os.path.split(path)
    os.makedirs(folder, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix=".saving_", dir=folder)
    try:
        new, old = os.path.join(tmp, name), os.path.join(tmp, "old")
        store = _open_file(new, "w")
        try:
            unsaved = _write_table(table, zarr.open_group(store, mode="w"), view)
        finally:
            if isinstance(store, zarr.ZipStore):
                store.close()
        if os.path.exists(path):
            os.replace(path, old)
        try:
            os.replace(new, path)
        except OSError:
            if os.path.exists(old):
                os.replace(old, path)
            raise
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if unsaved:
        warnings.warn("Saved the code but not the result of: "
                      + ", ".join(unsaved))
    return path


def load_table(file) -> Table:
    """Load a table saved with save_table (or the store of a ZarrTable).

    Loading runs no code, but editing or running cells afterwards does, so
    treat table files from others like scripts.
    """
    _require_zarr()
    path = table_path(file)
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    store = _open_file(path, "r")
    try:
        group = zarr.open_group(store, mode="r")
        meta = group.attrs.get(_META_KEY)
        if meta is None or _DATA_ARRAY_NAME not in group:
            raise ValueError(f"Not a table file: {path}")
        arr = group[_DATA_ARRAY_NAME]
        _refuse_pickle(arr)

        table = Table(
            axes=[_axis_from_dict(d) for d in meta["axes"]],
            mode=meta.get("table_mode", "normal"),
            lazy_eval=meta.get("lazy_eval", True),
            always_reevaluate=meta.get("always_reevaluate", False),
            use_numpy_backend=meta.get("numpy_backend", False),
        )
        if table.shape != arr.shape:
            raise ValueError(
                f"Damaged table file, {arr.shape} cells for {table.shape}: {path}")
        table.named_cells = _named_cells_from(meta)

        if table.use_numpy_backend:
            values = arr[...]
            if _uses_codec(arr, "json2"):
                for pos in np.ndindex(*values.shape):
                    values[pos] = _unpack(values[pos])
            table.data_array = values
            for key, formula in meta.get("formulas", {}).items():
                pos = table._array_position(_key_to_idx(key))
                table.formula_array[pos] = formula
        elif arr.dtype == object:
            _read_cells(table, arr, meta, lambda v: v is None)
        else:
            _read_cells(table, arr, meta, lambda v: False)
        table.file = path
        table.view = meta.get("view")
        return table
    finally:
        if isinstance(store, zarr.ZipStore):
            store.close()


# ---------------------------------------------------------------------------
# Store resolution
# ---------------------------------------------------------------------------

def _resolve_store(store):
    """Accept a path str, pathlib.Path, an existing zarr.Store, or None.

    None -> MemoryStore. A string ending in '.zip' -> ZipStore opened in 'a'
    mode. Everything else string-like -> DirectoryStore.
    """
    _require_zarr()
    if store is None:
        return zarr.MemoryStore()
    if isinstance(store, str) or hasattr(store, "__fspath__"):
        spath = os.fspath(store)
        if spath.lower().endswith(".zip"):
            return zarr.ZipStore(spath, mode="a")
        return zarr.DirectoryStore(spath)
    return store


# ---------------------------------------------------------------------------
# ZarrTable
# ---------------------------------------------------------------------------

class ZarrTable(Table):
    """
    Table subclass whose cells live in a zarr.Array.

    Every set/get continues to work through the inherited Table API —
    formulas, named cells, the dependency graph, undo/redo, and the
    Unreal renderer all see a normal Table. Under the hood, writes also
    land in a zarr Array inside a zarr Group, and the group's attrs
    carry the axes/formulas/named-cells so a later `ZarrTable.open()`
    fully reconstitutes the table.
    """

    DEFAULT_DTYPE = object

    def __init__(
        self,
        store: Any = None,
        path: str = "",
        shape: Union[Tuple, List, None] = None,
        axes: Optional[List[Axis]] = None,
        chunks: Union[Tuple, List, bool, None] = True,
        dtype: Any = None,
        fill_value: Any = None,
        compressor: Any = "default",
        object_codec: Any = None,
        zarr_mode: str = "a",
        overwrite: bool = False,
        allow_pickle: bool = False,
        # Forwarded to Table:
        mode: str = "normal",
        lazy_eval: bool = True,
        always_reevaluate: bool = False,
        enable_undo: bool = True,
        debug: bool = False,
        aggressive_debug: bool = False,
    ):
        """
        Args:
            store: Path str, zarr.Store, or None (MemoryStore).
            path: Group key inside the store (use '' for the root group).
            shape / axes: Same semantics as Table; required only when
                creating a new group.
            chunks: Zarr chunk shape. True = auto-chunk (zarr's heuristic),
                or pass a tuple matching shape.
            dtype: Numpy/Zarr dtype for cell values. Defaults to object
                with a JSON codec — fine for mixed types but bulkier.
                Pass 'float64' / 'int32' for tabular numeric data.
            fill_value: Default for unwritten cells (None for object dtype,
                0 for numeric).
            compressor: Passed to zarr; 'default' lets zarr pick Blosc.
            object_codec: Required when dtype=object; defaults to JSON.
            zarr_mode: 'r' (read), 'r+' (read/write existing), 'a' (open
                or create), 'w' (create, overwrite), 'w-' (create, error
                if exists). Maps roughly to zarr.open() modes.
            overwrite: Force a fresh array even if one exists.
            mode/lazy_eval/.../aggressive_debug: Passed to Table.__init__.
        """
        _require_zarr()

        # Set up the parent Table FIRST so axes/shape/cells/etc exist before
        # we hook into them. We pass the same shape/axes through; the Table
        # uses them to set self.axes, self.cells, self.named_cells, etc.
        super().__init__(
            shape=shape,
            axes=axes,
            mode=mode,
            lazy_eval=lazy_eval,
            always_reevaluate=always_reevaluate,
            use_numpy_backend=False,
            enable_undo=enable_undo,
            debug=debug,
            aggressive_debug=aggressive_debug,
        )

        # Stash the zarr-side state.
        self._store = _resolve_store(store)
        self._zarr_path = path
        self._owns_store_close = isinstance(store, (str, bytes)) or hasattr(store, "__fspath__")

        # Default dtype + codec for object storage.
        if dtype is None:
            dtype = self.DEFAULT_DTYPE
        if np.dtype(dtype) == object and object_codec is None:
            if _JSONCodec is None:
                raise ImportError(
                    "numcodecs is required for object dtype; "
                    "`pip install numcodecs`"
                )
            object_codec = _JSONCodec()
        self._dtype = np.dtype(dtype)
        self._fill_value = fill_value if fill_value is not None else (
            None if self._dtype == object else 0
        )

        # Try to open an existing group at this path; create if absent.
        self._zarr_group, self._zarr_arr, _created = self._open_or_create_group(
            chunks=chunks,
            compressor=compressor,
            object_codec=object_codec,
            zarr_mode=zarr_mode,
            overwrite=overwrite,
        )
        self._json_values = _uses_codec(self._zarr_arr, "json2")
        if not _created and not allow_pickle:
            _refuse_pickle(self._zarr_arr)

        if _created:
            self._write_metadata_to_attrs()
        else:
            # Hydrate self.axes / self.named_cells / formulas from attrs,
            # and self.cells from the array data, so the Table view matches
            # what's on disk.
            self._restore_from_zarr()
        # Axis indices the zarr array is laid out for (see _sync_shape)
        self._stored_indices = [list(a.indices) for a in self.axes]

        if self.aggressive_debug:
            print(
                f"[ZARR TABLE] backend={type(self._store).__name__} "
                f"path={self._zarr_path!r} shape={self.shape} "
                f"chunks={self._zarr_arr.chunks} dtype={self._zarr_arr.dtype}"
            )

    # ----- store/group setup -------------------------------------------------

    def _open_or_create_group(
        self,
        chunks,
        compressor,
        object_codec,
        zarr_mode: str,
        overwrite: bool,
    ) -> Tuple[Any, Any, bool]:
        """Open the group at self._zarr_path or create it. Returns
        (group, data_array, created_flag)."""

        # Open (or create) the group itself.
        if zarr_mode == "r":
            group = zarr.open_group(self._store, path=self._zarr_path, mode="r")
            arr_exists = _DATA_ARRAY_NAME in group
            if not arr_exists:
                raise PathNotFoundError(
                    f"No '{_DATA_ARRAY_NAME}' array under {self._zarr_path!r}"
                )
            arr = group[_DATA_ARRAY_NAME]
            return group, arr, False

        # For non-read modes, prefer open-or-create semantics.
        try:
            group = zarr.open_group(self._store, path=self._zarr_path, mode="a")
        except Exception:
            group = zarr.open_group(self._store, path=self._zarr_path, mode="w")

        arr_exists = _DATA_ARRAY_NAME in group
        if arr_exists and not overwrite and zarr_mode not in ("w",):
            arr = group[_DATA_ARRAY_NAME]
            return group, arr, False

        # Create the data array.
        target_shape = self.shape
        if not target_shape:
            raise ValueError(
                "Cannot create a new ZarrTable without shape or axes"
            )
        if isinstance(chunks, (list, tuple)):
            chunks = tuple(chunks)

        arr = group.create_dataset(
            name=_DATA_ARRAY_NAME,
            shape=target_shape,
            chunks=chunks,
            dtype=self._dtype,
            fill_value=self._fill_value,
            compressor=compressor,
            object_codec=object_codec,
            overwrite=True,
        )
        return group, arr, True

    # ----- metadata round-trip ----------------------------------------------

    def _write_metadata_to_attrs(self) -> None:
        self._zarr_group.attrs[_META_KEY] = _base_meta(self)

    def _restore_from_zarr(self) -> None:
        meta = self._zarr_group.attrs.get(_META_KEY)
        if meta is None:
            # Pre-existing zarr array without nd_table metadata — wrap it
            # using whatever axes the user passed in (or default ones based
            # on array shape).
            return

        # Axes
        axes = [_axis_from_dict(d) for d in meta.get("axes", [])]
        if axes:
            self.axes = axes
            self._setup_spreadsheet_labels()

        # Table-level flags (preserve user-passed values if attrs is silent).
        if "table_mode" in meta:
            self.mode = meta["table_mode"]
        if "lazy_eval" in meta:
            self.lazy_eval = bool(meta["lazy_eval"])
        if "always_reevaluate" in meta:
            self.always_reevaluate = bool(meta["always_reevaluate"])

        # Named cells
        self.named_cells = _named_cells_from(meta)
        self.view = meta.get("view")

        _read_cells(self, self._zarr_arr, meta, self._is_empty)

    def _encode(self, value):
        """Stored form of a value; the fill value if it has none."""
        if value is None:
            return self._fill_value
        if not self._json_values:
            return value
        try:
            return _pack(value)
        except (TypeError, RecursionError):
            return self._fill_value

    def _decode(self, value):
        return _unpack(value) if self._json_values else value

    def _decode_array(self, values):
        """Decoded copy of an array region (or of a single value)."""
        if not self._json_values:
            return values
        if not isinstance(values, np.ndarray):
            return _unpack(values)
        out = np.empty(values.shape, dtype=object)
        for pos in np.ndindex(*values.shape):
            out[pos] = _unpack(values[pos])
        return out

    def _is_empty(self, value) -> bool:
        if value is None and (self._fill_value is None):
            return True
        if self._dtype == object:
            return value is None
        try:
            return value == self._fill_value
        except Exception:
            return False

    def _array_pos_to_idx(self, arr_pos: Tuple[int, ...]) -> Tuple[int, ...]:
        return tuple(self.axes[i].indices[p] for i, p in enumerate(arr_pos))

    # ----- read fallback to zarr --------------------------------------------

    def __getitem__(self, key):
        """Override: if the cells mirror has nothing for this position,
        fall back to the zarr-side value (which may be the fill_value or
        a value written via write_region with mirror_cells=False)."""
        result = super().__getitem__(key)
        if result is not None:
            return result
        # Translate the key to an array position; bail on anything that
        # isn't a simple cell access (slices, cross-table, etc).
        try:
            from .ndtable import CellReference
            if isinstance(key, str) and key in self.named_cells:
                key = self.named_cells[key]
            if isinstance(key, CellReference):
                key = key.ref
            if isinstance(key, list):
                key = tuple(key)
            idx = self._normalize_index(key)
        except Exception:
            return None
        if not isinstance(idx, tuple) or any(isinstance(i, slice) for i in idx):
            return None
        self._sync_shape()
        try:
            arr_pos = self._array_position(idx)
        except (ValueError, IndexError):
            return None
        zv = self._zarr_arr[arr_pos]
        # For object dtype, treat None as "no cell here". For numeric
        # dtypes the fill_value is a real value the user is entitled to
        # read back, so return it as-is.
        if self._dtype == object and zv is None:
            return None
        return self._decode(zv)

    # ----- write-through hook -----------------------------------------------

    def _set_cell(self, idx, value):
        """Override: delegate to Table, then mirror the resulting state
        into the zarr array (and persist formulas via attrs)."""
        if isinstance(idx, list):
            idx = tuple(idx)

        # Let the parent handle: undo recording, dependency invalidation,
        # formula parsing, and self.cells mutation.
        super()._set_cell(idx, value)

        # Now mirror the post-state into zarr.
        self._sync_shape()
        arr_pos = self._array_position(idx)

        cell = self.cells.get(idx)
        if cell is None:
            self._zarr_arr[arr_pos] = self._fill_value
        elif cell.formula:
            # Try to write the cached value too so the array reflects
            # what a fresh Reader would compute; fall back to fill if the
            # formula hasn't been evaluated yet.
            raw = cell._cached_value if cell._evaluated else cell.raw_value
            self._zarr_arr[arr_pos] = self._encode(raw)
        else:
            self._zarr_arr[arr_pos] = self._encode(cell.raw_value)
        self._write_cell_attrs(idx)

    def set_code(self, idx, code: str) -> None:
        super().set_code(idx, code)
        self._write_cell_attrs(idx)

    def _write_cell_attrs(self, idx) -> None:
        """Persist a cell's formula, code and error (if they changed)."""
        before = self._zarr_group.attrs.get(_META_KEY, {})
        meta = json.loads(json.dumps(before))
        _cell_to_meta(meta, _idx_to_key(idx), self.cells.get(idx))
        if meta != before:
            self._zarr_group.attrs[_META_KEY] = meta

    def _sync_shape(self) -> None:
        """Match the zarr array to the axes after add_row/add_column/
        add_layer. Those can insert anywhere, shifting the positions of
        existing cells, so stored values are moved by their index."""
        old = self._stored_indices
        if all(len(a.indices) == len(o) for a, o in zip(self.axes, old)):
            return      # adding rows/columns/layers always changes a length
        new = [list(a.indices) for a in self.axes]
        arr = self._zarr_arr
        new_shape = tuple(len(i) for i in new)
        appended = len(old) == len(new) and all(
            n[:len(o)] == o for o, n in zip(old, new))
        if appended:
            arr.resize(new_shape)       # existing cells keep their positions
        else:
            values = arr[...]
            moved = np.full(new_shape, self._fill_value, dtype=arr.dtype)
            old_pos, new_pos = [], []
            for o, n in zip(old, new):
                where = {index: p for p, index in enumerate(n)}
                kept = [p for p, index in enumerate(o) if index in where]
                old_pos.append(kept)
                new_pos.append([where[o[p]] for p in kept])
            moved[np.ix_(*new_pos)] = values[np.ix_(*old_pos)]
            arr.resize(new_shape)
            arr[...] = moved
        self._stored_indices = new
        meta = dict(self._zarr_group.attrs.get(_META_KEY, {}))
        meta["axes"] = [_axis_to_dict(a) for a in self.axes]
        self._zarr_group.attrs[_META_KEY] = meta
        if self.aggressive_debug:
            print(f"[ZARR TABLE] resized data to {new_shape}")

    def name_cell(self, idx, name: str) -> None:
        super().name_cell(idx, name)
        # Persist updated named-cells map.
        meta = dict(self._zarr_group.attrs.get(_META_KEY, {}))
        meta["named_cells"] = {
            n: list(int(i) for i in ix) for n, ix in self.named_cells.items()
        }
        self._zarr_group.attrs[_META_KEY] = meta

    # ----- bulk region API (zarr's superpower) ------------------------------

    def write_region(
        self,
        slices: Union[Sequence[slice], Tuple],
        data: np.ndarray,
        mirror_cells: bool = True,
    ) -> None:
        """Bulk-write a numpy region into the underlying zarr array.

        Faster than per-cell setitem for big writes — only the relevant
        chunks are touched. By default also mirrors the values into
        `self.cells` so the rest of the nd_table layer sees them; pass
        `mirror_cells=False` to skip that (useful for write-then-forget
        bulk loads where you'll re-open later).
        """
        slices = tuple(slices)
        data = np.asarray(data)
        self._sync_shape()
        if self._json_values:
            packed = np.empty(data.shape, dtype=object)
            for pos in np.ndindex(*data.shape):
                packed[pos] = self._encode(data[pos])
            self._zarr_arr[slices] = packed
        else:
            self._zarr_arr[slices] = data

        if not mirror_cells:
            return

        # Walk the region and mirror into cells.
        # zarr Array slices accept plain slices; convert to numpy-style
        # ranges so we can re-emit indices.
        ranges = []
        for axis_i, sl in enumerate(slices):
            if isinstance(sl, slice):
                start, stop, step = sl.indices(self._zarr_arr.shape[axis_i])
                ranges.append(list(range(start, stop, step)))
            else:
                ranges.append([int(sl)])
        for arr_pos in product(*ranges):
            idx = self._array_pos_to_idx(arr_pos)
            # Index into data using the same relative offsets.
            data_pos = tuple(
                ranges[i].index(arr_pos[i]) for i in range(len(ranges))
            )
            try:
                value = data[data_pos] if data.shape else data.item()
            except IndexError:
                value = data  # broadcast scalar
            self.cells[idx] = Cell(raw_value=value)

    def read_region(self, slices: Union[Sequence[slice], Tuple]) -> np.ndarray:
        """Read a region from zarr as a numpy array (loads only the
        chunks the slice intersects)."""
        self._sync_shape()
        return self._decode_array(self._zarr_arr[tuple(slices)])

    # ----- inspection / control --------------------------------------------

    @property
    def zarr_array(self):
        return self._zarr_arr

    @property
    def zarr_group(self):
        return self._zarr_group

    @property
    def store(self):
        return self._store

    @property
    def chunks(self) -> Tuple[int, ...]:
        return tuple(self._zarr_arr.chunks)

    @property
    def nchunks(self) -> int:
        return self._zarr_arr.nchunks

    @property
    def info(self) -> str:
        return str(self._zarr_arr.info)

    def sync(self) -> None:
        """Flush any buffered attrs/data. Most stores write synchronously
        so this is usually a no-op; ZipStore and consolidated metadata
        benefit from it."""
        # Touch the attrs to force a write-through on stores that defer.
        # zarr re-serializes .zattrs on every assignment, so just
        # re-assigning the existing meta dict is enough.
        current = self._zarr_group.attrs.get(_META_KEY)
        if current is not None:
            self._zarr_group.attrs[_META_KEY] = current

    def consolidate_metadata(self):
        """Consolidate group metadata into a single .zmetadata key for
        fast remote opens. Returns the consolidated group."""
        return zarr.consolidate_metadata(self._store, path=self._zarr_path)

    def close(self) -> None:
        """Close the underlying store. Required for ZipStore. Safe to
        call on any store; subsequent reads/writes will fail."""
        if hasattr(self._store, "close"):
            try:
                self._store.close()
            except Exception:
                pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    # ----- copy / convert ---------------------------------------------------

    def copy_to(self, other_store, other_path: str = "") -> "ZarrTable":
        """Copy this table's group (data + attrs) into another store."""
        self._sync_shape()
        target_store = _resolve_store(other_store)
        # copy_all copies the data array and the group attrs (axes, formulas,
        # named cells); zarr.copy needs a name, which a root group lacks.
        # The copied filters carry the object codec, but zarr warns it is
        # missing; passing it again would encode every value twice.
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", "missing object_codec",
                                    FutureWarning)
            zarr.copy_all(
                source=self._zarr_group,
                dest=zarr.open_group(target_store, path=other_path, mode="a"),
                if_exists="replace",
            )
        return ZarrTable.open(target_store, path=other_path, mode="r+")

    def to_numpy(self, fill_value=None) -> np.ndarray:
        """Override: read straight from zarr instead of walking
        self.cells. Loads the whole array into memory — for big tables
        prefer read_region()."""
        self._sync_shape()
        if fill_value is None:
            return self._decode_array(self._zarr_arr[...])
        # For non-default fill, write into a fresh array.
        out = np.full(self.shape, fill_value, dtype=self._dtype)
        chunk = self._decode_array(self._zarr_arr[...])
        if self._dtype == object:
            mask = np.vectorize(lambda v: v is not None)(chunk)
        else:
            mask = chunk != self._fill_value
        out[mask] = chunk[mask]
        return out

    # ----- class methods ----------------------------------------------------

    @classmethod
    def open(
        cls,
        store,
        path: str = "",
        mode: str = "r+",
        **table_kwargs,
    ) -> "ZarrTable":
        """Reopen an existing Zarr-backed table.

        `mode='r'` opens read-only. `mode='r+'` opens read/write.
        Any keyword arg accepted by Table.__init__ (lazy_eval,
        aggressive_debug, ...) can be passed through.
        """
        _require_zarr()
        resolved = _resolve_store(store)
        group = zarr.open_group(resolved, path=path, mode=mode)
        if _DATA_ARRAY_NAME not in group:
            raise PathNotFoundError(
                f"No nd_table data array under {path!r} in {store!r}"
            )
        arr = group[_DATA_ARRAY_NAME]
        meta = group.attrs.get(_META_KEY, {})

        if meta.get("axes"):
            axes = [_axis_from_dict(d) for d in meta["axes"]]
            shape = None
        else:
            axes = None
            shape = arr.shape

        zt = cls(
            store=resolved,
            path=path,
            shape=shape,
            axes=axes,
            dtype=arr.dtype,
            zarr_mode=mode,
            **table_kwargs,
        )
        return zt

    @classmethod
    def from_table(
        cls,
        source: Table,
        store,
        path: str = "",
        chunks: Union[Tuple, List, bool, None] = True,
        dtype: Any = None,
        overwrite: bool = True,
        **kwargs,
    ) -> "ZarrTable":
        """Snapshot an existing Table into a new Zarr-backed table.

        Cells, formulas, named cells, and axes are all copied. The
        source table is not mutated.
        """
        # Clone axes (cheap; avoids shared references).
        axes = [_axis_from_dict(_axis_to_dict(a)) for a in source.axes]

        zt = cls(
            store=store,
            path=path,
            axes=axes,
            chunks=chunks,
            dtype=dtype,
            overwrite=overwrite,
            mode=getattr(source, "mode", "normal"),
            lazy_eval=source.lazy_eval,
            always_reevaluate=source.always_reevaluate,
            enable_undo=source.undo_system is not None,
            debug=source.debug,
            aggressive_debug=source.aggressive_debug,
        )

        # Replay cells through the public API so dependencies + formulas
        # come along intact.
        for idx, cell in source.cells.items():
            if cell.formula:
                zt[idx] = "=" + cell.formula
                if cell.code not in (None, "=" + cell.formula):
                    zt.set_code(idx, cell.code)
            elif cell.raw_value is not None or cell.code is not None:
                zt[idx] = CodeResult(cell.code, cell.raw_value, cell.error)

        for name, idx in source.named_cells.items():
            zt.name_cell(idx, name)

        return zt


__all__ = ["ZarrTable", "save_table", "load_table", "table_path"]
