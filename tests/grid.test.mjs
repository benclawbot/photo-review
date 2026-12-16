import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const source = fs.readFileSync(new URL('../photo-review.html', import.meta.url), 'utf8').split('<script>')[1].split('</script>')[0];

async function gallery(files) {
  const requests = [];
  const elements = {};
  function element(id) {
    return elements[id] ??= {
      value:'', on:{},
      addEventListener(name, fn) { this.on[name] = fn; },
      querySelectorAll() { return []; },
      querySelector() { return null; },
      showModal() { this.open = true; },
      close() { this.open = false; },
      click() { return this.on.click({currentTarget:this}); }
    };
  }
  const context = vm.createContext({
    document: {querySelector:element, addEventListener(){}},
    CSS: {escape: value=>value},
    setTimeout() {},
    async fetch(url, options) {
      if (url==='/api/files') return {ok:true, json:()=>files};
      const {paths}=JSON.parse(options.body);
      requests.push(paths);
      return {ok:true, json:()=>requests.length===1
        ? {removed:paths.slice(1),failed:[{path:paths[0],error:'busy'}]}
        : {removed:paths,failed:[]}};
    }
  });
  const run = code => vm.runInContext(code, context);
  await run(source);
  return {element,run,requests};
}

test('search-scoped date moves, hidden names and retry of failures only', async () => {
  const files = Array.from({length:25},(_,i)=>({
    name:i ? 'photo'+i:'hidden', path:i ? 'photo'+i:'hidden',
    date:'2026-10-26', type:'JPG', mime:'image/jpeg', size:200
  }));
  const {element,run,requests}=await gallery(files);
  element('#search').value='photo';
  element('#search').on.input();
  const group = checked => element('#grid').on.change({target:{matches:q=>q==='.date-pick',dataset:{date:files[0].date},checked}});
  group(true);
  assert.equal(run('selected.size'),24);
  assert.equal(run("selected.has('hidden')"),false);
  assert.match(element('#grid').innerHTML,/thumb=1/);
  run("selected.add('hidden')");
  group(false);
  assert.equal(run('selected.size'),1);
  group(true);
  element('#delete').click();
  assert.match(element('#names').textContent,/^\[Hidden\] hidden\n/);
  assert.equal(element('#names').textContent.split('\n').length,25);
  await element('#confirmDelete').click();
  assert.equal(run('selected.size'),1);
  assert.match(element('#reasons').textContent,/hidden: busy/);
  run("selected.add('unrelated')");
  element('#retry').click();
  await element('#confirmDelete').click();
  assert.deepEqual(requests[1],['hidden']);
  assert.equal(run("selected.has('unrelated')"),true);
  assert.equal(element('#failures').hidden,true);
});

test('arrows traverse rendered rows, including short groups', async () => {
  const {run} = await gallery([{name:'a',path:'a',date:null,type:'X',mime:'text/plain',size:1},{name:'z',path:'z',date:'2026-12-01',type:'X',mime:'text/plain',size:1}]);
  assert.equal(run('currentPath'),'z');
  const next = run('nextCard');
  const cards=[[0,0],[1,0],[2,0],[0,2],[0,4],[1,4]].map(([offsetLeft,offsetTop],i)=>({dataset:{path:'zabcde'[i]},offsetLeft,offsetTop}));
  for(const [path,key,expected] of [['z','Right','a'],['a','Up','a'],['b','Down','c'],['c','Down','d'],['e','Up','c'],['e','Right','e']]){
    assert.equal(next(cards,path,'Arrow'+key).dataset.path,expected);
  }
});
