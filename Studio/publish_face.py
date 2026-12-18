"""Publish only the avatar mesh after a complete and validated Blender export."""
import json
import gzip
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

studio=Path(__file__).resolve().parent
project=studio.parent
source=Path(sys.argv[1]).expanduser().resolve() if len(sys.argv)>1 else project/'model/マシュマロ死体_顔編集.blend'
blender=Path('/Applications/Blender.app/Contents/MacOS/Blender')
destination=studio/'assets/avatar.glb'
if not source.is_file() or source.suffix.lower()!='.blend':
    sys.exit(f'編集用のBlenderファイルが見つかりません。{source}')
if not blender.is_file():
    sys.exit('Blender.app が見つかりません。')
with tempfile.TemporaryDirectory(prefix='.face-build-',dir=studio) as temporary:
    build=Path(temporary)
    log=build/'blender.log'
    with log.open('w') as stream:
        result=subprocess.run([
            str(blender),'-b',str(source),'--python-exit-code','1',
            '-P',str(studio/'export_avatar.py'),'--',str(build)
        ],stdout=stream,stderr=subprocess.STDOUT)
    export=build/'avatar.glb'
    if result.returncode or not export.is_file():
        sys.exit('書き出しに失敗しました。以前の配信モデルを保持しました。\n'+'\n'.join(log.read_text().splitlines()[-20:]))
    with export.open('rb') as file:
        magic,version,total,json_length,kind=struct.unpack('<IIIII',file.read(20))
        if (magic,version,total,kind)!=(0x46546C67,2,export.stat().st_size,0x4E4F534A):
            sys.exit('GLBが正常に書き出せませんでした。以前の配信モデルを保持しました。')
        gltf=json.loads(file.read(json_length))
    nodes=gltf.get('nodes',[])
    names={node.get('name') for node in nodes}
    required={'頭部｜原画0201','Head','Chest','Hand.L','Hand.R'}
    roles={node.get('extras',{}).get('motion') for node in nodes}
    head=next((node for node in nodes if node.get('name')=='頭部｜原画0201'),{})
    expression=set(gltf['meshes'][head['mesh']].get('extras',{}).get('targetNames',[])) if 'mesh' in head else set()
    if not required<=names or not {'mouthFlow','eyeL','eyeR'}<=roles or not {'A','I','U','E','O'}<=expression:
        sys.exit('顔や表情のリグを確認できませんでした。以前の配信モデルを保持しました。')
    backup=studio/'.avatar.previous.glb'
    compressed=build/'avatar.glb.gz'
    with export.open('rb') as source_file, compressed.open('wb') as compressed_file:
        with gzip.GzipFile(fileobj=compressed_file,mode='wb',compresslevel=9,mtime=0) as gzip_file:
            shutil.copyfileobj(source_file,gzip_file)
    shutil.copyfile(destination,build/'previous.glb')
    os.replace(build/'previous.glb',backup)
    os.replace(export,destination)
    os.replace(compressed,studio/'assets/avatar.glb.gz')
print('配信用モデルに反映しました。')
