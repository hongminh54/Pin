from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

# Set encoding for Windows console
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# os.pathsep dung de phan tach duong dan tren cac he dieu hanh (Windows: ;, Unix: :)


def build_exe() -> None:
    project_dir = Path(__file__).resolve().parent
    script_path = project_dir / 'main.py'
    icon_path = project_dir / 'idea.ico'
    sound_path = project_dir / 'Windows Notify.wav'

    cmd = [
        sys.executable,
        '-m',
        'PyInstaller',
        '--onefile',
        '--windowed',
        '--name=BatteryMonitor',
        '--add-data',
        f'{icon_path}{os.pathsep}.',
        '--add-data',
        f'{sound_path}{os.pathsep}.',
        str(script_path),
    ]

    if icon_path.exists():
        cmd.insert(5, f'--icon={icon_path}')
        print('[OK] Found Icon!')
    else:
        print('[WARN] Icon Not Found!')

    if sound_path.exists():
        print('[OK] Found Sound!')
    else:
        print('[WARN] Sound Not Found!')

    print('\n[BUILD] Building Project...')
    print(f'[PATH] {project_dir}')

    result = subprocess.run(cmd, cwd=project_dir)

    if result.returncode == 0:
        print('\n[SUCCESS] Build Success!')
        print('[OUTPUT] File EXE: dist/BatteryMonitor.exe')
    else:
        print('\n[ERROR] Build Error!')
        sys.exit(result.returncode)


if __name__ == '__main__':
    build_exe()
