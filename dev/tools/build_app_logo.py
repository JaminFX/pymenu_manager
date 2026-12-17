"""Generate antialiased UI logo sizes offline; runtime has no Pillow dependency."""
from project_paths import SRC
import io
import shutil
from PIL import Image
from portable_icons import ico_png
from app_identity import LOGO_SIZES


def main():
    source=SRC/'logo.ico';assets=SRC/'assets'
    shutil.copy2(source,assets/'app.ico')
    raw=ico_png(source.read_bytes(),256)
    (assets/'app.png').write_bytes(raw)
    original=Image.open(io.BytesIO(raw)).convert('RGBA')
    for size in LOGO_SIZES:
        original.resize((size,size),Image.Resampling.LANCZOS).save(assets/f'app-{size}.png')
    print('Generated antialiased native-size logo PNGs:',LOGO_SIZES)


if __name__=='__main__':main()
