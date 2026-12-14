"""
cell_image.py - a picture shown in a table cell

    from ue_math.nd_table.cell_image import CellImage
    table['C2'] = CodeResult('lambda_I.png', CellImage('C:/diagrams/lambda_I.png'))

A CellImage is the image file's path (a str), so a saved table keeps the path
and anything that shows text shows the path. UnrealTableRenderer shows the
picture itself, flat in the plane of the text, its top-left corner where a
cell's text starts.
"""

import os


class CellImage(str):
    """Path of an image (any format PIL reads) to show in a table cell.

    size: length of the picture's longest side in UU; None for the
    renderer's IMAGE_SCALE (UU per pixel).
    """

    def __new__(cls, path, size=None):
        image = super().__new__(cls, os.fspath(path))
        image.size = size
        return image

    def __repr__(self):
        return f'CellImage({str.__repr__(self)})'

    def pil(self):
        """The picture as an RGBA PIL image."""
        from PIL import Image
        with Image.open(self) as img:
            return img.convert('RGBA')
