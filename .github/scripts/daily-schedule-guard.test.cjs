const {test} = require('node:test');
const assert = require('node:assert/strict');
const {slotStart, priorRun, main} = require('./daily-schedule-guard.cjs');
const current = {id: 20, workflow_id: 5, created_at:'2026-12-02T18:47:00Z'};
test('Dhaka midnight is previous UTC day 18:00', () => {
  assert.equal(slotStart('2026-12-03T04:00:00Z').toISOString(),'2026-12-02T18:00:00.000Z');
});
test('missing primary lets backup own the slot',()=> assert.equal(priorRun(current,[current]),undefined));
test('queued, running, successful and failed runs all prevent costly duplicates',()=> {
  for (const status of ['queued','in_progress','completed'])
    for (const conclusion of [null,'success','failure','cancelled','skipped'])
      assert.equal(priorRun(current,[{id:10,created_at:'2026-12-02T18:00:00Z',status,conclusion}]).id,10);
});
test('yesterday, current and later runs do not suppress backup',()=> {
  assert.equal(priorRun(current,[current,{id:1,created_at:'2026-12-02T17:59:59Z'},{id:30,created_at:'2026-12-02T19:00:00Z'}]),undefined);
});
test('same-second runs choose the smaller run ID',()=> {
  assert.equal(priorRun(current,[{...current,id:19}]).id,19);
  assert.equal(priorRun(current,[{...current,id:21}]),undefined);
});
test('explicit recovery never contacts API or gets suppressed',async()=> {
  let value;
  await main({github:{},context:{eventName:'workflow_dispatch'},core:{setOutput:(_,v)=>value=v,info:()=>{}}});
  assert.equal(value,'true');
});
test('API failure fails closed instead of launching another video',async()=> {
  await assert.rejects(main({context:{eventName:'schedule',repo:{},runId:20},github:{rest:{actions:{getWorkflowRun:async()=>{throw Error('API unavailable');}}}},core:{}}),/API unavailable/);
});
test('scheduled guard scopes query and emits skip output',async()=> {
  let output,query;
  await main({context:{eventName:'schedule',repo:{owner:'o',repo:'r'},runId:20},
    github:{rest:{actions:{getWorkflowRun:async()=>({data:current}),listWorkflowRuns:()=>{}}},paginate:async(_,q)=>{query=q;return [{id:10,created_at:'2026-12-02T18:00:00Z',status:'queued'}];}},
    core:{setOutput:(_,v)=>output=v,info:()=>{},summary:{addHeading(){return this;},addRaw(){return this;},async write(){}}}});
  assert.equal(output,'false');assert.equal(query.workflow_id,5);assert.equal(query.created,'>=2026-12-02T18:00:00.000Z');
});

test('failed and guard-only green runs do not block recovery; publication does',async()=> {
  for (const [conclusion,jobs,expected] of [
    ['failure',[{name:'prepare',conclusion:'failure'}],'true'],
    ['cancelled',[{name:'prepare',conclusion:'cancelled'}],'true'],
    ['success',[{name:'Claim daily generation slot without duplicates',conclusion:'success'},{name:'publish',conclusion:'skipped'}],'true'],
    ['success',[{name:'prepare',conclusion:'success'}],'false'],
    ['failure',[{name:'Publish and verify YouTube',conclusion:'success'},{name:'cleanup',conclusion:'failure'}],'false']]) {
    let output;
    await main({context:{eventName:'schedule',repo:{},runId:20},
      github:{rest:{actions:{getWorkflowRun:async()=>({data:current}),listWorkflowRuns:'runs',listJobsForWorkflowRun:'jobs'}},
        paginate:async(method)=>method==='runs'?[{id:10,created_at:'2026-12-02T18:00:00Z',status:'completed',conclusion}]:jobs},
      core:{setOutput:(_,v)=>output=v,info(){},summary:{addHeading(){return this;},addRaw(){return this;},async write(){}}}});
    assert.equal(output,expected,conclusion+JSON.stringify(jobs));
  }
});
test('job inspection API failure fails closed',async()=> {
  await assert.rejects(main({context:{eventName:'schedule',repo:{},runId:20},
    github:{rest:{actions:{getWorkflowRun:async()=>({data:current}),listWorkflowRuns:'runs',listJobsForWorkflowRun:'jobs'}},
      paginate:async(method)=>{if(method==='jobs')throw Error('jobs unavailable');return [{id:10,created_at:'2026-12-02T18:00:00Z',status:'completed',conclusion:'failure'}];}},core:{}}),/jobs unavailable/);
});
