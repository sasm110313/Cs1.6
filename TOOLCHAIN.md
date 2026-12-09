# Build toolchain

- Python 3 and Pillow 13.0.0.
- VHLT from [FreeSlave/vhlt](https://github.com/FreeSlave/vhlt), commit `13b83f91d093ef146a9a78834578994d85f99d96`. Build with `make`.
- GoldSrc StudioMDL from [fnky/studiomdl](https://github.com/fnky/studiomdl), commit `90a285aeea5f850a604be26bf18cf784e385baaf`. The shipped model was compiled on Linux x86-64 by changing the port’s pointer-alignment cast and related temporary pointer integer from `int` to `uintptr_t` in `src/write.c`. The exact patch and compiler flags are below. An existing native x86 GoldSrc StudioMDL can also compile the included QC and SMD source.
- Blender 4.3.2 and Intel Open Image Denoise 2.5.1 were used for the design previews.

```sh
git clone https://github.com/fnky/studiomdl.git
cd studiomdl
git checkout 90a285aeea5f850a604be26bf18cf784e385baaf
python3 - <<'PY'
from pathlib import Path
p = Path("src/write.c")
s = p.read_text()
s = s.replace("(int)((byte *)a + 3) & ~ 3", "(uintptr_t)((byte *)a + 3) & ~(uintptr_t)3")
s = s.replace("(int)pData", "(uintptr_t)pData").replace("int\t\t\t\tcur;", "uintptr_t\t\tcur;")
s = s.replace("%6d bytes (%d vertices", "%6td bytes (%d vertices")
s = s.replace("%6d bytes (%d tris", "%6td bytes (%d tris")
p.write_text("#include <stdint.h>\n" + s)
PY
make ARCH=-m64 BUILD_DIR=build/compat USER_FLAGS='-std=gnu89 -include string.h -fcommon' STUDIOMDL_COMMON_OBJECTS=-lm
```
