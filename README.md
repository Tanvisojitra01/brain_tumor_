# Brain Tumor MRI Dataset Audit

A small Python utility for checking the structure and basic consistency of a
brain MRI image dataset before research use. It creates a file-level inventory,
looks for image/mask pairs, checks basic image and mask properties, and flags
cases that need human review.

**This project audits data; it does not train a model or provide medical
diagnoses.** An automated check cannot verify a tumor label, patient identity,
or whether a mask follows the anatomy.

## What it can read

`main.py` scans files placed under `data/raw/`. It supports:

- Raster images: PNG, JPEG, BMP, and TIFF
- NIfTI volumes: `.nii` and `.nii.gz`
- Folder labels such as `glioma`, `meningioma`, `pituitary`, and `no_tumor`,
  including the aliases defined in `main.py`
- Masks identified by matching file stems or common `mask`, `seg`, and `label`
  naming patterns

Put each image in a folder named for its class when labels are known. Keep
dataset subfolders if they help identify classes or cases. For example:

```text
data/
└── raw/
    ├── glioma/
    │   └── patient_001/
    │       ├── scan.png
    │       └── scan_mask.png
    ├── meningioma/
    ├── pituitary/
    └── no_tumor/
```

Unknown folder labels are reported as `unknown`; the audit does not infer a
diagnosis from image pixels. DICOM, arbitrary CSV-based labels, and custom
annotation formats are not read directly. They need a dataset-specific
conversion or adapter.

## Setup

Use Python 3.10–3.12. From the project folder, create an environment and install
the listed dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

On macOS or Linux, use `.venv/bin/python` in place of
`.\.venv\Scripts\python.exe`.

## Run the audit

1. Obtain a dataset you are authorized to use and extract it under
   `data/raw/`, keeping useful class and case folders.
2. Run the audit from the project folder:

   ```powershell
   .\.venv\Scripts\python.exe main.py
   ```

3. Review the files created in `outputs/`:

   | File | Contents |
   | --- | --- |
   | `manifest.csv` | One row per scan, with its label, candidate patient ID, mask pairing, checks, and review notes |
   | `category_counts.csv` | Scan and usability counts by detected label |
   | `exclusions_and_review.csv` | Scans that are incomplete, uncertain, or need review |
   | `unmatched_masks.csv` | Masks that were not paired with a scan |
   | `audit.json` | Machine-readable summary of the audit |
   | `dataset_audit.md` | Human-readable summary and limitations |

The script stops with an explanatory message if it finds no supported scans.
Each run can replace files with the same names in `outputs/`.

## Optional: Cheng et al. MATLAB dataset

`adapt_matlab_dataset.py` converts the dataset's `.mat` files into image/mask
pairs that `main.py` can read. The dataset itself is not included in this
repository.

1. Extract the `.mat` files under `data/mat_source/`, preserving the dataset's
   subset folders.
2. If available, put `cvind.mat` at `data/raw/cvind.mat` so the adapter can
   copy its fold value into the mapping file.
3. Install the adapter's additional dependency:

   ```powershell
   .\.venv\Scripts\python.exe -m pip install pyfive
   ```

4. Convert the files, then run the audit:

   ```powershell
   .\.venv\Scripts\python.exe adapt_matlab_dataset.py
   .\.venv\Scripts\python.exe main.py
   ```

The adapter writes PNG scans and masks under `data/raw/<class>/patient_<ID>/`
and creates `data/raw/metadata_mapping.csv`. It supports MATLAB v5 and v7.3
files. Check the dataset's original documentation and terms before use or
redistribution.

## Read results carefully

- Counts are scan-file counts, not counts of independent patients.
- Patient IDs detected from names or folders are candidates, not verified
  identities. Confirm them against official dataset metadata before making
  patient-level split claims.
- Mask matching is based on filenames and folders. A match does not prove that
  the mask is correct or anatomically aligned.
- Geometry checks are preliminary. Visually inspect scan/mask overlays and
  confirm the annotation meaning and tumor label with the source documentation.
- A missing mask may be expected in a classification dataset; it cannot be
  used for supervised segmentation. Empty masks and ambiguous pairs need
  case-by-case review.
- BraTS segmentation labels do not by themselves establish tumor histology.

Keep medical data local, de-identified, and access-controlled. Do not use this
audit as a clinical diagnostic tool.

## Repository contents

- `main.py` — general image and NIfTI dataset audit
- `adapt_matlab_dataset.py` — optional MATLAB dataset converter
- `requirements.txt` — dependencies for the general audit
- `run_week1.bat` — Windows helper that creates the virtual environment,
  installs dependencies, and runs `main.py`

Datasets, generated audit reports, and local virtual environments are excluded
from version control. Add your own data locally; do not commit patient data.
