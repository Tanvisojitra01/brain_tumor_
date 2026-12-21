"""Dataset-specific adapter for Cheng et al. Brain Tumor MRI (.mat) dataset.

Reads MATLAB v7.3 (.mat / HDF5) files from data/mat_source/, extracts the
T1-weighted contrast-enhanced MRI slice, binary tumor mask, tumor class label,
and patient ID, and exports PNG image/mask pairs into data/raw/<label>/patient_<PID>/
for the Week 01 audit pipeline (main.py).
"""

from __future__ import annotations

import csv
import sys
import types
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.io import loadmat

# Stub numcodecs before importing pyfive so environments where native
# numcodecs DLLs are blocked by Application Control can still use pyfive.
if "numcodecs" not in sys.modules:
    _stub = types.ModuleType("numcodecs")
    _stub.Fletcher32 = lambda: None  # type: ignore[attr-defined]
    sys.modules["numcodecs"] = _stub

import pyfive  # noqa: E402
from pyfive.h5d import DatasetID  # noqa: E402
from pyfive.utilities import HDF5OffsetWrapper  # noqa: E402

# Patch DatasetID._fh so MATLAB v7.3 files with a 512-byte userblock resolve
# chunk B-tree addresses relative to the HDF5 superblock offset.
DatasetID._fh = property(  # type: ignore[method-assign]
    lambda self: HDF5OffsetWrapper(open(self._filename, "rb"), 512)
)

ROOT = Path(__file__).resolve().parent
MAT_SOURCE = ROOT / "data" / "mat_source"
RAW_OUT = ROOT / "data" / "raw"
LABEL_MAP = {
    1: "meningioma",
    2: "glioma",
    3: "pituitary",
}


def _decode_pid(raw_pid: np.ndarray) -> str:
    flat = np.asarray(raw_pid).ravel()
    if flat.dtype.kind in ("U", "S"):
        return "".join(str(x) for x in flat).strip()
    return "".join(chr(int(c)) for c in flat if int(c) != 0).strip()


def _load_mat_v73(path: Path) -> tuple[str, int, np.ndarray, np.ndarray]:
    with open(path, "rb") as fh:
        f = pyfive.File(fh)
        cj = f["cjdata"]
        pid = _decode_pid(cj["PID"][:])
        label_id = int(np.asarray(cj["label"][:]).ravel()[0])
        img = np.asarray(cj["image"][:]).T
        mask = np.asarray(cj["tumorMask"][:]).T
    return pid, label_id, img, mask


def _load_mat_v5(path: Path) -> tuple[str, int, np.ndarray, np.ndarray]:
    data = loadmat(path, struct_as_record=False, squeeze_me=True)
    cj = data["cjdata"]
    pid = str(cj.PID).strip()
    label_id = int(cj.label)
    img = np.asarray(cj.image)
    mask = np.asarray(cj.tumorMask)
    return pid, label_id, img, mask


def _load_mat(path: Path) -> tuple[str, int, np.ndarray, np.ndarray]:
    with open(path, "rb") as fh:
        header = fh.read(16)
    if header.startswith(b"MATLAB 7.3"):
        return _load_mat_v73(path)
    return _load_mat_v5(path)


def _normalize_to_uint8(img: np.ndarray) -> np.ndarray:
    arr = img.astype(np.float64)
    lo = float(np.min(arr))
    hi = float(np.max(arr))
    if hi <= lo:
        return np.zeros(arr.shape, dtype=np.uint8)
    scaled = 255.0 * (arr - lo) / (hi - lo)
    return np.clip(np.round(scaled), 0, 255).astype(np.uint8)


def _load_cvind() -> np.ndarray | None:
    cv_path = RAW_OUT / "cvind.mat"
    if not cv_path.exists():
        return None
    try:
        with open(cv_path, "rb") as fh:
            hdr = fh.read(16)
        if hdr.startswith(b"MATLAB 7.3"):
            with open(cv_path, "rb") as fh:
                f = pyfive.File(fh)
                return np.asarray(f["cvind"][:]).ravel()
        mat = loadmat(cv_path, squeeze_me=True)
        return np.asarray(mat["cvind"]).ravel()
    except Exception:
        return None


def main() -> None:
    mat_files = sorted(MAT_SOURCE.rglob("*.mat"), key=lambda p: (p.parent.name, int(p.stem) if p.stem.isdigit() else 0, p.name))
    if not mat_files:
        raise SystemExit(f"No .mat files found under {MAT_SOURCE}")

    cvind = _load_cvind()
    metadata_rows: list[dict[str, str]] = []

    for idx, mat_path in enumerate(mat_files, 1):
        pid, label_id, img, mask = _load_mat(mat_path)
        if label_id not in LABEL_MAP:
            raise ValueError(f"Unexpected label {label_id} in {mat_path}")
        label_name = LABEL_MAP[label_id]
        safe_pid = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in pid)
        out_dir = RAW_OUT / label_name / f"patient_{safe_pid}"
        out_dir.mkdir(parents=True, exist_ok=True)

        stem = mat_path.stem
        img_out = out_dir / f"{stem}.png"
        mask_out = out_dir / f"{stem}_mask.png"

        img_u8 = _normalize_to_uint8(img)
        mask_u8 = ((mask > 0).astype(np.uint8)) * 255

        Image.fromarray(img_u8, mode="L").save(img_out)
        Image.fromarray(mask_u8, mode="L").save(mask_out)

        cv_fold = ""
        if cvind is not None and stem.isdigit():
            slice_idx = int(stem) - 1
            if 0 <= slice_idx < len(cvind):
                cv_fold = str(int(cvind[slice_idx]))

        metadata_rows.append(
            {
                "slice_id": stem,
                "subset": mat_path.parent.name,
                "mat_path": mat_path.relative_to(ROOT).as_posix(),
                "patient_id": f"patient_{safe_pid}",
                "raw_pid": pid,
                "label_id": str(label_id),
                "tumor_type": label_name,
                "cv_fold": cv_fold,
                "image_shape": f"{img_u8.shape[0]}x{img_u8.shape[1]}",
                "mask_nonzero_pixels": str(int(np.count_nonzero(mask_u8))),
                "image_path": img_out.relative_to(ROOT).as_posix(),
                "mask_path": mask_out.relative_to(ROOT).as_posix(),
            }
        )

        if idx % 200 == 0 or idx == len(mat_files):
            print(f"Converted {idx}/{len(mat_files)} files", flush=True)

    meta_csv = RAW_OUT / "metadata_mapping.csv"
    with meta_csv.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(metadata_rows[0].keys()))
        writer.writeheader()
        writer.writerows(metadata_rows)

    print(f"Done! Exported {len(metadata_rows)} image/mask pairs and {meta_csv.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
