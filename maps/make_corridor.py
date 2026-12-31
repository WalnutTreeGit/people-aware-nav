"""Draw the corridor map: 15 m long, 3 m wide, closed at both ends.

  python3 maps/make_corridor.py

The corridor runs along x from -1 to 14, and along y from -1.5 to 1.5,
so the robot can start at (0, 0) as on the old map.
"""
import os

RES = 0.05                      # metres per pixel
X0, X1, Y0, Y1 = -1.0, 14.0, -1.5, 1.5
WALL, MARGIN = 0.15, 0.5        # wall thickness, and unknown space around the map
FREE, OCCUPIED, UNKNOWN = 254, 0, 205

here = os.path.dirname(os.path.abspath(__file__))
edge = WALL + MARGIN
width = round((X1 - X0 + 2 * edge) / RES)
height = round((Y1 - Y0 + 2 * edge) / RES)

pixels = bytearray()
for row in range(height):       # the first row of the image is the TOP (largest y)
    y = Y1 + edge - (row + 0.5) * RES
    for col in range(width):
        x = X0 - edge + (col + 0.5) * RES
        if X0 < x < X1 and Y0 < y < Y1:
            pixels.append(FREE)
        elif X0 - WALL < x < X1 + WALL and Y0 - WALL < y < Y1 + WALL:
            pixels.append(OCCUPIED)
        else:
            pixels.append(UNKNOWN)

with open(os.path.join(here, 'corridor.pgm'), 'wb') as f:
    f.write(f'P5\n{width} {height}\n255\n'.encode() + pixels)
with open(os.path.join(here, 'corridor.yaml'), 'w') as f:
    f.write(f'image: corridor.pgm\nmode: trinary\nresolution: {RES}\n'
            f'origin: [{X0 - edge:.2f}, {Y0 - edge:.2f}, 0]\nnegate: 0\n'
            'occupied_thresh: 0.65\nfree_thresh: 0.196\n')
print(width, height)
