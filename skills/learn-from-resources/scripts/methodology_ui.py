"""Server-rendered fallbacks for the whole-material view and content sources."""
from html import escape
from methodology import edge_label
from source_presentation import display_source, original_disclosure

def content_sources(unit):
    heading='Original sources'
    note='Unit range; items without a finer locator inherit this range.'
    return '<details class="unit-source-disclosure"><summary>'+heading+'</summary><p>'+escape(display_source(unit['source']))+'</p><small>'+note+'</small>'+original_disclosure(unit['source'])+'</details>'

def overview_markup(data):
    model=data.get('methodology')
    if not model: return ''
    title='Whole-material methodology'
    # Template is moved into the action-rules module by the fixed renderer script.
    body='<section class="whole-method" id="wholeMethod">'
    if model['status']=='not-applicable':
        body+='<p>'+escape(model['problem'])+'</p></section>'
        return '<template id="wholeMethodTemplate">'+body+'</template>'
    body+='<div class="method-map" id="methodMap"></div><div id="methodNodeDetail" class="method-node-detail" aria-live="polite" hidden></div>'
    body+='<details class="whole-text"><summary>'+'Complete structure and sources'+'</summary>'
    body+='<p>'+escape(model['note'])+'</p><p>'+escape(model['outcome'])+'</p>'
    for n in model['nodes']:
        body+='<h4>'+escape(n['title'])+'</h4><p>'+escape(n['action'])+'</p><p>'+escape(n['output'])+'</p>'
        for s in n['sources']: body+='<p class="relation-source">'+escape(display_source(s['source']))+'</p>'+original_disclosure(s['source'])
        linked=[r for r in data.get('decisionRules',[]) if r.get('id') in n['methodIds']]
        if linked:
            body+='<h5>'+'Related action rules'+'</h5>'
            for r in linked:
                body+='<p>'+escape(r['when']+' → '+r['do']+' · '+r['because'])+'</p><p class="relation-source">'+escape(display_source(r['source']))+'</p>'+original_disclosure(r['source'])
    names={n['id']:n['title'] for n in model['nodes']}
    for e in model['edges']:
        relation=' ('+edge_label(e)+')'
        body+='<p>'+escape(names[e['from']]+' → '+names[e['to']]+relation+' · '+e['condition']+' · '+e['handoff']+' · '+e['why'])+'</p><p class="relation-source">'+escape(display_source(e['source']))+'</p>'+original_disclosure(e['source'])
    body+='<div class="method-constraints">'
    for c in model['constraints']: body+='<p title="'+escape(display_source(c['source']),quote=True)+'">'+escape(c['text'])+'</p>'+original_disclosure(c['source'])
    body+='</div></details></section>'
    return '<template id="wholeMethodTemplate">'+body+'</template>'
