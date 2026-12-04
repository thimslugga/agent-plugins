"""Version 4.3 contracts and offline relation/application controls."""
from html import escape
import re
from source_presentation import display_source

RELATION_TYPES = {
    'prerequisite', 'sequence', 'causes', 'supports', 'contrasts',
    'part_of', 'applies', 'feedback', 'parallel',
}
ID = re.compile(r'^[A-Za-z][A-Za-z0-9_-]*$')


def validate_extensions(data, errors):
    meta = data.get('meta') if isinstance(data.get('meta'), dict) else {}
    version = data.get('schemaVersion')
    if meta.get('language') != 'en':
        errors.append('Set meta.language to en and supply English study content.')
    if meta.get('mode') != 'overview':
        return
    ids = set()
    for collection in ('frameworks', 'decisionRules'):
        items = data.get(collection)
        for index, item in enumerate(items if isinstance(items, list) else []):
            if not isinstance(item, dict):
                continue
            key = item.get('id')
            if key is None and version == '4.2':
                continue
            if not isinstance(key, str) or not ID.fullmatch(key) or key in ids:
                errors.append(f'{collection}[{index}].id must be valid and unique across frameworks and rules')
            else:
                ids.add(key)
    edges = data.get('relationships', [])
    if not isinstance(edges, list):
        errors.append('relationships must be an array')
        return
    edge_ids = set()
    allowed = {'id', 'from', 'to', 'type', 'explanation', 'evidence', 'source'}
    for i, edge in enumerate(edges):
        prefix = f'relationships[{i}]'
        if not isinstance(edge, dict):
            errors.append(prefix + ' must be an object')
            continue
        if set(edge) != allowed or any(not isinstance(edge.get(k), str) or not edge[k].strip() for k in allowed):
            errors.append(prefix + ' requires exactly id/from/to/type/explanation/evidence/source as nonempty strings')
            continue
        if not ID.fullmatch(edge['id']) or edge['id'] in edge_ids:
            errors.append(prefix + '.id must be valid and unique')
        edge_ids.add(edge['id'])
        if edge['from'] not in ids or edge['to'] not in ids or edge['from'] == edge['to']:
            errors.append(prefix + ' must connect two different existing framework/rule IDs')
        if edge['type'] not in RELATION_TYPES:
            errors.append(prefix + '.type is unsupported')
        if edge['evidence'] not in ('material', 'inference'):
            errors.append(prefix + '.evidence must be material or inference')


def extension_markup(data):
    if data['meta']['mode'] != 'overview':
        return ''
    options = ['<option value="auto">Ask AI to select suitable methods</option>']
    for name in ('frameworks', 'decisionRules'):
        for item in data.get(name, []):
            key = item.get('id')
            if not key:
                continue
            title = item.get('name') or item.get('do')
            options.append(f'<option value="{escape(key, quote=True)}">{escape(title)}</option>')
    return f'''
<dialog id="methodDialog" class="method-dialog" aria-labelledby="methodTitle">
 <form id="methodForm">
  <div class="method-heading"><h2 id="methodTitle">Apply these methods to my problem</h2>
  <button id="methodClose" type="button" aria-label="Close">×</button></div>
  <p>Describe your problem, copy the prompt, and paste it into your material conversation. This page does not call AI.</p>
  <label for="methodSelect">Choose a method</label><select id="methodSelect">{''.join(options)}</select>
  <label for="methodProblem">My problem (required)</label><textarea id="methodProblem" required maxlength="4000" rows="3"></textarea>
  <label for="methodGoal">Desired outcome (optional)</label><textarea id="methodGoal" maxlength="2000" rows="2"></textarea>
  <label for="methodLimits">Constraints (optional)</label><textarea id="methodLimits" maxlength="2000" rows="2"></textarea>
  <button class="method-primary" type="submit">Generate and copy prompt</button>
  <p id="methodStatus" role="status"></p>
  <label for="methodPrompt">Prompt preview / manual copy</label><textarea id="methodPrompt" readonly rows="7"></textarea>
 </form>
</dialog>'''


def relations_markdown(data):
    nodes = {item.get('id'): item.get('name') or item.get('do') for name in ('frameworks', 'decisionRules') for item in data.get(name, [])}
    edges = data.get('relationships', [])
    if not edges:
        return ''
    lines = ['\n## Relationships', '']
    for edge in edges:
        badge = 'Material evidence' if edge['evidence'] == 'material' else 'Inference for understanding'
        lines += [f"- {nodes[edge['from']]} → {nodes[edge['to']]} ({edge['type']}; {badge})", f"  {edge['explanation']}", f"  Source: {display_source(edge['source'])}", '']
    return '\n'.join(lines)
