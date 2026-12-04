"""Lightweight source checks; semantic support still requires reader review."""
from pathlib import Path
import hashlib
import re
from verify_coverage import load_json, collect_sources, PDF_RANGE, SLIDE_RANGE, EPUB_RANGE, expand_range


def verify_quick(data: dict, kb: Path) -> list[str]:
    required = ('full_text.txt', 'metadata.json', 'source_manifest.json', 'source_map.json',
                'material-security-report.json', 'performance-report.json', 'quick-audit.json')
    missing = [f'Quick overview knowledge base is missing: {name}' for name in required if not (kb / name).is_file()]
    if missing:
        return missing
    audit = load_json(kb / 'quick-audit.json')
    manifest = load_json(kb / 'source_manifest.json')
    source_map = load_json(kb / 'source_map.json')
    if not isinstance(audit, dict) or audit.get('schemaVersion') != 'learn-from-materials/quick-audit-v1' or audit.get('learningDepth') != 'quick':
        return ['quick-audit.json has an invalid schemaVersion or learningDepth']
    if not isinstance(manifest, dict) or not isinstance(manifest.get('sources'), list) or not manifest['sources']:
        return ['manifest.sources must be a nonempty array']
    if not isinstance(source_map, list) or not source_map or any(not isinstance(x, dict) for x in source_map):
        return ['source_map must be a nonempty array of objects']
    text = (kb / 'full_text.txt').read_text(encoding='utf-8')
    errors = []
    blocks = {x.get('source_id'): x for x in source_map}
    filenames = {x.get('filename') for x in manifest['sources'] if isinstance(x, dict)}
    if not all(isinstance(k, str) and k for k in blocks) or len(blocks) != len(source_map):
        return ['Source IDs must be nonempty and unique']
    for block in source_map:
        start, end = block.get('start_char'), block.get('end_char')
        if not isinstance(start, int) or not isinstance(end, int) or not 0 <= start <= end <= len(text):
            errors.append('Source block character offsets are invalid')
            continue
        if hashlib.sha256(text[start:end].encode()).hexdigest() != block.get('content_sha256'):
            errors.append('Source block hash differs from the extracted text')
        if Path(str(block.get('source_file', ''))).name not in filenames:
            errors.append('Source block file is missing from the manifest')
    groups = audit.get('structure')
    if not isinstance(groups, list) or not groups:
        return errors + ['Missing structure scan records']
    seen, scanned = [], set()
    for group in groups:
        if not isinstance(group, dict) or group.get('status') not in ('scanned', 'unreadable') or not group.get('title') or not group.get('note'):
            errors.append('A structure record needs a valid status, title, and scope note')
            continue
        ids = group.get('sourceIds')
        if not isinstance(ids, list) or not ids or any(not isinstance(i, str) for i in ids):
            errors.append('A structure record is missing source IDs')
            continue
        seen.extend(ids)
        if group['status'] == 'scanned':
            scanned.update(ids)
    if len(seen) != len(set(seen)) or set(seen) != set(blocks):
        errors.append('The structure scan must cover each source ID exactly once')
    evidence = audit.get('evidence')
    if not isinstance(evidence, list):
        return errors + ['Missing evidence checks for displayed citations']
    refs = set()
    for item in evidence:
        if not isinstance(item, dict) or not isinstance(item.get('source'), str):
            errors.append('Invalid evidence record')
            continue
        refs.add(item['source'])
        ids = item.get('sourceIds')
        if not isinstance(ids, list) or not ids or any(not isinstance(i, str) or i not in scanned or i not in blocks for i in ids):
            errors.append('Evidence cites an unknown or unreviewed source block')
            continue
        selected = [blocks[i] for i in ids]
        quote = item.get('quote')
        if item.get('checked') is not True or not isinstance(quote, str) or not quote.strip():
            errors.append('Evidence must include a verified quotation from the source')
            continue
        if not any(quote in text[b.get('start_char', 0):b.get('end_char', 0)] for b in selected):
            errors.append(f"Evidence quote does not occur in the cited source blocks: {', '.join(ids)}")
        for part in re.split(r'[;；]', item['source']):
            named = [name for name in filenames if name and name in part]
            if not named and len(filenames) == 1:
                named = list(filenames)
            if not named:
                errors.append('Each citation in a multi-file guide must name a source file')
            subset = [b for b in selected if Path(str(b.get('source_file', ''))).name in named]
            if not subset:
                errors.append('Citation filename does not match its evidence IDs')
            for regex, field in ((PDF_RANGE, 'pdf_page'), (SLIDE_RANGE, 'slide'), (EPUB_RANGE, 'epub_section')):
                for match in regex.finditer(part):
                    claimed = expand_range(int(match[1]), int(match[2]) if match[2] else None)
                    if not claimed.issubset({b.get(field) for b in subset}):
                        errors.append('Citation range falls outside the cited source blocks')
    if refs != set(collect_sources(data)):
        errors.append('Evidence records must match the displayed citations exactly')
    limits = audit.get('limitations')
    if not isinstance(limits, list) or not limits or not all(isinstance(s, str) and s.strip() for s in limits):
        errors.append('Quick overview requires a statement of scope and specific limitations')
    return errors
