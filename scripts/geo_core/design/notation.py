"""Canonicalise the model's shorthand without changing its geometry or approved text."""
import copy
import re

def normalize(plan,sheet):
    result=copy.deepcopy(plan)
    text=sheet['copy']
    fields=set(next(iter(sheet.get('items',[])),{}))
    def visit(ops,env=None):
        for j,op in enumerate(ops):
            if not isinstance(op,list) or not op:continue
            kind=op[0]
            if kind=='each' and len(op)==3:
                visit(op[2],op[1])
                continue
            if kind=='T' and len(op)>=2 and isinstance(op[1],str):
                item=op[1]
                if env=='items' and item in fields:op[1]='={'+item+'}'
                elif item in text:pass
                elif item in text.values():op[1]=next(k for k,v in text.items() if v==item)
                elif item.rsplit('.',1)[-1] in text and re.fullmatch(r'[\w.]+',item):op[1]=item.rsplit('.',1)[-1]
                elif item.startswith('^') and item[1:] in sheet.get('context',[]):op[1]='='+item[1:]
                elif not item.startswith(('=','^')) and re.search(r'[\u3400-\u9fff{}]',item):op[1]='='+item
                if env=='rows' and op[1].startswith('='):
                    op[1]=op[1].replace('{q}','{no}')
            if not env and kind in ('T','B','L','D','A'):
                params=op[2:-1] if kind=='T' else op[1:-1]
                if (any(isinstance(x,str) and re.search(r'\bi\b',x) for x in params)
                        or (kind=='T' and re.search(r'\{\w+\}',str(op[1])))):
                    if 'items' in sheet and not sheet.get('rows'):ops[j]=['each','items',[op]]
                    elif sheet.get('rows') and 'items' not in sheet:ops[j]=['each','rows',[op]]
    try:visit(result['ops'])
    except (AttributeError,KeyError,IndexError,TypeError):pass
    return result
