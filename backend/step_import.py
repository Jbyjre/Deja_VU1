"""
STEP models into the Slicer (14 December 2026).

A STEP file (.step or .stp) is the exact shape a design program keeps, made of curved faces rather than triangles, so the
browser cannot draw it. The slicing engine reads STEP itself (its model loader turns a .step or .stp file into a mesh) and its
command line writes each object of a loaded model as an STL file (`--export-stls <folder>`; read from the engine's v2.4 source,
CLI `export_models`). So the shape is turned into triangles by the same program that slices it, and the STL lands in the library
like any other model. Nothing here reads STEP itself, and the person's file name never reaches the command line.

Several objects in one STEP file are joined into one STL: the Slicer's Split separates them again.
"""

import os
import tempfile

import file_library
import mesh_tools
import slicer_bridge

STEP_EXTENSIONS = (".step", ".stp")
TIMEOUT_SECONDS = 300          # a large assembly can take a few minutes to turn into triangles
MAX_OBJECTS = 200


class StepError(ValueError):
    """A STEP file that could not become a model, said in words."""


def is_step(name):
    return str(name or "").lower().endswith(STEP_EXTENSIONS)


def stl_name(name):
    """The library name the converted model gets: the STEP file's own name with .stl, never replacing a file."""
    base = os.path.basename(str(name or "").replace("\\", "/"))
    stem = (base[:-5] if base.lower().endswith(".step") else
            base[:-4] if base.lower().endswith(".stp") else base)
    stem = stem.strip() or "model"
    return file_library.free_name(stem[:110] + ".stl")


def _engine():
    path, _ = slicer_bridge.slicer_path()
    if not path or not os.path.isfile(path):
        raise StepError(
            "The slicing engine turns STEP files into a model the Slicer can show, and none is set "
            "up yet. Install it from the Slicer's Engine button, or export the model as STL from "
            "your design program."
        )
    return path


def _joined(folder):
    """Every STL the engine wrote, in name order, joined into one binary STL. Returns (bytes, objects)."""
    names = sorted(n for n in os.listdir(folder)
                   if n.lower().endswith(".stl") and not n.startswith("."))
    if not names:
        return None, 0
    if len(names) > MAX_OBJECTS:
        raise StepError(
            f"That STEP file holds {len(names)} objects. The Slicer takes up to {MAX_OBJECTS} from "
            "one file."
        )
    triangles = []
    for name in names:
        with open(os.path.join(folder, name), "rb") as fh:
            triangles.extend(mesh_tools.parse_stl(fh.read()))
        if len(triangles) > mesh_tools.MAX_TRIANGLES:
            raise StepError(
                "That STEP file makes more triangles than the Slicer can hold. Export it from your "
                "design program with a coarser resolution, as STL.")
    if not triangles:
        return None, 0
    return mesh_tools.to_binary_stl(triangles, "Deja Vu1 from STEP"), len(names)


def convert(name, data):
    """
    Turn a STEP file's bytes into an STL in the library. Returns {file, name, objects, words}.
    Raises StepError (in words) when there is no engine, the engine cannot read the file, or it takes too long.
    """
    if not is_step(name):
        raise StepError("Choose a .step or .stp file")
    if not data:
        raise StepError("The file is empty")
    if len(data) > file_library.MAX_BYTES:
        raise StepError(f"Files over {file_library.MAX_BYTES // (1024 * 1024)} MB can't be added")
    target = stl_name(name)                 # refuses a name the library cannot hold before any work
    engine = _engine()
    with tempfile.TemporaryDirectory(prefix="dejavu1-step-") as tmp:
        source = os.path.join(tmp, "model" + os.path.splitext(str(name))[1].lower())
        with open(source, "wb") as fh:
            fh.write(data)
        out = os.path.join(tmp, "objects")
        os.mkdir(out)
        try:
            code, _, _ = slicer_bridge._run([engine, "--export-stls", out, source],
                                            TIMEOUT_SECONDS,
                                            cwd=tmp)
        except slicer_bridge.EngineStartFailed as exc:
            raise StepError(f"The slicing engine did not start: {exc}")
        if code is None:
            raise StepError(
                f"The slicing engine took longer than {TIMEOUT_SECONDS // 60} minutes to read that "
                "STEP file and was stopped. Export it as STL from your design program instead.")
        stl, objects = _joined(out)
        if stl is None:
            raise StepError(
                f"The slicing engine could not read {os.path.basename(str(name))} (it stopped with "
                f"code {code} and wrote no model). The file may be damaged or hold no solid shapes; "
                "export it as STL from your design program instead.")
    entry = file_library.save(target,
                              stl,
                              origin="step",
                              note=f"Made from {os.path.basename(str(name))} by the slicing engine")
    if objects == 1:
        words = f"{entry['name']} is ready: the slicing engine turned the STEP file into a model."
    else:
        words = (
            f"{entry['name']} is ready: the slicing engine turned the STEP file's {objects} objects "
            "into one model. Split separates them again.")
    return {"file": entry, "name": entry["name"], "objects": objects, "words": words}
