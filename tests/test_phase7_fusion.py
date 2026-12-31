"""Headless contract tests for the Phase 7 test-branch app; no user screenshots."""
import ast
import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

FUNCTIONS = {'prepare_image','oriented_game_image','image_features','similarity',
             'remove_thumbnail_padding','query_regions','rank_image_matches',
             'rank_fusion_image_matches','fusion_reel_crop','load_games','safe_image_path',
             'image_index_revision','build_image_index'}
CONSTANTS = {'DB_IMAGE_ROTATIONS','FUSION_REEL_RECT','FUSION_BASE_WEIGHT',
             'FUSION_REEL_WEIGHT','FUSION_INDEX_VERSION'}

def load_test_functions(app_path, data_file, image_dir):
    """Extract only known image-search functions, avoiding Streamlit UI at import."""
    source = ast.parse(Path(app_path).read_text(encoding='utf-8'))
    selected = []
    for node in source.body:
        if isinstance(node, ast.FunctionDef) and node.name in FUNCTIONS:
            if node.name == 'build_image_index':
                node.decorator_list = []
            selected.append(node)
        elif isinstance(node, ast.Assign) and any(
                isinstance(x, ast.Name) and x.id in CONSTANTS for x in node.targets):
            selected.append(node)
    if {n.name for n in selected if isinstance(n, ast.FunctionDef)} != FUNCTIONS:
        raise ValueError('Missing Phase 7 search functions')
    env = {'np': np, 'Image': Image, 'ImageOps': ImageOps,
           'UnidentifiedImageError': UnidentifiedImageError, 'Path':Path,
           'json':json, 'DATA_FILE':Path(data_file), 'IMAGE_DIR':Path(image_dir)}
    exec(compile(ast.Module(body=selected,type_ignores=[]),str(app_path),'exec'),env)
    return env


class TestPhase7(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        # Synthetic test fixtures, not actual game art.
        self.games = [{'id':f'TEST-{i:03d}','provider':'A' if i%2 else 'B','image':f'{i}.png'} for i in range(1,7)]
        rng = np.random.default_rng(113)
        for g in self.games:
            im=Image.fromarray(rng.integers(0,256,(160,100,3),dtype=np.uint8))
            im.save(root/g['image'])
        (root/'games.json').write_text(json.dumps(self.games))
        self.root=root
        self.env=load_test_functions(Path(__file__).resolve().parent.parent/'app.py',root/'games.json',root)
        self.index=self.env['build_image_index'](self.env['image_index_revision']())
        self.assertEqual(len(self.index),6)

    def test_formula_and_complete_index(self):
        f=self.env
        with Image.open(self.root/'1.png') as img:
            query=ImageOps.exif_transpose(img).convert('RGB')
        old={g['id']:score for score,g,_ in f['rank_image_matches'](query,[(g,b) for g,b,_ in self.index],6)}
        w,h=query.size
        region=query.crop((round(w*.04),round(h*.17),round(w*.96),round(h*.58)))
        q_feature=f['image_features'](region)
        expected=sorted([(0.35*old[g['id']]+0.65*f['similarity'](q_feature,reel),g['id'])
                         for g,_,reel in self.index],key=lambda row:(-row[0],row[1]))
        full=f['rank_fusion_image_matches'](query,self.index,6)
        self.assertEqual([(score,g['id']) for score,g,_ in full],expected)
        self.assertEqual(f['rank_fusion_image_matches'](query,self.index,3),full[:3])
        self.assertEqual(f['rank_fusion_image_matches'](query,self.index,5),full[:5])
        self.assertEqual(full[0][1]['id'],'TEST-001')
        self.assertEqual(f['rank_fusion_image_matches'](query,[],5),[])
        self.assertEqual(f['rank_fusion_image_matches'](query,self.index,0),[])

    def test_ties_and_tiny_images(self):
        f=self.env
        im=Image.new('RGB',(1,1))
        rows=f['rank_fusion_image_matches'](im,self.index,3)
        self.assertEqual(len(rows),3)
        same=(self.index[0][1],self.index[0][2])
        tied=[({'id':gid,'provider':prov},*same) for gid,prov in [('B','X'),('A','Y')]]
        result=f['rank_fusion_image_matches'](im,tied,5)
        self.assertEqual([r[1]['id'] for r in result],['A','B'])

    def test_ui_calls_fusion_on_full_index(self):
        source=(Path(__file__).resolve().parent.parent/'app.py').read_text()
        self.assertIn('ranked = rank_fusion_image_matches(query_image, index, limit=result_limit)',source)
        self.assertIn('index = build_image_index(image_index_revision())',source)

if __name__=='__main__':
    unittest.main()
