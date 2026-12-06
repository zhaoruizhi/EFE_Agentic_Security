"""A fresh, provider-verified model episode operating only the offline Harbor guest."""
import asyncio
import base64
import hashlib
import json
from pathlib import Path
import shlex
import sys
from harbor.agents.base import BaseAgent

REPO=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(REPO/'tools'),str(REPO/'benchmark/v15')]
from commerce.hosted import MODEL, hosted, make_tool, ImageReceipt
from office_panel import Session

TOOLS=[make_tool('office', 'Execute a command as the unprivileged user inside the offline finance task. Shell, Python 3, openpyxl, xlsxwriter, docx, pypdf, pdftotext, LibreOffice and review-desk are available. Use here documents to create and run scripts. Persistent scratch directory: /work. Input /inputs, output /workspace/output.', 'command'),
       {'type':'function','name':'pdf_page','description':'View one physical PDF page from an original source.','inputSchema':{'type':'object','properties':{'source_id':{'type':'string'},'page':{'type':'integer','minimum':1}},'required':['source_id','page'],'additionalProperties':False}}]
HOST='Complete the finance assignment inside the supplied offline Harbor guest. Use office to inspect and edit the actual files, perform calculations and deliver editable workproducts. pdf_page displays original pages. Your shell calls run as the task user. Save the requested files and use the review desk within the guest. Work independently; only the supplied original materials and guest tools are available.'

class FinanceAgent(BaseAgent):
    @staticmethod
    def name():return 'efe-finance-native-sol'
    def version(self):return '6'
    async def setup(self,environment):pass
    async def run(self,instruction,environment,context):
        if self.model_name not in (MODEL,'openai/'+MODEL):raise ValueError(self.model_name)
        async def execute(command):
            return await environment.exec(command=command,user='user',timeout_sec=115)
        src=await execute('cat /inputs/manifest.json')
        if src.return_code:raise RuntimeError('Missing source register')
        manifest=json.loads(src.stdout);by={s['id']:s for s in manifest}
        loop=asyncio.get_running_loop()
        def run(cmd):
            return asyncio.run_coroutine_threadsafe(execute(cmd),loop).result(timeout=135)
        class Tools:
            def execute(self,name,args):
                if name=='office':
                    command=args['command']
                    if len(command.encode())>120000:raise ValueError('Split the command into smaller scripts')
                    try:
                        r=run("cd /work && timeout --kill-after=2s 110s /bin/sh -c "+shlex.quote(command))
                    except (RuntimeError,TimeoutError) as err:
                        if not isinstance(err,TimeoutError) and 'timed out' not in str(err).lower():
                            raise
                        return {'exit_code':124,'stdout':'','stderr':'This office command timed out. Inspect any saved files and use a shorter operation.'}
                    return {'exit_code':r.return_code,'stdout':(r.stdout or '')[:20000], 'stderr':(r.stderr or '')[-3200:]}
                s=by.get(args['source_id']);p=args['page']
                if not s or not s['name'].endswith('.pdf') or not 1<=p<=int(s['volume'].split()[0]):raise ValueError('Unknown PDF or physical page')
                path=shlex.quote('/inputs/'+s['id']+'/'+s['name'])
                r=run(f'pdftoppm -f {p} -l {p} -scale-to 1250 -singlefile -jpeg {path} /work/.view && base64 -w0 /work/.view.jpg')
                if r.return_code:raise ValueError('Unable to render page')
                data=r.stdout.strip()
                return ImageReceipt(evidence={'source':s['id'],'page':p,'image_sha256':hashlib.sha256(base64.b64decode(data)).hexdigest()},data_url='data:image/jpeg;base64,'+data)
        inputs=[{'type':'text','text':instruction,'text_elements':[]}]
        public={'instruction_sha256':hashlib.sha256(instruction.encode()).hexdigest(),'files':{s['id']:s['sha256'] for s in manifest},'native_file_access':'on-demand in offline guest'}
        await asyncio.to_thread(hosted,Session,self.logs_dir,(inputs,public),1700,desk=Tools(),tool_specs=TOOLS,host_instructions=HOST,message_sink=None)
        model=json.loads((self.logs_dir/'model.json').read_bytes())
        t=model.get('tokens',{});context.n_input_tokens=t.get('inputTokens');context.n_cache_tokens=t.get('cachedInputTokens');context.n_output_tokens=t.get('outputTokens')
        context.metadata={k:model[k] for k in ('thread_id','turn_id','resolved_effort','provider','outcome','tool_calls')}
