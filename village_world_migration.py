"""One-time installation of the commissioned village layouts, before world population.

The bundled snapshot is world-only. A merge into saved worlds updates the
commissioned room/template/spawn records, never account, player, or config files.
The marker is written last; interrupted installs can be safely resumed.
"""
from copy import deepcopy
from pathlib import Path
import json
import math
import shutil
import tempfile
import storage

MARKER = '.village_world_15_550.json'
FILES = ('world_state.json', 'areas.json', 'templates.json', 'spawn_points.json', 'ocean_ports.json')


def installed():
    return (Path(storage.DATA_DIR) / MARKER).is_file()


def _ports(existing, additions):
    result = deepcopy(existing)
    for p in additions:
        p = dict(p)
        same = next((q for q in result if q['name'].casefold() == p['name'].casefold()), None)
        # The earlier world update may have put the ports in stub village rooms.
        # Move those named destinations to their newly constructed country harbors.
        if same:
            same['room_vnum'] = p['room_vnum']
            continue
        if any(q['room_vnum'] == p['room_vnum'] for q in result):
            continue
        if any(math.hypot(q['x']-p['x'], q['z']-p['z']) < 200 for q in result):
            origin = (p['x'], p['z'])
            choices = ((origin[0]+dx, origin[1]+dz) for s in range(250,5001,250) for dx,dz in ((s,0),(-s,0),(0,s),(0,-s),(s,s),(-s,-s)))
            location = next(((x,z) for x,z in choices if 0<=x<=20000 and 0<=z<=20000 and all(math.hypot(q['x']-x,q['z']-z)>=200 for q in result)), None)
            if location is None:
                raise ValueError('Unable to position new harbor without a port collision')
            p['x'],p['z']=location
        result.append(p)
    return result


def _merge(current, wanted, changes):
    """Apply only the supplied records to a live save. Keep unrelated keys."""
    if not current['world_state'].get('rooms'):
        return deepcopy(wanted)
    for kind in ('rooms','mobs','items'):
        target = current['world_state'].setdefault(kind,{})
        incoming = wanted['world_state'][kind]
        for key in changes[kind]:
            target[key] = deepcopy(incoming[key])
    # Remove just the known obsolete deletion that erased commissioned roads.
    state=current['world_state']
    state['deleted_areas'] = [x for x in state.get('deleted_areas',[]) if not (x.get('start')==20501 and x.get('end')==21500)]
    state['country_expansion_v1'] = deepcopy(wanted['world_state']['country_expansion_v1'])
    # Preserve the original Leaf and Whirlpool settlement and all other area metadata.
    for key in changes['areas']:
        old=current['areas'].get(key)
        val=deepcopy(wanted['areas'][key])
        if old and (old.get('vnum_start'),old.get('vnum_end')) != (val['vnum_start'],val['vnum_end']):
            raise ValueError('Area VNUM reservation changed: '+key)
        if old:
            old['prototype']=False; old['prototype_owner']=''
        else:
            current['areas'][key]=val
    for val in current['areas'].values():
        val['prototype']=False;val['prototype_owner']=''
    # Validate against unrelated custom reservations before making any writes.
    bounds=sorted((v['vnum_start'],v['vnum_end'],k) for k,v in current['areas'].items())
    for left,right in zip(bounds,bounds[1:]):
        if left[1]>=right[0]:
            raise ValueError('Overlapping area reservations: '+left[2]+' / '+right[2])
    for kind in ('mobs','items'):
        target=current['templates'].setdefault(kind,{})
        for key in changes['templates'][kind]:
            target[key]=deepcopy(wanted['templates'][kind][key])
    points=current['spawn_points'].setdefault('points',{})
    for key in changes['removed_points']:
        points.pop(key,None)
    # Remove old village placeholder spawn points in the replaced layouts,
    # including the abandoned local exam experiments, without touching Leaf.
    routes=state['country_expansion_v1']['village_clones']
    ranges=[(r['start'],r['start']+(2499 if k in ('water','moon','stone','cloud','sand') else 999)) for k,r in routes.items()]
    newpoints=wanted['spawn_points']['points']
    for key,point in list(points.items()):
        if any(lo<=point['room_vnum']<=hi for lo,hi in ranges) and key not in newpoints:
            points.pop(key)
    for key in changes['points']:
        points[key]=deepcopy(newpoints[key])
    return current


def install_once():
    if installed():
        return False
    import village_world_payload
    import water_travel
    package=village_world_payload.load()
    wanted=package['world']
    current={'world_state':storage.load_world_state(),'areas':storage.load_areas(),'templates':storage.load_custom_templates(),'spawn_points':storage.load_spawn_points()}
    output=_merge(current,wanted,package['changes'])
    ports=_ports(water_travel.ports(),package['ports'])
    rooms=output['world_state']['rooms']
    for p in package['ports']:
        if str(p['room_vnum']) not in rooms:
            raise ValueError('Missing harbor room: '+p['name'])
    # Back up all affected files independently from the release archive.
    storage.ensure_dirs()
    dest=Path(storage.DATA_DIR)
    backup=Path(tempfile.mkdtemp(prefix='before-village-15_550-',dir=dest))
    for name in FILES:
        if (dest/name).exists():
            shutil.copy2(dest/name,backup/name)
    try:
        storage.save_world_state(output['world_state'])
        storage.save_areas(output['areas'])
        storage.save_custom_templates(output['templates'])
        storage.save_spawn_points(output['spawn_points'])
        water_travel.save_ports(ports)
        storage._atomic_write_json(str(dest/MARKER), {'version':15550,'backup':backup.name})
    except BaseException:
        for name in FILES:
            if (backup/name).exists():
                shutil.copy2(backup/name,dest/name)
            else:
                (dest/name).unlink(missing_ok=True)
        raise
    print('[Village construction] Installed full regional village layouts, country roads and harbors.')
    return True
