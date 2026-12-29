"""Image decoding, Zero-DCE inference and traditional comparison."""
import io
import os
import time
import threading
from functools import lru_cache
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageOps, UnidentifiedImageError
from .model import enhance_net_nopool

ROOT = Path(__file__).resolve().parents[1]
WEIGHTS = ROOT / 'models' / 'Epoch99.pth'
MAX_BYTES = 15 * 1024 * 1024
MAX_PIXELS = 30_000_000
MAX_SIDE = 1024
DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
if DEVICE.type == 'cpu':
    torch.set_num_threads(max(1, min(4, os.cpu_count() or 1)))
LOCK = threading.Lock()

@lru_cache(maxsize=1)
def get_model():
    net = enhance_net_nopool().to(DEVICE)
    net.load_state_dict(torch.load(WEIGHTS, map_location=DEVICE, weights_only=True), strict=True)
    return net.eval()

def decode_image(data):
    if not data or len(data) > MAX_BYTES:
        raise ValueError('Choose an image up to 15 MB.')
    try:
        with Image.open(io.BytesIO(data)) as source:
            if source.format not in ('JPEG', 'PNG', 'WEBP'):
                raise ValueError('Only JPEG, PNG and WebP are supported.')
            if source.width * source.height > MAX_PIXELS:
                raise ValueError('Image exceeds 30 megapixels.')
            source = ImageOps.exif_transpose(source)
            if 'A' in source.getbands() or 'transparency' in source.info:
                rgba = source.convert('RGBA')
                background = Image.new('RGBA', rgba.size, (255,255,255,255))
                image = Image.alpha_composite(background, rgba).convert('RGB')
            else:
                image = source.convert('RGB')
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError('This file is not a readable image.') from exc
    original_size = image.size
    image.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
    return image, original_size

def png_bytes(array):
    buffer = io.BytesIO()
    Image.fromarray(array).save(buffer, format='PNG')
    return buffer.getvalue()

def measure(array):
    rgb = array.astype(np.float32) / 255.0
    luminance = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    return {'brightness': round(float(luminance.mean()*100), 2),
            'contrast': round(float(luminance.std()*100), 2)}

def enhance(data, method='zero-dce'):
    if method not in ('zero-dce', 'brightness'):
        raise ValueError('Unknown enhancement method.')
    image, original_size = decode_image(data)
    arr = np.array(image)
    start = time.perf_counter()
    if method == 'zero-dce':
        with LOCK, torch.inference_mode():
            model = get_model()
            x = torch.from_numpy(arr.copy()).to(DEVICE, dtype=torch.float32).permute(2,0,1).unsqueeze(0) / 255.0
            _, y, _ = model(x)
            result = (y.squeeze(0).permute(1,2,0).clamp(0,1)*255).round().to(torch.uint8).cpu().numpy()
    else:
        result = np.clip(arr.astype(np.float32)*2.0, 0, 255).round().astype(np.uint8)
    elapsed = (time.perf_counter()-start)*1000
    return {'original': png_bytes(arr), 'enhanced': png_bytes(result),
            'before': measure(arr), 'after': measure(result),
            'original_size': list(original_size), 'output_size': list(image.size),
            'resized': image.size != original_size, 'method': method,
            'device': DEVICE.type if method == 'zero-dce' else 'cpu',
            'processing_ms': round(elapsed, 1)}
