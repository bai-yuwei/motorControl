"""Check the actual binary STL files, reorient for FDM, validate the exported bytes."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
import numpy as np
import trimesh
import gen_print_parts as P

ROOT = Path(__file__).resolve().parent
names = 'e6_base e6_spacer blade clamp_frame e5_fairlead guide_post joint_frame pulley pulley_sleeve sensor_mount sheath_clamp swing_arm target_platform'.split()
rotations = {'swing_arm':np.diag([1,-1,-1]),
             'guide_post':np.array([[0,0,1],[0,1,0],[-1,0,0]])}

def check(m):
    assert m.is_volume and m.body_count == 1 and m.is_winding_consistent
    assert np.isfinite(m.vertices).all() and m.area_faces.min()>1e-9
    assert len(np.unique(np.sort(m.faces,axis=1),axis=0))==len(m.faces)

def slices(m):
    # Each non-vertex plane must have only closed chains. Count incident
    # segments by mesh edge, avoiding rounding of interpolated XY coordinates.
    heights=m.vertices[m.edges_unique,2]
    idx=m.edges_unique_inverse.reshape(-1,3)
    planes=np.arange(.100013,m.extents[2],.2)
    for z in planes:
        crosses=(heights[:,0]>z)!=(heights[:,1]>z)
        active=crosses[idx]
        assert active.any() and np.all(active.sum(axis=1)%2==0)
        assert np.all(np.bincount(idx[active])[crosses.nonzero()[0]]==2)
    return len(planes)

def main():
    packed={}
    rows=['part,qty,X_mm,Y_mm,Z_mm,bed_mm2,sections,volume_mm3']
    for name in names:
        m=trimesh.load_mesh(ROOT/'stl'/(name+'.stl'))
        check(m)
        raw=m.volume
        r=rotations.get(name,np.eye(3))
        m.vertices=m.vertices@r.T
        m.apply_translation(-m.bounds[0])
        data=m.export(file_type='stl')
        m=trimesh.load_mesh(BytesIO(data),file_type='stl')
        check(m)
        assert abs(raw-m.volume)<raw*1e-5
        area=m.area_faces[m.triangles[:,:,2].max(axis=1)<1e-5].sum()
        assert area>1 and m.bounds[0,2]==0
        count=slices(m)
        qty=2 if name in ('sheath_clamp','pulley_sleeve') else 1
        folder='FIT_E5/' if name in ('sensor_mount','e5_fairlead') else 'FIT_E6/' if name in ('target_platform','e6_base','e6_spacer') else 'PRINT/'
        packed[f'{folder}{name}_x{qty}.stl']=data
        rows.append(f'{name},{qty},'+','.join(f'{x:.2f}' for x in m.extents)+f',{area:.2f},{count},{m.volume:.2f}')
        print(rows[-1])
    assert packed['PRINT/blade_x1.stl']==packed['PRINT/clamp_frame_x1.stl']
    post=P.make_guide_post()
    worst=0
    for t in np.arange(-45,45.01,.25):
        a=P.arm_global(float(t))
        _,_,_,u,v=P.rope_geom(t)
        line=P.capsule((u[0],P.ROPE_Y,u[1]),(v[0],P.ROPE_Y,v[1]),P.ROPE_R)
        worst=max(worst,P.intersect(a,post).volume(),P.intersect(line,a).volume(),P.intersect(line,post).volume())
    print('max overlap',worst)
    assert worst<1e-5
    with ZipFile(ROOT/'FDM_v018.zip','w',ZIP_DEFLATED) as out:
        for name,data in packed.items():
            out.writestr(name,data)
        out.writestr('checks.csv','\n'.join(rows))
        out.write(ROOT/'print_notes.md','print_notes.md')
        out.write(ROOT/'force_sensors.md','force_sensors.md')
        for name in ('fixture.md','drawings/assembly_detail_wheel.png','drawings/paper_contact.png'):
            out.write(ROOT/name,name)

if __name__=='__main__':
    main()
