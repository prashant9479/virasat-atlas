"""Turn a coloured point cloud (fused_points.ply from COLMAP) into a web-ready GLB model.

Usage:
    python scripts/mesh_points.py photo_packs/out3/fused_points.ply photo_packs/rani-ki-vav.glb --faces 150000

Steps: remove stray points, Poisson surface (open3d), drop low-density surface that was only guessed,
keep the largest connected piece, simplify, export GLB with vertex colours.
Needs: pip install open3d trimesh numpy
"""
import argparse
import os
import sys

import numpy as np
import open3d as o3d
import trimesh


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("points")
    ap.add_argument("output")
    ap.add_argument("--faces", type=int, default=150_000)
    ap.add_argument("--depth", type=int, default=10, help="Poisson depth: higher is more detail (9-11)")
    ap.add_argument("--keep-orientation", action="store_true", help="skip the upright fix (COLMAP models are stored upside down)")
    ap.add_argument("--trim", type=float, default=0.06, help="drop this fraction of the lowest-density surface")
    args = ap.parse_args()

    pc = o3d.io.read_point_cloud(args.points)
    print("points:", len(pc.points), "normals:", pc.has_normals(), "colours:", pc.has_colors())
    if not args.keep_orientation:
        # COLMAP uses y-down, z-forward cameras: turn the model 180 degrees about x so it stands upright (y up).
        pc.rotate(np.diag([1.0, -1.0, -1.0]), center=(0, 0, 0))
        upright = os.path.splitext(args.points)[0] + "_upright.ply"
        o3d.io.write_point_cloud(upright, pc)
        print("upright points saved:", upright)
    pc, _ = pc.remove_statistical_outlier(nb_neighbors=20, std_ratio=2.0)
    print("after outlier removal:", len(pc.points))
    if not pc.has_normals():
        pc.estimate_normals(o3d.geometry.KDTreeSearchParamHybrid(radius=0.1, max_nn=30))
    mesh, density = o3d.geometry.TriangleMesh.create_from_point_cloud_poisson(pc, depth=args.depth)
    density = np.asarray(density)
    mesh.remove_vertices_by_mask(density < np.quantile(density, args.trim))
    # keep the biggest connected piece (the monument), drop floating bits
    labels, counts, _ = mesh.cluster_connected_triangles()
    labels, counts = np.asarray(labels), np.asarray(counts)
    mesh.remove_triangles_by_mask(labels != counts.argmax())
    mesh.remove_unreferenced_vertices()
    print("surface:", len(mesh.triangles), "faces")
    if len(mesh.triangles) > args.faces:
        mesh = mesh.simplify_quadric_decimation(args.faces)
    mesh.compute_vertex_normals()
    tmp = args.output + ".tmp.ply"
    o3d.io.write_triangle_mesh(tmp, mesh)
    m = trimesh.load(tmp, force="mesh")
    os.remove(tmp)
    m.export(args.output)
    print("GLB:", args.output, os.path.getsize(args.output) // 1024, "KB,", len(m.faces), "faces")
    return 0


if __name__ == "__main__":
    sys.exit(main())
