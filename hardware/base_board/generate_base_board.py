"""Rebuild D22 Rev B design files from the reviewed placement, pin map and routes."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
from board_parts import ROOT


def run(*cmd):
    subprocess.run(cmd, cwd=ROOT, check=True)


def checks():
    run('kicad-cli','sch','erc','--severity-all','--exit-code-violations','-o','base_board_erc.txt','base_board.kicad_sch')
    for board,options in [('base_board',['--schematic-parity','--refill-zones']),('base_board_lane',[])]:
        run('kicad-cli','pcb','drc',*options,'--severity-all','--exit-code-violations','-o',
            board+'_drc.txt',board+'.kicad_pcb')
    run(sys.executable,'-B','validate_design.py')


def rebuild():
    cli = shutil.which('kicad-cli')
    if not cli:
        raise SystemExit('KiCad 10 CLI required')
    bundled = os.getenv('KICAD_PYTHON',str(Path(cli).with_name('python.exe')))
    run(sys.executable,'-B','generate_schematic.py')
    run(cli,'sch','export','netlist','-o','base_board.net','base_board.kicad_sch')
    run(bundled,'-B','generate_physical_board.py')
    run(cli,'pcb','drc','--schematic-parity','--refill-zones','--save-board','--exit-code-violations',
        '-o','base_board_drc.txt','base_board.kicad_pcb')
    run(sys.executable,'-B','generate_lane_board.py')
    checks()
    run(cli,'sch','export','pdf','-o','base_board.pdf','base_board.kicad_sch')
    run(cli,'pcb','render','--width','1800','--height','1500','--zoom','1.12',
        '--background','opaque','--quality','high','-o','base_board_3d.png','base_board.kicad_pcb')


if __name__=='__main__':
    rebuild()

