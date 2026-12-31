"""Draw the hospital-like map: four corridors, 3 m wide, in a # pattern.

  python3 maps/make_hospital.py

Two corridors run along x (centre lines y = 0 and y = 9) and two along y
(centre lines x = 8 and x = 18). The robot starts at (0, 0), bottom left.
"""
import os

RES = 0.10                      # metres per pixel (coarser than the corridor map: less to compute)
X0, X1, Y0, Y1 = -1.0, 27.0, -6.0, 15.0
ALONG_X, ALONG_Y = (0.0, 9.0), (8.0, 18.0)
HALF, WALL, MARGIN = 1.5, 0.2, 0.5
FREE, OCCUPIED, UNKNOWN = 254, 0, 205


def in_corridor(x, y, grow=0.0):
    """Is this point in a corridor? With grow > 0: in a corridor or its wall."""
    if not (X0 - grow < x < X1 + grow and Y0 - grow < y < Y1 + grow):
        return False
    return (any(abs(y - c) < HALF + grow for c in ALONG_X)
            or any(abs(x - c) < HALF + grow for c in ALONG_Y))


here = os.path.dirname(os.path.abspath(__file__))
edge = WALL + MARGIN
width = round((X1 - X0 + 2 * edge) / RES)
height = round((Y1 - Y0 + 2 * edge) / RES)
pixels = bytearray()
for row in range(height):       # the first row of the image is the TOP (largest y)
    y = Y1 + edge - (row + 0.5) * RES
    for col in range(width):
        x = X0 - edge + (col + 0.5) * RES
        pixels.append(FREE if in_corridor(x, y)
                      else OCCUPIED if in_corridor(x, y, WALL) else UNKNOWN)

with open(os.path.join(here, 'hospital.pgm'), 'wb') as f:
    f.write(f'P5\n{width} {height}\n255\n'.encode() + pixels)
with open(os.path.join(here, 'hospital.yaml'), 'w') as f:
    f.write(f'image: hospital.pgm\nmode: trinary\nresolution: {RES}\n'
            f'origin: [{X0 - edge:.2f}, {Y0 - edge:.2f}, 0]\nnegate: 0\n'
            'occupied_thresh: 0.65\nfree_thresh: 0.196\n')
print(width, height)
