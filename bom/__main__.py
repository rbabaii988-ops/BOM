import argparse, json, sys
from . import api

def main():
    parser=argparse.ArgumentParser(description='BOM system: execute one Python API operation with JSON arguments')
    parser.add_argument('operation',nargs='?',help='e.g. bom_project_add; use --list to see operations')
    parser.add_argument('arguments',nargs='?',default='{}',help='JSON object of keyword arguments')
    parser.add_argument('--list',action='store_true'); args=parser.parse_args()
    names=sorted(n for n in dir(api) if n.startswith('bom_') and callable(getattr(api,n)))
    if args.list: print('\n'.join(names)); return 0
    if args.operation not in names: parser.error('Unknown operation; use --list')
    try:
        kwargs=json.loads(args.arguments)
        if not isinstance(kwargs,dict): raise ValueError('Arguments must be a JSON object')
        out=getattr(api,args.operation)(**kwargs)
    except (ValueError,TypeError) as e: out={'success':False,'data':None,'errors':[str(e)],'warnings':[]}
    print(json.dumps(out,indent=2,ensure_ascii=False,default=str)); return 0 if out['success'] else 1
if __name__=='__main__': sys.exit(main())
