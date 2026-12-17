"""Build-only pixel checks for antialiased logo assets."""
from project_paths import SRC,SECURITY,VERSION
from PIL import Image
import json
from app_identity import LOGO_SIZES


def main():
    source=Image.open(SRC/'assets/app.png').convert('RGBA')
    result={}
    for size in LOGO_SIZES:
        current=Image.open(SRC/f'assets/app-{size}.png').convert('RGBA')
        assert current.tobytes()==source.resize((size,size),Image.Resampling.LANCZOS).tobytes(),size
        if size<256:assert current.tobytes()!=source.resize((size,size),Image.Resampling.NEAREST).tobytes(),size
        result[str(size)]={'size':current.size,'fractional_alpha_pixels':sum(0<a<255 for a in current.getchannel('A').get_flattened_data())}
    report={'filter':'LANCZOS','native_size_assets_match':True,'different_from_nearest_neighbor':True,'sizes':result}
    (SECURITY/f'logo-quality-{VERSION}.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))


if __name__=='__main__':main()
