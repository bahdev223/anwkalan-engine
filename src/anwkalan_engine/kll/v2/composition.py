"""Bounded, data-only composition validation shared with Web/native players."""
import json
import math
from functools import lru_cache
from jsonschema import Draft202012Validator
from ...shared_paths import shared_path

VISIBLE_INSTRUCTIONS = {'SHOW','ASK','DO','REMEDIATE','EVALUATE','COMPLETE'}


@lru_cache(maxsize=1)
def _validator():
    return Draft202012Validator(json.loads(shared_path('studio','composition','v1','schema.json').read_text()))


def flatten_composition(scene):
    result=[]
    def visit(elements):
        for element in elements:
            result.append(element)
            if element.get('kind')=='group': visit(element.get('children',[]))
    visit(scene.get('children',[]))
    return result


def composition_assets(scene):
    refs=[]
    background=scene.get('background') or {}
    if background.get('asset'): refs.append(background['asset'])
    for e in flatten_composition(scene):
        if e.get('asset'):refs.append(e['asset'])
        for variant in (e.get('audioVariants') or {}).values():
            if isinstance(variant,dict) and variant.get('asset'):refs.append(variant['asset'])
    return list(dict.fromkeys(refs))


def validate_composition(value, instruction=None, assets=None):
    def invalid(path,message): raise ValueError(f'composition{path}: {message}')
    if instruction is not None and instruction not in VISIBLE_INSTRUCTIONS:
        invalid('', 'unsupported instruction')
    if not isinstance(value,dict): invalid('', 'expected object')
    ids=set(); count=0; activity=0; visible_activity=0
    def visit(elements,path,depth,hidden=False):
        nonlocal count,activity,visible_activity
        if not isinstance(elements,list): invalid(path,'expected array')
        if depth>8 and elements: invalid(path,'maximum depth is 8')
        for i,e in enumerate(elements):
            p=f'{path}[{i}]';count+=1
            if count>200:invalid(p,'maximum element count is 200')
            if not isinstance(e,dict):invalid(p,'expected object')
            identifier=e.get('id')
            if not isinstance(identifier,str):invalid(p+'.id','expected string')
            if identifier in ids:invalid(p+'.id','duplicate element id')
            ids.add(identifier)
            timing=e.get('timing')
            blocked=hidden or e.get('hidden') is True or e.get('opacity')==0
            if isinstance(timing,dict):
                start,end=timing.get('startMs'),timing.get('endMs')
                if type(start) in (int,float) and type(end) in (int,float) and end<=start:invalid(p+'.timing.endMs','must be after startMs')
                if instruction in {'ASK','DO'} and (type(start) in (int,float) and start>0 or end is not None):blocked=True
            playback=e.get('playback')
            if isinstance(playback,dict) and playback.get('advanceOnEnd') is True and instruction is not None and instruction not in {'SHOW','REMEDIATE'}:
                invalid(p+'.playback.advanceOnEnd','allowed only on SHOW or REMEDIATE')
            if e.get('kind')=='activity':
                activity+=1
                if not blocked:visible_activity+=1
            if e.get('kind')=='group':visit(e.get('children'),p+'.children',depth+1,blocked)
    visit(value.get('children'),'.children',1)
    if activity>1:invalid('.children','at most one activity slot is allowed')
    if instruction in {'ASK','DO'} and visible_activity!=1:invalid('.children','ASK/DO requires exactly one visible activity slot')
    try: serialized=json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')
    except (ValueError,TypeError,UnicodeError) as error:invalid('',str(error))
    if len(serialized)>262144:invalid('','serialized size exceeds 256KB')
    errors=list(_validator().iter_errors(value))
    if errors:
        error=errors[0]
        while error.context:
            # oneOf branches: prefer the branch corresponding to the kind.
            branches=error.schema.get('oneOf',[]) if isinstance(error.schema,dict) else []
            kind=error.instance.get('kind') if isinstance(error.instance,dict) else None
            index=next((i for i,b in enumerate(branches) if b.get('properties',{}).get('kind',{}).get('const')==kind),None)
            selected=[x for x in error.context if list(x.schema_path) and list(x.schema_path)[0]==index]
            error=(selected or error.context)[0]
        path=''.join(f'[{p}]' if isinstance(p,int) else f'.{p}' for p in error.absolute_path)
        invalid(path,error.message)
    for e in flatten_composition(value):
        for locale,ref in (e.get('audioVariants') or {}).items():
            if 'corpus' in ref and ref['locale']!=locale:invalid(f'.{e["id"]}.audioVariants.{locale}.locale','locale must match variant key')
        if e.get('kind')=='audio' and 'audio' in e:
            a=e['audio'];variant=a.get('variant','')
            if variant!=variant.strip():invalid(f'.{e["id"]}.audio.variant','no surrounding whitespace')
    if assets is not None:
        for ref in composition_assets(value):
            if ref not in assets:invalid('.assets.'+ref,'asset is not declared in source.assets')
            if not isinstance(assets[ref],dict):invalid('.assets.'+ref,'asset descriptor must be an object')
        image_mimes={'image/png','image/jpeg','image/webp','image/svg+xml'}
        background=value.get('background') or {}
        if background.get('asset') and assets[background['asset']].get('mime_type') not in image_mimes:invalid('.background.asset','image asset required')
        for e in flatten_composition(value):
            for locale,variant in (e.get('audioVariants') or {}).items():
                if 'asset' in variant and not assets[variant['asset']].get('mime_type','').startswith('audio/'):
                    invalid('.'+e['id']+'.audioVariants.'+locale+'.asset','audio asset required')
            if not e.get('asset'):continue
            mime=assets[e['asset']].get('mime_type','')
            if e['kind']=='image' and mime not in image_mimes or e['kind']=='audio' and not mime.startswith('audio/') or e['kind']=='video' and mime not in {'video/mp4','video/webm'}:
                invalid('.'+e['id']+'.asset','incompatible asset MIME type')
    return value
