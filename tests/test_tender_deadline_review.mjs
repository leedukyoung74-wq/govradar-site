import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync, existsSync} from 'node:fs';
import {runInNewContext} from 'node:vm';

const JS = readFileSync('web/tender_deadline_review.js', 'utf8');

class Node {
  constructor(name='div') {
    this.tagName = name.toUpperCase();
    this.children = [];
    this.attributes = {};
    this.parentNode = null;
    this.className = '';
    this.textContent = '';
  }
  appendChild(node) {node.parentNode = this; this.children.push(node); return node;}
  setAttribute(key,value) {this.attributes[key] = String(value);}
  querySelector(selector) {
    if (selector === '.tender-review[role=region]') {
      return this.children.find(n => n.className === 'tender-review' && n.attributes.role === 'region') || null;
    }
    return null;
  }
  insertAdjacentElement(where,node) {
    assert.equal(where,'afterend');
    assert.ok(this.parentNode);
    const idx = this.parentNode.children.indexOf(this);
    this.parentNode.children.splice(idx+1,0,node);
    node.parentNode = this.parentNode;
    return node;
  }
  remove() {
    if (!this.parentNode) return;
    const list=this.parentNode.children;
    list.splice(list.indexOf(this),1);
    this.parentNode=null;
  }
}
function setup() {
  const root = {location:{href:'https://radar.wmm-hoa.com/ko/mdb/'}};
  const document = {createElement:(name)=>new Node(name)};
  runInNewContext(JS,{window:root,document,URL});
  const parent=new Node('main'),list=new Node('ul');
  parent.appendChild(list);
  return {render:root.GovRadarTenderDeadlineReview.render, parent,list};
}
function rows(n=1) {
  return Array.from({length:n},(_,i)=>({
    source:'World Bank',deadline_zone_unverified:true,open_status:'LOCAL_DEADLINE_REVIEW',
    title:'Source notice '+i,iso:'TZ',deadline_at:'2026-12-01T10:30',
    url:'https://projects.worldbank.org/en/projects-operations/procurement-detail/OP00481630'
  }));
}
const flatten=(root)=>[root,...root.children.flatMap(flatten)];

test('separate verification panel is hidden for an old feed without review data',()=>{
  const {render,parent,list}=setup();
  assert.equal(render(list,{items:rows()},'ko'),0);
  assert.equal(parent.children.length,1);
  assert.equal(render(list,{},'ko'),0);
});

test('seven languages have specific caution text and never imply an open tender',()=>{
  for(const lang of ['ko','en','es','fr','ar','vi','id']){
    const {render,parent,list}=setup();
    assert.equal(render(list,{deadline_review:rows(2)},lang),2);
    const panel=parent.querySelector('.tender-review[role=region]');
    assert.ok(panel,lang);
    const nodes=flatten(panel);
    assert.equal(nodes.filter(n=>n.tagName==='A').length,2);
    assert.ok(nodes.some(n=>n.tagName==='SUMMARY' && n.textContent.includes('(2)')));
    assert.ok(nodes.some(n=>n.className==='tender-review-note' && n.textContent.length>70),lang);
    assert.equal(nodes.some(n=>n.className.split(/\s+/).includes('hot') || n.className.includes('urgent') || n.className.includes('watch')),false);
    assert.equal(nodes.filter(n=>n.tagName==='BUTTON').length,0);
    assert.equal(nodes.filter(n=>n.tagName==='A').every(n=>n.rel === 'noopener noreferrer nofollow'),true);
  }
});

test('external URL must remain HTTPS and exactly official World Bank domain',()=>{
  const {render,parent,list}=setup();
  const malicious=rows(4);
  malicious[0].url='javascript:alert(1)';
  malicious[1].url='https://projects.worldbank.org.evil.example/phishing';
  malicious[2].url='http://projects.worldbank.org/unsafe';
  render(list,{deadline_review:malicious},'ko');
  const nodes=flatten(parent);
  assert.equal(nodes.filter(n=>n.tagName==='A').length,1);
  assert.equal(nodes.filter(n=>n.tagName==='A')[0].href,malicious[3].url);
});

test('unverified or differently sourced rows are not displayed, same panel is replaced',()=>{
  const {render,parent,list}=setup();
  const a=rows(1)[0],b={...a,source:'SAM.gov (US)'},c={...a,deadline_zone_unverified:false};
  assert.equal(render(list,{deadline_review:[a,b,c]},'en'),1);
  assert.equal(render(list,{deadline_review:[a]},'en'),1);
  assert.equal(parent.children.filter(n=>n.className==='tender-review').length,1);
});

test('malformed values are text only and no HTML injection is possible',()=>{
  const {render,parent,list}=setup();
  const item={...rows(1)[0],title:'<img src=x onerror=alert(1)>'};
  render(list,{deadline_review:[item]},'en');
  const nodes=flatten(parent);
  assert.ok(nodes.some(n=>n.tagName==='STRONG' && n.textContent===item.title));
  assert.equal(nodes.some(n=>n.tagName==='IMG'),false);
});

test('preview contains the exact local script copied by build.py',()=>{
  assert.ok(existsSync('dist/assets/tender_deadline_review.js'),
    'build must copy the reviewed JS into deployable assets');
  assert.equal(readFileSync('dist/assets/tender_deadline_review.js','utf8'),JS);
});
