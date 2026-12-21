from pathlib import Path
import csv, json, re, hashlib
from collections import Counter
import numpy as np
from PIL import Image
import nibabel as nib

ROOT=Path(__file__).resolve().parent
RAW=ROOT/'data/raw'; OUT=ROOT/'outputs'
EXT=('.png','.jpg','.jpeg','.bmp','.tif','.tiff','.nii','.nii.gz')
LABELS={'glioma':'glioma','glioma_tumor':'glioma','meningioma':'meningioma','meningioma_tumor':'meningioma','pituitary':'pituitary','pituitary_tumor':'pituitary','notumor':'no_tumor','no_tumor':'no_tumor','no tumor':'no_tumor','normal':'no_tumor'}
def stem(p): return re.sub(r'\.nii\.gz$|\.[^.]+$','',p.name.lower())
def ismask(p): return any(x.lower() in {'mask','masks','seg','segmentation','segmentations','labels'} for x in p.relative_to(RAW).parts[:-1]) or bool(re.search(r'[_-](mask|seg|label)(?:[_-]\d+)?$',stem(p)))
def key(p): return re.sub(r'[_-](mask|seg|label)(?=$|[_-]\d+$)','',stem(p))
def load(p):
    if p.name.lower().endswith(('.nii','.nii.gz')):
        n=nib.load(p); a=np.asanyarray(n.dataobj); return a,n.affine
    with Image.open(p) as im: return np.asarray(im.convert('L')),None

def write(name,rows,fields):
    with (OUT/name).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)
def rel(p): return p.relative_to(ROOT).as_posix()
def main():
    OUT.mkdir(exist_ok=True); RAW.mkdir(parents=True,exist_ok=True)
    files=sorted(p for p in RAW.rglob('*') if p.is_file() and p.name.lower().endswith(EXT))
    masks=[p for p in files if ismask(p)]; scans=[p for p in files if not ismask(p)]
    if not scans: raise SystemExit('No supported scans found. Extract your dataset into data/raw. See README.')
    index={}
    for m in masks: index.setdefault(key(m),[]).append(m)
    rows=[]; used=set(); hashes={}
    for p in scans:
        parts=p.relative_to(RAW).parts; label=next((LABELS[x.lower()] for x in reversed(parts[:-1]) if x.lower() in LABELS),'unknown')
        pid=next((x for x in parts if re.fullmatch(r'(?:BraTS[-_].+|(?:patient|subject|case|sub)[-_]?\d+)',x,re.I)), '')
        candidates=index.get(key(p),[])
        if not candidates and re.search(r'[_-](t1ce|t1|t2|flair|t1n|t1c|t2w|t2f)$',stem(p)):
            candidates=index.get(re.sub(r'[_-](t1ce|t1|t2|flair|t1n|t1c|t2w|t2f)$','',stem(p)),[])
        local=[m for m in candidates if m.parent==p.parent]
        if local: candidates=local
        m=candidates[0] if len(candidates)==1 else None
        r=dict(file_path=rel(p),patient_id=pid,patient_id_status='filename_or_folder_candidate' if pid else 'missing',tumor_type=label,slice_count='',mask_path=rel(m) if m else '',image_status='valid',mask_status='ambiguous' if len(candidates)>1 else 'missing',classification_usable=False,segmentation_candidate=False,notes='',sha256='')
        notes=[]
        try:
            a,aff=load(p)
            if a.ndim not in (2,3) or not a.size or not np.isfinite(a).all(): raise ValueError('Invalid dimensions or nonfinite values')
            r['slice_count']=a.shape[2] if a.ndim==3 else 1
            h=hashlib.sha256(p.read_bytes()).hexdigest(); r['sha256']=h
            if h in hashes: r['image_status']='duplicate'; notes.append('Exact duplicate of '+hashes[h])
            else: hashes[h]=rel(p)
            if m:
                used.add(m)
                try:
                    b,baff=load(m)
                    if a.shape!=b.shape: r['mask_status']='shape_mismatch'
                    elif (aff is None)!=(baff is None) or (aff is not None and not np.allclose(aff,baff,atol=1e-4)): r['mask_status']='geometry_mismatch'
                    elif not np.isfinite(b).all() or np.any(b<0) or not np.allclose(b,np.round(b)): r['mask_status']='invalid_values'
                    elif not np.any(b): r['mask_status']='empty_mask_review'
                    else: r['mask_status']='geometry_pass_visual_review_required'
                except Exception as e: r['mask_status']='unreadable'; notes.append(str(e))
        except Exception as e: r['image_status']='unreadable'; notes.append(str(e))
        r['classification_usable']=r['image_status']=='valid' and label!='unknown'
        r['segmentation_candidate']=r['image_status']=='valid' and r['mask_status']=='geometry_pass_visual_review_required'
        if not pid: notes.append('Patient identity not verified; do not assume image-level split is patient-level')
        if label=='unknown': notes.append('Tumor category not established')
        r['notes']='; '.join(notes); rows.append(r)
    fields=list(rows[0]); write('manifest.csv',rows,fields)
    write('exclusions_and_review.csv',[r for r in rows if not r['classification_usable'] or not r['segmentation_candidate'] or not r['patient_id']],fields)
    write('unmatched_masks.csv',[{'mask_path':rel(m)} for m in masks if m not in used],['mask_path'])
    counts=[]
    for label in sorted(set(r['tumor_type'] for r in rows)):
        group=[r for r in rows if r['tumor_type']==label]; counts.append(dict(tumor_type=label,scans=len(group),classification_usable=sum(r['classification_usable'] for r in group),segmentation_candidates=sum(r['segmentation_candidate'] for r in group),paired_masks=sum(bool(r['mask_path']) for r in group)))
    write('category_counts.csv',counts,list(counts[0]))
    summary=dict(scans=len(rows),mask_files=len(masks),paired_scans=sum(bool(r['mask_path']) for r in rows),missing_patient_ids=sum(not r['patient_id'] for r in rows),candidate_patient_ids=len({r['patient_id'] for r in rows if r['patient_id']}),mask_status=dict(Counter(r['mask_status'] for r in rows)),image_status=dict(Counter(r['image_status'] for r in rows)),categories=counts)
    (OUT/'audit.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    (OUT/'dataset_audit.md').write_text('# Week 01 dataset audit\n\nResearch prototype only; not clinical diagnosis.\n\n```json\n'+json.dumps(summary,indent=2)+'\n```\n\nPatient IDs and mask anatomy require source documentation and visual confirmation. Counts are scan files, not independent patients. Geometry passing does not establish annotation correctness. Unknown labels are excluded from classification.\n',encoding='utf-8')
    print(json.dumps(summary,indent=2)); print('Audit written to',OUT)
if __name__=='__main__': main()
