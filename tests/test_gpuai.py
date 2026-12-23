"""GPU.ai Ref2VA selection and switching. No network or real weights needed."""
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('restore', ROOT / 'scripts' / 'restore.py')
restore = importlib.util.module_from_spec(spec)
spec.loader.exec_module(restore)

PRUNED = 'diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors'
FULL = 'diffusion_models/minimax_h3_ref2va_int8_convrot.safetensors'
BF16 = 'diffusion_models/minimax_h3_ref2va_pruned_bf16.safetensors'
NVFP4 = 'text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors'
INT8 = 'text_encoders/qwen3vl_32b_minimax_h3_int8_convrot.safetensors'
VIDEO8 = 'vae/minimax_h3_video_vae_int8_convrot.safetensors'
VIDEO16 = 'vae/minimax_h3_video_vae_fp16.safetensors'
AUDIO = 'vae/minimax_h3_audio_vae_fp32.safetensors'
PATCH8 = 'model_patches/minimax_h3_fun_controlnet_union_2.0_pruned_int8_convrot.safetensors'
PATCH16 = 'model_patches/minimax_h3_fun_controlnet_union_2.0_pruned_bf16.safetensors'
EXPECTED = {
    1: ('pruned-int8', {PRUNED, NVFP4, VIDEO8, AUDIO, PATCH8}),
    2: ('pruned-bf16', {PRUNED, INT8, VIDEO16, AUDIO, PATCH16}),
    3: ('bypass', {FULL, INT8, VIDEO16, AUDIO}),
    4: ('pruned-bf16', {BF16, INT8, VIDEO16, AUDIO, PATCH16}),
}


class GPUAIProfiles(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.comfy = self.root / 'ComfyUI'
        self.models = self.comfy / 'models'
        self.models.mkdir(parents=True)
        (self.root / 'manifests').mkdir()
        self.fetches = []

    def fetch(self, repo_id, filename, local_dir, **kwargs):
        self.assertEqual(repo_id, 'Comfy-Org/MiniMax-H3')
        self.fetches.append(filename)
        target = Path(local_dir) / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b'mock')
        return str(target)

    def prepare(self, number):
        relative = f'manifests/h3-gpuai-{number}.json'
        manifest = json.loads((ROOT / relative).read_text())
        mode, expected = EXPECTED[number]
        self.assertEqual(manifest['union_2_0'], mode)
        self.assertEqual(manifest['nodes'], [])
        self.assertCountEqual([m['source'] for m in manifest['models']], expected)
        for item in manifest['models']:
            self.assertEqual(item['target'], item['source'])
            self.assertGreater(item['size_bytes'], 0)
            if item['target'] == VIDEO8:
                self.assertEqual(item['size_bytes'], 2811065184)
            item['size_bytes'] = 4  # Test with tiny files in a disposable copy.
        (self.root / relative).write_text(json.dumps(manifest))
        self.fetches.clear()
        with mock.patch.object(restore, 'hf_hub_download', side_effect=self.fetch):
            restore.restore_models(f'h3-gpuai-{number}', self.root, self.root / 'assets',
                                   self.comfy, sys.executable)

    def test_switch_and_repeat_preserve_shared_models_and_patches(self):
        for number, new in [(1, EXPECTED[1][1]), (2, {INT8, VIDEO16, PATCH16}),
                            (3, {FULL}), (4, {BF16}), (1, set())]:
            with self.subTest(number=number):
                self.prepare(number)
                self.assertCountEqual(self.fetches, new)
                for path in EXPECTED[number][1] | {PATCH8}:
                    self.assertEqual((self.models / path).read_bytes(), b'mock')

    def test_full_int8_never_creates_patch_directory(self):
        self.prepare(3)
        self.assertCountEqual(self.fetches, EXPECTED[3][1])
        self.assertFalse((self.models / 'model_patches').exists())

    def test_wrong_size_at_same_name_is_preserved(self):
        vae = self.models / VIDEO8
        vae.parent.mkdir()
        vae.write_bytes(b'other variant')
        with self.assertRaisesRegex(ValueError, 'size mismatch'):
            self.prepare(1)
        self.assertEqual(vae.read_bytes(), b'other variant')

    def test_incomplete_download_is_not_linked(self):
        def short_download(repo_id, filename, local_dir):
            path = Path(local_dir) / 'short'
            path.write_bytes(b'x')
            return str(path)

        with mock.patch.object(self, 'fetch', short_download):
            with self.assertRaisesRegex(ValueError, 'size mismatch'):
                self.prepare(3)
        self.assertFalse((self.models / FULL).is_symlink())

    def test_changed_link_target_is_not_reused(self):
        self.prepare(2)
        (self.models / PATCH16).write_bytes(b'x')
        with self.assertRaisesRegex(ValueError, 'size mismatch'):
            self.prepare(2)
        self.assertEqual((self.models / PATCH16).read_bytes(), b'x')
