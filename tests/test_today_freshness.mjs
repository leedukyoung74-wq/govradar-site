import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync, existsSync} from 'node:fs';
import {runInNewContext} from 'node:vm';

const source = readFileSync('web/today_freshness.js', 'utf8');
const root = {};
runInNewContext(source, {window:root,Date,Number});
const f = root.GovRadarTodayFreshness;
const stamp = {date:'2026-12-02',updated:'2026-12-02T05:46Z',n:{urgent:228,new:119}};

test('KST rollover is 15:00 UTC, not host UTC midnight',()=>{
  assert.equal(f.kstDay(Date.parse('2026-12-02T14:59:59Z')),'2026-12-02');
  assert.equal(f.kstDay(Date.parse('2026-12-02T15:00:00Z')),'2026-12-03');
});

test('current KST collection qualifies before rollover',()=>{
  assert.equal(f.isCurrent(stamp,Date.parse('2026-12-02T14:59:59Z')),true);
});

test('old 228 urgent labels are NOT current at 00:00 KST',()=>{
  assert.equal(f.isCurrent(stamp,Date.parse('2026-12-02T15:00:00Z')),false);
  assert.equal(stamp.n.urgent,228,'source snapshot is preserved without mutating its evidence');
});

test('invalid dates, missing timestamps and future timestamps fail closed',()=>{
  const now=Date.parse('2026-12-02T12:00:00Z');
  assert.equal(f.isCurrent({},now),false);
  assert.equal(f.isCurrent({date:'2026-12-02'},now),false);
  assert.equal(f.isCurrent({date:'2026-12-02',updated:'not-a-date'},now),false);
  assert.equal(f.isCurrent({date:'2026-12-02',updated:'2026-12-02T12:06:00Z'},now),false);
  assert.equal(f.isCurrent(stamp,Infinity),false);
});

test('current-day data older than 36 hours must fail independently',()=>{
  const s={date:'2026-12-03',updated:'2026-12-02T00:00:00Z'};
  assert.equal(f.isCurrent(s,Date.parse('2026-12-03T14:59:59Z')),false);
});

test('all seven generated home pages include freshness guard and last-updated explanation',()=>{
  for(const lang of ['ko','en','es','fr','ar','vi','id']){
    const html=readFileSync('dist/'+lang+'/index.html','utf8');
    assert.ok(html.includes('/assets/today_freshness.js'),lang);
    assert.ok(html.includes('GovRadarTodayFreshness.isCurrent(d)'),lang);
    assert.ok(html.includes('td-up'),lang);
  }
  assert.ok(existsSync('dist/assets/today_freshness.js'));
  assert.equal(readFileSync('dist/assets/today_freshness.js','utf8'),source);
});
