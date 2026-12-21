# Brain Tumor MRI — Week 01

1. Extract this ZIP. Open the folder in VS Code. Use Python 3.10–3.12.
2. Extract your downloaded dataset into data/raw (keep original subfolders). Do not put ZIP/RAR archives there without extracting.
3. In the VS Code terminal run `python -m venv .venv`, then on Windows `.venv\Scripts\python.exe -m pip install -r requirements.txt` and `.venv\Scripts\python.exe main.py`.
4. Inspect outputs/manifest.csv, category_counts.csv, exclusions_and_review.csv, unmatched_masks.csv, audit.json and dataset_audit.md.

Supported: common raster images and NIfTI volumes; folder labels glioma, meningioma, pituitary, no_tumor and listed aliases in main.py. Mask pairing uses matching filename stems, mask/seg/label suffixes and common BraTS modality suffixes. Ambiguous matches are not accepted. DICOM, MATLAB, arbitrary CSV labels and custom naming need a dataset-specific adapter. BraTS segmentation labels do not establish tumor histology. Slice counts are axial array depth for 3D volumes and one per raster file. Counts are file-level, not patient-level. Patient IDs are candidates only, not verified. No synthetic masks or labels are generated. Raster masks are checked as grayscale; color-coded annotations need custom decoding.

## Required manual verification
Compare candidate patient IDs with official metadata. Inspect original MRI and mask overlays in an image viewer (e.g. 3D Slicer for NIfTI); verify anatomical alignment and label meaning. Record reviewer findings in outputs/manual_review.csv using the supplied template. Check duplicates, conflicting labels and ambiguous pairs; correct dataset-specific mappings before rerunning. Do not use missing IDs for patient-level split claims. Missing masks may be normal for classification-only datasets; they cannot support supervised segmentation. An empty mask may be legitimate for a negative case but requires confirmation. Geometry checks alone do not verify annotation anatomy.

Week 01 does not train models. Research only, not clinical diagnosis. Keep patient data local and de-identified. Actual audit counts depend on your dataset.
