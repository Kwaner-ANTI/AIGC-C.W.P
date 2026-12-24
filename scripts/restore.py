#!/usr/bin/env python3
"""Restore only the selected AI Workbench workload assets.

ComfyUI/vLLM process lifecycle remains owned by the existing Workbench Runtime
(or the provider's already configured service manager). No duplicate launcher.
"""
import json
import os
from pathlib import Path
import subprocess
import sys

from huggingface_hub import hf_hub_download, snapshot_download


def within_relative(text):
    p = Path(text)
    if p.is_absolute() or not p.parts or '..' in p.parts:
        raise ValueError(f'Invalid relative model path: {text!r}')
    return p


def node_install(item, comfy, python):
    name = item['name']
    repo = item['url']
    folder = comfy / 'custom_nodes' / name
    if not folder.exists():
        folder.parent.mkdir(parents=True, exist_ok=True)
        print(f'[nodes] installing {name}', flush=True)
        subprocess.run(['git', 'clone', '--depth', '1', repo, str(folder)], check=True)
        req = folder / 'requirements.txt'
        if req.is_file():
            subprocess.run([python, '-m', 'pip', 'install', '-r', str(req)], check=True)
    else:
        print(f'[nodes] present, preserved: {folder}', flush=True)


def check_model_size(path, item):
    """Only manifests with an exact byte count distinguish same-name variants."""
    expected = item.get('size_bytes')
    if expected is not None:
        actual = path.stat().st_size
        if actual != expected:
            raise ValueError(f'Model size mismatch for {path}: expected {expected} bytes, found {actual}. '
                             'File preserved. Check the model variant or incomplete transfer.')


def progress_class(source, size):
    # The Hub's HTTP reader and Xet reconstruction reporter both accept a
    # per-file tqdm class. Older versions may only expose reconstruction.
    from time import monotonic
    from tqdm import tqdm

    class Progress(tqdm):
        transferred = None

        def __init__(self, *args, **kwargs):
            kwargs.pop('name', None)
            super().__init__(*args, **dict(kwargs, disable=True))
            self.n = int(kwargs.get('initial') or 0)
            self.valid = kwargs.get('total') == size and kwargs.get('unit') == 'B'
            self.last = 0
            self.emit()

        def emit(self, force=False):
            if self.valid and (force or monotonic() - self.last >= .5):
                self.last = monotonic()
                print('[aiw-bytes]', json.dumps([source, self.n, Progress.transferred]), flush=True)

        def update(self, n=1):
            self.n += n
            self.emit()

        def update_transfer(self, n):
            # Resume offsets and local chunk hits are never network bytes.
            if n > 0:
                Progress.transferred = (Progress.transferred or 0) + n
                self.emit()

        def set_transfer_postfix_str(self, *args, **kwargs):
            pass

        def close(self):
            if getattr(self, 'valid', False):
                self.emit(True)
                self.valid = False

    return Progress


def restore_models(profile, repo_root, asset_root, comfy, python):
    manifest_path = repo_root / 'manifests' / f'{profile}.json'
    if not manifest_path.is_file():
        raise ValueError(f'Unknown workload profile: {profile}')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if not (comfy / 'models').is_dir():
        raise RuntimeError(f'ComfyUI models folder not found: {comfy}/models; set AIW_COMFY_DIR')
    from huggingface_hub import __version__
    print(f'[restore] {profile}; huggingface_hub={__version__}; comfy={comfy}', flush=True)
    if manifest.get('union_2_0') == 'bypass':
        print('[workflow] Full INT8: bypass Union in ComfyUI. Existing patches and workflows are unchanged.', flush=True)
    for item in manifest.get('nodes', []):
        node_install(item, comfy, python)
    for item in manifest['models']:
        repo = item['repo']
        revision = item.get('revision')
        source = within_relative(item['source'])
        target = within_relative(item['target'])
        dest = comfy / 'models' / target
        monitor = os.environ.get('AIW_PROGRESS') == '1' and item.get('size_bytes')
        if monitor:
            print(f'[check] {target}', flush=True)
        # An image/template may already ship the selected model. Reusing a present
        # regular file avoids wasting GPU time downloading it again.
        if dest.is_file() and not dest.is_symlink():
            check_model_size(dest, item)
            print(f'[reuse] pre-existing model file: {dest}', flush=True)
            continue
        remote_local_dir = asset_root / 'repos' / repo.replace('/', '__')
        downloaded_location = remote_local_dir / source
        if dest.is_symlink():
            if dest.exists() and dest.resolve() == downloaded_location.resolve():
                check_model_size(dest, item)
                print(f'[reuse] linked model: {dest}', flush=True)
                continue
            raise FileExistsError(f'Conflicting or broken model link: {dest}; resolve it before retrying')
        if dest.exists():
            raise FileExistsError(f'Conflicting model path: {dest}')
        remote_local_dir.mkdir(parents=True, exist_ok=True)
        print(f'[model] {repo} : {source}', flush=True)
        params = {'repo_id': repo, 'filename': source.as_posix(), 'local_dir': str(remote_local_dir)}
        if revision:
            params['revision'] = revision
        if monitor:
            import inspect
            if 'tqdm_class' in inspect.signature(hf_hub_download).parameters:
                params['tqdm_class'] = progress_class(item['source'], item['size_bytes'])
        downloaded = Path(hf_hub_download(**params)).resolve()
        check_model_size(downloaded, item)
        if monitor:
            print(f'[link] {target}', flush=True)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.symlink_to(downloaded)
        print(f'[ready] {dest}', flush=True)
    print(f'[complete] {profile}: required downloads linked; start or reuse your existing Runtime', flush=True)


def restore_vlm(asset_root):
    repo = os.environ.get('AIW_VLM_REPO', '').strip()
    if not repo or '/' not in repo:
        raise ValueError('Set AIW_VLM_REPO=OWNER/MODEL for the specific model selected in Workbench Model Registry')
    revision = os.environ.get('AIW_VLM_REVISION', '').strip() or None
    target = asset_root / 'vlm' / repo.replace('/', '__')
    target.mkdir(parents=True, exist_ok=True)
    print(f'[vlm] downloading selected repository {repo} to {target}', flush=True)
    kwargs = {'repo_id': repo, 'local_dir': str(target)}
    if revision:
        kwargs['revision'] = revision
    snapshot_download(**kwargs)
    print(f'[complete] model files: {target}\nConfigure existing Workbench vLLM workload separately; no server was started.', flush=True)


def main():
    profile, root = sys.argv[1], Path(sys.argv[2])
    asset_root = Path(os.environ.get('AIW_ASSETS_ROOT', '/workspace/aiworkbench-assets')).expanduser()
    comfy = Path(os.environ.get('AIW_COMFY_DIR', '/workspace/ComfyUI')).expanduser()
    python = os.environ.get('AIW_PYTHON', sys.executable)
    asset_root.mkdir(parents=True, exist_ok=True)
    if profile == 'vlm':
        restore_vlm(asset_root)
    else:
        restore_models(profile, root, asset_root, comfy, python)


if __name__ == '__main__':
    main()
