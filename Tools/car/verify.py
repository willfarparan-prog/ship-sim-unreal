"""Check an Unreal -ShipDriveTest capture from either launch path."""
from pathlib import Path
import re
import sys

folder = Path(sys.argv[1])
log = (folder/'run.log').read_text(errors='replace')
pattern = (r'SHIPSIM drive test ([\d.]+) car (\d) foot (\d) view (-?\d+) '
           r'speed (-?[\d.]+) position (.*) feet (.*) \| (.*)')
steps = [m.groups() for m in re.finditer(pattern, log)]
assert steps, 'No drive test events'
assert 'street placement failed' not in log and 'Fatal error:' not in log
for photo in ('street', 'first', 'door', 'driver', 'chase', 'moving', 'hood', 'wide', 'exit', 'boat'):
    assert (folder/(photo+'.png')).stat().st_size > 10000, photo


def step(when, expected):
    row = min(steps, key=lambda s: abs(float(s[0])-when))
    assert abs(float(row[0])-when) < .25 and tuple(map(int,row[1:4])) == expected, row
    return row


start = step(4, (1,1,0))
door = step(6.6, (1,1,0))
assert 'Drive Cayo GT' in door[7] and start[6] != door[6], door
chase = step(7.6, (1,0,0))
moving = step(9.1, (1,0,0))
hood = step(9.9, (1,0,1))
wide = step(10.6, (1,0,2))
assert chase[5] != moving[5] and float(moving[4]) > 5
assert float(hood[4]) > float(moving[4]) and float(wide[4]) > float(hood[4])
assert float(step(14.3, (1,0,0))[4]) < 1
assert 'Drive Cayo GT' in step(15.2, (1,1,0))[7]
step(16.4, (0,0,-1))
print(f'{folder.name} passed. Walked to car, drove at {float(wide[4])*2.23694:.1f} mph, switched views, stopped, exited, returned to boat.')
