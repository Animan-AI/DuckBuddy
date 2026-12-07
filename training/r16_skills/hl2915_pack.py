"""Measured 121 g HL-2915 pack with its mass already included in the trunk."""

from functools import partial

import mujoco
import numpy as np


def shape(spec):
    """Return compiled trunk-frame bounds of the old pack and rear of both shells."""
    model = spec.compile()
    trunk = model.body("trunk_base").id
    meshes = {}
    for i in range(model.ngeom):
        if (
            model.geom_bodyid[i] != trunk
            or model.geom_type[i] != mujoco.mjtGeom.mjGEOM_MESH
        ):
            continue
        mesh_id = model.geom_dataid[i]
        name = model.mesh(mesh_id).name
        if name not in ("np_f970", "left_shell", "right_shell") or name in meshes:
            continue
        start = model.mesh_vertadr[mesh_id]
        vertices = model.mesh_vert[start : start + model.mesh_vertnum[mesh_id]]
        rot = np.empty(9)
        mujoco.mju_quat2Mat(rot, model.geom_quat[i])
        xyz = vertices @ rot.reshape(3, 3).T + model.geom_pos[i]
        meshes[name] = (xyz.min(0), xyz.max(0))
    lo, hi = meshes["np_f970"]
    return (
        (lo + hi) / 2,
        hi - lo,
        min(meshes[s][0][0] for s in ("left_shell", "right_shell")),
    )


def replace_pack(make_robot, case):
    spec = make_robot()
    old, old_size, shell_rear = shape(make_robot())
    size = np.array([0.024, 0.039, 0.066])  # x fore/aft, y across, z vertical
    # Use the original inner mounting face or the reported 0–3 mm rear overhang.
    new = old.copy()
    if case == "old_face":
        new[0] = old[0] + old_size[0] / 2 - size[0] / 2
    elif case in ("flush_0mm", "flush_3mm"):
        overhang = 0.003 if case == "flush_3mm" else 0.0
        new[0] = shell_rear - overhang + size[0] / 2
    else:
        raise ValueError(case)
    trunk = spec.body("trunk_base")
    pack = [g for g in trunk.geoms if g.meshname == "np_f970"]
    assert len(pack) == 2
    for g in pack:
        defaults = g.classname
        if hasattr(spec, "delete"):
            spec.delete(g)
        else:  # MuJoCo 3.3 Windows replay
            g.delete()
        trunk.add_geom(
            defaults,
            type=mujoco.mjtGeom.mjGEOM_BOX,
            pos=new,
            quat=[1, 0, 0, 0],
            size=size / 2,
        )
    # Total mass already includes a battery. Shift the first and second
    # mass moments of an assumed 121 g submass, without adding it twice.
    mass = trunk.mass
    pack_mass = 0.121
    c = np.array(trunk.ipos)
    new_c = c + pack_mass / mass * (new - old)
    xx, yy, zz, xy, xz, yz = trunk.fullinertia
    inertia = np.array([[xx, xy, xz], [xy, yy, yz], [xz, yz, zz]])

    def axes(r):
        return (r @ r) * np.eye(3) - np.outer(r, r)

    def inertia_box(s):
        return np.diag(((s @ s) - s * s) / 12)

    inertia += mass * (axes(c) - axes(new_c))
    inertia += pack_mass * (
        inertia_box(size) - inertia_box(old_size) + axes(new) - axes(old)
    )
    eigen = np.linalg.eigvalsh(inertia)
    assert eigen[0] > 0 and eigen[0] + eigen[1] >= eigen[2]
    trunk.ipos = new_c
    trunk.fullinertia = inertia[[0, 1, 2, 0, 0, 1], [0, 1, 2, 1, 2, 2]]
    check = spec.copy().compile()
    trunk_id = check.body("trunk_base").id
    boxes = [
        i
        for i in range(check.ngeom)
        if check.geom_bodyid[i] == trunk_id
        and check.geom_type[i] == mujoco.mjtGeom.mjGEOM_BOX
        and check.geom_contype[i]
        and check.geom_conaffinity[i]
    ]
    assert any(
        np.allclose(check.geom_size[i], size / 2)
        and np.allclose(check.geom_pos[i], new)
        and np.allclose(check.geom_quat[i], [1, 0, 0, 0])
        for i in boxes
    )
    return spec


def edit(case, robot):
    robot.spec_fn = partial(replace_pack, robot.spec_fn, case)
