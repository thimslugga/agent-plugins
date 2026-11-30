"""Check visible framework relationships, methodology graphs, and supporting evidence."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RELATION_TYPES = {
    'prerequisite', 'sequence', 'causes', 'supports',
    'contrasts', 'part_of', 'applies', 'feedback', 'parallel',
}
MIN_EXPLANATION = 40


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.info: list[str] = []

    def error(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    def note(self, msg: str) -> None:
        self.info.append(msg)

    def as_dict(self) -> dict:
        return {'ok': not self.errors, 'errors': self.errors,
                'warnings': self.warnings, 'info': self.info}


def _node_ids(page: dict) -> list[str]:
    ids: list[str] = []
    for key in ('frameworks', 'decisionRules'):
        for item in page.get(key) or []:
            if isinstance(item, dict) and isinstance(item.get('id'), str):
                ids.append(item['id'])
    return ids


def check_page(page: dict, allow_empty: bool = False, strict_quick: bool = False,
               ledger: dict | None = None) -> Report:
    """Check the framework relationships in one overview."""
    rep = Report()
    if page.get('meta', {}).get('mode') != 'overview':
        rep.note('Skipping relationship checks for a non-overview page')
        return rep

    quick = page.get('meta', {}).get('learningDepth') == 'quick'
    soft = quick and not strict_quick
    soft_or_allowed = soft or (allow_empty and ledger is None)

    nodes = _node_ids(page)
    edges = page.get('relationships')
    if not isinstance(edges, list):
        rep.error('relationships must be an array')
        return rep

    framework_ids = {n['id'] for n in page.get('frameworks') or [] if isinstance(n, dict) and isinstance(n.get('id'), str)}
    visible = [e for e in edges if isinstance(e, dict) and e.get('from') in framework_ids and e.get('to') in framework_ids]
    independent = {x['frameworkId'] for x in (ledger or {}).get('independentFrameworks', [])}
    unsupported = (ledger or {}).get('relationStatus') == 'unsupported'
    rep.note(f'Nodes: {len(nodes)} (frameworks: {len(page.get("frameworks") or [])} / '
             f'rules: {len(page.get("decisionRules") or [])}), edges: {len(edges)}, visible framework edges: {len(visible)}')

    if len(framework_ids) >= 2 and not visible:
        msg = f'Empty framework graph: {len(framework_ids)} frameworks with no edges between frameworks. Edges to rules are hidden in this view.'
        (rep.warn if soft_or_allowed or unsupported else rep.error)(msg)
    if unsupported and visible:
        rep.error('The page links frameworks that the ledger classifies as unrelated')

    if visible:
        degree = {n: 0 for n in framework_ids}
        for edge in visible:
            for key in ('from', 'to'):
                if edge.get(key) in degree:
                    degree[edge[key]] += 1
        orphans = [n for n in framework_ids if degree[n] == 0 and n not in independent]
        if orphans:
            msg = (f'{len(orphans)} disconnected framework nodes: ' + ', '.join(sorted(orphans)[:12])
                   + ('…' if len(orphans) > 12 else '')
                   + '. Add supported links or document their independence in the rule ledger.')
            (rep.warn if soft_or_allowed else rep.error)(msg)

    seen_pairs: dict[tuple[str, str, str], int] = {}
    for index, edge in enumerate(edges):
        if not isinstance(edge, dict):
            rep.error(f'relationships[{index}] must be an object')
            continue
        pair = (str(edge.get('from')), str(edge.get('to')), str(edge.get('type')))
        if pair[0] == pair[1]:
            rep.error(f'relationships[{index}] links a node to itself')
        if pair in seen_pairs:
            rep.warn(f'relationships[{index}] and relationships[{seen_pairs[pair]}] '
                     f'duplicate the edge {pair[0]} → {pair[1]} ({pair[2]})')
        else:
            seen_pairs[pair] = index
        if edge.get('type') not in RELATION_TYPES:
            rep.error(f'relationships[{index}].type is unsupported')

    if edges:
        material = sum(1 for e in edges if isinstance(e, dict) and e.get('evidence') == 'material')
        inference = sum(1 for e in edges if isinstance(e, dict) and e.get('evidence') == 'inference')
        rep.note(f'Evidence counts: material {material}, inference {inference}')
        if material == 0:
            rep.warn('All edges are inferred. None cite a direct statement of the relationship.')
        elif inference and inference / max(material + inference, 1) > 0.5:
            rep.warn(f'Inferred edges account for {inference}/{material + inference} of the graph. '
                     'Check whether the material states any of these relationships directly.')

    weak = [str(e.get('id') or i) for i, e in enumerate(edges)
            if isinstance(e, dict) and len(str(e.get('explanation') or '').strip()) < MIN_EXPLANATION]
    if weak:
        rep.warn(f'{len(weak)} edges have short explanations (<{MIN_EXPLANATION} characters): ' + ', '.join(weak[:12]))

    frameworks = page.get('frameworks') or []
    rules = page.get('decisionRules') or []
    if not quick and frameworks and not rules:
        if ledger and all(c['status'] == 'excluded' for c in ledger['candidates']) and all(u['status'] in ('reviewed', 'no-rules') for u in ledger['units']):
            rep.note('Each unit records why it contains no action rules')
        else:
            rep.error('No action rules found. Review each unit and record the reason in the rule ledger.')
    elif not quick and rules and len(frameworks) >= 8 and len(rules) <= max(3, len(frameworks) // 10):
        rep.warn(f'Found {len(rules)} action rules across {len(frameworks)} frameworks. '
                 f'Check each supported condition, action, and rationale. '
                 f'Review unit takeaways and procedures for omitted rules.')

    return rep


def check_methodology(model: dict) -> Report:
    """Check the structure of the methodology graph."""
    rep = Report()
    nodes = model.get('nodes') or []
    edges = model.get('edges') or []
    ids = {n['id'] for n in nodes if isinstance(n, dict) and isinstance(n.get('id'), str)}
    rep.note(f'Methodology: {len(ids)} nodes, {len(edges)} edges')
    if model.get('status') == 'ready':
        if len(ids) >= 2 and not edges:
            rep.error(f'Empty methodology graph: {len(ids)} nodes and no edges')
        if edges and ids:
            degree = {i: 0 for i in ids}
            for e in edges:
                if isinstance(e, dict):
                    if e.get('from') in degree:
                        degree[e['from']] += 1
                    if e.get('to') in degree:
                        degree[e['to']] += 1
            orphans = [i for i in ids if degree[i] == 0]
            if orphans:
                rep.error('Disconnected methodology nodes: ' + ', '.join(sorted(orphans)))
        if (model.get('structure') == 'process' and len(ids) >= 4
                and len(edges) == len(ids) - 1
                and all(isinstance(e, dict) and e.get('kind') == 'main' for e in edges)):
            rep.warn('The methodology graph is linear. Check the source for parallel steps, branches, comparisons, or feedback.')
    return rep


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('page', type=Path)
    p.add_argument('--knowledge-base', type=Path, default=None,
                   help='Also check the graph in <kb>/methodology.json')
    p.add_argument('--allow-empty', action='store_true',
                   help='Report empty graphs and disconnected nodes as warnings')
    p.add_argument('--strict-quick', action='store_true',
                   help='Treat graph findings as errors in quick mode')
    p.add_argument('--legacy', action='store_true', help='Check an older page without requiring the rule ledger')
    p.add_argument('--require-candidates', action='store_true', help='Require the 1.04 relationship candidate ledger and verify mappings in both directions')
    p.add_argument('--json', action='store_true', help='Print machine-readable results')
    a = p.parse_args()

    try:
        page = json.loads(a.page.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as exc:
        print(f'Cannot read page.json: {exc}', file=sys.stderr)
        return 2

    ledger = None
    if a.knowledge_base and page.get('meta', {}).get('learningDepth') == 'systematic' and not a.legacy:
        from action_rules import load_and_validate
        from methods import bind, read, validate_library
        try:
            library = validate_library(read(a.knowledge_base / 'methods.json'), a.knowledge_base)
            page = bind(page, library)
            page['methodology'] = read(a.knowledge_base / 'methodology.json')
            ledger = load_and_validate(page, a.knowledge_base)
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            print(f'Rule ledger validation failed: {exc}', file=sys.stderr)
            return 1
    rep = check_page(page, allow_empty=a.allow_empty, strict_quick=a.strict_quick, ledger=ledger)
    if a.require_candidates or (a.knowledge_base and (a.knowledge_base / 'relation-ledger.json').is_file()):
        try:
            if a.legacy or not a.knowledge_base:
                raise ValueError('Candidate validation requires a knowledge base and cannot use --legacy')
            from relation_ledger import load_and_validate as check_inventory
            inventory = check_inventory(page, a.knowledge_base)
            expected = {x['frameworkId'] for x in inventory['isolatedFrameworks']}
            if ledger is not None and expected != {x['frameworkId'] for x in ledger['independentFrameworks']}:
                raise ValueError('Action-rule and relation ledgers disagree on isolated frameworks')
            rep.note('Candidate decisions match the rendered edges in both directions. Review the source to confirm meaning.')
            reasons = [x['reason'].strip() for x in inventory['isolatedFrameworks']]
            if len(reasons) != len(set(reasons)):
                rep.warn('Repeated explanations for omitted edges. Check scope, candidates, and evidence for each decision.')
        except (OSError, ValueError, KeyError, TypeError) as exc:
            rep.error('Relationship candidate validation failed: ' + str(exc))
    if a.knowledge_base:
        model_path = a.knowledge_base / 'methodology.json'
        if model_path.exists():
            try:
                rep2 = check_methodology(json.loads(model_path.read_text(encoding='utf-8')))
                rep.errors += rep2.errors
                rep.warnings += rep2.warnings
                rep.info += rep2.info
            except json.JSONDecodeError as exc:
                rep.error(f'Cannot parse methodology.json: {exc}')
        else:
            rep.warn(f'Missing {model_path}. Skipping methodology graph checks.')

    if a.json:
        print(json.dumps(rep.as_dict(), ensure_ascii=False, indent=2))
    else:
        for line in rep.info:
            print(f'· {line}')
        for line in rep.warnings:
            print(f'WARN  {line}')
        for line in rep.errors:
            print(f'ERROR {line}')
        print(('Relationship checks passed' if not rep.errors else f'Relationship checks failed: {len(rep.errors)} errors'),
              f'({len(rep.warnings)} warnings)')
    return 1 if rep.errors else 0


if __name__ == '__main__':
    from cli_output import configure_output
    configure_output()
    sys.exit(main())
