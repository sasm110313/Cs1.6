"""Build the GoldSrc map and its studio model with pinned-compatible tools."""
import argparse
import os
import shutil
import subprocess
from pathlib import Path

from generate import DESIGN, ROOT, generate
from verify import BSP, verify
from walk_verify import verify_walks


def tool(directory, name):
    for suffix in ("", ".exe"):
        candidate = directory / (name + suffix)
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"{name} missing from {directory}")


def run(command, work, log):
    command = [str(x) for x in command]
    with log.open("wb") as handle:
        result = subprocess.run(command, cwd=work, stdout=handle, stderr=subprocess.STDOUT, check=False)
    if result.returncode:
        raise RuntimeError(f"{command[0]} returned {result.returncode}\n{log.read_text(errors='replace')[-2400:]}")
    print(f"Completed {Path(command[0]).name}", flush=True)


def build(out, vhlt, studio, mode, variant, threads):
    map_name = DESIGN["map"] + ("" if variant == "full" else "_" + variant)
    generate(out, map_name, variant != "bare", variant == "prototype")
    model_work = out / "studio"
    run([studio, "chandelier.qc"], model_work, out / "studiomdl.log")
    map_file = map_name + ".map"
    jobs = [
        ("hlcsg", ["-wadinclude", "qom_gallery.wad"]),
        ("hlbsp", []),
        ("hlvis", ["-fast"] if mode == "quick" else ["-full"]),
        ("hlrad", ["-bounce", "1"] if mode == "quick" else ["-bounce", "4", "-chop", "96"]),
    ]
    for name, options in jobs:
        run([tool(vhlt, name), *options, "-threads", str(threads), map_file], out, out / (name + ".log"))
    install_outputs(out, map_name, variant)


def install_outputs(out, map_name, variant):
    model_work = out / "studio"
    package = out / "cstrike"
    (package / "maps").mkdir(parents=True, exist_ok=True)
    (package / "models/qom_gallery").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(out / (map_name + ".bsp"), package / "maps" / (map_name + ".bsp"))
    model = package / "models/qom_gallery/chandelier.mdl"
    shutil.copyfile(model_work / "chandelier.mdl", model)
    (package / "maps" / (map_name + ".res")).write_text("models/qom_gallery/chandelier.mdl\n")
    verify(package / "maps" / (map_name + ".bsp"), model, out / "hlbsp.log", variant,
           out / "verification.json")
    if variant != "prototype" and map_name.startswith("qom_arch_gallery_v4"):
        verify_walks(BSP(package / "maps" / (map_name + ".bsp")), out / "walking-verification.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "build")
    parser.add_argument("--vhlt", type=Path, required=True, help="directory containing hlcsg, hlbsp, hlvis, hlrad")
    parser.add_argument("--studiomdl", type=Path, required=True)
    parser.add_argument("--mode", choices=["quick", "release"], default="release")
    parser.add_argument("--variant", choices=["full", "prototype", "bare"], default="full")
    parser.add_argument("--threads", type=int, default=min(4, os.cpu_count() or 1))
    args = parser.parse_args()
    build(args.out.resolve(), args.vhlt.resolve(), args.studiomdl.resolve(),
          args.mode, args.variant, args.threads)


if __name__ == "__main__":
    main()
