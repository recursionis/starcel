"""
cell_settings.py - how code cells (the Text3D executors spawned with =) run
==========================================================================

Every cell can use ``cell_settings``, e.g. type into a cell and run it:

    cell_settings.shared_namespace = False   # each run starts empty again
    cell_settings.show_output = False        # no output line under cells
    cell_settings.reset()                    # forget everything cells defined

shared_namespace  True: like a notebook, a def/import/variable from one cell
                  can be used in any other cell. False: each run of a cell
                  starts with a fresh, empty namespace.
show_output       True: printed text, the last line's value, or the error
                  is shown under the cell after it runs.
output_scale      Size of that output executor relative to the cell. 1.0:
                  the same size as the cell (and as the executors = and
                  tables spawn).
output_max_lines  Output longer than this is cut, ending '... (N more
                  lines)'. None: show it all (huge output builds a huge,
                  slow Text3D).
output_max_width  Lines longer than this are cut, ending '...'. None: no cut.

Change the defaults below to keep a choice across launches.
"""

shared_namespace = True
show_output = True
output_scale = 1.0
output_max_lines = None
output_max_width = None

# The globals all cells share while shared_namespace is on
namespace = {}


def reset():
    """Forget every name the cells have defined."""
    namespace.clear()
    return 'cell namespace cleared'


def run_namespace():
    """The globals for one run of a cell."""
    return namespace if shared_namespace else {}
