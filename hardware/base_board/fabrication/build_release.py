"""Generate and check an engineering-sample package. No procurement or release approval."""
import csv
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from board_parts import ROOT, CATALOG, parts
from generate_base_board import run, checks

LAYERS='F.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts'
PLOTS = ['base_board-'+s for s in ('F_Cu.gtl','B_Cu.gbl','F_Mask.gts','B_Mask.gbs','F_Paste.gtp',
         'B_Paste.gbp','F_Silkscreen.gto','B_Silkscreen.gbo','Edge_Cuts.gm1')]
CAM = PLOTS+['base_board-job.gbrjob','base_board-PTH.drl','base_board-NPTH.drl']
POS,BOM,ZIP = 'base_board_pos.csv','base_board_bom.csv','D22_RevB_CAM.zip'
FILES = CAM+[POS,BOM,ZIP]
MANIFEST='SHA256SUMS.txt'
SOURCES=['../base_board.kicad_pcb','../base_board.kicad_sch','../netlist.csv','../board_parts.py',
         '../base_board.kicad_pro','lcsc_20261220.csv']


def inventory():
    for r,p in parts.items():
        if p.kind in ('TP','H'):
            continue
        model,package,url=CATALOG[p.code]
        yield [r,p.value,p.role,'DNP' if p.dnp else 'FIT',str(int(not p.dnp)),p.code,model,package,p.footprint,url]


def stencil(d):
    """Plot only F.Paste from a temporary variant. Keep the editable board intact."""
    work = d/'stencil'
    work.mkdir()
    def omit(match):
        fp=match[0]
        ref=re.search(r'\(property "Reference" "([^"]+)"',fp)[1]
        return fp.replace('"F.Paste"','') if parts[ref].dnp else fp
    source=(ROOT/'base_board.kicad_pcb').read_text(encoding='utf8')
    variant=work/'base_board.kicad_pcb'
    variant.write_text(re.sub(r'\n\t\(footprint .*?\n\t\)',omit,source,flags=re.S),encoding='utf8')
    run('kicad-cli','pcb','export','gerbers','--layers','F.Paste','-o',str(work)+os.sep,variant)
    name='base_board-F_Paste.gtp'
    def openings(path):
        aperture=ref=None
        result=[]
        for line in path.read_text().splitlines():
            if line.startswith('%TO.C,'):
                ref=line[6:-2]
            elif re.fullmatch(r'D\d+\*',line):
                aperture=line
            elif line.endswith('D03*'):
                result.append((ref,aperture,line))
        return sorted(result)
    full=openings(d/name)
    fitted=openings(work/name)
    if len(full)!=72 or len(fitted)!=68 or fitted!=[x for x in full if not parts[x[0]].dnp]:
        raise ValueError('Unexpected change in stencil flashes')
    shutil.copyfile(work/name,d/name)


def check_files(base):
    for f in FILES:
        if not (base/f).is_file() or (base/f).stat().st_size<100:
            raise ValueError('Missing or empty: '+f)
    with (base/BOM).open(encoding='utf-8-sig',newline='') as f:
        if list(csv.reader(f))[1:]!=list(inventory()):
            raise ValueError('BOM differs from parts list')
    with (base/POS).open(encoding='utf8',newline='') as f:
        rows=list(csv.DictReader(f))
    if sorted(x['Ref'] for x in rows)!=sorted(x[0] for x in inventory() if x[3]=='FIT'):
        raise ValueError('Unexpected or missing fitted components')
    for row in rows:
        p=parts[row['Ref']]
        if (float(row['PosX']),-float(row['PosY']),float(row['Rot'])%360,row['Side'])!=(p.x,p.y,p.angle%360,'top'):
            raise ValueError(row)
    job=json.loads((base/CAM[-3]).read_text(encoding='utf8'))
    if sorted(x['Path'] for x in job['FilesAttributes'])!=sorted(PLOTS):
        raise ValueError('Incomplete Gerber layer set')
    paste=(base/'base_board-F_Paste.gtp').read_text()
    if paste.count('D03*')!=68 or any('%TO.C,'+r+'*%' in paste for r,p in parts.items() if p.dnp):
        raise ValueError('Incorrect fitted stencil')
    edge=(base/PLOTS[-1]).read_text()
    if 'X100000000Y-80000000D01*' not in edge or 'X0Y0D01*' not in edge:
        raise ValueError('Check board outline')
    if (base/CAM[-2]).read_text().count('M15')!=3 or (base/CAM[-1]).read_text().count('\nX')!=4:
        raise ValueError('Check DC jack slots or mounting holes')
    with ZipFile(base/ZIP) as bundle:
        if sorted(bundle.namelist())!=sorted(CAM) or any(bundle.read(f)!=(base/f).read_bytes() for f in CAM):
            raise ValueError('CAM ZIP differs from plotted layers')


def hashes():
    return ''.join(hashlib.sha256((HERE/f).read_bytes()).hexdigest()+'  '+f+'\n' for f in SOURCES+FILES)


def verify():
    check_files(HERE)
    if hashes()!=(HERE/MANIFEST).read_text(encoding='utf8'):
        raise ValueError('Package or design changed. Rebuild from the verified design.')
    print('Rev B digital checks PASS | 9 Gerbers, PTH + NPTH, 47 fitted components | engineering sample only')


def build():
    checks()
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        def export(fmt,*args):
            run('kicad-cli','pcb','export',fmt,*args,'base_board.kicad_pcb')
        export('gerbers','--layers',LAYERS,'--check-zones','-o',tmp+os.sep)
        stencil(d)
        export('drill','--excellon-separate-th','--excellon-oval-format','route','-o',tmp+os.sep)
        export('pos','--format','csv','--units','mm','--exclude-dnp','-o',d/POS)
        with (d/BOM).open('w',encoding='utf-8-sig',newline='') as f:
            out=csv.writer(f)
            out.writerow(['Ref','Value','Function','Assembly','Qty','LCSC','MPN','Package','Footprint','URL'])
            out.writerows(inventory())
        with ZipFile(d/ZIP,'w',ZIP_DEFLATED) as bundle:
            for name in CAM:
                bundle.write(d/name,name)
        check_files(d)
        for name in FILES:
            shutil.copyfile(d/name,HERE/name)
        (HERE/MANIFEST).write_text(hashes(),encoding='utf8')
    verify()


if __name__=='__main__':
    build()

