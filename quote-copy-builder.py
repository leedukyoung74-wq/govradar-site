"""Apply six approved fit-quote copy changes to existing public HTML only."""
import argparse
import hashlib
import json
import re
from pathlib import Path

COPY = {
    'en': ('per-tender fit assessment (KRW 100,000)', 'per-tender fit assessment (by quote)'),
    'es': ('Revisión de idoneidad de un anuncio aquí (₩100.000)', 'Revisión de idoneidad de un anuncio aquí (previo presupuesto)'),
    'fr': ("Examen d'adéquation d'un avis ici (100 000 ₩)", "Examen d'adéquation d'un avis ici (sur devis)"),
    'ar': ('مراجعة ملاءمة لإعلان هنا (100,000 وون)', 'مراجعة ملاءمة لإعلان هنا (حسب عرض السعر)'),
    'vi': ('Xem xét mức phù hợp cho một thông báo ở đây (₩100.000)', 'Xem xét mức phù hợp cho một thông báo ở đây (theo báo giá)'),
    'id': ('Tinjauan kesesuaian untuk pengumuman di sini (₩100.000)', 'Tinjauan kesesuaian untuk pengumuman di sini (berdasarkan penawaran harga)'),
}

def digest(data): return hashlib.sha256(data).hexdigest()

def plan(root):
    changes = []
    totals = {}
    for lang, (old, new) in COPY.items():
        old, new = old.encode(), new.encode()
        files = [root/'en/pricing/index.html'] if lang == 'en' else sorted((root/lang).glob('*/index.html'))
        if not files: raise ValueError(f'No input for {lang}')
        counts = {'scanned': 0, 'changed': 0, 'redirects': 0, 'already_correct': 0, 'not_applicable': 0}
        for p in files:
            if not p.is_file() or p.is_symlink() or p.resolve().parent.parent.parent != root.resolve():
                raise ValueError(f'Unexpected path {p}')
            b = p.read_bytes(); counts['scanned'] += 1
            if re.search(rb'http-equiv\s*=\s*["\']refresh["\']', b, re.I):
                if old in b: raise ValueError(f'Unexpected old copy in redirect {p}')
                counts['redirects'] += 1; continue
            if lang == 'en':
                prefix = b'Analysis members get two member requests (quick checks) a month. The '
                suffix = b' below is a separate, detailed product with document list and consortium plan.'
            else:
                prefix = f'href="/{lang}/pricing/?p=fit#order">'.encode(); suffix = b'</a>'
            old_full, new_full = prefix+old+suffix, prefix+new+suffix
            if old not in b:
                if new_full in b: counts['already_correct'] += 1
                else: counts['not_applicable'] += 1
                continue
            if b.count(old_full)!=1 or new in b:
                raise ValueError(f'Ambiguous HTML copy at {p}')
            # Country pages also embed the same translated string at S[11]
            # in the tender-intel script. Validate the JSON array before editing.
            replacements = [(old_full, new_full)]
            if lang != 'en':
                pattern = rb'<script>\(function\(\)\{var S=(\[[^\r\n]*?\]),sec=document\.getElementById\("tender-intel"\);'
                matches = list(re.finditer(pattern, b))
                if len(matches) != 1:
                    raise ValueError(f'Ambiguous tender-intel array at {p}')
                arr = json.loads(matches[0].group(1))
                if len(arr) != 18 or arr[11] != old.decode():
                    raise ValueError(f'Unexpected tender-intel copy at {p}')
                old_json = json.dumps(old.decode(), ensure_ascii=False).encode()
                new_json = json.dumps(new.decode(), ensure_ascii=False).encode()
                if matches[0].group(1).count(old_json) != 1 or b.count(old_json) != 1:
                    raise ValueError(f'Ambiguous JSON copy at {p}')
                replacements.append((old_json, new_json))
            if b.count(old) != len(replacements):
                raise ValueError(f'Unexpected extra old copy at {p}')
            revised = b
            for before, after in replacements:
                revised = revised.replace(before, after, 1)
            restored = revised
            for before, after in reversed(replacements):
                if restored.count(after) != 1:
                    raise ValueError(f'Ambiguous replacement at {p}')
                restored = restored.replace(after, before, 1)
            if restored != b or old in revised: raise AssertionError('Round-trip mismatch')
            changes.append((p,b,revised)); counts['changed'] += 1
        if not counts['changed'] and not counts['already_correct']:
            raise ValueError(f'No verified applicable copy for {lang}')
        totals[lang]=counts
    return changes,totals

def main():
    p=argparse.ArgumentParser(); p.add_argument('--public',type=Path,required=True); p.add_argument('--report',type=Path,required=True); p.add_argument('--apply',action='store_true'); args=p.parse_args()
    root=args.public.resolve(); changes,totals=plan(root)
    if args.apply:
        for path,b,new in changes:
            if path.read_bytes()!=b: raise ValueError('File changed during planning')
            path.write_bytes(new)
        remaining,_=plan(root)
        if remaining: raise AssertionError('Idempotence failed')
    report={'scope':'exact fit-quote copy only; existing redirects and all other bytes unchanged','applied_to_local_checkout':args.apply,'languages':totals,'changed_count':len(changes),'files':[{'path':str(path.relative_to(root)), 'before_sha256':digest(b),'after_sha256':digest(new)} for path,b,new in changes]}
    args.report.parent.mkdir(parents=True,exist_ok=True); args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps({'changed_count':len(changes),'languages':totals},ensure_ascii=False))

if __name__=='__main__': main()
